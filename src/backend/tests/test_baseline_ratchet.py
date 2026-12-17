"""HC-RATCHET-001..: scripts/baseline_ratchet.py (AGU-BASELINE-RATCHET, owner AGENTIC-UP-Q1/Q5).

The ratchet compares every scripts/baselines/*.json and src/frontend/eslint-suppressions.json at the PR head
with the same file at the MERGE BASE of the PR head and main (never the main tip). It is run as a
subprocess against throwaway git repos built in tmp_path, so the exit code and the printed text are
what CI and an agent actually see.

Every fail-closed test also asserts the script's own `baseline_ratchet:` message. Without it, a missing
script would pass them: python exits 2 for a file it cannot open, which is the same code as a usage error.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "scripts" / "baseline_ratchet.py"
CI_YML = REPO_ROOT / ".github" / "workflows" / "ci.yml"

RUFF = "scripts/baselines/ruff.json"
LAYERS = "scripts/baselines/layers.json"
ROUTES = "scripts/baselines/route_direct_calls.json"
ESLINT = "src/frontend/eslint-suppressions.json"

WHY = (
    "Why banned: baselines hold old violations so they can be paid down; a new entry hides a new "
    "violation. Fix: fix the new site instead. The baseline may only shrink."
)


def grew(path: str, key: str, old: int, new: int) -> str:
    return f"Baseline grew: {path} {key} ({old} to {new}). {WHY}"


def ekey(**fields: object) -> str:
    """Canonical JSON of an entry minus its count (the script's key for an `entries` file)."""
    return json.dumps(fields, sort_keys=True, separators=(",", ":"))


# --- throwaway repos ---------------------------------------------------------------------------


def _env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
        GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com",
        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull,
    )
    return env


def git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, env=_env(), timeout=120
    )
    assert proc.returncode == 0, f"git {' '.join(args)}: {proc.stderr}"
    return proc.stdout.strip()


def _write(root: Path, files: dict[str, object]) -> None:
    """str is written as is, dict/list as JSON, None deletes the file."""
    for rel, content in files.items():
        path = root / rel
        if content is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        text = content if isinstance(content, str) else json.dumps(content, indent=1)
        path.write_text(text + "\n", encoding="utf-8")


def _commit(root: Path, message: str) -> None:
    git(root, "add", "-A")
    git(root, "commit", "--allow-empty", "-m", message)


