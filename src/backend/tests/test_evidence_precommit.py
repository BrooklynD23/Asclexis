"""HC-EVPC-001..014: the versioned pre-commit hook that runs the evidence-bundle guard (EVIDENCE-PRECOMMIT).

Every test is a real `git commit` in a throw-away repository. The repo's own `scripts/hooks/pre-commit` and
`scripts/install_hooks.sh` are copied in (not re-implemented), the real guard `tests/test_evidence_bundles.py` runs
behind them, and the installer is the thing that points `core.hooksPath` at the hook. A break in any of those
files therefore reaches these tests (recurring-failures 16). Nothing here calls the hook's logic as a function:
a function call could not see a hook that is not executable, not installed, or not wired to git (recurring-failures 1, 10).

What the tests cannot see: a hook skipped with `--no-verify` or never installed (CI's guard is the backstop), and a
git older than the one on this box. Each test says what it would fail to notice.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).parent / "fixtures" / "evidence"
GOOD = FIX / "good" / "sample-run"
BAD_NAME = FIX / "bad" / "non_synthetic_name" / "sample-run"

HOOK = "scripts/hooks/pre-commit"
INSTALLER = "scripts/install_hooks.sh"
# The guard and everything it loads, at the same repo-relative paths (the guard finds redaction.py from its own path).
GUARD_FILES = (
    "src/backend/tests/test_evidence_bundles.py",
    "src/backend/tests/fixtures/evidence/synthetic_allowlist.json",
    "src/backend/modules/redaction.py",
)
TIMEOUT = 120


def _env(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "HC_PYTHON"}
    env.update(
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        HC_PYTHON=sys.executable,  # the guard needs only the stdlib; a fixed interpreter keeps the run deterministic
    )
    env.update(extra)
    return env


def _run(args: list[str], cwd: Path, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT, env=_env(**env))


def _git(repo: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    return _run(["git", *args], repo, **env)


def _copy(rel: str, repo: Path) -> None:
    dest = repo / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / rel, dest)  # copy2 keeps the mode: a non-executable hook stays non-executable


def _commit(repo: Path, message: str = "c", **env: str) -> subprocess.CompletedProcess[str]:
    return _git(repo, "commit", "-q", "-m", message, **env)


def _head(repo: Path) -> str:
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _stage_bundle(repo: Path, src: Path, name: str = "sample-run") -> Path:
    dest = repo / "docs" / "evidence" / name
    shutil.copytree(src, dest)
    _git(repo, "add", "docs/evidence")
    assert _git(repo, "add", "-f", f"docs/evidence/{name}/backend.log").returncode == 0  # *.log is ignored in the real repo
    return dest


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A repo with the real hook installed by the real installer, the real guard committed, one commit in."""
    r = tmp_path / "clone"
    r.mkdir()
    assert _git(r, "init", "-q", "-b", "main").returncode == 0
    _git(r, "config", "user.name", "Hook Test")
    _git(r, "config", "user.email", "hook-test@example.invalid")
    _git(r, "config", "commit.gpgsign", "false")
    for rel in (HOOK, INSTALLER, *GUARD_FILES):
        _copy(rel, r)
    installed = _run(["sh", str(r / INSTALLER)], tmp_path)  # run from OUTSIDE the clone: the script resolves itself from $0
    assert installed.returncode == 0, installed.stdout + installed.stderr
    assert _git(r, "config", "--local", "core.hooksPath").stdout.strip() == "scripts/hooks"
    _git(r, "add", "scripts", "src")
    first = _commit(r, "scaffold")
    assert first.returncode == 0, first.stdout + first.stderr  # a commit with no evidence passes
    return r


# --- the installer ---------------------------------------------------------------------------------------------


