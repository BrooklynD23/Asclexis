"""HC-RTH-001..013: route tests must go through HTTP (AGU-ROUTE-HTTP).

An AST guard over every .py under tests/ (conftest and helpers too, not support/).
Any use of a function decorated with a router verb (`@<x>router.get/post/put/patch/
delete/api_route`, in api/ or any other product module such as monitoring/health.py),
or a `pytest.raises(HTTPException)`, is a direct handler test: it skips FastAPI's
dependency graph, so a broken `Depends(...)` or auth check is invisible (a
restore endpoint that returned 400 on every request passed its tests this way).

`scripts/baselines/route_direct_calls.json` holds today's per-file counts. It
only shrinks: a file above its count fails, a file below its count fails too
(stale allowance), and a file missing from the baseline with any site fails.
"""

from __future__ import annotations

import ast
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parents[1]
BASELINE_PATH = REPO_ROOT / "scripts" / "baselines" / "route_direct_calls.json"

VERBS = {"get", "post", "put", "patch", "delete", "api_route"}
KIND_CALLS = "direct_calls"
KIND_RAISES = "raises_http_exception"
SELF_NAME = "test_route_tests_use_http.py"


class Site(NamedTuple):
    path: str  # tests-relative posix path
    line: int
    kind: str
    name: str  # handler name, or "HTTPException" for raises
    call: bool = True  # False: a bare reference such as `f = x.handler`


# --------------------------------------------------------------------------- scan

# Directories that never hold product routes (tests are what we scan; the rest is tooling).
SKIP_DIRS = {"tests", "__pycache__", "node_modules", "site-packages", "migrations"}


def _module_key(root: Path, path: Path) -> str:
    rel = path.relative_to(root).with_suffix("")
    parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
    return ".".join(parts)


def collect_routes(root: Path) -> dict[str, set[str]]:
    """Map full dotted module (e.g. "api.documents", "monitoring.health") to handler names.

    Every product module under `root` with a `*router.<verb>` decorated function counts,
    not only api/: monitoring/health.py serves the auth-checked health and metrics routes.
    """
    routes: dict[str, set[str]] = defaultdict(set)
    for path in sorted(root.rglob("*.py")):
        rel_parts = path.relative_to(root).parts
        if any(p in SKIP_DIRS or p.startswith(".") or p.endswith("venv") for p in rel_parts[:-1]):
            continue
        key = _module_key(root, path)
        if not key:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                _is_route_decorator(d) for d in node.decorator_list
            ):
                routes[key].add(node.name)
    return dict(routes)


def _is_route_decorator(dec: ast.expr) -> bool:
    call = dec.func if isinstance(dec, ast.Call) else dec
    return (
        isinstance(call, ast.Attribute)
        and call.attr in VERBS
        and re.search(r"router$", ast.unparse(call.value)) is not None
    )


def scan_module(path: Path, rel: str, routes: dict[str, set[str]]) -> list[Site]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    handler_names: dict[str, str] = {}  # local name -> handler name
    module_exprs: dict[str, str] = {}  # dotted expression as written -> route module key
    http_exc_names = {"HTTPException"}
    raises_names: set[str] = set()

    def bind(local: str, target: str) -> None:
        """`local` names module/package `target`: make `local[.sub]` resolve to route modules."""
        for key in routes:
            if key == target or key.startswith(target + "."):
                module_exprs[local + key[len(target) :]] = key

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mod = node.module
            for alias in node.names:
                local = alias.asname or alias.name
                if alias.name == "*":
                    for name in routes.get(mod, ()):
                        handler_names[name] = name
                    continue
                if alias.name in routes.get(mod, ()):
                    handler_names[local] = alias.name
                bind(local, f"{mod}.{alias.name}")
                if mod == "pytest" and alias.name == "raises":
                    raises_names.add(local)
                if alias.name == "HTTPException":
                    http_exc_names.add(local)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    bind(alias.asname, alias.name)
                else:  # `import a.b.c` binds `a`: a.b.c.* and a.* are both reachable
                    top = alias.name.split(".")[0]
                    bind(top, top)

    call_funcs = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    sites: list[Site] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id in handler_names:
                sites.append(
                    Site(
                        rel, node.lineno, KIND_CALLS, handler_names[node.id], id(node) in call_funcs
                    )
                )
        elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
            key = module_exprs.get(ast.unparse(node.value))
            if key is not None and node.attr in routes[key]:
                sites.append(Site(rel, node.lineno, KIND_CALLS, node.attr, id(node) in call_funcs))
        elif isinstance(node, ast.Call) and _is_pytest_raises(node.func, raises_names):
            arg = (
                node.args[0]
                if node.args
                else next((k.value for k in node.keywords if k.arg == "expected_exception"), None)
            )
            if arg is not None and _mentions_http_exception(arg, http_exc_names):
                sites.append(Site(rel, node.lineno, KIND_RAISES, "HTTPException"))
    return sorted(sites, key=lambda s: (s.line, s.kind, s.name))