def scenario(
    tmp_path: Path,
    base: dict[str, object],
    head: dict[str, object],
    main_after: dict[str, object] | None = None,
) -> Path:
    """main = base commit (then `main_after`, if given); pr branches off the base commit and applies `head`."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    _write(root, {"README.md": "x", **base})
    _commit(root, "base")
    git(root, "checkout", "-q", "-b", "pr")
    _write(root, head)
    _commit(root, "pr head")
    git(root, "checkout", "-q", "main")
    if main_after:
        _write(root, main_after)
        _commit(root, "main moves on")
    return root


def run(root: Path, *extra: str, base_ref: str = "main", head: str = "pr") -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, str(SCRIPT), "--repo-root", str(root), "--base-ref", base_ref, "--head", head, *extra]
    return subprocess.run(cmd, capture_output=True, text=True, env=_env(), timeout=120)


def assert_fail_closed(proc: subprocess.CompletedProcess[str]) -> None:
    assert proc.returncode == 2, (proc.returncode, proc.stdout, proc.stderr)
    assert "baseline_ratchet:" in proc.stderr, proc.stderr
    assert "Baseline grew" not in proc.stdout


def ruff_file(*entries: tuple[str, str, str, int]) -> dict:
    return {
        "version": 1,
        "entries": [{"path": p, "code": c, "line": ln, "count": n} for p, c, ln, n in entries],
    }


A = ("api/a.py", "BLE001", "except Exception:", 2)
B = ("api/b.py", "S110", "pass", 1)
NEW = ("api/new.py", "BLE001", "except Exception:", 1)

# --- HC-RATCHET-001..004: the four fixture pairs the plan asks for -------------------------------


def test_hc_ratchet_001_removed_entry_passes(tmp_path: Path) -> None:
    root = scenario(tmp_path, {RUFF: ruff_file(A, B)}, {RUFF: ruff_file(A)})
    proc = run(root)
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert "Baseline grew" not in proc.stdout


def test_hc_ratchet_002_lowered_count_passes(tmp_path: Path) -> None:
    lowered = ("api/a.py", "BLE001", "except Exception:", 1)
    root = scenario(tmp_path, {RUFF: ruff_file(A, B)}, {RUFF: ruff_file(lowered, B)})
    proc = run(root)
    assert proc.returncode == 0, (proc.stdout, proc.stderr)


def test_hc_ratchet_003_new_entry_fails_with_the_exact_text(tmp_path: Path) -> None:
    root = scenario(tmp_path, {RUFF: ruff_file(A)}, {RUFF: ruff_file(A, NEW)})
    proc = run(root)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    key = ekey(path="api/new.py", code="BLE001", line="except Exception:")
    assert grew(RUFF, key, 0, 1) in proc.stdout.splitlines()


def test_hc_ratchet_004_raised_count_fails_with_the_exact_text(tmp_path: Path) -> None:
    raised = ("api/a.py", "BLE001", "except Exception:", 3)
    root = scenario(tmp_path, {RUFF: ruff_file(A, B)}, {RUFF: ruff_file(raised, B)})
    proc = run(root)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    key = ekey(path="api/a.py", code="BLE001", line="except Exception:")
    assert proc.stdout.splitlines() == [grew(RUFF, key, 2, 3)]


# --- HC-RATCHET-005/006: all four real file shapes ----------------------------------------------

LAYER_1 = {"importer": "api.x", "imported": "api.y", "name": "f", "kind": "api"}
LAYER_2 = {"importer": "api.x", "imported": "api.z", "name": "g", "kind": "api"}


def layers_file(*entries: dict) -> dict:
    return {"description": "d", "entries": list(entries)}


def routes_file(**files: dict) -> dict:
    return dict(files)


def eslint_file(**files: int) -> dict:
    return {f: {"no-restricted-syntax": {"count": n}} for f, n in files.items()}


# (case id, file, base data, head data, (key, old, new))
GROWTH_CASES = [
    ("ruff-new", RUFF, ruff_file(A), ruff_file(A, NEW),
     (ekey(path="api/new.py", code="BLE001", line="except Exception:"), 0, 1)),
    ("ruff-raised", RUFF, ruff_file(A), ruff_file(("api/a.py", "BLE001", "except Exception:", 5)),
     (ekey(path="api/a.py", code="BLE001", line="except Exception:"), 2, 5)),
    ("layers-new", LAYERS, layers_file(LAYER_1), layers_file(LAYER_1, LAYER_2),
     (ekey(importer="api.x", imported="api.z", name="g", kind="api"), 0, 1)),
    ("layers-duplicate", LAYERS, layers_file(LAYER_1), layers_file(LAYER_1, LAYER_1),
     (ekey(importer="api.x", imported="api.y", name="f", kind="api"), 1, 2)),
    ("routes-new-file", ROUTES,
     routes_file(**{"test_a.py": {"direct_calls": 2, "raises_http_exception": 0}}),
     routes_file(**{"test_a.py": {"direct_calls": 2, "raises_http_exception": 0},
                    "test_new.py": {"direct_calls": 1, "raises_http_exception": 0}}),
     ("test_new.py > direct_calls", 0, 1)),
    ("routes-raised", ROUTES,
     routes_file(**{"test_a.py": {"direct_calls": 2, "raises_http_exception": 0}}),
     routes_file(**{"test_a.py": {"direct_calls": 3, "raises_http_exception": 0}}),
     ("test_a.py > direct_calls", 2, 3)),
    ("eslint-new-file", ESLINT, eslint_file(**{"src/pages/A.tsx": 1}),
     eslint_file(**{"src/pages/A.tsx": 1, "src/pages/B.tsx": 1}),
     ("src/pages/B.tsx > no-restricted-syntax > count", 0, 1)),
    ("eslint-raised", ESLINT, eslint_file(**{"src/pages/A.tsx": 1}), eslint_file(**{"src/pages/A.tsx": 2}),
     ("src/pages/A.tsx > no-restricted-syntax > count", 1, 2)),
]

SHRINK_CASES = [
    ("ruff-removed", RUFF, ruff_file(A, B), ruff_file(A)),
    ("ruff-lowered", RUFF, ruff_file(A), ruff_file(("api/a.py", "BLE001", "except Exception:", 1))),
    ("layers-removed", LAYERS, layers_file(LAYER_1, LAYER_2), layers_file(LAYER_1)),
    ("layers-emptied", LAYERS, layers_file(LAYER_1), layers_file()),
    ("routes-lowered", ROUTES,
     routes_file(**{"test_a.py": {"direct_calls": 2, "raises_http_exception": 1}}),
     routes_file(**{"test_a.py": {"direct_calls": 1, "raises_http_exception": 1}})),
    ("routes-file-removed", ROUTES,
     routes_file(**{"test_a.py": {"direct_calls": 2, "raises_http_exception": 0}}), routes_file()),
    ("eslint-lowered", ESLINT, eslint_file(**{"src/pages/A.tsx": 3}), eslint_file(**{"src/pages/A.tsx": 2})),
    ("eslint-file-removed", ESLINT, eslint_file(**{"src/pages/A.tsx": 1}), {}),
]


@pytest.mark.parametrize(("path", "base", "head", "expected"), [c[1:] for c in GROWTH_CASES], ids=[c[0] for c in GROWTH_CASES])
def test_hc_ratchet_005_growth_fails_for_every_real_shape(tmp_path, path, base, head, expected) -> None:
    root = scenario(tmp_path, {path: base}, {path: head})
    proc = run(root)
    key, old, new = expected
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert proc.stdout.splitlines() == [grew(path, key, old, new)]


@pytest.mark.parametrize(("path", "base", "head"), [c[1:] for c in SHRINK_CASES], ids=[c[0] for c in SHRINK_CASES])
def test_hc_ratchet_006_shrink_passes_for_every_real_shape(tmp_path, path, base, head) -> None:
    root = scenario(tmp_path, {path: base}, {path: head})
    proc = run(root)
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert "Baseline grew" not in proc.stdout


def test_hc_ratchet_006b_duplicates_are_summed(tmp_path: Path) -> None:
    """Two equal ruff entries are one key with count 2; the same total in one entry is no growth."""
    base = ruff_file(("api/a.py", "BLE001", "x", 1), ("api/a.py", "BLE001", "x", 1))
    same_total = ruff_file(("api/a.py", "BLE001", "x", 2))
    assert run(scenario(tmp_path, {RUFF: base}, {RUFF: same_total})).returncode == 0
    more = ruff_file(("api/a.py", "BLE001", "x", 3))
    other = tmp_path / "second"
    other.mkdir()
    proc = run(scenario(other, {RUFF: base}, {RUFF: more}))
    assert proc.returncode == 1
    assert proc.stdout.splitlines() == [grew(RUFF, ekey(path="api/a.py", code="BLE001", line="x"), 2, 3)]


def test_hc_ratchet_006c_other_top_level_keys_are_ignored(tmp_path: Path) -> None:
    base = {"version": 1, "description": "old words", "entries": [{"path": "p", "code": "C", "line": "l", "count": 1}]}
    head = {"version": 2, "description": "new words", "entries": [{"path": "p", "code": "C", "line": "l", "count": 1}]}
    assert run(scenario(tmp_path, {RUFF: base}, {RUFF: head})).returncode == 0


# --- HC-RATCHET-007/008: the merge base, never the main tip (L0 note) ---------------------------


def test_hc_ratchet_007_main_moving_on_does_not_fail_an_unchanged_pr(tmp_path: Path) -> None:
    """AGU-LINT-E712 lands on main after the branch point and adds ruff entries. The PR head did not touch them."""
    root = scenario(
        tmp_path,
        base={RUFF: ruff_file(A)},
        head={"docs.txt": "pr work"},
        main_after={RUFF: ruff_file(A, NEW)},
    )
    # Sanity: against the main TIP the PR head looks like a shrink, against the merge base it is identical.
    proc = run(root)
    assert proc.returncode == 0, (proc.stdout, proc.stderr)


def test_hc_ratchet_008_pr_adding_an_entry_still_fails_when_main_moved_on(tmp_path: Path) -> None:
    extra = ("api/pr_only.py", "S110", "pass", 1)
    root = scenario(
        tmp_path,
        base={RUFF: ruff_file(A)},
        head={RUFF: ruff_file(A, extra)},
        main_after={RUFF: ruff_file(A, NEW)},
    )
    proc = run(root)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert proc.stdout.splitlines() == [grew(RUFF, ekey(path="api/pr_only.py", code="S110", line="pass"), 0, 1)]


def test_hc_ratchet_008b_pr_entry_equal_to_one_main_added_later_still_fails(tmp_path: Path) -> None:
    """The comparison is against the merge base, so main adding the same entry later does not excuse the PR."""
    root = scenario(
        tmp_path,
        base={RUFF: ruff_file(A)},
        head={RUFF: ruff_file(A, NEW)},
        main_after={RUFF: ruff_file(A, NEW)},
    )
    proc = run(root)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert "Baseline grew" in proc.stdout


# --- HC-RATCHET-009..012: files that are new, deleted or unchanged ------------------------------

NEW_FILE = "scripts/baselines/fresh.json"
FRESH = {"version": 1, "entries": [{"path": "p", "code": "C", "line": "l", "count": 2}]}


def test_hc_ratchet_009_new_file_with_no_reader_at_the_merge_base_passes(tmp_path: Path) -> None:
    root = scenario(tmp_path, {RUFF: ruff_file(A)}, {NEW_FILE: FRESH})
    proc = run(root)
    assert proc.returncode == 0, (proc.stdout, proc.stderr)


def test_hc_ratchet_010_new_file_named_by_a_tracked_script_at_the_merge_base_fails(tmp_path: Path) -> None:
    reader = f'BASELINE = "{NEW_FILE}"\n'
    root = scenario(tmp_path, {"scripts/check_x.py": reader}, {NEW_FILE: FRESH})
    proc = run(root)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    key = ekey(code="C", line="l", path="p")
    assert grew(NEW_FILE, key, 0, 2) in proc.stdout.splitlines()
    assert "scripts/check_x.py" in proc.stdout  # the reader is named so the agent can find it


def test_hc_ratchet_010b_reader_under_src_and_github_also_counts(tmp_path: Path) -> None:
    for i, reader_path in enumerate(("src/backend/tests/test_x.py", ".github/workflows/x.yml")):
        sub = tmp_path / f"case{i}"
        sub.mkdir()
        root = scenario(sub, {reader_path: f"path: {NEW_FILE}\n"}, {NEW_FILE: FRESH})
        proc = run(root)
        assert proc.returncode == 1, (reader_path, proc.stdout, proc.stderr)


def test_hc_ratchet_010c_a_reader_added_in_the_same_pr_passes(tmp_path: Path) -> None:
    """The row that adds a baseline and its checker together proves its checker in its own planted test."""
    root = scenario(tmp_path, {RUFF: ruff_file(A)}, {NEW_FILE: FRESH, "scripts/check_x.py": f'"{NEW_FILE}"\n'})
    assert run(root).returncode == 0


def test_hc_ratchet_010d_docs_mentions_and_self_mentions_do_not_count(tmp_path: Path) -> None:
    selfref = {"version": 1, "description": f"lives at {NEW_FILE}", "entries": []}
    root = scenario(tmp_path, {"docs/notes.md": f"see {NEW_FILE}\n"}, {NEW_FILE: selfref})
    assert run(root).returncode == 0


def test_hc_ratchet_011_deleted_file_passes(tmp_path: Path) -> None:
    root = scenario(tmp_path, {RUFF: ruff_file(A), LAYERS: layers_file(LAYER_1)}, {LAYERS: None})
    assert run(root).returncode == 0


def test_hc_ratchet_012_identical_files_pass_and_print_nothing_about_growth(tmp_path: Path) -> None:
    root = scenario(tmp_path, {RUFF: ruff_file(A), ESLINT: eslint_file(**{"src/pages/A.tsx": 1})}, {"x.txt": "y"})
    proc = run(root)
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert "Baseline grew" not in proc.stdout


# --- HC-RATCHET-013..016: fail closed ------------------------------------------------------------

UNSUPPORTED = {
    "invalid-json": "{not json",
    "bool-leaf": {"test_a.py": {"direct_calls": True}},
    "string-leaf": {"test_a.py": {"direct_calls": "2"}},
    "float-leaf": {"test_a.py": {"direct_calls": 1.5}},
    "null-leaf": {"test_a.py": {"direct_calls": None}},
    "list-outside-entries": {"test_a.py": {"direct_calls": [1, 2]}},
    "top-level-list": [1, 2],
    "entries-not-a-list": {"entries": {"a": 1}},
    "entry-not-an-object": {"entries": ["x"]},
    "entry-count-not-an-int": {"entries": [{"path": "p", "count": "1"}]},
    "entry-count-bool": {"entries": [{"path": "p", "count": True}]},
}


@pytest.mark.parametrize("bad", list(UNSUPPORTED.values()), ids=list(UNSUPPORTED))
def test_hc_ratchet_013_unsupported_head_shape_exits_2(tmp_path: Path, bad: object) -> None:
    root = scenario(tmp_path, {RUFF: ruff_file(A)}, {ROUTES: bad})
    assert_fail_closed(run(root))


def test_hc_ratchet_014_an_unchanged_unsupported_file_still_fails_the_pr(tmp_path: Path) -> None:
    """Every head file is parsed, changed or not, so the PR that introduces a bad shape cannot hide behind a no-op."""
    bad = {"test_a.py": {"direct_calls": True}}
    root = scenario(tmp_path, {ROUTES: bad}, {"x.txt": "y"})
    assert_fail_closed(run(root))


def test_hc_ratchet_015_shallow_history_with_no_merge_base_exits_2(tmp_path: Path) -> None:
    origin = scenario(tmp_path, {RUFF: ruff_file(A)}, {RUFF: ruff_file(A, NEW)}, main_after={"y.txt": "z"})
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", "--depth", "1", "--no-single-branch", f"file://{origin}", str(clone))
    assert git(clone, "rev-parse", "--is-shallow-repository") == "true"
    # Both refs resolve, but their shared ancestor was cut off. Never fall back to the main tip.
    proc = run(clone, base_ref="origin/main", head="origin/pr")
    assert_fail_closed(proc)
    assert "merge base" in proc.stderr


def test_hc_ratchet_016_unknown_ref_exits_2(tmp_path: Path) -> None:
    root = scenario(tmp_path, {RUFF: ruff_file(A)}, {RUFF: ruff_file(A)})
    assert_fail_closed(run(root, base_ref="no-such-ref"))
    assert_fail_closed(run(root, head="no-such-ref"))


def test_hc_ratchet_017_not_a_git_repo_exits_2(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    assert_fail_closed(run(plain))


def test_hc_ratchet_018_unknown_option_exits_2() -> None:
    proc = subprocess.run([sys.executable, str(SCRIPT), "--bogus"], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 2
    assert "usage" in proc.stderr.lower()


# --- HC-RATCHET-019: the real tree ---------------------------------------------------------------


def _load_script():
    spec = importlib.util.spec_from_file_location("baseline_ratchet_under_test", SCRIPT)
    assert spec and spec.loader, SCRIPT
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_hc_ratchet_019_real_tree_passes_against_itself() -> None:
    proc = run(REPO_ROOT, base_ref="HEAD", head="HEAD")
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    assert "Baseline grew" not in proc.stdout


def test_hc_ratchet_019b_all_real_baseline_files_parse_and_are_not_empty() -> None:
    module = _load_script()
    paths = sorted((REPO_ROOT / "scripts" / "baselines").glob("*.json")) + [REPO_ROOT / ESLINT]
    seen = {p.name for p in paths}
    assert {"ruff.json", "layers.json", "route_direct_calls.json", "eslint-suppressions.json"} <= seen
    for path in paths:
        counts = module.normalise(json.loads(path.read_text(encoding="utf-8")), path.name)
        assert counts, f"{path.name} parsed to no keys; the ratchet would guard nothing"
        assert all(isinstance(n, int) and not isinstance(n, bool) for n in counts.values())


def test_hc_ratchet_019c_a_real_baseline_with_one_more_entry_fails(tmp_path: Path) -> None:
    """Planted violation on the real file: take today's ruff.json, add one entry, expect FAIL."""
    real = json.loads((REPO_ROOT / RUFF).read_text(encoding="utf-8"))
    planted = json.loads(json.dumps(real))
    planted["entries"].append({"path": "api/planted.py", "code": "BLE001", "line": "except Exception:", "count": 1})
    root = scenario(tmp_path, {RUFF: real}, {RUFF: planted})
    proc = run(root)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert proc.stdout.splitlines() == [
        grew(RUFF, ekey(path="api/planted.py", code="BLE001", line="except Exception:"), 0, 1)
    ]


