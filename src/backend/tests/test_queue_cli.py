"""scripts/queue.py and scripts/decisions.py: read-only queue and owner-decision lookups (DOCS-QUEUE-CLI).

Every test runs the CLIs as subprocesses against a throwaway git repo built under tmp_path, with --ref HEAD.

HC-QCLI-001  an unknown id exits 1 with a message and no traceback (queue get/plan/licence, decisions get)
HC-QCLI-002  queue get returns the row's cells with its source file and line (text and --json)
HC-QCLI-003  a row only in the FIRST-sorted of several archive files is found, with that file and its line
HC-QCLI-004  ready lists only READY rows, one line each, kind cut to 80 characters
HC-QCLI-005  search finds ids in queue and archive, snippets cut to 200 characters
HC-QCLI-006  plan prints the linked plan section only
HC-QCLI-007  licence prints the expanded tokens (be/ becomes src/backend/, braces expand)
HC-QCLI-008  decisions find caps each row at 1500 characters unless --full, with line numbers
HC-QCLI-009  decisions get returns the full row for an id followed by a parenthesis
HC-QCLI-010  every subcommand leaves the fixture repo untouched (git status, mtimes, bytes)
HC-QCLI-011  a bad --ref exits 1 with a message and no traceback
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
QUEUE_CLI = SCRIPTS / "queue.py"
DECISIONS_CLI = SCRIPTS / "decisions.py"

QDIR = "docs/plans/2099-build-program"
QUEUE_PATH = f"{QDIR}/queue.md"
ARCHIVE_A = f"{QDIR}/queue-archive-a.md"
ARCHIVE_B = f"{QDIR}/queue-archive-b.md"
OWNER_PATH = "docs/capstone-report/owner-decisions-2099-01-01.md"
PLAN_PATH = "docs/plans/fx-plan.md"

HEADER = "| id | lane | kind | depends_on | owner gates | ask-first | files | est h | runtime | status |"
SEP = "|---|---|---|---|---|---|---|---|---|---|"
LONG_KIND = "KIND-" + "k" * 300
LONG_STATUS = "**READY** " + "s" * 400 + " NEEDLE " + "t" * 400

QUEUE_TEXT = f"""# Queue

## Active

