"""HC-LAY-001..013, HC-PKG-001..007 and HC-CYC-001..005 -- backend import layering
(AGU-LAYERS), deep-package roots (BACKEND-PACKAGE-BOUNDARIES) and import cycles
(BACKEND-IMPORT-CYCLES).

Layers, top to bottom (a module may import only from its own tier or below)::

    main.py
    api
    modules
    core, monitoring, security   (shared infrastructure tier)
    models

Placement of monitoring/ and security/: they are middleware and health
plumbing. core/ imports them (core/logging_setup.py -> monitoring.correlation,
modules/agent/metrics.py -> monitoring.metrics) and they import core
(monitoring/health.py -> core.auth, security/input_validator.py ->
core.config). Putting them above core would make today's core -> monitoring
edge a violation that is not a real design fault; putting them below core
would make their core imports violations. So they share core's tier: they may
import core, monitoring, security and models, and may not import modules,
api or main. That also closes the obvious loophole: core cannot reach modules
through security, because security itself may not import modules.

Banned (each one is a rule, not a style preference):

1. ``layer``   -- an import from a higher tier (modules or core importing api,
   core importing modules, models importing core/monitoring/security/modules,
   anything but main importing main). Sole carve-out: FOUNDATION, three
   (module, name) pairs that models/ may import from core/ (see below).
2. ``api``     -- one api router module importing another. api/__init__.py,
   the aggregator that includes the routers, is exempt for its own
   ``api.<router>`` imports only.
3. ``private`` -- importing a leading-underscore name from another module
   (``from x import _name``). Dunder names are not private. Attribute use
   (``x._name``) is out of scope: only import statements are checked.

4. ``tests``   -- product code importing test code (``tests.*``). Product must
   never depend on tests: they change freely and may hold fixtures.

Scope: every .py under api, modules, core, models, monitoring, security and
main.py, parsed with the stdlib ``ast`` module. Module-level and in-function
imports both count, including ``if TYPE_CHECKING`` imports. Relative imports
are resolved. Imports of third-party code and of unlayered first-party
packages (scripts, migrations) are ignored. Known gap: scripts.* stays unlayered
because runtime product helpers live there (api/backup.py imports scripts.backup).
Product code importing ``tests.*`` is its own banned kind (4 below).

Allowlist: scripts/baselines/layers.json holds today's edges. An entry is one
distinct (importer, imported, name, kind). A second import of the same thing
in the same importer module (for example a duplicate in-function import) is
the same edge, so it needs no entry; a new import in a NEW importer module is
a different entry and always fails. Counting occurrences instead would turn
every unrelated refactor of a line into baseline churn without making the
boundary any stricter. The allowlist only shrinks: an entry whose edge no
longer exists fails the test until it is deleted.

Package roots (HC-PKG, a second rule on the same scan): modules.agent,
core.llm and modules.wearables (``DEEP_PACKAGES``) are deep packages. A product
module outside one may import its root only (``import modules.agent``,
``from modules.agent import run_agent``), never a module inside it
(``from modules.agent.graph import x``). Files inside the package, and inside
its subpackages, import each other freely. One level only: modules.agent.guardrails
is internal to modules.agent, not a deep package of its own.

What counts as "imported": the module the statement loads, resolved with the
same ``_module_files``/``_resolve_from`` as the layer rule. ``from pkg import x``
where ``pkg.x`` is a module is an import of ``pkg.x`` (so ``from modules.agent
import graph`` is reported, ``from modules.agent import some_name`` is not).
``from pkg.sub import x`` imports ``pkg.sub.x`` when that is a module, else
``pkg.sub`` itself, which is an internal module and is reported. Module-level,
in-function, relative and ``TYPE_CHECKING`` imports all count. An edge is
keyed by (importer, imported module) with no name: a repeat import of the
same internal module by the same importer is the same edge.

Baseline: scripts/baselines/packages.json (a new file; layers.json is not
touched). It holds today's internal imports, only shrinks, and a new entry is
never the fix: export the name from the package root, keep that export list
small, and import it from the root.

What a green suite could miss: a dynamic import (importlib, a string passed to
a loader) is invisible to an AST scan; attribute access through an allowed root
import is not checked; the rule says nothing about whether a package root is a
good interface; and tests (tests/) are not scanned, so they may still reach
internals.

Import cycles (HC-CYC, a third rule on the same import walk, ``iter_imports``):
two graphs over the product modules, an edge per resolved import to another
product module (the module the statement loads, as above; self-edges ignored).
The module-level graph holds imports that run when the module is imported: not
inside a def or lambda, not under ``if TYPE_CHECKING:`` or ``if
typing.TYPE_CHECKING:`` (class bodies, try/except, plain ``if`` and the ``else``
of a TYPE_CHECKING test do run). The lazy graph adds in-function imports.
TYPE_CHECKING imports never run, so they are in neither graph. A cycle is a
strongly connected component of two or more modules.

- Module-level cycle: fails. There is no baseline (0 today). Fix: move the shared
  name down a layer, or pass it in as an argument; a lazy import is not a fix.
- Lazy cycles: the modules that sit in any lazy cycle must equal
  scripts/baselines/import_cycles.json. A module that joins a cycle fails; a
  baselined module no longer in any cycle fails as stale. The baseline only
  shrinks.

Known limits, on top of the dynamic-import gap above: a new lazy edge between two
modules already in the same baselined cycle is not caught (the baseline is by
module, not by edge); importing ``a.b.c`` also runs ``a/__init__`` and
``a/b/__init__``, which is not modelled (adding those edges merges the lazy graph
into one 108-module component, which is not the rule); ``if not TYPE_CHECKING:``
and ``if TYPE_CHECKING and x:`` are not recognised as guards; and scripts/ and
migrations/ are unscanned, so a cycle through them is not seen.
"""

from __future__ import annotations

import ast
import json
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALLOWLIST_PATH = Path(__file__).resolve().parents[3] / "scripts" / "baselines" / "layers.json"
PACKAGES_PATH = Path(__file__).resolve().parents[3] / "scripts" / "baselines" / "packages.json"
CYCLES_PATH = Path(__file__).resolve().parents[3] / "scripts" / "baselines" / "import_cycles.json"