# --- HC-RATCHET-020: the ci.yml wiring -----------------------------------------------------------


def _ratchet_step() -> tuple[dict, list[dict]]:
    steps = yaml.safe_load(CI_YML.read_text(encoding="utf-8"))["jobs"]["docs-lint"]["steps"]
    found = [s for s in steps if "baseline_ratchet.py" in str(s.get("run", ""))]
    assert len(found) == 1, "docs-lint must have exactly one step that runs baseline_ratchet.py"
    return found[0], steps


def test_hc_ratchet_020_ci_step_is_pull_request_only() -> None:
    step, _ = _ratchet_step()
    assert step["if"] == "github.event_name == 'pull_request'"


def test_hc_ratchet_020b_ci_step_runs_the_base_copy_on_merge_base_inputs() -> None:
    step, _ = _ratchet_step()
    run_text = str(step["run"])
    for needle in (
        "git show HEAD^1:scripts/baseline_ratchet.py",  # the base copy: a PR cannot loosen the gate that judges it
        "$RUNNER_TEMP",
        "--unshallow",                                   # fetch-depth 2 has no merge base
        "--repo-root .",
        "--base-ref HEAD^1",
        "--head HEAD^2",
    ):
        assert needle in run_text, needle
    # the base copy is the one that runs when it exists; the head copy only runs when the base has none
    assert "git cat-file -e HEAD^1:scripts/baseline_ratchet.py" in run_text