def _is_pytest_raises(func: ast.expr, raises_names: set[str]) -> bool:
    if isinstance(func, ast.Attribute):
        return func.attr == "raises" and ast.unparse(func.value) == "pytest"
    return isinstance(func, ast.Name) and func.id in raises_names


def _mentions_http_exception(arg: ast.expr, names: set[str]) -> bool:
    """HTTPException, fastapi.HTTPException, an import alias, or a tuple holding one."""
    for node in ast.walk(arg):
        if isinstance(node, ast.Name) and node.id in names:
            return True
        if isinstance(node, ast.Attribute) and node.attr == "HTTPException":
            return True
    return False


def scan_tests(tests_root: Path, routes: dict[str, set[str]]) -> list[Site]:
    """Every *.py under tests (conftest and helpers too), except this file and support/."""
    sites: list[Site] = []
    for path in sorted(tests_root.rglob("*.py")):
        rel = path.relative_to(tests_root).as_posix()
        if rel == SELF_NAME or rel.startswith("support/"):
            continue
        sites.extend(scan_module(path, rel, routes))
    return sites


# ------------------------------------------------------------------------- check

WHY_FIX = {
    KIND_CALLS: (
        "Why banned: a direct call skips FastAPI's dependency graph, so a broken Depends(...) "
        "or auth check is invisible (a restore endpoint that returned 400 on every request "
        "passed its tests this way).\n"
        "Fix: use tests.support.routes.route_client(router, prefix, ...) and assert "
        "response.status_code."
    ),
    KIND_RAISES: (
        "Why banned: pytest.raises(HTTPException) only passes when the handler is called as a "
        "plain function, which skips FastAPI's dependency graph and the real status-code "
        "mapping.\n"
        "Fix: use tests.support.routes.route_client(router, prefix, ...) and assert "
        "response.status_code (and response.json()['detail'])."
    ),
}
MSG_STALE = (
    "HC-RTH: baseline stale: lower {file} {kind} to {found} "
    "(baseline says {allowed}). The baseline only shrinks and a freed allowance must not "
    "be reusable: edit scripts/baselines/route_direct_calls.json."
)
MSG_REMOVE = (
    "HC-RTH: baseline stale: remove the {file} entry from "
    "scripts/baselines/route_direct_calls.json (no direct route-handler sites remain). "
    "The baseline only shrinks and a freed allowance must not be reusable."
)


def _site_line(s: Site) -> str:
    if s.kind == KIND_RAISES:
        return f"{s.path}:{s.line} uses pytest.raises(HTTPException) around a handler."
    if s.call:
        return f"{s.path}:{s.line} calls route handler {s.name}() directly."
    return f"{s.path}:{s.line} references route handler {s.name} outside HTTP (direct call, partial, or signature inspection)."