# Lower rank = higher layer. A module may import equal or greater rank only.
LAYER_RANK = {
    "main": 0,
    "api": 1,
    "modules": 2,
    "core": 3,
    "monitoring": 3,
    "security": 3,
    "models": 4,
}
SCAN_ROOTS = ("api", "modules", "core", "models", "monitoring", "security")

# models/ may import exactly these names from core/ and nothing else there. The
# declarative bases and the time helper live in core by design; moving them would
# touch an ask-first file (core/profile_database.py). Name-level, not whole modules.
FOUNDATION = frozenset(
    {
        ("core.database", "Base"),
        ("core.profile_database", "ProfileDatabaseBase"),
        ("core.time", "utcnow"),
    }
)

KIND_LAYER = "layer"
KIND_API = "api"
KIND_PRIVATE = "private"
KIND_TESTS = "tests"
KIND_PACKAGE = "package"

# Deep packages: outside code imports the root only. One level; subpackages
# (modules.agent.guardrails, modules.agent.nodes) are internal to their package.
DEEP_PACKAGES = ("modules.agent", "core.llm", "modules.wearables")


class Edge(NamedTuple):
    importer: str
    imported: str
    name: str | None
    kind: str


def _sort_key(edge: Edge) -> tuple[str, str, str, str]:
    return (edge.kind, edge.importer, edge.imported, edge.name or "")


def _module_files(root: Path) -> dict[str, Path]:
    """Map dotted module name -> file for every product module under root."""
    files: dict[str, Path] = {}
    main = root / "main.py"
    if main.is_file():
        files["main"] = main
    for pkg in SCAN_ROOTS:
        base = root / pkg
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            parts = list(path.relative_to(root).with_suffix("").parts)
            if parts[-1] == "__init__":
                parts = parts[:-1]
            files[".".join(parts)] = path
    return files


def _package_of(module: str, path: Path) -> str:
    """Dotted package that relative imports in this module resolve against."""
    if path.name == "__init__.py":
        return module
    return module.rpartition(".")[0]


def _resolve_from(node: ast.ImportFrom, module: str, path: Path) -> str | None:
    """Absolute dotted base module of a ``from`` import, or None if unresolvable."""
    if node.level == 0:
        return node.module
    package = _package_of(module, path)
    parts = package.split(".") if package else []
    drop = node.level - 1
    if drop > len(parts):
        return None
    parts = parts[: len(parts) - drop]
    if node.module:
        parts.append(node.module)
    return ".".join(parts) or None


def _layer_of(module: str) -> str | None:
    top = module.split(".")[0]
    return top if top in LAYER_RANK else None


def _is_private(name: str) -> bool:
    return name.startswith("_") and not (name.startswith("__") and name.endswith("__"))


def _classify(importer: str, imported: str, name: str | None) -> list[Edge]:
    """Layer and api-router edges for one resolved import."""
    out: list[Edge] = []
    src, dst = _layer_of(importer), _layer_of(imported)
    if src is None:
        return out
    if imported.split(".")[0] == "tests":
        out.append(Edge(importer, imported, name, KIND_TESTS))
        return out
    if dst is None:
        return out
    if src == "models" and (imported, name) in FOUNDATION:
        return out
    if LAYER_RANK[dst] < LAYER_RANK[src]:
        out.append(Edge(importer, imported, name, KIND_LAYER))
    if src == "api" and dst == "api" and importer != imported:
        aggregator_include = importer == "api" and imported.startswith("api.")
        if not aggregator_include:
            out.append(Edge(importer, imported, name, KIND_API))
    return out


CTX_MODULE = "module"  # runs when the module is imported
CTX_FUNCTION = "function"  # inside a def or lambda: runs when it is called
CTX_TYPE_CHECKING = "type_checking"  # under ``if TYPE_CHECKING:``: never runs


class ImportRef(NamedTuple):
    """One resolved import, one per imported name.

    ``imported`` is the module the statement loads: the submodule when
    ``from base import x`` names one, else ``base``. ``name`` is the imported
    name when ``imported`` is not itself that name (None for a plain ``import``,
    a star import or a submodule). ``base`` and ``member`` are the raw
    ``from base import member`` parts (None for a plain ``import``).
    """

    importer: str
    imported: str
    name: str | None
    context: str
    base: str | None
    member: str | None


def _is_type_checking_test(test: ast.expr) -> bool:
    if isinstance(test, ast.Name):
        return test.id == "TYPE_CHECKING"
    return isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"


def _walk_with_context(tree: ast.AST) -> Iterator[tuple[ast.AST, str]]:
    """Every node with the context it runs in (a TYPE_CHECKING body stays TYPE_CHECKING)."""
    stack: list[tuple[ast.AST, str]] = [(tree, CTX_MODULE)]
    while stack:
        node, ctx = stack.pop()
        yield node, ctx
        if isinstance(node, ast.If) and _is_type_checking_test(node.test):
            stack.extend((child, CTX_TYPE_CHECKING) for child in node.body)
            stack.extend((child, ctx) for child in node.orelse)
            continue
        child_ctx = ctx
        if ctx == CTX_MODULE and isinstance(
            node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
        ):
            child_ctx = CTX_FUNCTION
        stack.extend((child, child_ctx) for child in ast.iter_child_nodes(node))