def test_hc_evpc_001_installer_sets_hooks_path_for_its_own_clone_and_says_so(tmp_path: Path) -> None:
    """Would not notice: a hooksPath that is set but whose target is not executable (HC-EVPC-009 covers that)."""
    r = tmp_path / "clone"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _copy(HOOK, r)
    _copy(INSTALLER, r)
    other = tmp_path / "elsewhere"  # a different repo as cwd: the installer must act on the clone that holds it
    other.mkdir()
    _git(other, "init", "-q", "-b", "main")

    out = _run(["sh", str(r / INSTALLER)], other)
    assert out.returncode == 0, out.stdout + out.stderr
    assert _git(r, "config", "--local", "core.hooksPath").stdout.strip() == "scripts/hooks"
    assert _git(other, "config", "--local", "core.hooksPath").returncode == 1  # untouched
    assert "core.hooksPath set to scripts/hooks" in out.stdout
    assert str(r.resolve()) in out.stdout
    assert not (r / ".git" / "hooks" / "pre-commit").exists()  # .git/hooks is not touched

    again = _run(["sh", str(r / INSTALLER)], other)  # idempotent
    assert again.returncode == 0
    assert _git(r, "config", "--local", "--get-all", "core.hooksPath").stdout.split() == ["scripts/hooks"]


def test_hc_evpc_002_installer_names_the_hooks_path_it_replaces(tmp_path: Path) -> None:
    """Would not notice: a replaced value that is silently dropped by a script that only prints a fixed string."""
    r = tmp_path / "clone"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _copy(HOOK, r)
    _copy(INSTALLER, r)
    _git(r, "config", "core.hooksPath", "/some/old/hooks")

    out = _run(["sh", str(r / INSTALLER)], tmp_path)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "/some/old/hooks" in out.stdout
    assert _git(r, "config", "--local", "core.hooksPath").stdout.strip() == "scripts/hooks"


# --- the hook, through real `git commit` -----------------------------------------------------------------------


def test_hc_evpc_003_bad_bundle_is_refused_and_head_does_not_move(repo: Path) -> None:
    """Would not notice: a guard that passes the fixture for the wrong reason (HC-EVB-019 owns the guard's verdicts)."""
    before = _head(repo)
    _stage_bundle(repo, BAD_NAME)
    out = _commit(repo)
    assert out.returncode != 0, out.stdout + out.stderr
    assert _head(repo) == before
    text = out.stdout + out.stderr
    assert "person-shaped value outside the synthetic allowlist" in text  # the guard's own problem line reaches the user
    assert "Zebediah" not in text  # the value is never printed
    assert "git commit --no-verify" not in text and "--no-verify" not in text  # the hook does not advertise the bypass


def test_hc_evpc_004_good_bundle_commits(repo: Path) -> None:
    """Would not notice: a hook that accepts the good bundle only because it never ran the guard (003/005-008 cover that)."""
    before = _head(repo)
    _stage_bundle(repo, GOOD)
    out = _commit(repo)
    assert out.returncode == 0, out.stdout + out.stderr
    assert _head(repo) != before
    assert "docs/evidence/sample-run/manifest.json" in _git(repo, "ls-tree", "-r", "--name-only", "HEAD").stdout


def test_hc_evpc_005_commit_outside_evidence_never_starts_python(repo: Path) -> None:
    """Would not notice: a slow path that happens to be fast; it proves python is not started, not that it is quick."""
    before = _head(repo)
    (repo / "notes.txt").write_text("hello\n")
    _git(repo, "add", "notes.txt")
    out = _commit(repo, HC_PYTHON="/nonexistent/python-that-is-not-there")
    assert out.returncode == 0, out.stdout + out.stderr
    assert _head(repo) != before
    assert "evidence" not in (out.stdout + out.stderr).lower()