def check(sites: list[Site], baseline: dict[str, dict[str, int]]) -> list[str]:
    by_key: dict[tuple[str, str], list[Site]] = defaultdict(list)
    for s in sites:
        by_key[(s.path, s.kind)].append(s)
    problems: list[str] = []
    for file in sorted(set(baseline) | {s.path for s in sites}):
        entry = baseline.get(file, {})
        found_total = sum(len(by_key.get((file, k), [])) for k in (KIND_CALLS, KIND_RAISES))
        allowed_total = sum(int(entry.get(k, 0)) for k in (KIND_CALLS, KIND_RAISES))
        if file in baseline and found_total == 0 and allowed_total > 0:
            problems.append(MSG_REMOVE.format(file=file))
            continue
        for kind in (KIND_CALLS, KIND_RAISES):
            found_sites = by_key.get((file, kind), [])
            found, allowed = len(found_sites), int(entry.get(kind, 0))
            if found > allowed:
                header = (
                    f"HC-RTH: found {found}, baseline {allowed} in {file} ({kind}): "
                    "one of these sites is new (diff against origin/main)."
                )
                lines = [_site_line(s) for s in found_sites]
                problems.append(
                    "\n".join([header, *lines, WHY_FIX[kind], "Do not raise the baseline count."])
                )
            elif found < allowed:
                problems.append(
                    MSG_STALE.format(file=file, kind=kind, found=found, allowed=allowed)
                )
    return problems


def load_baseline(path: Path = BASELINE_PATH) -> dict[str, dict[str, int]]:
    return json.loads(path.read_text(encoding="utf-8"))


def format_baseline(sites: list[Site]) -> str:
    """Sorted, one file per line."""
    counts: dict[str, dict[str, int]] = {}
    for s in sites:
        entry = counts.setdefault(s.path, {KIND_CALLS: 0, KIND_RAISES: 0})
        entry[s.kind] += 1
    lines = [f"  {json.dumps(f)}: {json.dumps(counts[f])}" for f in sorted(counts)]
    return "{\n" + ",\n".join(lines) + "\n}\n"


# ------------------------------------------------------------------------ tests


def _make_tree(tmp_path: Path) -> tuple[Path, Path]:
    """A fake backend root (api/, monitoring/, tests/) and its tests dir."""
    root = tmp_path / "backend"
    api = root / "api"
    mon = root / "monitoring"
    tests = root / "tests"
    api.mkdir(parents=True)
    mon.mkdir()
    (tests / "support").mkdir(parents=True)
    (api / "__init__.py").write_text("", encoding="utf-8")
    (mon / "__init__.py").write_text("", encoding="utf-8")
    (api / "things.py").write_text(
        "from fastapi import APIRouter\n"
        "router = APIRouter()\n\n"
        "@router.get('/things')\nasync def list_things():\n    return []\n\n"
        "@router.post('/things', status_code=201)\nasync def make_thing():\n    return {}\n\n"
        "@router.api_route('/any', methods=['GET'])\nasync def any_thing():\n    return {}\n\n"
        "def helper():\n    return 1\n",
        encoding="utf-8",
    )
    (mon / "health.py").write_text(
        "from fastapi import APIRouter\n"
        "health_router = APIRouter()\n\n"
        "@health_router.get('/health')\nasync def health_check():\n    return {}\n",
        encoding="utf-8",
    )
    # the tests dir is never a source of routes, even when it holds a router
    (tests / "support" / "fake_routes.py").write_text(
        "from fastapi import APIRouter\nrouter = APIRouter()\n\n"
        "@router.get('/x')\nasync def not_a_product_route():\n    return {}\n",
        encoding="utf-8",
    )
    return root, tests


def _sites(root: Path) -> list[Site]:
    return scan_tests(root / "tests", collect_routes(root))


def _plant(tests: Path, name: str, body: str) -> None:
    (tests / name).write_text(body, encoding="utf-8")


def test_hc_rth_001_planted_direct_call_fails(tmp_path):
    root, tests = _make_tree(tmp_path)
    _plant(
        tests,
        "test_planted.py",
        "import pytest\nfrom api.things import list_things\n\n"
        "@pytest.mark.asyncio\nasync def test_x():\n    await list_things()\n",
    )
    problems = check(_sites(root), {})
    assert len(problems) == 1
    first_line = problems[0].splitlines()[0]
    assert first_line == (
        "HC-RTH: found 1, baseline 0 in test_planted.py (direct_calls): "
        "one of these sites is new (diff against origin/main)."
    )
    assert "test_planted.py:6 calls route handler list_things() directly." in problems[0]
    assert "Why banned:" in problems[0] and "Fix:" in problems[0]
    assert "Do not raise the baseline count" in problems[0]