def iter_imports(module: str, path: Path, files: dict[str, Path]) -> Iterator[ImportRef]:
    """Every import in one product module, resolved the way both scanners need.

    The one import walk: the layer, package and cycle rules all read it, so they
    cannot drift apart on how an import is resolved. Relative imports are
    resolved; an unresolvable one is skipped. Each rule applies its own filter.
    """
    tree = ast.parse(path.read_bytes(), filename=str(path))
    for node, ctx in _walk_with_context(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield ImportRef(module, alias.name, None, ctx, None, None)
        elif isinstance(node, ast.ImportFrom):
            base = _resolve_from(node, module, path)
            if base is None:
                continue
            for alias in node.names:
                submodule = f"{base}.{alias.name}"
                if alias.name == "*":
                    yield ImportRef(module, base, None, ctx, base, alias.name)
                elif submodule in files:
                    yield ImportRef(module, submodule, None, ctx, base, alias.name)
                else:
                    yield ImportRef(module, base, alias.name, ctx, base, alias.name)


def scan_tree(root: Path) -> list[Edge]:
    """Every distinct violating edge in the tree under ``root``, sorted."""
    files = _module_files(root)
    edges: set[Edge] = set()
    for module, path in files.items():
        for ref in iter_imports(module, path, files):
            if ref.base is not None and (
                _layer_of(ref.base) is None and ref.base.split(".")[0] != "tests"
            ):
                continue
            edges.update(_classify(module, ref.imported, ref.name))
            if ref.member is not None and _is_private(ref.member) and ref.base != module:
                edges.add(Edge(module, ref.base, ref.member, KIND_PRIVATE))
    return sorted(edges, key=_sort_key)


def load_allowlist(path: Path) -> list[Edge]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Edge(e["importer"], e["imported"], e["name"], e["kind"]) for e in data["entries"]]


def compare(found: list[Edge], allowed: list[Edge]) -> tuple[list[Edge], list[Edge]]:
    """Return (new violations not in the allowlist, stale allowlist entries)."""
    found_set, allowed_set = set(found), set(allowed)
    new = sorted(found_set - allowed_set, key=_sort_key)
    stale = sorted(allowed_set - found_set, key=_sort_key)
    return new, stale


def format_violation(edge: Edge) -> str:
    name = edge.name or edge.imported
    head = f"Layer violation: {edge.importer} imports {edge.imported}"
    if edge.name:
        head += f" ({edge.name})"
    head += ". "
    tail = " Do not add an allowlist entry."
    if edge.kind == KIND_TESTS:
        return (
            f"Layer violation: {edge.importer} imports test code {edge.imported}"
            + (f" ({edge.name})" if edge.name else "")
            + ". Why banned: product code must not depend on tests; tests can change "
            "freely and may hold fixtures. Fix: move the shared helper into modules/ "
            "(or core/) and import it from both. Do not add an allowlist entry."
        )
    if edge.kind == KIND_LAYER and _layer_of(edge.importer) == "models":
        return (
            head + "Why banned: models/ is the bottom layer; it may import only "
            "core.database.Base, core.profile_database.ProfileDatabaseBase and "
            "core.time.utcnow. "
            f"Fix: move {name} into models/ or pass it in as an argument." + tail
        )
    if edge.kind == KIND_LAYER:
        # Tier of the imported module decides where the shared code should move.
        if _layer_of(edge.imported) == "api":
            fix = (
                f"move {name} into modules/ (or core/ if it has no feature logic), "
                "import it from there in both places, and delete the allowlist entry "
                "for this edge."
            )
        else:
            fix = (
                f"move {name} down into core/ (or models/ if it is only data shape), "
                "import it from there in both places, and delete the allowlist entry "
                "for this edge. A lazy in-function import is not a fix."
            )
        return (
            head + "Why banned: a layer must not import from a higher one (top to bottom: "
            "main, api, modules, core/monitoring/security, models); it creates the import cycles that the "
            '"# lazy:" imports work around, and couples safety logic to HTTP code. '
            f"Fix: {fix}" + tail
        )
    if edge.kind == KIND_API:
        return (
            head + "Why banned: api routers must not import each other; a router that "
            "reaches into another router couples endpoints and creates import cycles. "
            f"Fix: move {name} into modules/ (or core/ if it has no feature logic) and "
            "import it from there in both routers, then delete the allowlist entry for "
            "this edge." + tail
        )
    return (
        head + "Why banned: a leading-underscore name is private to its module; importing "
        "it freezes an internal detail as an API and breaks silently on rename. "
        f"Fix: make {name} public (drop the underscore) or add a public wrapper in "
        f"{edge.imported}, import that, and delete the allowlist entry for this edge." + tail
    )


def format_stale(edge: Edge) -> str:
    return (
        f"Stale allowlist entry: {edge.importer} -> {edge.imported} "
        f"(name={edge.name!r}, kind={edge.kind}) no longer exists in the tree. "
        "Why: the allowlist only shrinks. Fix: delete this entry from "
        "scripts/baselines/layers.json. Do not leave it as a placeholder for a "
        "future violation."
    )


def check_tree(root: Path, allowed: list[Edge]) -> list[str]:
    """All failure messages for a tree against an allowlist (empty = pass)."""
    new, stale = compare(scan_tree(root), allowed)
    return [format_violation(e) for e in new] + [format_stale(e) for e in stale]


def _deep_package_of(module: str) -> str | None:
    """The deep package a module lives inside (not the root itself), or None."""
    for pkg in DEEP_PACKAGES:
        if module.startswith(f"{pkg}."):
            return pkg
    return None


def _inside(module: str, pkg: str) -> bool:
    return module == pkg or module.startswith(f"{pkg}.")


def scan_package_tree(root: Path) -> list[Edge]:
    """Every distinct (importer, internal module) edge into a deep package, sorted."""
    files = _module_files(root)
    edges: set[Edge] = set()

    def consider(importer: str, imported: str) -> None:
        pkg = _deep_package_of(imported)
        if pkg is not None and not _inside(importer, pkg):
            edges.add(Edge(importer, imported, None, KIND_PACKAGE))

    for module, path in files.items():
        for ref in iter_imports(module, path, files):
            consider(module, ref.imported)
    return sorted(edges, key=_sort_key)


def load_package_baseline(path: Path) -> list[Edge]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Edge(e["importer"], e["imported"], None, KIND_PACKAGE) for e in data["entries"]]


def format_package_violation(edge: Edge) -> str:
    pkg = _deep_package_of(edge.imported) or edge.imported
    init = f"{pkg.replace('.', '/')}/__init__.py"
    return (
        f"Package boundary violation: {edge.importer} imports {edge.imported}, which is "
        f"inside {pkg}. Why banned: {pkg} is a deep package; code outside it may use its "
        "root only, so the package can change inside without touching its importers. "
        f"Fix: export the name from {init} (keep that export list small) and import it "
        f"from {pkg} instead. Do not add a baseline entry."
    )


