"""HC-FSZ-001..007 -- product function size ratchet (FUNCTION-SIZE-RATCHET).

A product function longer than LIMIT lines fails. The functions that were
already over the limit are baselined in scripts/baselines/function_size.json
at their size on the day the ratchet landed, and may not grow.

Size is ``end_lineno - lineno + 1`` where ``lineno`` is the ``def`` line
(decorators are excluded; docstring and comments are included). A nested
function is measured on its own and its lines also count toward its parent,
so moving lines into an inner ``def`` does not get a function under the limit.

Scope is the product modules of tests/test_layer_boundaries.py: main.py plus
every .py under api, modules, core, models, monitoring and security.
Tests, migrations and scripts are out. The roots are copied here, not
imported, so the two scans can change independently.

Fails when:
  * a function over LIMIT has no baseline entry;
  * a baselined function is longer than its count;
  * a baseline entry's function is gone or is now LIMIT lines or fewer
    (stale: delete the entry).

A function that shrank but is still over LIMIT passes; lowering its count is
optional (forcing it would make parallel PRs conflict in one file).

scripts/baseline_ratchet.py reads "count" in each entry, so raising a number
in the baseline file also fails the ratchet.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
BASELINE_PATH = Path(__file__).resolve().parents[3] / "scripts" / "baselines" / "function_size.json"

LIMIT = 100
SCAN_ROOTS = ("api", "modules", "core", "models", "monitoring", "security")

FIX = (
    "extract a helper named for what it does, in the same module, and call it; "
    "do not add or raise a baseline entry."
)


def _product_files(root: Path) -> list[Path]:
    files: list[Path] = []
    main = root / "main.py"
    if main.is_file():
        files.append(main)
    for pkg in SCAN_ROOTS:
        base = root / pkg
        if base.is_dir():
            files.extend(p for p in sorted(base.rglob("*.py")) if "__pycache__" not in p.parts)
    return files


def _collect(node: ast.AST, prefix: str, out: dict[str, int]) -> None:
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qualname = f"{prefix}{child.name}"
            size = child.end_lineno - child.lineno + 1
            # Same qualname twice (if/else defs): keep the larger, never hide a long one.
            out[qualname] = max(size, out.get(qualname, 0))
            _collect(child, f"{qualname}.", out)
        elif isinstance(child, ast.ClassDef):
            _collect(child, f"{prefix}{child.name}.", out)
        else:
            _collect(child, prefix, out)


def scan_functions(root: Path) -> dict[tuple[str, str], int]:
    """Map (path relative to root, qualname) -> size in lines, for every product function."""
    sizes: dict[tuple[str, str], int] = {}
    for path in _product_files(root):
        per_file: dict[str, int] = {}
        _collect(ast.parse(path.read_text(encoding="utf-8")), "", per_file)
        rel = path.relative_to(root).as_posix()
        for qualname, size in per_file.items():
            sizes[(rel, qualname)] = size
    return sizes


def check(sizes: dict[tuple[str, str], int], entries: list[dict]) -> list[str]:
    """Return one message per violation; empty means the tree matches the baseline."""
    baseline = {(e["path"], e["qualname"]): e["count"] for e in entries}
    problems: list[str] = []
    for (path, qualname), size in sorted(sizes.items()):
        name = f"{path}::{qualname}"
        if size <= LIMIT:
            continue
        if (path, qualname) not in baseline:
            problems.append(f"{name} is {size} lines, over the limit of {LIMIT}. Fix: {FIX}")
        elif size > baseline[(path, qualname)]:
            problems.append(
                f"{name} is {size} lines, over its baseline count of {baseline[(path, qualname)]} "
                f"(limit {LIMIT}). Fix: {FIX}"
            )
    for (path, qualname), count in sorted(baseline.items()):
        name = f"{path}::{qualname}"
        size = sizes.get((path, qualname))
        if size is None:
            problems.append(f"{name} is in the baseline (count {count}) but the function is gone: delete the entry.")
        elif size <= LIMIT:
            problems.append(
                f"{name} is in the baseline (count {count}) but is now {size} lines, "
                f"within the limit of {LIMIT}: delete the entry."
            )
    return problems


def _load_entries() -> list[dict]:
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))["entries"]


def _func_src(name: str, size: int, indent: str = "", is_async: bool = False) -> str:
    """Source of a function that measures exactly ``size`` lines."""
    kw = "async def" if is_async else "def"
    body = [f"{indent}    x = 1"] * (size - 2) + [f"{indent}    return x"]
    return "\n".join([f"{indent}{kw} {name}():", *body]) + "\n"


def _plant(root: Path, rel: str, source: str) -> None:
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(source, encoding="utf-8")


def _entry(path: str, qualname: str, count: int) -> dict:
    return {"path": path, "qualname": qualname, "count": count}


def test_hc_fsz_001_real_tree_matches_baseline() -> None:
    problems = check(scan_functions(BACKEND_DIR), _load_entries())
    assert not problems, "\n".join(problems)


def test_hc_fsz_002_new_function_over_limit_fails_and_names_the_fix(tmp_path: Path) -> None:
    _plant(tmp_path, "modules/big.py", _func_src("too_long", 101))
    problems = check(scan_functions(tmp_path), [])
    assert len(problems) == 1
    message = problems[0]
    assert "modules/big.py::too_long" in message
    assert "101" in message
    assert "100" in message
    assert "extract a helper named for what it does" in message
    assert "do not add or raise a baseline entry" in message


def test_hc_fsz_002b_function_at_the_limit_passes(tmp_path: Path) -> None:
    _plant(tmp_path, "modules/ok.py", _func_src("exactly_limit", 100))
    sizes = scan_functions(tmp_path)
    assert sizes[("modules/ok.py", "exactly_limit")] == 100
    assert check(sizes, []) == []


def test_hc_fsz_002c_scope_is_product_modules_only(tmp_path: Path) -> None:
    long_src = _func_src("long_one", 150)
    _plant(tmp_path, "main.py", long_src)
    for pkg in SCAN_ROOTS:
        _plant(tmp_path, f"{pkg}/sub/mod.py", long_src)
    for out_of_scope in ("tests/t.py", "migrations/m.py", "scripts/s.py", "modules/__pycache__/c.py"):
        _plant(tmp_path, out_of_scope, long_src)
    scanned = {path for path, _ in scan_functions(tmp_path)}
    assert scanned == {"main.py", *(f"{pkg}/sub/mod.py" for pkg in SCAN_ROOTS)}


def test_hc_fsz_003_baselined_function_one_line_over_its_count_fails(tmp_path: Path) -> None:
    _plant(tmp_path, "core/grown.py", _func_src("grown", 121))
    sizes = scan_functions(tmp_path)
    problems = check(sizes, [_entry("core/grown.py", "grown", 120)])
    assert len(problems) == 1
    assert "core/grown.py::grown" in problems[0]
    assert "121" in problems[0]
    assert "120" in problems[0]
    assert "do not add or raise a baseline entry" in problems[0]
    assert check(sizes, [_entry("core/grown.py", "grown", 121)]) == []


def test_hc_fsz_003b_shrunk_but_still_over_limit_passes(tmp_path: Path) -> None:
    _plant(tmp_path, "core/shrunk.py", _func_src("shrunk", 110))
    assert check(scan_functions(tmp_path), [_entry("core/shrunk.py", "shrunk", 150)]) == []


def test_hc_fsz_004_entry_for_a_gone_function_is_stale(tmp_path: Path) -> None:
    _plant(tmp_path, "core/other.py", _func_src("other", 5))
    problems = check(scan_functions(tmp_path), [_entry("core/other.py", "vanished", 130)])
    assert len(problems) == 1
    assert "core/other.py::vanished" in problems[0]
    assert "gone" in problems[0]
    assert "delete the entry" in problems[0]
    # A whole file that is gone is the same case.
    problems = check(scan_functions(tmp_path), [_entry("core/missing.py", "f", 130)])
    assert len(problems) == 1 and "gone" in problems[0]


def test_hc_fsz_004b_entry_for_a_function_now_within_the_limit_is_stale(tmp_path: Path) -> None:
    _plant(tmp_path, "core/small.py", _func_src("small", 100))
    problems = check(scan_functions(tmp_path), [_entry("core/small.py", "small", 130)])
    assert len(problems) == 1
    assert "core/small.py::small" in problems[0]
    assert "100" in problems[0]
    assert "delete the entry" in problems[0]


def test_hc_fsz_005_method_and_function_of_same_name_are_separate_entries(tmp_path: Path) -> None:
    source = (
        _func_src("run", 105)
        + "\n\nclass Worker:\n"
        + _func_src("run", 120, indent="    ")
        + "\n"
        + _func_src("fetch", 111, indent="    ", is_async=True)
    )
    _plant(tmp_path, "modules/same.py", source)
    sizes = scan_functions(tmp_path)
    assert sizes[("modules/same.py", "run")] == 105
    assert sizes[("modules/same.py", "Worker.run")] == 120
    assert sizes[("modules/same.py", "Worker.fetch")] == 111  # async def is measured
    # One entry covers one function, not both.
    problems = check(sizes, [_entry("modules/same.py", "run", 105)])
    assert sorted(p.split(" is ")[0] for p in problems) == [
        "modules/same.py::Worker.fetch",
        "modules/same.py::Worker.run",
    ]
    entries = [
        _entry("modules/same.py", "run", 105),
        _entry("modules/same.py", "Worker.run", 120),
        _entry("modules/same.py", "Worker.fetch", 111),
    ]
    assert check(sizes, entries) == []


def test_hc_fsz_006_lines_moved_into_a_nested_function_still_count_for_the_parent(tmp_path: Path) -> None:
    inner = _func_src("inner", 98, indent="    ")
    # def line + inner (98) + return = 100: at the limit, passes.
    _plant(tmp_path, "api/nested.py", "def outer():\n" + inner + "    return inner()\n")
    sizes = scan_functions(tmp_path)
    assert sizes[("api/nested.py", "outer.inner")] == 98
    assert sizes[("api/nested.py", "outer")] == 100
    assert check(sizes, []) == []
    # One more line in the parent: 101 in total. The nested function is still 98 and not
    # reported; the parent is.
    _plant(tmp_path, "api/nested.py", "def outer():\n" + inner + "    y = 1\n    return inner()\n")
    sizes = scan_functions(tmp_path)
    assert sizes[("api/nested.py", "outer.inner")] == 98
    problems = check(sizes, [])
    assert len(problems) == 1
    assert "api/nested.py::outer is 101" in problems[0]


def test_hc_fsz_007_baseline_is_sorted_distinct_canonical_and_over_the_limit() -> None:
    text = BASELINE_PATH.read_text(encoding="utf-8")
    data = json.loads(text)
    assert list(data) == ["description", "entries"]
    assert isinstance(data["description"], str) and data["description"]
    entries = data["entries"]
    assert entries, "baseline must not be empty (baseline_ratchet.py HC-RATCHET-019b requires entries)"
    for entry in entries:
        assert list(entry) == ["path", "qualname", "count"], entry
        assert isinstance(entry["count"], int) and not isinstance(entry["count"], bool)
        assert entry["count"] > LIMIT, f"{entry['path']}::{entry['qualname']} count {entry['count']} is not over {LIMIT}"
        assert "\\" not in entry["path"], entry
    keys = [(e["path"], e["qualname"]) for e in entries]
    assert keys == sorted(keys), "entries must be sorted by (path, qualname)"
    assert len(keys) == len(set(keys)), "entries must be distinct by (path, qualname)"
    assert text == json.dumps(data, indent=2) + "\n", "baseline must be json.dumps(indent=2) plus a newline"