def test_hc_rth_002_planted_pytest_raises_http_exception_fails(tmp_path):
    root, tests = _make_tree(tmp_path)
    _plant(
        tests,
        "test_planted.py",
        "import pytest\nimport fastapi\nfrom fastapi import HTTPException as HE\n"
        "from starlette.exceptions import HTTPException as SHE\n\n"
        "def test_a():\n    with pytest.raises(HE):\n        pass\n\n"
        "def test_b():\n    with pytest.raises(fastapi.HTTPException):\n        pass\n\n"
        "def test_c():\n    with pytest.raises((ValueError, SHE)):\n        pass\n\n"
        "def test_d():\n    with pytest.raises(ValueError):\n        pass\n\n"
        "def test_e():\n    with pytest.raises(expected_exception=HE):\n        pass\n",
    )
    sites = _sites(root)
    assert [(s.kind, s.line) for s in sites] == [(KIND_RAISES, n) for n in (7, 11, 15, 23)]
    problems = check(sites, {})
    assert len(problems) == 1
    assert "found 4, baseline 0 in test_planted.py (raises_http_exception)" in problems[0]
    assert "test_planted.py:7 uses pytest.raises(HTTPException)" in problems[0]
    assert "test_planted.py:23 uses pytest.raises(HTTPException)" in problems[0]


def test_hc_rth_003_alias_and_module_attribute_calls_are_found(tmp_path):
    root, tests = _make_tree(tmp_path)
    _plant(
        tests,
        "test_planted.py",
        "import api.things\nimport api.things as t\nfrom api import things\n"
        "from api.things import make_thing as mk, helper\n\n"
        "async def test_x():\n"
        "    await api.things.list_things()\n"
        "    await t.make_thing()\n"
        "    await things.any_thing()\n"
        "    await mk()\n"
        "    helper()\n"
        "    t.helper()\n",
    )
    assert sorted((s.line, s.name) for s in _sites(root)) == [
        (7, "list_things"),
        (8, "make_thing"),
        (9, "any_thing"),
        (10, "make_thing"),
    ]


def test_hc_rth_004_http_style_test_passes(tmp_path):
    root, tests = _make_tree(tmp_path)
    _plant(
        tests,
        "test_http.py",
        "from fastapi import FastAPI\nfrom fastapi.testclient import TestClient\n"
        "from api import things\n\n"
        "def test_ok():\n"
        "    app = FastAPI()\n    app.include_router(things.router)\n"
        "    response = TestClient(app).get('/things')\n"
        "    assert response.status_code == 200\n",
    )
    assert _sites(root) == []
    assert check([], {}) == []


def test_hc_rth_005_stale_baseline_fails_and_equal_passes(tmp_path):
    root, tests = _make_tree(tmp_path)
    _plant(
        tests,
        "test_old.py",
        "from api.things import list_things\n\nasync def test_x():\n    await list_things()\n",
    )
    sites = _sites(root)
    exact = {"test_old.py": {KIND_CALLS: 1, KIND_RAISES: 0}}
    assert check(sites, exact) == []
    stale = {"test_old.py": {KIND_CALLS: 3, KIND_RAISES: 0}}
    assert check(sites, stale) == [
        "HC-RTH: baseline stale: lower test_old.py direct_calls to 1 (baseline says 3). "
        "The baseline only shrinks and a freed allowance must not be reusable: "
        "edit scripts/baselines/route_direct_calls.json."
    ]
    over = {"test_old.py": {KIND_CALLS: 0, KIND_RAISES: 0}}
    assert len(check(sites, over)) == 1
    assert "calls route handler list_things()" in check(sites, over)[0]


def test_hc_rth_006_guard_excludes_itself_and_support(tmp_path):
    root, tests = _make_tree(tmp_path)
    body = "from api.things import list_things\n\nasync def test_x():\n    await list_things()\n"
    _plant(tests, SELF_NAME, body)
    _plant(tests / "support", "test_helper.py", body)
    assert _sites(root) == []


def test_hc_rth_007_real_tree_matches_committed_baseline():
    routes = collect_routes(BACKEND_ROOT)
    assert "api.documents" in routes, "api routes not found: the route collector is broken"
    assert "monitoring.health" in routes, "monitoring routes not found: the collector is broken"
    sites = scan_tests(BACKEND_ROOT / "tests", routes)
    problems = check(sites, load_baseline())
    assert not problems, "\n\n" + "\n\n".join(problems)