def format_package_stale(edge: Edge) -> str:
    return (
        f"Stale package baseline entry: {edge.importer} -> {edge.imported} no longer "
        "exists in the tree. Why: the baseline only shrinks. Fix: delete this entry "
        "from scripts/baselines/packages.json. Do not leave it as a placeholder for a "
        "future violation."
    )


def check_package_tree(root: Path, allowed: list[Edge]) -> list[str]:
    """All failure messages for a tree against the package baseline (empty = pass)."""
    new, stale = compare(scan_package_tree(root), allowed)
    return [format_package_violation(e) for e in new] + [format_package_stale(e) for e in stale]


def import_graph(root: Path, *, lazy: bool) -> dict[str, set[str]]:
    """Product module -> product modules it imports.

    ``lazy=False``: imports that run on import. ``lazy=True``: those plus
    in-function imports. TYPE_CHECKING imports are in neither.
    """
    files = _module_files(root)
    wanted = {CTX_MODULE, CTX_FUNCTION} if lazy else {CTX_MODULE}
    graph: dict[str, set[str]] = {module: set() for module in files}
    for module, path in files.items():
        for ref in iter_imports(module, path, files):
            if ref.context in wanted and ref.imported in files and ref.imported != module:
                graph[module].add(ref.imported)
    return graph


