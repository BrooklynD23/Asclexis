"""Guards for ``scripts/win_check_batch.sh`` and its Windows twin (HC-WCB-001…008).

WIN-CHECK-WEEKLY: once a week L0 builds one ``wincheck/<yyyy-ww>`` branch from
``origin/main`` plus every PR that waits on an owner Windows check, and the
owner walks one checklist script on Windows.

- HC-WCB-001: both scripts exist; the ``.sh`` is executable and LF-only; the
  ``.ps1`` supports ``-WhatIf`` and holds no delete command.
- HC-WCB-002: two clean PRs are merged ``--no-ff`` in the order given, the
  branch is pushed, and L0's own checkout is left alone.
- HC-WCB-003: a conflict stops with the PR number and pushes nothing.
- HC-WCB-004: a PR whose head moved since the pinned SHA is refused.
- HC-WCB-005: a PR that changes ``.github/workflows/`` is refused.
- HC-WCB-006: a closed PR is refused.
- HC-WCB-007: a PR without a full pinned SHA, or a bad week, is a usage error.
- HC-WCB-008: an existing ``wincheck/<yyyy-ww>`` branch is never overwritten.
- HC-WCB-009: a ``wincheck/<yyyy-ww>`` branch that exists only locally is
  refused and is still there afterwards.
- HC-WCB-010: the ``.ps1`` refuses when ports 8000 or 3000 have a listener,
  before it starts ``dev.ps1`` (which force-kills whatever holds those ports).

Every case runs the real script against a throwaway clone of a throwaway bare
``origin`` in ``tmp_path``; ``gh`` is a stub on ``PATH`` that answers only the
PR state. No network, no real repository.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parents[1]
SH = REPO_ROOT / "scripts" / "win_check_batch.sh"
PS1 = REPO_ROOT / "scripts" / "win_check_batch.ps1"
WEEK = "2026-50"
BRANCH = f"wincheck/{WEEK}"

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("bash") is None or shutil.which("git") is None,
    reason="needs bash+git",
)

_GH_STUB = """#!/usr/bin/env bash
# Test stub: answers `gh pr view <n> --json state -q .state` from $GH_STUB_DIR/<n> (default OPEN).
[ "$1" = pr ] && [ "$2" = view ] || { echo "unexpected gh call: $*" >&2; exit 64; }
cat "$GH_STUB_DIR/$3" 2>/dev/null || echo OPEN
"""


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, f"git {' '.join(args)}: {done.stderr}"
    return done.stdout.strip()


def _commit(repo: Path, rel: str, text: str, message: str) -> str:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


class Sandbox:
    """A bare ``origin``, L0's clone of it, and a ``gh`` stub."""

    def __init__(self, tmp_path: Path) -> None:
        self.origin = tmp_path / "origin.git"
        self.seed = tmp_path / "seed"
        self.work = tmp_path / "work"
        self.gh_dir = tmp_path / "gh-state"
        self.bin = tmp_path / "bin"
        self.gh_dir.mkdir()
        self.bin.mkdir()
        gh = self.bin / "gh"
        gh.write_text(_GH_STUB, encoding="utf-8")
        gh.chmod(0o755)

        subprocess.run(
            ["git", "init", "-q", "--bare", "-b", "main", str(self.origin)], check=True, timeout=60
        )
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.seed)], check=True, timeout=60)
        self._identity(self.seed)
        _git(self.seed, "remote", "add", "origin", str(self.origin))
        (self.seed / ".github" / "workflows").mkdir(parents=True)
        (self.seed / ".github" / "workflows" / "ci.yml").write_text("name: CI\n", encoding="utf-8")
        _commit(self.seed, "app.txt", "base\n", "base")
        _git(self.seed, "push", "-q", "origin", "main")

        subprocess.run(
            ["git", "clone", "-q", str(self.origin), str(self.work)], check=True, timeout=60
        )
        self._identity(self.work)

    @staticmethod
    def _identity(repo: Path) -> None:
        _git(repo, "config", "user.email", "l0@example.invalid")
        _git(repo, "config", "user.name", "L0 Test")
        _git(repo, "config", "commit.gpgsign", "false")

    def pr(self, number: int, rel: str, text: str) -> str:
        """Publish a fake PR as ``refs/pull/<n>/head`` (one commit on main); return its head SHA."""
        _git(self.seed, "checkout", "-q", "-B", f"pr-{number}", "main")
        sha = _commit(self.seed, rel, text, f"PR {number}")
        _git(self.seed, "push", "-q", "-f", "origin", f"HEAD:refs/pull/{number}/head")
        _git(self.seed, "checkout", "-q", "main")
        return sha

    def run(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = dict(
            os.environ,
            PATH=f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            GH_STUB_DIR=str(self.gh_dir),
        )
        return subprocess.run(
            ["bash", str(SH), *args],
            cwd=self.work,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def origin_has_branch(self) -> bool:
        heads = _git(self.origin, "for-each-ref", "--format=%(refname)", "refs/heads")
        return f"refs/heads/{BRANCH}" in heads.splitlines()

    def assert_nothing_left(self) -> None:
        """A refused or conflicted run pushes nothing and leaves no branch, worktree or file behind."""
        assert not self.origin_has_branch()
        assert _git(self.work, "branch", "--list", BRANCH) == ""
        assert len(_git(self.work, "worktree", "list", "--porcelain").split("worktree ")) == 2
        assert _git(self.work, "status", "--porcelain") == ""
        assert _git(self.work, "rev-parse", "--abbrev-ref", "HEAD") == "main"


@pytest.fixture
def box(tmp_path: Path) -> Sandbox:
    return Sandbox(tmp_path)


def test_hc_wcb_001_scripts_present_and_safe() -> None:
    assert SH.is_file() and PS1.is_file()
    assert os.access(SH, os.X_OK), "win_check_batch.sh must be executable"
    assert b"\r" not in SH.read_bytes(), "win_check_batch.sh must be LF-only"
    sh = SH.read_text(encoding="utf-8")
    assert "--force" not in sh and "push -f" not in sh, "the batch branch is never force-pushed"
    ps1 = PS1.read_text(encoding="utf-8")
    assert ps1.isascii(), "Windows PowerShell 5.1 reads a BOM-less file as ANSI"
    assert "SupportsShouldProcess" in ps1 and "ShouldProcess(" in ps1
    lowered = ps1.lower()
    for banned in ("remove-item", "rmdir", "clear-content", "git clean", "reset --hard", "-force"):
        assert banned not in lowered, f"win_check_batch.ps1 must not use {banned!r}"
    assert "asclexis-316" in ps1, "the .ps1 must refuse the owner's asclexis-316 folder by name"


def test_hc_wcb_002_clean_batch_merges_in_order_and_pushes(box: Sandbox) -> None:
    first = box.pr(668, "one.txt", "one\n")
    second = box.pr(677, "two.txt", "two\n")

    done = box.run(WEEK, f"668:{first}", f"677:{second}")

    assert done.returncode == 0, done.stderr
    assert box.origin_has_branch()
    base = _git(box.origin, "rev-parse", "main")
    log = _git(box.origin, "log", "--first-parent", "--format=%P", f"main..{BRANCH}").splitlines()
    # Newest first: each entry is a real two-parent merge of the pinned head.
    assert [line.split()[1] for line in log] == [second, first]
    assert log[-1].split()[0] == base
    tree = _git(box.origin, "ls-tree", "-r", "--name-only", BRANCH).splitlines()
    assert {"one.txt", "two.txt", "app.txt"} <= set(tree)
    for needle in (BRANCH, "#668", "#677", first, second, "win_check_batch.ps1"):
        assert needle in done.stdout
    # L0's checkout is left alone: same branch, no new file, no leftover worktree.
    assert _git(box.work, "status", "--porcelain") == ""
    assert _git(box.work, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert len(_git(box.work, "worktree", "list", "--porcelain").split("worktree ")) == 2


def test_hc_wcb_003_conflict_stops_with_the_pr_number(box: Sandbox) -> None:
    first = box.pr(668, "app.txt", "from 668\n")
    second = box.pr(677, "app.txt", "from 677\n")

    done = box.run(WEEK, f"668:{first}", f"677:{second}")

    assert done.returncode != 0
    assert "CONFLICT PR #677" in done.stderr
    box.assert_nothing_left()


def test_hc_wcb_004_moved_head_refused(box: Sandbox) -> None:
    pinned = box.pr(668, "one.txt", "one\n")
    moved = box.pr(668, "one.txt", "one, pushed again\n")
    assert moved != pinned

    done = box.run(WEEK, f"668:{pinned}")

    assert done.returncode != 0
    assert "REFUSED PR #668" in done.stderr and "moved" in done.stderr
    box.assert_nothing_left()


def test_hc_wcb_005_workflow_change_refused(box: Sandbox) -> None:
    clean = box.pr(668, "one.txt", "one\n")
    # A new file name: the filter is the directory, not the one workflow main already has.
    sneaky = box.pr(677, ".github/workflows/e2e.yml", "name: E2E\n")

    done = box.run(WEEK, f"668:{clean}", f"677:{sneaky}")

    assert done.returncode != 0
    assert "REFUSED PR #677" in done.stderr and ".github/workflows/e2e.yml" in done.stderr
    box.assert_nothing_left()

    edited = box.pr(677, ".github/workflows/ci.yml", "name: CI\n# changed\n")
    done = box.run(WEEK, f"668:{clean}", f"677:{edited}")
    assert done.returncode != 0
    assert "REFUSED PR #677" in done.stderr and ".github/workflows/ci.yml" in done.stderr
    box.assert_nothing_left()


def test_hc_wcb_006_closed_pr_refused(box: Sandbox) -> None:
    sha = box.pr(668, "one.txt", "one\n")
    (box.gh_dir / "668").write_text("CLOSED\n", encoding="utf-8")

    done = box.run(WEEK, f"668:{sha}")

    assert done.returncode != 0
    assert "REFUSED PR #668" in done.stderr and "CLOSED" in done.stderr
    box.assert_nothing_left()


@pytest.mark.parametrize(
    "args",
    [
        (WEEK,),
        (WEEK, "668"),
        (WEEK, "668:c3187e08"),
        ("2026-W50", "668:" + "a" * 40),
        ("2026-54", "668:" + "a" * 40),
    ],
)
def test_hc_wcb_007_usage_errors(box: Sandbox, args: tuple[str, ...]) -> None:
    box.pr(668, "one.txt", "one\n")

    done = box.run(*args)

    assert done.returncode == 2
    assert "usage:" in done.stderr
    box.assert_nothing_left()


def test_hc_wcb_008_existing_branch_never_overwritten(box: Sandbox) -> None:
    sha = box.pr(668, "one.txt", "one\n")
    assert box.run(WEEK, f"668:{sha}").returncode == 0
    before = _git(box.origin, "rev-parse", BRANCH)

    again = box.run(WEEK, f"668:{sha}")

    assert again.returncode != 0
    assert "already exists" in again.stderr
    assert _git(box.origin, "rev-parse", BRANCH) == before


def test_hc_wcb_009_local_only_branch_refused_and_kept(box: Sandbox) -> None:
    sha = box.pr(668, "one.txt", "one\n")
    _git(box.work, "branch", BRANCH, "main")
    before = _git(box.work, "rev-parse", f"refs/heads/{BRANCH}")

    done = box.run(WEEK, f"668:{sha}")

    assert done.returncode != 0
    assert "already exists" in done.stderr
    assert _git(box.work, "rev-parse", f"refs/heads/{BRANCH}") == before, (
        "the local branch must survive"
    )
    assert not box.origin_has_branch()
    assert len(_git(box.work, "worktree", "list", "--porcelain").split("worktree ")) == 2
    assert _git(box.work, "status", "--porcelain") == ""


def test_hc_wcb_010_ps1_refuses_busy_ports_before_starting_dev_ps1() -> None:
    """Static pin (the .ps1 cannot run on CI): the port guard exists and sits before every Start-Process."""
    ps1 = PS1.read_text(encoding="utf-8")
    assert "GetActiveTcpListeners" in ps1
    assert "@(8000, 3000)" in ps1, (
        "dev.ps1 frees exactly these two ports by killing their listeners"
    )
    body = ps1.split("#>", 1)[1]
    assert body.count("Start-Process") == 1
    guard_calls = [i for i in range(len(body)) if body.startswith("Assert-PortsFree", i)]
    assert len(guard_calls) >= 3, (
        "defined once, called before the checkout and again right before dev.ps1"
    )
    start = body.index("Start-Process")
    between = body[max(i for i in guard_calls if i < start) : start]
    assert "git" not in between and "Read-Host" not in between, (
        "nothing slow between the last guard and the start"
    )
    guard = body[body.index("function Assert-PortsFree") : body.index("function Test-PathInside")]
    assert "Stop-Batch" in guard and "catch" in guard, (
        "a busy port or an unreadable listener list is a refusal"
    )