def test_hc_rth_008_baseline_file_is_sorted_one_file_per_line():
    text = BASELINE_PATH.read_text(encoding="utf-8")
    baseline = json.loads(text)
    assert list(baseline) == sorted(baseline)
    assert all(set(v) == {KIND_CALLS, KIND_RAISES} for v in baseline.values())
    assert all(v[KIND_CALLS] + v[KIND_RAISES] > 0 for v in baseline.values()), (
        "an all-zero entry is a stale allowance: remove it"
    )
    assert len(text.splitlines()) == len(baseline) + 2


def test_hc_rth_009_non_api_product_router_module_is_collected(tmp_path):
    root, tests = _make_tree(tmp_path)
    routes = collect_routes(root)
    assert routes["monitoring.health"] == {"health_check"}
    assert "support.fake_routes" not in routes and "tests.support.fake_routes" not in routes
    _plant(
        tests,
        "test_planted.py",
        "from monitoring.health import health_check\n"
        "import monitoring.health as mh\n\n"
        "async def test_x():\n    await health_check()\n    await mh.health_check()\n",
    )
    assert [(s.line, s.name) for s in _sites(root)] == [(5, "health_check"), (6, "health_check")]


def test_hc_rth_010_conftest_and_helper_modules_are_scanned(tmp_path):
    root, tests = _make_tree(tmp_path)
    body = "from api.things import list_things\n\nasync def helper():\n    await list_things()\n"
    _plant(tests, "conftest.py", body)
    _plant(tests, "helpers.py", body)
    (tests / "agent").mkdir()
    _plant(tests / "agent", "harness.py", body)
    assert sorted(s.path for s in _sites(root)) == ["agent/harness.py", "conftest.py", "helpers.py"]


def test_hc_rth_011_star_import_and_bare_package_import_are_found(tmp_path):
    root, tests = _make_tree(tmp_path)
    _plant(
        tests,
        "test_star.py",
        "from api.things import *\n\nasync def test_x():\n    await list_things()\n",
    )
    _plant(
        tests,
        "test_bare.py",
        "import api\nimport monitoring\n\n"
        "async def test_x():\n    await api.things.make_thing()\n    await monitoring.health.health_check()\n",
    )
    _plant(
        tests,
        "test_pkg_alias.py",
        "import api as a\n\nasync def test_x():\n    await a.things.any_thing()\n",
    )
    assert sorted((s.path, s.line, s.name) for s in _sites(root)) == [
        ("test_bare.py", 5, "make_thing"),
        ("test_bare.py", 6, "health_check"),
        ("test_pkg_alias.py", 4, "any_thing"),
        ("test_star.py", 4, "list_things"),
    ]


def test_hc_rth_012_handler_references_count_not_only_call_nodes(tmp_path):
    root, tests = _make_tree(tmp_path)
    _plant(
        tests,
        "test_refs.py",
        "import functools\nfrom api import things\nfrom api.things import list_things\n\n"
        "def test_x():\n"
        "    f = things.make_thing\n"
        "    g = functools.partial(list_things)\n"
        "    h = getattr(things, 'any_thing')\n",
    )
    sites = _sites(root)
    assert sorted((s.line, s.name) for s in sites) == [(6, "make_thing"), (7, "list_things")]
    assert all(s.kind == KIND_CALLS for s in sites)
    problems = check(sites, {})
    assert "test_refs.py:6 references route handler make_thing" in problems[0]


def test_hc_rth_013_baseline_file_with_zero_sites_says_remove_the_entry(tmp_path):
    root, _ = _make_tree(tmp_path)
    gone = {"test_gone.py": {KIND_CALLS: 2, KIND_RAISES: 1}}
    assert check(_sites(root), gone) == [
        "HC-RTH: baseline stale: remove the test_gone.py entry from "
        "scripts/baselines/route_direct_calls.json (no direct route-handler sites remain). "
        "The baseline only shrinks and a freed allowance must not be reusable."
    ]