def find_cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    """Strongly connected components of two or more nodes (iterative Tarjan), sorted."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    cycles: list[list[str]] = []
    for start in sorted(graph):
        if start in index:
            continue
        index[start] = low[start] = len(index)
        stack.append(start)
        on_stack.add(start)
        work = [(start, iter(sorted(graph[start])))]
        while work:
            node, neighbours = work[-1]
            for nxt in neighbours:
                if nxt not in index:
                    index[nxt] = low[nxt] = len(index)
                    stack.append(nxt)
                    on_stack.add(nxt)
                    work.append((nxt, iter(sorted(graph[nxt]))))
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            else:
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[node])
                if low[node] == index[node]:
                    component = []
                    while True:
                        member = stack.pop()
                        on_stack.discard(member)
                        component.append(member)
                        if member == node:
                            break
                    if len(component) >= 2:
                        cycles.append(sorted(component))
    return sorted(cycles)


def load_cycle_baseline(path: Path) -> list[str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [e["module"] for e in data["entries"]]


def format_module_cycle(members: list[str]) -> str:
    return (
        f"Module-level import cycle: {', '.join(members)}. Why banned: these modules "
        "import each other while they load, so whether the app starts depends on which "
        "one is imported first. Fix: move the shared name down a layer (into a lower "
        "module both can import), or pass it in as an argument; a lazy (in-function) "
        "import is not a fix; there is no baseline for this rule."
    )


def format_new_cycle_member(module: str) -> str:
    return (
        f"Import cycle: {module} sits in a lazy import cycle (a loop that closes only "
        "through in-function imports) and is not in the baseline. Why banned: the lazy "
        "import hides a loop between these modules, and a later move to module level "
        "breaks startup. Fix: break the cycle by moving the shared name down a layer or "
        "passing it in as an argument; do not add a baseline entry."
    )


def format_stale_cycle_member(module: str) -> str:
    return (
        f"Stale cycle baseline entry: {module} is in no lazy import cycle any more. "
        "Why: the baseline only shrinks. Fix: delete this entry from "
        "scripts/baselines/import_cycles.json. Do not leave it as a placeholder for a "
        "future cycle."
    )


def check_module_cycles(root: Path) -> list[str]:
    """One failure message per module-level import cycle (empty = pass)."""
    return [format_module_cycle(c) for c in find_cycles(import_graph(root, lazy=False))]


def check_lazy_cycles(root: Path, baseline: list[str]) -> list[str]:
    """Failure messages for lazy-cycle members that differ from the baseline."""
    members = {m for cycle in find_cycles(import_graph(root, lazy=True)) for m in cycle}
    allowed = set(baseline)
    return [format_new_cycle_member(m) for m in sorted(members - allowed)] + [
        format_stale_cycle_member(m) for m in sorted(allowed - members)
    ]


# --------------------------------------------------------------------------
# Real tree
# --------------------------------------------------------------------------


def test_hc_lay_001_real_tree_matches_allowlist():
    messages = check_tree(BACKEND_DIR, load_allowlist(ALLOWLIST_PATH))
    assert not messages, "\n\n".join(messages)


def test_hc_lay_002_allowlist_is_sorted_distinct_and_well_formed():
    raw = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
    entries = raw["entries"]
    for entry in entries:
        assert set(entry) == {"importer", "imported", "name", "kind"}, entry
        assert entry["kind"] in {KIND_LAYER, KIND_API, KIND_PRIVATE, KIND_TESTS}, entry
    edges = load_allowlist(ALLOWLIST_PATH)
    assert edges == sorted(edges, key=_sort_key), "layers.json entries must be sorted"
    assert len(set(edges)) == len(edges), "layers.json has duplicate entries"
    assert ALLOWLIST_PATH.read_text(encoding="utf-8") == _dump(edges), (
        "layers.json is not in canonical form (indent=2, trailing newline)"
    )


def _dump(edges: list[Edge]) -> str:
    payload = {
        "description": (
            "Today's backend layering violations (see tests/test_layer_boundaries.py). "
            "The allowlist only shrinks: never add an entry, fix the import instead."
        ),
        "entries": [e._asdict() for e in sorted(edges, key=_sort_key)],
    }
    return json.dumps(payload, indent=2) + "\n"


def _dump_packages(edges: list[Edge]) -> str:
    payload = {
        "description": (
            "Today's imports of a module inside a deep package (modules.agent, core.llm, "
            "modules.wearables) from outside it (see tests/test_layer_boundaries.py). "
            "The baseline only shrinks: never add an entry, export the name from the "
            "package root instead."
        ),
        "entries": [
            {"importer": e.importer, "imported": e.imported} for e in sorted(edges, key=_sort_key)
        ],
    }
    return json.dumps(payload, indent=2) + "\n"


def _dump_cycles(modules: list[str]) -> str:
    payload = {
        "description": (
            "Modules that sit in an import cycle closed only through in-function imports "
            "(see tests/test_layer_boundaries.py). The baseline only shrinks: never add an "
            "entry, break the cycle instead."
        ),
        "entries": [{"module": m} for m in sorted(modules)],
    }
    return json.dumps(payload, indent=2) + "\n"


# --------------------------------------------------------------------------
# Test of the test: fake trees through the same checker
# --------------------------------------------------------------------------


def _write_tree(root: Path, files: dict[str, str]) -> Path:
    for rel, body in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


_CLEAN = {
    "main.py": "from api import docs\nfrom core import base\n",
    "api/__init__.py": "from api.docs import router\nfrom . import notes\n",
    "api/docs.py": "from modules import svc\nfrom core.base import helper\nrouter = 1\n",
    "api/notes.py": "from models.item import Item\nfrom core import base\n",
    "modules/__init__.py": "",
    "modules/svc.py": "from core.base import helper\nfrom models.item import Item\nfrom . import util\n",
    "modules/util.py": "from core.base import helper\n",
    "core/__init__.py": "",
    "core/base.py": "from models.item import Item\nfrom monitoring.corr import get_id\n",
    "monitoring/__init__.py": "",
    "monitoring/corr.py": "from core.base import helper\n",
    "security/__init__.py": "",
    "security/mw.py": "from monitoring.corr import get_id\nfrom core import base\n",
    "models/__init__.py": "",
    "models/item.py": "from . import other\n",
    "models/other.py": "",
}


def test_hc_lay_003_clean_fake_tree_passes(tmp_path):
    root = _write_tree(tmp_path, _CLEAN)
    assert scan_tree(root) == []
    assert check_tree(root, []) == []


def test_hc_lay_004_planted_modules_to_api_import_is_reported(tmp_path):
    files = dict(_CLEAN)
    files["modules/svc.py"] += "def f():\n    from api.docs import router\n"
    edges = scan_tree(_write_tree(tmp_path, files))
    assert Edge("modules.svc", "api.docs", "router", KIND_LAYER) in edges
    messages = check_tree(tmp_path, [])
    assert any(
        m.startswith("Layer violation: modules.svc imports api.docs (router).")
        and "Do not add an allowlist entry." in m
        and "Fix: move router into modules/" in m
        for m in messages
    ), messages


def test_hc_lay_005_planted_core_to_modules_import_is_reported(tmp_path):
    files = dict(_CLEAN)
    files["core/base.py"] += "import modules.util\n"
    edges = scan_tree(_write_tree(tmp_path, files))
    assert Edge("core.base", "modules.util", None, KIND_LAYER) in edges


def test_hc_lay_006_planted_api_to_api_import_is_reported(tmp_path):
    files = dict(_CLEAN)
    files["api/notes.py"] += "from api.docs import router\n"
    files["api/docs.py"] += "from .notes import thing\n"
    edges = scan_tree(_write_tree(tmp_path, files))
    assert Edge("api.notes", "api.docs", "router", KIND_API) in edges
    assert Edge("api.docs", "api.notes", "thing", KIND_API) in edges
    # the aggregator's own includes are not reported
    assert not [e for e in edges if e.importer == "api"]


def test_hc_lay_007_planted_private_name_import_is_reported(tmp_path):
    files = dict(_CLEAN)
    files["modules/util.py"] += "from core.base import _secret, __version__\n"
    edges = scan_tree(_write_tree(tmp_path, files))
    assert Edge("modules.util", "core.base", "_secret", KIND_PRIVATE) in edges
    assert not [e for e in edges if e.name == "__version__"]
    messages = check_tree(tmp_path, [])
    assert any("modules.util imports core.base (_secret)" in m for m in messages)


def test_hc_lay_008_infra_tier_is_not_a_loophole(tmp_path):
    files = dict(_CLEAN)
    files["security/mw.py"] += "from modules import svc\n"
    files["monitoring/corr.py"] += "from api import docs\n"
    files["models/item.py"] += "from core.base import helper\n"
    edges = scan_tree(_write_tree(tmp_path, files))
    assert Edge("security.mw", "modules.svc", None, KIND_LAYER) in edges
    assert Edge("monitoring.corr", "api.docs", None, KIND_LAYER) in edges
    assert Edge("models.item", "core.base", "helper", KIND_LAYER) in edges
    # nothing may import main
    files["core/base.py"] += "import main\n"
    assert Edge("core.base", "main", None, KIND_LAYER) in scan_tree(_write_tree(tmp_path, files))


def test_hc_lay_009_allowlist_hides_known_edge_but_not_a_new_importer(tmp_path):
    files = dict(_CLEAN)
    files["modules/svc.py"] += "from api.docs import router\n"
    root = _write_tree(tmp_path, files)
    known = Edge("modules.svc", "api.docs", "router", KIND_LAYER)
    assert check_tree(root, [known]) == []
    # a duplicate import of the same thing in the same importer is the same edge
    files["modules/svc.py"] += "def f():\n    from api.docs import router\n"
    root = _write_tree(tmp_path, files)
    assert check_tree(root, [known]) == []
    # the same import in a NEW importer module must fail
    files["modules/util.py"] += "from api.docs import router\n"
    root = _write_tree(tmp_path, files)
    messages = check_tree(root, [known])
    assert len(messages) == 1 and "modules.util imports api.docs" in messages[0]


def test_hc_lay_010_stale_allowlist_entry_fails(tmp_path):
    root = _write_tree(tmp_path, _CLEAN)
    gone = Edge("modules.svc", "api.docs", "router", KIND_LAYER)
    messages = check_tree(root, [gone])
    assert len(messages) == 1
    assert "Stale allowlist entry" in messages[0]
    assert "delete this entry" in messages[0].lower()
    assert "only shrinks" in messages[0]


def test_hc_lay_011_models_may_import_only_the_foundation_names_from_core(tmp_path):
    files = dict(_CLEAN)
    files["core/database.py"] = ""
    files["core/profile_database.py"] = ""
    files["core/time.py"] = ""
    files["models/item.py"] = (
        "from core.database import Base\n"
        "from core.profile_database import ProfileDatabaseBase\n"
        "from core.time import utcnow\n"
    )
    root = _write_tree(tmp_path, files)
    assert scan_tree(root) == []
    files["models/other.py"] = "from core.database import some_other_name\n"
    edges = scan_tree(_write_tree(tmp_path, files))
    assert edges == [Edge("models.other", "core.database", "some_other_name", KIND_LAYER)]
    assert check_tree(root, []) == [
        "Layer violation: models.other imports core.database (some_other_name). "
        "Why banned: models/ is the bottom layer; it may import only core.database.Base, "
        "core.profile_database.ProfileDatabaseBase and core.time.utcnow. "
        "Fix: move some_other_name into models/ or pass it in as an argument. "
        "Do not add an allowlist entry."
    ]


def test_hc_lay_012_bom_prefixed_file_is_still_checked(tmp_path):
    files = dict(_CLEAN)
    files["modules/util.py"] = "\ufefffrom api.docs import router\n"
    files["core/cookie.py"] = "# -*- coding: utf-8 -*-\nfrom modules import svc\n"
    edges = scan_tree(_write_tree(tmp_path, files))
    assert Edge("modules.util", "api.docs", "router", KIND_LAYER) in edges
    assert Edge("core.cookie", "modules.svc", None, KIND_LAYER) in edges


def test_hc_lay_013_product_code_importing_tests_is_reported(tmp_path):
    files = dict(_CLEAN)
    files["core/base.py"] += "def f():\n    from tests.helpers import make\n"
    files["modules/util.py"] += "import tests.fixtures\n"
    edges = scan_tree(_write_tree(tmp_path, files))
    assert Edge("core.base", "tests.helpers", "make", KIND_TESTS) in edges
    assert Edge("modules.util", "tests.fixtures", None, KIND_TESTS) in edges
    messages = check_tree(tmp_path, [])
    assert any(
        m.startswith("Layer violation: core.base imports test code tests.helpers (make). ")
        and "Why banned: product code must not depend on tests; tests can change freely "
        "and may hold fixtures. Fix: move the shared helper into modules/ (or core/) and "
        "import it from both. Do not add an allowlist entry."
        in m
        for m in messages
    ), messages


# --------------------------------------------------------------------------
# HC-PKG: deep packages are imported through their root (BACKEND-PACKAGE-BOUNDARIES)
# --------------------------------------------------------------------------

_PKG_TREE = {
    **_CLEAN,
    "modules/agent/__init__.py": "from .graph import run_agent\n",
    "modules/agent/graph.py": "",
    "modules/agent/cache.py": "",
    "modules/agent/guardrails/__init__.py": "",
    "modules/agent/guardrails/classifier.py": "",
    "modules/agent/nodes/__init__.py": "",
    "modules/agent/nodes/plan.py": "",
    "modules/agentic.py": "",
    "core/llm/__init__.py": "",
    "core/llm/factory.py": "",
    "core/llm/provider.py": "",
    "modules/wearables/__init__.py": "",
    "modules/wearables/parser.py": "",
}


def _pkg_edge(importer: str, imported: str) -> Edge:
    return Edge(importer, imported, None, KIND_PACKAGE)


def test_hc_pkg_001_real_tree_matches_package_baseline():
    messages = check_package_tree(BACKEND_DIR, load_package_baseline(PACKAGES_PATH))
    assert not messages, "\n\n".join(messages)


def test_hc_pkg_002_package_baseline_is_sorted_distinct_and_well_formed():
    assert DEEP_PACKAGES == ("modules.agent", "core.llm", "modules.wearables")
    raw = json.loads(PACKAGES_PATH.read_text(encoding="utf-8"))
    assert set(raw) == {"description", "entries"}
    assert "only shrinks" in raw["description"]
    for entry in raw["entries"]:
        assert set(entry) == {"importer", "imported"}, entry
        owners = [p for p in DEEP_PACKAGES if entry["imported"].startswith(f"{p}.")]
        assert owners, entry
        for p in owners:
            assert entry["importer"] != p and not entry["importer"].startswith(f"{p}."), entry
    edges = load_package_baseline(PACKAGES_PATH)
    assert edges == sorted(edges, key=_sort_key), "packages.json entries must be sorted"
    assert len(set(edges)) == len(edges), "packages.json has duplicate entries"
    assert PACKAGES_PATH.read_text(encoding="utf-8") == _dump_packages(edges), (
        "packages.json is not in canonical form (indent=2, trailing newline)"
    )


def test_hc_pkg_003_planted_internal_import_is_reported_with_the_fix(tmp_path):
    files = dict(_PKG_TREE)
    files["api/docs.py"] += "from modules.agent.graph import run_agent\n"
    files["api/notes.py"] += "from core.llm.factory import make\n"
    files["modules/svc.py"] += "import modules.wearables.parser\n"
    root = _write_tree(tmp_path, files)
    assert scan_package_tree(root) == [
        _pkg_edge("api.docs", "modules.agent.graph"),
        _pkg_edge("api.notes", "core.llm.factory"),
        _pkg_edge("modules.svc", "modules.wearables.parser"),
    ]
    messages = check_package_tree(root, [])
    assert len(messages) == 3, messages
    first = next(m for m in messages if "api.docs" in m)
    assert first.startswith("Package boundary violation: api.docs imports modules.agent.graph")
    assert "inside modules.agent" in first
    assert "export" in first and "modules/agent/__init__.py" in first
    assert "keep that export list small" in first
    assert "import it from modules.agent" in first
    assert "Do not add a baseline entry." in first
    assert "core.llm" in next(m for m in messages if "api.notes" in m)
    assert "modules/wearables/__init__.py" in next(m for m in messages if "modules.svc" in m)
    # a layer scan of the same tree stays out of this rule's way
    assert scan_tree(root) == []


def test_hc_pkg_004_inside_the_package_and_its_subpackages_imports_are_free(tmp_path):
    files = dict(_PKG_TREE)
    files["modules/agent/graph.py"] = (
        "from modules.agent.cache import a\n"
        "from .cache import b\n"
        "from . import cache\n"
        "from .guardrails import classifier\n"
        "import modules.agent.nodes.plan\n"
        "def f():\n    from modules.agent.nodes import plan\n"
    )
    files["modules/agent/guardrails/classifier.py"] = (
        "from modules.agent.graph import c\n"
        "from ..cache import d\n"
        "from modules.agent.nodes.plan import e\n"
    )
    files["modules/agent/nodes/plan.py"] = "from ..guardrails import classifier\n"
    files["modules/agent/__init__.py"] = "from .graph import run_agent\nfrom . import cache\n"
    root = _write_tree(tmp_path, files)
    assert scan_package_tree(root) == []
    # free only for its own package: a sibling whose name starts the same is outside
    files["modules/agentic.py"] = "from modules.agent.graph import run_agent\n"
    # and an agent module reaching into another deep package is outside that one
    files["modules/agent/cache.py"] = "from core.llm.factory import make\n"
    assert scan_package_tree(_write_tree(tmp_path, files)) == [
        _pkg_edge("modules.agent.cache", "core.llm.factory"),
        _pkg_edge("modules.agentic", "modules.agent.graph"),
    ]


def test_hc_pkg_005_root_imports_pass_and_from_package_import_submodule_is_reported(tmp_path):
    files = dict(_PKG_TREE)
    files["api/docs.py"] += (
        "import modules.agent\n"
        "from modules.agent import run_agent\n"
        "from modules.agent import *\n"
        "from modules import agent\n"
        "from core.llm import LLMProvider\n"
        "from core import llm\n"
        "import core.llm\n"
    )
    assert scan_package_tree(_write_tree(tmp_path, files)) == []
    files["api/docs.py"] += "from modules.agent import graph\n"
    files["api/notes.py"] += "from modules.agent import guardrails\n"
    files["modules/svc.py"] += "from modules.agent.guardrails import classifier\n"
    files["modules/util.py"] += "from modules.agent.guardrails import some_name\n"
    files["main.py"] += (
        "import modules.agent.cache as c\nfrom core.llm import factory, LLMProvider\n"
    )
    assert scan_package_tree(_write_tree(tmp_path, files)) == [
        _pkg_edge("api.docs", "modules.agent.graph"),
        _pkg_edge("api.notes", "modules.agent.guardrails"),
        _pkg_edge("main", "core.llm.factory"),
        _pkg_edge("main", "modules.agent.cache"),
        _pkg_edge("modules.svc", "modules.agent.guardrails.classifier"),
        # a name taken from an intermediate subpackage: the subpackage is the module
        _pkg_edge("modules.util", "modules.agent.guardrails"),
    ]


def test_hc_pkg_006_relative_in_function_and_type_checking_imports_are_reported(tmp_path):
    files = dict(_PKG_TREE)
    files["modules/svc.py"] += "from .agent.graph import run_agent\n"
    files["modules/util.py"] += "from .agent import cache\n"
    files["api/docs.py"] += "def f():\n    from modules.agent.nodes.plan import go\n"
    files["api/notes.py"] += (
        "from typing import TYPE_CHECKING\n"
        "if TYPE_CHECKING:\n"
        "    from core.llm.provider import Provider\n"
    )
    assert scan_package_tree(_write_tree(tmp_path, files)) == [
        _pkg_edge("api.docs", "modules.agent.nodes.plan"),
        _pkg_edge("api.notes", "core.llm.provider"),
        _pkg_edge("modules.svc", "modules.agent.graph"),
        _pkg_edge("modules.util", "modules.agent.cache"),
    ]


def test_hc_pkg_007_baseline_hides_known_edge_but_not_a_new_importer_or_a_stale_entry(tmp_path):
    files = dict(_PKG_TREE)
    files["api/docs.py"] += "from modules.agent.graph import run_agent\n"
    known = _pkg_edge("api.docs", "modules.agent.graph")
    root = _write_tree(tmp_path, files)
    assert check_package_tree(root, [known]) == []
    # a repeat import of the same module, with other names or in a function, is the same edge
    files["api/docs.py"] += (
        "from modules.agent.graph import other\ndef f():\n    import modules.agent.graph\n"
    )
    assert check_package_tree(_write_tree(tmp_path, files), [known]) == []
    # the same internal module imported by a NEW importer must fail
    files["api/notes.py"] += "from modules.agent.graph import run_agent\n"
    messages = check_package_tree(_write_tree(tmp_path, files), [known])
    assert len(messages) == 1 and "api.notes imports modules.agent.graph" in messages[0]
    # the baselined importer reaching a DIFFERENT internal module must fail
    files["api/notes.py"] = _PKG_TREE["api/notes.py"]
    files["api/docs.py"] += "from modules.agent.cache import thing\n"
    messages = check_package_tree(_write_tree(tmp_path, files), [known])
    assert len(messages) == 1 and "api.docs imports modules.agent.cache" in messages[0]
    # an entry whose edge is gone is stale
    messages = check_package_tree(_write_tree(tmp_path, dict(_PKG_TREE)), [known])
    assert len(messages) == 1
    assert "Stale" in messages[0] and "api.docs -> modules.agent.graph" in messages[0]
    assert "only shrinks" in messages[0]
    assert "scripts/baselines/packages.json" in messages[0]


# --------------------------------------------------------------------------
# Import cycles (HC-CYC, BACKEND-IMPORT-CYCLES)
# --------------------------------------------------------------------------

_CYC_BASE = {
    "modules/__init__.py": "",
    "modules/a.py": "from modules import b\n",
    "modules/b.py": "x = 1\n",
    "modules/c.py": "from modules import a\n",
}


def _cyc_tree(tmp_path: Path, **overrides: str) -> Path:
    """A small acyclic tree; ``overrides`` maps module name (a, b, c, d) to its new source."""
    files = dict(_CYC_BASE)
    for name, body in overrides.items():
        files[f"modules/{name}.py"] = body
    return _write_tree(tmp_path, files)


def test_hc_cyc_001_real_tree_has_no_module_level_cycle():
    messages = check_module_cycles(BACKEND_DIR)
    assert not messages, "\n\n".join(messages)


def test_hc_cyc_002_planted_module_level_cycle_is_reported_with_the_fix(tmp_path):
    root = _cyc_tree(tmp_path)
    assert check_module_cycles(root) == []  # control: the unplanted tree is clean
    # b -> a closes a -> b -> a at module level
    root = _cyc_tree(tmp_path, b="from modules import a\n")
    messages = check_module_cycles(root)
    assert len(messages) == 1, messages
    msg = messages[0]
    assert "modules.a" in msg and "modules.b" in msg
    assert "modules.c" not in msg  # c only imports into the cycle; it is not part of it
    assert "Fix: move the shared name down a layer" in msg
    assert "pass it in as an argument" in msg
    assert "a lazy (in-function) import is not a fix" in msg
    assert "there is no baseline for this rule" in msg
    # a ring of three is one cycle, not three pairs; members come out sorted
    root = _cyc_tree(tmp_path, b="from modules import c\n")
    assert find_cycles(import_graph(root, lazy=False)) == [["modules.a", "modules.b", "modules.c"]]
    assert len(check_module_cycles(root)) == 1


def test_hc_cyc_003_lazy_members_equal_the_baseline(tmp_path):
    members = ["modules.a", "modules.b"]
    real = check_lazy_cycles(BACKEND_DIR, load_cycle_baseline(CYCLES_PATH))
    assert not real, "\n\n".join(real)
    # a -> b at module level, b -> a inside a function: a lazy cycle, no module-level one
    root = _cyc_tree(tmp_path, b="def f():\n    from modules import a\n")
    assert check_module_cycles(root) == []
    assert check_lazy_cycles(root, members) == []
    # a member that is not in the baseline fails and names the fix
    messages = check_lazy_cycles(root, [])
    assert len(messages) == 2
    for module, msg in zip(members, messages):
        assert f"{module} sits in a lazy import cycle" in msg
        assert "Fix: break the cycle" in msg
        assert "do not add a baseline entry" in msg
    # a baselined module that is in no cycle is stale and names the fix
    messages = check_lazy_cycles(root, [*members, "modules.c"])
    assert len(messages) == 1, messages
    assert "Stale cycle baseline entry: modules.c" in messages[0]
    assert "Fix: delete this entry from scripts/baselines/import_cycles.json" in messages[0]
    # an entry for a module that does not exist at all is stale too
    messages = check_lazy_cycles(root, [*members, "modules.ghost"])
    assert len(messages) == 1 and "modules.ghost" in messages[0]
    # a second cycle elsewhere is a new member even when the first one is baselined
    root = _cyc_tree(tmp_path, b="def f():\n    from modules import a\n", c="x = 1\n")
    files = {
        "modules/d.py": "from modules import e\n",
        "modules/e.py": "def f():\n    import modules.d\n",
    }
    root = _write_tree(root, files)
    messages = check_lazy_cycles(root, members)
    assert len(messages) == 2
    assert "modules.d sits in a lazy import cycle" in messages[0]
    assert "modules.e sits in a lazy import cycle" in messages[1]


def test_hc_cyc_004_type_checking_closes_no_cycle_and_in_function_closes_only_a_lazy_one(tmp_path):
    def graphs(**overrides: str) -> tuple[list[list[str]], list[list[str]]]:
        root = _cyc_tree(tmp_path, **overrides)
        return (
            find_cycles(import_graph(root, lazy=False)),
            find_cycles(import_graph(root, lazy=True)),
        )

    cycle = [["modules.a", "modules.b"]]
    # control: the same b -> a edge at module level closes a cycle in both graphs
    assert graphs(b="from modules import a\n") == (cycle, cycle)
    # TYPE_CHECKING imports never run: no cycle in either graph
    for guard in ("TYPE_CHECKING", "typing.TYPE_CHECKING"):
        body = f"import typing\nfrom typing import TYPE_CHECKING\nif {guard}:\n    from modules import a\n"
        assert graphs(b=body) == ([], []), guard
    # an import in a function nested in a TYPE_CHECKING block still never runs
    nested = "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    def f():\n        from modules import a\n"
    assert graphs(b=nested) == ([], [])
    # the else branch of a TYPE_CHECKING guard does run
    orelse = "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    pass\nelse:\n    from modules import a\n"
    assert graphs(b=orelse) == (cycle, cycle)
    # in-function imports (def and async def) close a cycle in the lazy graph only
    assert graphs(b="def f():\n    from modules import a\n") == ([], cycle)
    assert graphs(b="async def f():\n    import modules.a\n") == ([], cycle)
    # a class body, a try block and a plain module-level if all run on import
    for wrapper in (
        "class K:\n    from modules import a\n",
        "try:\n    from modules import a\nexcept ImportError:\n    pass\n",
        "if True:\n    from modules import a\n",
    ):
        assert graphs(b=wrapper) == (cycle, cycle), wrapper
    # a self-import is not a cycle
    assert graphs(b="from modules import b\n") == ([], [])
    # an import of a name inside a module (not a submodule) is an edge to that module
    assert graphs(b="from modules.a import thing\n") == (cycle, cycle)


def test_hc_cyc_005_cycle_baseline_is_sorted_distinct_and_canonical():
    raw = json.loads(CYCLES_PATH.read_text(encoding="utf-8"))
    assert set(raw) == {"description", "entries"}
    for entry in raw["entries"]:
        assert set(entry) == {"module"}, entry
    modules = load_cycle_baseline(CYCLES_PATH)
    assert modules == sorted(modules), "import_cycles.json entries must be sorted"
    assert len(set(modules)) == len(modules), "import_cycles.json has duplicate entries"
    assert CYCLES_PATH.read_text(encoding="utf-8") == _dump_cycles(modules), (
        "import_cycles.json is not in canonical form (indent=2, trailing newline)"
    )
    assert "only shrinks" in raw["description"]
