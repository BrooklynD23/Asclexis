"""HC-RTH-001..008: route tests must go through HTTP (AGU-ROUTE-HTTP).

An AST guard over every test module. A call to a function decorated with an api
router verb (`@router.get/post/put/patch/delete`, `@router.api_route`), or a
`pytest.raises(HTTPException)`, is a direct handler test: it skips FastAPI's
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


# --------------------------------------------------------------------------- scan


def collect_routes(api_root: Path) -> dict[str, set[str]]:
    """Map dotted module path under api (e.g. "documents", "sub.mod") to handler names."""
    routes: dict[str, set[str]] = defaultdict(set)
    for path in sorted(api_root.rglob("*.py")):
        rel = path.relative_to(api_root).with_suffix("")
        parts = rel.parts[:-1] if rel.name == "__init__" else rel.parts
        if not parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
                _is_route_decorator(d) for d in node.decorator_list
            ):
                routes[".".join(parts)].add(node.name)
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
    module_aliases: dict[str, str] = {}  # local dotted expr -> api module key
    http_exc_names = {"HTTPException"}
    raises_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            mod = node.module
            if mod == "api" or mod.startswith("api."):
                key = mod[4:]
                for alias in node.names:
                    local = alias.asname or alias.name
                    if key and alias.name in routes.get(key, ()):
                        handler_names[local] = alias.name
                    submodule = f"{key}.{alias.name}" if key else alias.name
                    if submodule in routes:
                        module_aliases[local] = submodule
            for alias in node.names:
                if alias.name == "HTTPException":
                    http_exc_names.add(alias.asname or alias.name)
                if mod == "pytest" and alias.name == "raises":
                    raises_names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("api.") and alias.name[4:] in routes:
                    # `import api.x as m` binds m; `import api.x` is used as api.x.handler
                    module_aliases[alias.asname or alias.name] = alias.name[4:]
    sites: list[Site] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in handler_names:
            sites.append(Site(rel, node.lineno, KIND_CALLS, handler_names[func.id]))
        elif isinstance(func, ast.Attribute):
            base = module_aliases.get(ast.unparse(func.value))
            if base is not None and func.attr in routes[base]:
                sites.append(Site(rel, node.lineno, KIND_CALLS, func.attr))
        if (
            _is_pytest_raises(func, raises_names)
            and node.args
            and _mentions_http_exception(node.args[0], http_exc_names)
        ):
            sites.append(Site(rel, node.lineno, KIND_RAISES, "HTTPException"))
    return sites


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
    sites: list[Site] = []
    for path in sorted(tests_root.rglob("test_*.py")):
        rel = path.relative_to(tests_root).as_posix()
        if rel == SELF_NAME or rel.startswith("support/"):
            continue
        sites.extend(scan_module(path, rel, routes))
    return sites


# ------------------------------------------------------------------------- check


MSG_CALLS = (
    "HC-RTH: {file}:{line} calls route handler {name}() directly.\n"
    "Why banned: a direct call skips FastAPI's dependency graph, so a broken Depends(...) "
    "or auth check is invisible (a restore endpoint that returned 400 on every request "
    "passed its tests this way).\n"
    "Fix: use tests.support.routes.route_client(router, prefix, ...) and assert "
    "response.status_code.\n"
    "Do not raise the baseline count ({file} {kind}: baseline {allowed}, found {found})."
)
MSG_RAISES = (
    "HC-RTH: {file}:{line} uses pytest.raises(HTTPException) around a handler.\n"
    "Why banned: it only passes when the handler is called as a plain function, which "
    "skips FastAPI's dependency graph and the real status-code mapping.\n"
    "Fix: use tests.support.routes.route_client(router, prefix, ...) and assert "
    "response.status_code (and response.json()['detail']).\n"
    "Do not raise the baseline count ({file} {kind}: baseline {allowed}, found {found})."
)
MSG_STALE = (
    "HC-RTH: baseline stale: lower {file} {kind} to {found} "
    "(baseline says {allowed}). The baseline only shrinks and a freed allowance must not "
    "be reusable: edit scripts/baselines/route_direct_calls.json."
)


def check(sites: list[Site], baseline: dict[str, dict[str, int]]) -> list[str]:
    by_key: dict[tuple[str, str], list[Site]] = defaultdict(list)
    for s in sites:
        by_key[(s.path, s.kind)].append(s)
    problems: list[str] = []
    files = set(baseline) | {s.path for s in sites}
    for file in sorted(files):
        for kind, template in ((KIND_CALLS, MSG_CALLS), (KIND_RAISES, MSG_RAISES)):
            found_sites = by_key.get((file, kind), [])
            found = len(found_sites)
            allowed = int(baseline.get(file, {}).get(kind, 0))
            if found > allowed:
                problems.extend(
                    template.format(
                        file=file,
                        line=s.line,
                        name=s.name,
                        kind=kind,
                        allowed=allowed,
                        found=found,
                    )
                    for s in sorted(found_sites, key=lambda s: s.line)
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
    api = tmp_path / "api"
    tests = tmp_path / "tests"
    api.mkdir()
    (tests / "support").mkdir(parents=True)
    (api / "__init__.py").write_text("", encoding="utf-8")
    (api / "things.py").write_text(
        "from fastapi import APIRouter\n"
        "router = APIRouter()\n\n"
        "@router.get('/things')\nasync def list_things():\n    return []\n\n"
        "@router.post('/things', status_code=201)\nasync def make_thing():\n    return {}\n\n"
        "@router.api_route('/any', methods=['GET'])\nasync def any_thing():\n    return {}\n\n"
        "def helper():\n    return 1\n",
        encoding="utf-8",
    )
    return api, tests


def _sites(tmp_path: Path) -> list[Site]:
    api, tests = tmp_path / "api", tmp_path / "tests"
    return scan_tests(tests, collect_routes(api))


def test_hc_rth_001_planted_direct_call_fails(tmp_path):
    _, tests = _make_tree(tmp_path)
    (tests / "test_planted.py").write_text(
        "import pytest\nfrom api.things import list_things\n\n"
        "@pytest.mark.asyncio\nasync def test_x():\n    await list_things()\n",
        encoding="utf-8",
    )
    problems = check(_sites(tmp_path), {})
    assert len(problems) == 1
    assert "HC-RTH: test_planted.py:6 calls route handler list_things() directly." in problems[0]
    assert "Why banned:" in problems[0] and "Fix:" in problems[0]
    assert "Do not raise the baseline count" in problems[0]


def test_hc_rth_002_planted_pytest_raises_http_exception_fails(tmp_path):
    _, tests = _make_tree(tmp_path)
    (tests / "test_planted.py").write_text(
        "import pytest\nimport fastapi\nfrom fastapi import HTTPException as HE\n"
        "from starlette.exceptions import HTTPException as SHE\n\n"
        "def test_a():\n    with pytest.raises(HE):\n        pass\n\n"
        "def test_b():\n    with pytest.raises(fastapi.HTTPException):\n        pass\n\n"
        "def test_c():\n    with pytest.raises((ValueError, SHE)):\n        pass\n\n"
        "def test_d():\n    with pytest.raises(ValueError):\n        pass\n",
        encoding="utf-8",
    )
    sites = _sites(tmp_path)
    assert [s.kind for s in sites] == [KIND_RAISES] * 3
    problems = check(sites, {})
    assert len(problems) == 3
    assert "test_planted.py:7 uses pytest.raises(HTTPException)" in problems[0]


def test_hc_rth_003_alias_and_module_attribute_calls_are_found(tmp_path):
    _, tests = _make_tree(tmp_path)
    (tests / "test_planted.py").write_text(
        "import api.things\nimport api.things as t\nfrom api import things\n"
        "from api.things import make_thing as mk, helper\n\n"
        "async def test_x():\n"
        "    await api.things.list_things()\n"
        "    await t.make_thing()\n"
        "    await things.any_thing()\n"
        "    await mk()\n"
        "    helper()\n"
        "    t.helper()\n",
        encoding="utf-8",
    )
    sites = _sites(tmp_path)
    assert sorted((s.line, s.name) for s in sites) == [
        (7, "list_things"),
        (8, "make_thing"),
        (9, "any_thing"),
        (10, "make_thing"),
    ]


def test_hc_rth_004_http_style_test_passes(tmp_path):
    _, tests = _make_tree(tmp_path)
    (tests / "test_http.py").write_text(
        "from fastapi import FastAPI\nfrom fastapi.testclient import TestClient\n"
        "from api import things\n\n"
        "def test_ok():\n"
        "    app = FastAPI()\n    app.include_router(things.router)\n"
        "    response = TestClient(app).get('/things')\n"
        "    assert response.status_code == 200\n",
        encoding="utf-8",
    )
    assert _sites(tmp_path) == []
    assert check([], {}) == []


def test_hc_rth_005_stale_baseline_fails_and_equal_passes(tmp_path):
    _, tests = _make_tree(tmp_path)
    (tests / "test_old.py").write_text(
        "from api.things import list_things\n\nasync def test_x():\n    await list_things()\n",
        encoding="utf-8",
    )
    sites = _sites(tmp_path)
    exact = {"test_old.py": {KIND_CALLS: 1, KIND_RAISES: 0}}
    assert check(sites, exact) == []
    stale = {"test_old.py": {KIND_CALLS: 3, KIND_RAISES: 0}}
    assert check(sites, stale) == [
        "HC-RTH: baseline stale: lower test_old.py direct_calls to 1 (baseline says 3). "
        "The baseline only shrinks and a freed allowance must not be reusable: "
        "edit scripts/baselines/route_direct_calls.json."
    ]
    gone = {"test_gone.py": {KIND_CALLS: 2, KIND_RAISES: 0}}
    assert any("lower test_gone.py direct_calls to 0" in p for p in check([], gone))
    over = {"test_old.py": {KIND_CALLS: 0, KIND_RAISES: 0}}
    assert (
        len(check(sites, over)) == 1
        and "calls route handler list_things()" in check(sites, over)[0]
    )


def test_hc_rth_006_guard_excludes_itself_and_support(tmp_path):
    _, tests = _make_tree(tmp_path)
    body = "from api.things import list_things\n\nasync def test_x():\n    await list_things()\n"
    (tests / SELF_NAME).write_text(body, encoding="utf-8")
    (tests / "support" / "test_helper.py").write_text(body, encoding="utf-8")
    assert _sites(tmp_path) == []


def test_hc_rth_007_real_tree_matches_committed_baseline():
    routes = collect_routes(BACKEND_ROOT / "api")
    assert routes, "no route handlers found under api/: the route collector is broken"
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
