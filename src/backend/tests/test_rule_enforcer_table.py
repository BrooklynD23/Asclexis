"""HC-ENF-001..006 -- the rule-to-enforcer table (RULE-ENFORCER-TABLE).

docs/agentic/rule-enforcers.md pairs each agent rule with the check that
enforces it, the test that plants a violation, and its level. These tests
fail when a named enforcer or proof does not exist, is not tracked, or is not
run by CI.

What this can NOT see: that a row pairs a rule with the RIGHT check. A row
that names a real, tracked, CI-run test for the wrong rule stays green. The
proof column and review are the only guard on that. A rule that is in
CLAUDE.md but was never given a row is invisible here too.

Reference syntax in the table (backtick spans in the "where stated",
"enforcer" and "proof" cells):

    `path/to/file.ext`            a repo path
    `path/to/file.ext::symbol`    a repo path plus a test id, function name,
                                  rule code or section name that the file
                                  must contain

Prose-only rows say ``none (prose only): <reason>`` in the enforcer cell and
``none`` in the proof cell. A row with an enforcer but no planted-violation
test says ``none (<reason>)`` in the proof cell, which keeps the gap visible.

Every planted-violation check calls the same parser and validators the real
table goes through, on an in-memory string or a mutated copy of the real
table, so each check can fail.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]

# The literal table path keeps a later docs-only edit of the table running Backend Tests (change_scope).
TABLE_PATH = "docs/agentic/rule-enforcers.md"
CI_PATH = ".github/workflows/ci.yml"
OWNER_DECISIONS_PATH = "docs/capstone-report/owner-decisions-2026-09-27.md"
BASELINE_DIR = "scripts/baselines"
ESLINT_BASELINE = "src/frontend/eslint-suppressions.json"

COLUMNS = ("rule", "where stated", "level", "enforcer", "proof", "exception")
LEVELS = ("architecture", "lint", "test", "prose only")
PROSE_ONLY = "none (prose only)"
# Suffixes of enforcer files that CI does not run but reads (config and data).
DATA_SUFFIXES = (".json", ".js", ".toml", ".yml", ".md")

_SPAN = re.compile(r"`([^`]+)`")
_PROSE_REASON = re.compile(r"^none \(prose only\): \S.{9,}$")
_PROOF_NONE_REASON = re.compile(r"^none \(\S.{9,}\)$")


@dataclass(frozen=True)
class Row:
    line: int
    cells: dict[str, str]

    @property
    def label(self) -> str:
        return f"row at line {self.line} ({self.cells['rule'][:60]!r})"


@dataclass(frozen=True)
class Ref:
    path: str
    symbol: str | None


# ---------------------------------------------------------------------------
# Loading and parsing
# ---------------------------------------------------------------------------


def _read(rel: str) -> str:
    return (REPO_ROOT / rel).read_text(encoding="utf-8")


def _tracked_files() -> set[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True, check=True
    ).stdout
    return set(out.splitlines())


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_table(text: str) -> tuple[list[Row], list[str]]:
    """Return (rows, problems). The table is the one whose header names the six columns."""
    rows: list[Row] = []
    problems: list[str] = []
    state = "before"  # before the header, in the table, or past it (later tables are ignored)
    for n, line in enumerate(text.splitlines(), start=1):
        if not line.lstrip().startswith("|"):
            if state == "in":
                state = "done"
            continue
        if state == "done":
            continue
        cells = _split_row(line)
        if state == "before":
            if tuple(c.lower() for c in cells) == COLUMNS:
                state = "in"
            continue
        if all(set(c) <= set("-: ") for c in cells):
            continue  # the |---|---| separator
        if len(cells) != len(COLUMNS):
            problems.append(f"line {n}: {len(cells)} cells, expected {len(COLUMNS)}")
            continue
        rows.append(Row(n, dict(zip(COLUMNS, cells, strict=True))))
    if state == "before":
        problems.append(f"no table with the header {' | '.join(COLUMNS)} found")
    elif not rows:
        problems.append("the table has no rows")
    return rows, problems


def refs(cell: str) -> list[Ref]:
    """Path references in a cell. A span without a '/' (and not a root file) is not a reference."""
    out: list[Ref] = []
    for span in _SPAN.findall(cell):
        path, _, symbol = span.partition("::")
        if "/" in path or path in ("CLAUDE.md", "AGENT.md"):
            out.append(Ref(path, symbol or None))
    return out


# ---------------------------------------------------------------------------
# Validators (one per HC-ENF id); each returns a list of problem strings
# ---------------------------------------------------------------------------


def shape_problems(rows: list[Row]) -> list[str]:
    problems: list[str] = []
    for row in rows:
        for col in COLUMNS:
            if not row.cells[col]:
                problems.append(f"{row.label}: empty {col!r} cell")
        level = row.cells["level"]
        if level not in LEVELS:
            problems.append(f"{row.label}: level {level!r} is not one of {LEVELS}")
        if not any(r.symbol for r in refs(row.cells["where stated"])):
            problems.append(
                f"{row.label}: where stated names no `path::phrase` reference to the text that states the rule"
            )
        prose = row.cells["enforcer"].startswith(PROSE_ONLY)
        if prose != (level == "prose only"):
            problems.append(f"{row.label}: level {level!r} does not match the enforcer cell")
    return problems


def path_problems(rows: list[Row], tracked: set[str]) -> list[str]:
    problems: list[str] = []
    for row in rows:
        for col in ("where stated", "enforcer", "proof"):
            for ref in refs(row.cells[col]):
                if ref.path not in tracked:
                    problems.append(
                        f"{row.label}: {col} names {ref.path}, which is not a tracked file"
                    )
    return problems


def symbol_problems(rows: list[Row], read) -> list[str]:
    problems: list[str] = []
    for row in rows:
        for col in ("where stated", "enforcer", "proof"):
            for ref in refs(row.cells[col]):
                if ref.symbol is None:
                    continue
                try:
                    text = read(ref.path)
                except FileNotFoundError:
                    continue  # path_problems reports a missing file
                if ref.symbol.startswith("test_"):
                    found = re.search(rf"\bdef {re.escape(ref.symbol)}\b", text) is not None
                else:
                    found = ref.symbol in text
                if not found:
                    problems.append(
                        f"{row.label}: {col} names {ref.path}::{ref.symbol}, "
                        f"but {ref.path} does not contain it"
                    )
    return problems


def _ci_names_script(path: str, ci_text: str) -> bool:
    """True when a non-comment line of ci.yml holds the whole `scripts/<name>` path token.

    A basename substring is not enough: `scripts/lint.py` must not match `scripts/agent_lint.py`, and a
    name that only a YAML comment mentions is not a step CI runs.
    """
    code = "\n".join(re.sub(r"(^|\s)#.*$", "", line) for line in ci_text.splitlines())
    return re.search(rf"(?<![\w./-]){re.escape(path)}(?![\w-])", code) is not None


def _runs_in_ci(path: str, ci_text: str) -> bool | None:
    """True: a check CI runs. False: the path looks like one but CI would not run it. None: neither."""
    p = Path(path)
    if path.startswith("scripts/") and p.suffix in (".py", ".sh"):
        return _ci_names_script(path, ci_text)
    if path.startswith("src/backend/tests/") and p.suffix == ".py":
        return p.name.startswith("test_")  # pytest collects test_*.py only
    if path.startswith("src/frontend/src/") and re.search(r"\.test\.tsx?$", p.name):
        return True  # vitest run covers src/**/*.test.ts(x)
    return None


def ci_problems(rows: list[Row], ci_text: str) -> list[str]:
    problems: list[str] = []
    # The two test runners CI uses for the directories below. Fail loudly if CI stops running them.
    if "run-backend-tests.sh" not in ci_text:
        problems.append("ci.yml no longer runs scripts/run-backend-tests.sh")
    if "vitest run" not in ci_text:
        problems.append("ci.yml no longer runs vitest")
    for row in rows:
        enforcer_refs = refs(row.cells["enforcer"])
        if not row.cells["enforcer"].startswith(PROSE_ONLY) and not (
            enforcer_refs and _runs_in_ci(enforcer_refs[0].path, ci_text)
        ):
            problems.append(
                f"{row.label}: enforcer must start with a `path` that is a script named in {CI_PATH} "
                f"or a test CI runs; a config or data file may only come after it"
            )
        for col in ("enforcer", "proof"):
            for ref in refs(row.cells[col]):
                p = Path(ref.path)
                runs = _runs_in_ci(ref.path, ci_text)
                if runs:
                    continue
                if runs is None and col == "enforcer" and p.suffix in DATA_SUFFIXES:
                    continue  # config or data the enforcer reads
                if ref.path.startswith("scripts/") and runs is False:
                    problems.append(
                        f"{row.label}: {col} script {ref.path} is not named in {CI_PATH}"
                    )
                elif ref.path.startswith("src/backend/tests/") and runs is False:
                    problems.append(
                        f"{row.label}: {col} {ref.path} is not a test_*.py file, so pytest skips it"
                    )
                else:
                    problems.append(
                        f"{row.label}: {col} {ref.path} is under no directory CI runs "
                        f"(pytest: src/backend/tests, vitest: src/frontend/src, scripts: named in {CI_PATH})"
                    )
    return problems


def baseline_problems(rows: list[Row], baselines: list[str]) -> list[str]:
    haystack = "\n".join(r.cells["enforcer"] for r in rows)  # the rule that reads it, not a mention
    return [
        f"{b} is named by no row; add the row for the rule that reads it"
        for b in baselines
        if b not in haystack
    ]


def owner_decision_ids(text: str) -> set[str]:
    ids: set[str] = set()
    for line in text.splitlines():
        if not line.startswith("|"):
            continue
        first = _split_row(line)[0]
        for part in first.split(" / "):
            if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]*", part):
                ids.add(part)
    return ids


def reason_problems(rows: list[Row], owner_ids: set[str]) -> list[str]:
    problems: list[str] = []
    for row in rows:
        enforcer, proof, exc = (row.cells[c] for c in ("enforcer", "proof", "exception"))
        if enforcer.startswith(PROSE_ONLY):
            if not _PROSE_REASON.match(enforcer):
                problems.append(
                    f"{row.label}: a prose-only row needs 'none (prose only): <reason>'"
                )
            if proof != "none":
                problems.append(
                    f"{row.label}: a prose-only row has nothing to prove; proof must be 'none'"
                )
        elif not refs(proof) and not _PROOF_NONE_REASON.match(proof):
            problems.append(
                f"{row.label}: proof names no planted-violation test and gives no 'none (<reason>)'"
            )
        if exc != "none":
            for ident in (i.strip() for i in exc.split(",")):
                if ident not in owner_ids:
                    problems.append(
                        f"{row.label}: exception {ident!r} is not a row of {OWNER_DECISIONS_PATH}"
                    )
    return problems


# ---------------------------------------------------------------------------
# Fixtures for planted cases
# ---------------------------------------------------------------------------

HEADER = (
    "| Rule | Where stated | Level | Enforcer | Proof | Exception |\n|---|---|---|---|---|---|\n"
)
GOOD_PROOF_PATH = "src/backend/tests/test_agent_lint.py"
GOOD_PROOF_TEST = "test_hc_agl_034_planted_llama_cpp_outside_core_llm_fails_with_agent_text"
GOOD = {
    "rule": "no bad thing",
    "stated": "`CLAUDE.md::Hard invariants`",
    "level": "lint",
    "enforcer": "`scripts/agent_lint.py::TID251`",
    "proof": f"`{GOOD_PROOF_PATH}::{GOOD_PROOF_TEST}`",
    "exc": "none",
}
GOOD_TRACKED = {"CLAUDE.md", "scripts/agent_lint.py", GOOD_PROOF_PATH}


def _table(**over: str) -> str:
    c = {**GOOD, **over}
    return (
        HEADER
        + f"| {c['rule']} | {c['stated']} | {c['level']} | {c['enforcer']} | {c['proof']} | {c['exc']} |\n"
    )


def _real_text(root: Path = REPO_ROOT) -> str:
    path = root / TABLE_PATH
    assert path.is_file(), (
        f"{TABLE_PATH} is missing; HC-ENF cannot check a table that does not exist"
    )
    return path.read_text(encoding="utf-8")


def _real_rows() -> list[Row]:
    rows, problems = parse_table(_real_text())
    assert problems == [], problems
    return rows


def _plant(text: str, old: str, new: str) -> str:
    assert old in text, (
        f"planted-violation target {old!r} is not in the table; the plant would test nothing"
    )
    return text.replace(old, new, 1)


# ---------------------------------------------------------------------------
# HC-ENF-001: the table parses and every row has six non-empty cells
# ---------------------------------------------------------------------------


def test_hc_enf_001_table_parses_and_every_cell_is_filled():
    rows, problems = parse_table(_real_text())
    assert problems == [], problems
    assert len(rows) >= 10, f"only {len(rows)} rows; the seed mapping alone has more"
    assert shape_problems(rows) == []


def test_hc_enf_001_planted_breaks_are_caught():
    ok_rows, ok_problems = parse_table(_table())
    assert ok_problems == [] and shape_problems(ok_rows) == []
    # An empty cell.
    rows, _ = parse_table(_table(proof=""))
    assert any("empty 'proof' cell" in p for p in shape_problems(rows))
    # A row with five cells.
    _, problems = parse_table(HEADER + "| a | b | c | d | e |\n")
    assert any("5 cells" in p for p in problems)
    # No table at all, and a header with the wrong columns.
    assert parse_table("# nothing here\n")[1]
    assert parse_table("| Rule | Level |\n|---|---|\n| a | b |\n")[1]
    # A level outside the four, and a level that contradicts the enforcer.
    rows, _ = parse_table(_table(level="vibes"))
    assert any("not one of" in p for p in shape_problems(rows))
    rows, _ = parse_table(_table(level="prose only"))
    assert any("does not match the enforcer" in p for p in shape_problems(rows))
    # A where-stated cell with no `path::phrase` reference: plain text, or a path with no phrase.
    for stated in ("CLAUDE.md Hard invariants", "`CLAUDE.md`", "see the docs"):
        rows, _ = parse_table(_table(stated=stated))
        assert any("where stated" in p and "path::phrase" in p for p in shape_problems(rows)), (
            stated
        )
    rows, _ = parse_table(_table(stated="`CLAUDE.md::Hard invariants`, `AGENT.md`"))
    assert shape_problems(rows) == []


def test_hc_enf_001_a_missing_table_file_fails_with_its_path(tmp_path):
    with pytest.raises(AssertionError, match=re.escape(TABLE_PATH)):
        _real_text(tmp_path)


# ---------------------------------------------------------------------------
# HC-ENF-002: every path is a tracked file
# ---------------------------------------------------------------------------


def test_hc_enf_002_every_named_path_is_a_tracked_file():
    assert path_problems(_real_rows(), _tracked_files()) == []


def test_hc_enf_002_a_missing_path_fails_and_names_the_row():
    rows, _ = parse_table(_table(rule="the planted rule", enforcer="`scripts/agent_lint_gone.py`"))
    problems = path_problems(rows, GOOD_TRACKED)
    assert len(problems) == 1
    assert "the planted rule" in problems[0] and "scripts/agent_lint_gone.py" in problems[0]
    # Same on the real table: rename one enforcer path in a copy.
    mutated = _plant(_real_text(), "`scripts/agent_lint.py", "`scripts/agent_lint_gone.py")
    rows, problems = parse_table(mutated)
    assert problems == []
    found = path_problems(rows, _tracked_files())
    assert found and all("agent_lint_gone.py" in p and "row at line" in p for p in found)
    # A proof path and a where-stated path are checked too.
    rows, _ = parse_table(_table(proof="`src/backend/tests/test_gone.py::test_x`"))
    assert any("proof names" in p for p in path_problems(rows, GOOD_TRACKED))
    rows, _ = parse_table(_table(stated="`docs/gone.md::x`"))
    assert any("where stated names" in p for p in path_problems(rows, GOOD_TRACKED))


# ---------------------------------------------------------------------------
# HC-ENF-003: a named test id, function, code or section is in the file
# ---------------------------------------------------------------------------


def test_hc_enf_003_every_named_symbol_is_in_its_file():
    assert symbol_problems(_real_rows(), _read) == []


def test_hc_enf_003_a_missing_symbol_fails():
    files = {
        "scripts/agent_lint.py": "TID251 here",
        "CLAUDE.md": "## Hard invariants",
        GOOD_PROOF_PATH: f"def {GOOD_PROOF_TEST}(): pass",
    }
    rows, _ = parse_table(_table())
    assert symbol_problems(rows, files.__getitem__) == []
    for gone in ("scripts/agent_lint.py", "CLAUDE.md"):
        broken = {**files, gone: "nothing"}
        assert symbol_problems(rows, broken.__getitem__), gone
    # A test id is a function definition, not any substring: a longer name does not match.
    longer = {**files, GOOD_PROOF_PATH: f"def {GOOD_PROOF_TEST}_x(): pass"}
    assert symbol_problems(rows, longer.__getitem__)
    # And on the real table: rename one symbol in a copy.
    mutated = _plant(
        _real_text(), "::test_hc_lay_001_real_tree_matches_allowlist", "::test_hc_lay_001_gone"
    )
    rows, _ = parse_table(mutated)
    assert any("test_hc_lay_001_gone" in p for p in symbol_problems(rows, _read))


# ---------------------------------------------------------------------------
# HC-ENF-004: scripts are named in ci.yml; tests sit under a directory CI runs
# ---------------------------------------------------------------------------


def test_hc_enf_004_enforcers_run_in_ci():
    assert ci_problems(_real_rows(), _read(CI_PATH)) == []


def test_hc_enf_004_planted_enforcers_that_ci_does_not_run_fail():
    ci = "run: bash scripts/run-backend-tests.sh\nrun: npx vitest run\nrun: python scripts/agent_lint.py\n"
    rows, _ = parse_table(_table())
    assert ci_problems(rows, ci) == []
    # A script that ci.yml never names.
    rows, _ = parse_table(_table(enforcer="`scripts/orphan_check.py`"))
    assert any("orphan_check.py is not named" in p for p in ci_problems(rows, ci))
    # A test pytest would not collect, and a test outside the run directories.
    rows, _ = parse_table(_table(proof="`src/backend/tests/helper_check.py`"))
    assert any("pytest skips it" in p for p in ci_problems(rows, ci))
    rows, _ = parse_table(_table(proof="`src/backend/scripts/test_x.py`"))
    assert any("under no directory CI runs" in p for p in ci_problems(rows, ci))
    # CI that stops running the backend tests or vitest.
    assert any(
        "run-backend-tests" in p for p in ci_problems(rows, "npx vitest run scripts/agent_lint.py")
    )
    assert any("vitest" in p for p in ci_problems(rows, "bash scripts/run-backend-tests.sh"))
    # Real table, real ci.yml with the one step removed.
    broken_ci = (
        _read(CI_PATH)
        .replace("scripts/agent_lint.py", "scripts/other.py")
        .replace("agent_lint.py", "x.py")
    )
    assert any("agent_lint.py is not named" in p for p in ci_problems(_real_rows(), broken_ci))


CI_STUB = "run: bash scripts/run-backend-tests.sh\nrun: npx vitest run\nrun: python scripts/agent_lint.py\n"


def test_hc_enf_004_an_enforced_row_must_name_something_runnable_first():
    ok = (
        "`scripts/agent_lint.py::TID251`, baseline `scripts/baselines/ruff.json`",
        "`scripts/agent_lint.py`, `src/frontend/eslint.config.js`, `scripts/baselines/ruff.json`",
        f"`{GOOD_PROOF_PATH}::{GOOD_PROOF_TEST}`, baseline `scripts/baselines/ruff.json`",
        "`src/frontend/src/__tests__/dep-boundaries.test.ts::HC-FDC-001`",
    )
    for enforcer in ok:
        rows, _ = parse_table(_table(enforcer=enforcer))
        assert ci_problems(rows, CI_STUB) == [], enforcer
    # Each of these names no check that runs: all four passed every validator before this check.
    bad = (
        "agent_lint TID251",  # no backticks, so no reference at all
        "`docs/agentic/harness.md`",  # a doc is not a check
        "`CLAUDE.md::Local-first`",  # the rule's own text is not a check
        "`src/frontend/eslint.config.js`",  # config alone
        "`scripts/baselines/ruff.json`",  # data alone
        "`src/frontend/eslint.config.js`, `scripts/agent_lint.py`",  # data first, check second
    )
    for enforcer in bad:
        rows, _ = parse_table(_table(enforcer=enforcer))
        problems = ci_problems(rows, CI_STUB)
        assert any("must start with" in p for p in problems), enforcer
        assert all("row at line" in p for p in problems), enforcer
    # Data files are never a valid proof.
    rows, _ = parse_table(_table(proof="`scripts/baselines/ruff.json`"))
    assert any("under no directory CI runs" in p for p in ci_problems(rows, CI_STUB))
    # A prose-only row has no enforcer to check.
    rows, _ = parse_table(
        _table(enforcer=f"{PROSE_ONLY}: nothing checks this", level="prose only", proof="none")
    )
    assert ci_problems(rows, CI_STUB) == []
    # The real table with the check removed from the front of one row.
    mutated = _plant(
        _real_text(),
        "`scripts/baseline_ratchet.py`, `src/frontend/eslint.config.js`",
        "`src/frontend/eslint.config.js`",
    )
    rows, problems = parse_table(mutated)
    assert problems == []
    assert any("must start with" in p for p in ci_problems(rows, _read(CI_PATH)))


def test_hc_enf_004_a_script_is_named_by_its_path_not_by_a_basename_substring():
    # CI_STUB names scripts/agent_lint.py. These names are substrings of it and must not count as run.
    for path in ("scripts/lint.py", "scripts/agent.py", "scripts/_lint.py", "scripts/gent_lint.py"):
        rows, _ = parse_table(_table(enforcer=f"`{path}::x`"))
        assert any("must start with" in p for p in ci_problems(rows, CI_STUB)), path
    # A name that only a YAML comment mentions is not a step CI runs.
    commented = CI_STUB.replace("python scripts/agent_lint.py", "# python scripts/agent_lint.py")
    rows, _ = parse_table(_table(enforcer="`scripts/agent_lint.py::TID251`"))
    assert any("must start with" in p for p in ci_problems(rows, commented))
    trailing = CI_STUB.replace("python scripts/agent_lint.py", "echo hi  # scripts/agent_lint.py")
    assert any("must start with" in p for p in ci_problems(rows, trailing))
    # The real names still resolve against the real ci.yml.
    assert _runs_in_ci("scripts/agent_lint.py", _read(CI_PATH))


# ---------------------------------------------------------------------------
# HC-ENF-005: no orphan baseline
# ---------------------------------------------------------------------------


def _real_baselines() -> list[str]:
    on_disk = sorted(
        f"{BASELINE_DIR}/{p.name}" for p in (REPO_ROOT / BASELINE_DIR).iterdir() if p.is_file()
    )
    return on_disk + [ESLINT_BASELINE]


def test_hc_enf_005_every_baseline_is_named_by_a_row():
    baselines = _real_baselines()
    assert len(baselines) >= 7, (
        f"expected the six scripts/baselines files plus eslint, got {baselines}"
    )
    assert baseline_problems(_real_rows(), baselines) == []


def test_hc_enf_005_an_orphan_baseline_fails():
    orphan = f"{BASELINE_DIR}/brand_new.json"
    problems = baseline_problems(_real_rows(), _real_baselines() + [orphan])
    assert problems == [f"{orphan} is named by no row; add the row for the rule that reads it"]
    # Removing the one row that names a baseline from the real table orphans it.
    kept = [
        r
        for r in _real_rows()
        if f"{BASELINE_DIR}/route_direct_calls.json" not in r.cells["enforcer"]
    ]
    assert len(kept) < len(_real_rows())
    assert baseline_problems(kept, _real_baselines()) == [
        f"{BASELINE_DIR}/route_direct_calls.json is named by no row; add the row for the rule that reads it"
    ]
    # Only the enforcer cell counts: a baseline named in the Rule, Where-stated, Proof or Exception cell is still an orphan.
    named = f"{BASELINE_DIR}/x.json"
    for col in ("rule", "stated", "proof", "exc"):
        rows, _ = parse_table(_table(**{col: f"`{named}`"}))
        assert baseline_problems(rows, [named]) == [
            f"{named} is named by no row; add the row for the rule that reads it"
        ], col
    rows, _ = parse_table(_table(enforcer=f"`scripts/agent_lint.py`, baseline `{named}`"))
    assert baseline_problems(rows, [named]) == []


# ---------------------------------------------------------------------------
# HC-ENF-006: prose-only rows say why; exceptions name an owner-decisions row
# ---------------------------------------------------------------------------


def test_hc_enf_006_prose_only_rows_have_a_reason_and_exceptions_are_owner_rows():
    ids = owner_decision_ids(_read(OWNER_DECISIONS_PATH))
    assert {"D3", "D12"} <= ids, "owner-decisions parse lost D3 or D12"
    rows = _real_rows()
    assert any(r.cells["level"] == "prose only" for r in rows), (
        "no prose-only row: the table is hiding gaps"
    )
    assert reason_problems(rows, ids) == []


def test_hc_enf_006_planted_breaks_fail():
    ids = {"D3", "D12"}
    ok_rows, _ = parse_table(
        _table(
            enforcer=f"{PROSE_ONLY}: nothing checks this",
            level="prose only",
            proof="none",
            exc="D3, D12",
        )
    )
    assert reason_problems(ok_rows, ids) == []
    # A prose-only row with no reason, and with a stub reason.
    for enforcer in (PROSE_ONLY, f"{PROSE_ONLY}: todo"):
        rows, _ = parse_table(_table(enforcer=enforcer, level="prose only", proof="none"))
        assert any("needs 'none (prose only)" in p for p in reason_problems(rows, ids)), enforcer
    # An exception that is not an owner-decisions row.
    rows, _ = parse_table(_table(exc="D3, D99"))
    assert any("'D99'" in p for p in reason_problems(rows, ids))
    # An enforced row with no proof and no reason.
    rows, _ = parse_table(_table(proof="none"))
    assert any("planted-violation" in p for p in reason_problems(rows, ids))
    rows, _ = parse_table(_table(proof="none (no test plants a time-source violation)"))
    assert reason_problems(rows, ids) == []
    # The real table with one exception id changed.
    mutated = _plant(_real_text(), "D12 |", "D120 |")
    rows, _ = parse_table(mutated)
    assert any(
        "'D120'" in p
        for p in reason_problems(rows, owner_decision_ids(_read(OWNER_DECISIONS_PATH)))
    )