def test_hc_evpc_006_bad_content_staged_then_fixed_only_in_the_working_tree_is_refused(repo: Path) -> None:
    """Would not notice: a bad file that reaches the index by a path other than `git add` (git commit -a re-stages)."""
    before = _head(repo)
    bundle = _stage_bundle(repo, BAD_NAME)
    shutil.rmtree(bundle)  # the working tree is fixed (here: the bad bundle is replaced by a good one) ...
    shutil.copytree(GOOD, bundle)  # ... but the index still holds the bad bytes
    assert _git(repo, "diff", "--quiet").returncode == 1  # the working tree and the index really differ
    out = _commit(repo)  # a plain commit takes the index, not the working tree
    assert out.returncode != 0, out.stdout + out.stderr
    assert _head(repo) == before
    assert "person-shaped value outside the synthetic allowlist" in out.stdout + out.stderr


def test_hc_evpc_007_stray_file_under_evidence_without_a_manifest_is_refused(repo: Path) -> None:
    """Would not notice: a stray file in a folder that DOES hold a manifest (the guard's unlisted-file rule owns that)."""
    before = _head(repo)
    (repo / "docs" / "evidence").mkdir(parents=True)
    (repo / "docs" / "evidence" / "notes.txt").write_text("stray\n")
    _git(repo, "add", "docs/evidence")
    out = _commit(repo)
    assert out.returncode != 0, out.stdout + out.stderr
    assert _head(repo) == before
    assert "docs/evidence/notes.txt: file is outside any bundle" in out.stdout + out.stderr


def test_hc_evpc_008_guard_that_cannot_run_refuses_the_commit(repo: Path) -> None:
    """Would not notice: a guard that fails for a reason the hook mislabels; both causes below are refusals."""
    before = _head(repo)
    _stage_bundle(repo, GOOD)  # a bundle the guard would pass
    missing = _commit(repo, HC_PYTHON="/nonexistent/python-that-is-not-there")
    assert missing.returncode != 0, missing.stdout + missing.stderr
    assert _head(repo) == before
    assert "HC_PYTHON" in missing.stdout + missing.stderr  # tells the user how to pick an interpreter

    (repo / "src/backend/modules/redaction.py").unlink()  # the guard runs but exits 2: strict redaction did not load
    broken = _commit(repo)
    assert broken.returncode != 0, broken.stdout + broken.stderr
    assert _head(repo) == before
    assert "HC_PYTHON" in broken.stdout + broken.stderr


def test_hc_evpc_009_hook_and_installer_are_executable_in_the_repo() -> None:
    """Would not notice: an executable bit lost only on a checkout with core.fileMode=false (the index mode is what ships)."""
    for rel in (HOOK, INSTALLER):
        mode = _git(REPO_ROOT, "ls-files", "-s", "--", rel).stdout.split()[:1]
        assert mode == ["100755"], f"{rel}: index mode {mode}; run `git update-index --chmod=+x {rel}`"


def test_hc_evpc_010_deleting_a_whole_bundle_passes_but_gutting_one_does_not(repo: Path) -> None:
    """Would not notice: a deletion that leaves another bundle bad (only touched bundles are re-checked)."""
    _stage_bundle(repo, GOOD)
    assert _commit(repo).returncode == 0

    # Remove one listed file: the bundle still has its manifest, so it is re-checked, and the manifest now lies.
    before = _head(repo)
    _git(repo, "rm", "-q", "-f", "docs/evidence/sample-run/summary.json")
    gutted = _commit(repo)
    assert gutted.returncode != 0, gutted.stdout + gutted.stderr
    assert _head(repo) == before
    assert "summary.json" in gutted.stdout + gutted.stderr

    # Remove the whole bundle: nothing is left to check.
    _git(repo, "reset", "-q", "--hard")
    _git(repo, "rm", "-q", "-r", "-f", "docs/evidence/sample-run")
    gone = _commit(repo)
    assert gone.returncode == 0, gone.stdout + gone.stderr
    assert _head(repo) != before