def test_hc_ratchet_020c_ci_step_cannot_be_made_to_pass_silently() -> None:
    step, steps = _ratchet_step()
    text = yaml.safe_dump(step)
    assert "continue-on-error" not in text
    assert "|| true" not in text
    assert "retry" not in text.lower()
    assert "set +e" not in text
    # it must not be a no-op on the gate's own failure: the python3 line is the last command and not piped
    last = [ln for ln in str(step["run"]).splitlines() if ln.strip() and not ln.strip().startswith("#")][-1]
    assert last.startswith("python3 ") and "|" not in last and "&" not in last, last


def test_hc_ratchet_020d_docs_lint_job_stays_unconditional_and_check_precedes_regenerate() -> None:
    """HC-SCOPE-008 contract: no job-level if/needs on docs-lint, `--check` before regenerate."""
    jobs = yaml.safe_load(CI_YML.read_text(encoding="utf-8"))["jobs"]
    assert "if" not in jobs["docs-lint"] and "needs" not in jobs["docs-lint"]
    _, steps = _ratchet_step()
    runs = [str(s.get("run", "")) for s in steps]
    check_at = next(i for i, r in enumerate(runs) if "generate_docs_index.py --check" in r)
    regen_at = next(i for i, r in enumerate(runs) if r.startswith("python3 scripts/generate_docs_index.py &&"))
    assert check_at < regen_at