{HEADER}
{SEP}
| FX-READY | E | {LONG_KIND} | none | none | none | `be/modules/foo.py`, `fe/pages/Bar.tsx`, `be/tests/test_{{a,b}}.py`, plan [FX §B](../fx-plan.md#b-fx-section) | 4.5 | claude (Sonnet) | {LONG_STATUS} |
| FX-BLOCKED | D | short kind | FX-READY | none | none | `be/x.py` | 1 | claude | blocked: waiting |
| FX-DONE | D | done kind | none | none | none | `be/y.py` | 1 | claude | **done** (#1) |
"""

ARCHIVE_A_TEXT = f"""# Archive A

## Done

{HEADER}
{SEP}
| FX-ARCHIVED-A | C | old kind A | none | none | none | `be/old_a.py` | 2 | claude | done (#2) |
"""

ARCHIVE_B_TEXT = f"""# Archive B

## Done

{HEADER}
{SEP}
| FX-ARCHIVED-B | C | old kind B | none | none | none | `be/old_b.py` | 2 | claude | done (#3) |
"""

PLAN_TEXT = """# Plan

## A. FX-FIRST

Text of the first section that must not be printed.

## B. FX section

Owner decision text. Edit `scripts/fx.py` and `src/backend/tests/test_fx.py`.

### B.1 detail

Sub-section detail line.

## C. FX-LAST

Text of the last section that must not be printed.
"""

BIG_OPTION = "BIGOPTION " + "o" * 3000
OWNER_TEXT = f"""# Owner Decisions

## Decisions

| # | Question (short) | Owner's choice | Option text as presented | Recommended? |
|---|---|---|---|---|
| FX-Q1 (2026-12-09, L0 AskUserQuestion) | "Queue format?" | **Markdown** | "Keep it. {BIG_OPTION}" | yes |
| FX-Q2 | "Another?" | **Yes** | "Short option." | yes |
"""


def _git(root: Path, *args: str) -> str:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
        capture_output=True, text=True, check=True, env=env,
    ).stdout


@pytest.fixture(scope="module")
def repo(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("qcli")
    _git(root, "init", "-q", "-b", "main")
    for rel, text in (
        (QUEUE_PATH, QUEUE_TEXT),
        (ARCHIVE_A, ARCHIVE_A_TEXT),
        (ARCHIVE_B, ARCHIVE_B_TEXT),
        (OWNER_PATH, OWNER_TEXT),
        (PLAN_PATH, PLAN_TEXT),
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    _git(root, "add", ".")
    _git(root, "commit", "-q", "-m", "fixture")
    return root


def _run(script: Path, repo: Path, *args: str) -> subprocess.CompletedProcess:
    # Files, not pipes: a hung child must not block on pipe EOF (recurring-failures 21).
    out, err = repo / ".." / f"{repo.name}.out", repo / ".." / f"{repo.name}.err"
    with open(out, "w") as fo, open(err, "w") as fe:
        p = subprocess.run([sys.executable, str(script), *args], cwd=repo, stdout=fo, stderr=fe, timeout=60)
    return subprocess.CompletedProcess(p.args, p.returncode, Path(out).read_text(), Path(err).read_text())


def queue(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return _run(QUEUE_CLI, repo, *args, "--ref", "HEAD")


def decisions(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return _run(DECISIONS_CLI, repo, *args, "--ref", "HEAD")


def _line_of(text: str, needle: str) -> int:
    return next(n for n, line in enumerate(text.splitlines(), 1) if needle in line)


def _snapshot(root: Path) -> dict:
    snap = {}
    for p in sorted(root.rglob("*")):
        if ".git" in p.relative_to(root).parts or not p.is_file():
            continue
        st = p.stat()
        snap[str(p.relative_to(root))] = (st.st_mtime_ns, st.st_size, hashlib.sha256(p.read_bytes()).hexdigest())
    return snap


def test_hc_qcli_001_unknown_id_exits_nonzero(repo):
    for r in (
        queue(repo, "get", "NO-SUCH-ID"),
        queue(repo, "get", "NO-SUCH-ID", "--json"),
        queue(repo, "plan", "NO-SUCH-ID"),
        queue(repo, "licence", "NO-SUCH-ID"),
        decisions(repo, "get", "NO-SUCH-ID"),
    ):
        assert r.returncode == 1, r
        assert "NO-SUCH-ID" in r.stderr
        assert "Traceback" not in r.stderr
        assert r.stdout == ""
    # The same fixture answers a real id, so the failures above are not a script that never ran.
    assert queue(repo, "get", "FX-READY").returncode == 0
    assert decisions(repo, "get", "FX-Q2").returncode == 0


def test_hc_qcli_002_get_returns_cells_file_and_line(repo):
    r = queue(repo, "get", "FX-BLOCKED", "--json")
    assert r.returncode == 0, r.stderr
    row = json.loads(r.stdout)
    assert row["id"] == "FX-BLOCKED"
    assert row["file"] == QUEUE_PATH
    assert row["line"] == _line_of(QUEUE_TEXT, "| FX-BLOCKED |")
    assert row["cells"]["status"] == "blocked: waiting"
    assert row["cells"]["depends_on"] == "FX-READY"
    assert row["cells"]["est h"] == "1"
    assert row["cells"]["files"] == "`be/x.py`"

    text = queue(repo, "get", "FX-BLOCKED")
    assert text.returncode == 0
    assert f"{QUEUE_PATH}:{_line_of(QUEUE_TEXT, '| FX-BLOCKED |')}" in text.stdout
    assert "blocked: waiting" in text.stdout


def test_hc_qcli_003_row_only_in_first_sorted_archive_is_found(repo):
    # queue-archive-a.md sorts BEFORE queue-archive-b.md; reading only sorted()[-1] would miss it.
    for script_args in (("get", "FX-ARCHIVED-A", "--json"),):
        r = queue(repo, *script_args)
        assert r.returncode == 0, r.stderr
        row = json.loads(r.stdout)
        assert row["file"] == ARCHIVE_A
        assert row["line"] == _line_of(ARCHIVE_A_TEXT, "| FX-ARCHIVED-A |")
    r = queue(repo, "get", "FX-ARCHIVED-B", "--json")
    assert json.loads(r.stdout)["file"] == ARCHIVE_B
    text = queue(repo, "get", "FX-ARCHIVED-A")
    assert f"{ARCHIVE_A}:{_line_of(ARCHIVE_A_TEXT, '| FX-ARCHIVED-A |')}" in text.stdout


def test_hc_qcli_004_ready_lists_only_ready_with_kind_cut(repo):
    r = queue(repo, "ready")
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert len(lines) == 1, lines
    fields = lines[0].split("\t")
    assert fields[0] == "FX-READY"
    assert fields[1] == "E"
    assert fields[2] == "4.5"
    assert fields[3] == LONG_KIND[:80]
    assert len(fields[3]) <= 80
    assert "FX-BLOCKED" not in r.stdout and "FX-DONE" not in r.stdout


def test_hc_qcli_005_search_caps_snippets_and_reads_archives(repo):
    r = queue(repo, "search", "needle")
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert len(lines) == 1
    rid, where, snippet = lines[0].split("\t")
    assert rid == "FX-READY"
    assert where == f"{QUEUE_PATH}:{_line_of(QUEUE_TEXT, '| FX-READY |')}"
    assert 0 < len(snippet) <= 200
    assert "NEEDLE" in snippet.upper()

    r = queue(repo, "search", "old kind")
    assert sorted(line.split("\t")[0] for line in r.stdout.splitlines()) == ["FX-ARCHIVED-A", "FX-ARCHIVED-B"]
    assert queue(repo, "search", "no-row-contains-this-text-zzz").returncode == 1


def test_hc_qcli_006_plan_prints_linked_section_only(repo):
    r = queue(repo, "plan", "FX-READY")
    assert r.returncode == 0, r.stderr
    assert "## B. FX section" in r.stdout
    assert "Owner decision text." in r.stdout
    assert "Sub-section detail line." in r.stdout
    assert "first section that must not be printed" not in r.stdout
    assert "last section that must not be printed" not in r.stdout
    # A row with no plan link is a failure, not an empty success.
    none = queue(repo, "plan", "FX-BLOCKED")
    assert none.returncode == 1 and "FX-BLOCKED" in none.stderr


def test_hc_qcli_007_licence_prints_expanded_tokens(repo):
    r = queue(repo, "licence", "FX-READY")
    assert r.returncode == 0, r.stderr
    tokens = r.stdout.split()
    assert "src/backend/modules/foo.py" in tokens
    assert "src/frontend/src/pages/Bar.tsx" in tokens
    assert "src/backend/tests/test_a.py" in tokens
    assert "src/backend/tests/test_b.py" in tokens
    # tokens that come from the linked plan section's backticks
    assert "scripts/fx.py" in tokens
    assert "src/backend/tests/test_fx.py" in tokens
    assert not any("{" in t or t.startswith("be/") for t in tokens)


def test_hc_qcli_008_decisions_find_caps_rows(repo):
    r = decisions(repo, "find", "BIGOPTION")
    assert r.returncode == 0, r.stderr
    lines = r.stdout.splitlines()
    assert len(lines) == 1
    where, _, row = lines[0].partition(": ")
    assert where == f"{OWNER_PATH}:{_line_of(OWNER_TEXT, 'BIGOPTION')}"
    assert row.startswith("| FX-Q1")
    assert 0 < len(row) <= 1500

    full = decisions(repo, "find", "BIGOPTION", "--full")
    frow = full.stdout.splitlines()[0].partition(": ")[2]
    assert len(frow) > 3000 and "o" * 3000 in frow

    assert decisions(repo, "find", "no-row-contains-this-text-zzz").returncode == 1


def test_hc_qcli_009_decisions_get_matches_id_before_parenthesis(repo):
    r = decisions(repo, "get", "FX-Q1")
    assert r.returncode == 0, r.stderr
    assert "BIGOPTION" in r.stdout and "o" * 3000 in r.stdout
    assert f"{OWNER_PATH}:{_line_of(OWNER_TEXT, '| FX-Q1')}" in r.stdout
    assert "FX-Q2" not in r.stdout
    # an id that is only a prefix of another id is not a match
    assert decisions(repo, "get", "FX").returncode == 1


def _pycache() -> dict:
    d = SCRIPTS / "__pycache__"
    return {p.name: p.stat().st_mtime_ns for p in d.iterdir()} if d.is_dir() else {}


SUBCOMMANDS = [
    (QUEUE_CLI, ("get", "FX-READY")),
    (QUEUE_CLI, ("get", "FX-ARCHIVED-A", "--json")),
    (QUEUE_CLI, ("get", "NO-SUCH-ID")),
    (QUEUE_CLI, ("ready",)),
    (QUEUE_CLI, ("plan", "FX-READY")),
    (QUEUE_CLI, ("licence", "FX-READY")),
    (QUEUE_CLI, ("search", "NEEDLE")),
    (DECISIONS_CLI, ("find", "BIGOPTION")),
    (DECISIONS_CLI, ("find", "BIGOPTION", "--full")),
    (DECISIONS_CLI, ("get", "FX-Q1")),
]


@pytest.mark.parametrize("script,args", SUBCOMMANDS, ids=lambda v: v.name if isinstance(v, Path) else " ".join(v))
def test_hc_qcli_010_subcommands_write_nothing(repo, script, args):
    before_files = _snapshot(repo)
    before_pyc = _pycache()
    before_status = _git(repo, "status", "--porcelain", "--ignored")
    r = _run(script, repo, *args, "--ref", "HEAD")
    assert r.returncode in (0, 1), r  # 1 is the unknown-id answer; anything else is a crash
    assert "Traceback" not in r.stderr
    assert _snapshot(repo) == before_files
    assert _git(repo, "status", "--porcelain", "--ignored") == before_status == ""
    # Importing queue_drift and pr_licence_gate must not leave bytecode in scripts/ either.
    assert _pycache() == before_pyc


def test_hc_qcli_011_bad_ref_exits_one_without_traceback(repo):
    for script, args in ((QUEUE_CLI, ("ready",)), (DECISIONS_CLI, ("find", "x"))):
        r = _run(script, repo, *args, "--ref", "no-such-ref")
        assert r.returncode == 1, r
        assert "no-such-ref" in r.stderr
        assert "Traceback" not in r.stderr