def test_hc_evpc_011_deleting_only_a_manifest_leaves_orphans_and_is_refused(repo: Path) -> None:
    """Would not notice: a manifest deleted together with every other file of its bundle (that is a whole-bundle delete)."""
    _stage_bundle(repo, GOOD)
    assert _commit(repo).returncode == 0
    before = _head(repo)
    _git(repo, "rm", "-q", "-f", "docs/evidence/sample-run/manifest.json")
    out = _commit(repo)
    assert out.returncode != 0, out.stdout + out.stderr
    assert _head(repo) == before
    assert "file is outside any bundle" in out.stdout + out.stderr


def test_hc_evpc_012_root_readme_alone_needs_no_bundle_and_a_staged_symlink_is_refused(repo: Path) -> None:
    """Would not notice: a symlink to a real bundle file (the guard's own symlink rule owns links inside a bundle)."""
    (repo / "docs" / "evidence").mkdir(parents=True)
    (repo / "docs" / "evidence" / "README.md").write_text("# Evidence bundles\n")
    _git(repo, "add", "docs/evidence/README.md")
    ok = _commit(repo, HC_PYTHON="/nonexistent/python-that-is-not-there")  # nothing to scan: python is not needed
    assert ok.returncode == 0, ok.stdout + ok.stderr

    before = _head(repo)
    (repo / "docs" / "evidence" / "link.txt").symlink_to("README.md")
    _git(repo, "add", "docs/evidence/link.txt")
    out = _commit(repo)
    assert out.returncode != 0, out.stdout + out.stderr
    assert _head(repo) == before
    assert "docs/evidence/link.txt: file is outside any bundle" in out.stdout + out.stderr  # refused for THIS reason


def test_hc_evpc_013_names_git_has_to_quote_are_refused_even_inside_a_good_bundle(repo: Path) -> None:
    """Would not notice: a name git quotes in some other way (a tab, a non-ASCII byte); only a quote and a newline are tried.

    Git prints such a path quoted, so the hook never matches it to a bundle and finds nothing to scan. Without the
    refusal the file below would commit unscanned (verified by disabling the check: rc 0, value committed).
    """
    _stage_bundle(repo, GOOD)
    assert _commit(repo).returncode == 0  # a good bundle is already committed: the stray name lands inside it
    secret = "Patient: Zebediah Quarrington DOB 03/14/1961\n"
    for rel in ('docs/evidence/sample-run/a"b.txt', "docs/evidence/sample-run/a\nb.txt", 'docs/evidence/a"b.txt'):
        before = _head(repo)
        (repo / rel).write_text(secret)
        added = _git(repo, "add", "--", rel)
        assert added.returncode == 0, added.stdout + added.stderr
        assert rel in _git(repo, "ls-files", "-z").stdout.split("\0")  # it really is staged under that name
        out = _commit(repo)
        text = out.stdout + out.stderr
        assert out.returncode != 0, f"{rel!r}: " + text
        assert _head(repo) == before, rel
        assert "control or quote character" in text, rel
        assert "Zebediah" not in text, rel
        _git(repo, "rm", "-q", "-f", "--cached", "--", rel)  # unstage it for the next name
        (repo / rel).unlink()


def test_hc_evpc_014_root_readme_that_is_a_symlink_is_refused(repo: Path) -> None:
    """Would not notice: a README symlink that points inside a real bundle (the guard's symlink rule owns that)."""
    before = _head(repo)
    (repo / "docs" / "evidence").mkdir(parents=True)
    (repo / "docs" / "evidence" / "README.md").symlink_to("../../scripts/install_hooks.sh")
    _git(repo, "add", "docs/evidence/README.md")
    assert _git(repo, "ls-files", "-s", "--", "docs/evidence/README.md").stdout.startswith("120000")  # staged as a link
    out = _commit(repo)
    assert out.returncode != 0, out.stdout + out.stderr
    assert _head(repo) == before
    assert "docs/evidence/README.md: file is outside any bundle" in out.stdout + out.stderr
