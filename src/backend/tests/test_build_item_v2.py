"""HC-BIV2-001..: build-item.js v2 (ORCH-BUILD-ITEM-V2): ticket pack, resume after a ruling, patch-id lens skip.

build-item.js is a Workflow script (top-level `return`/`await`, `agent`), so it cannot be imported. Two ways in:

* the pure helpers (packError, resumeError, resumeMismatch, reusableVerdict, ...) are extracted by name, as
  test_build_item_focused_local.py does, and run under node;
* the whole script runs under node as an async function with a stubbed `agent`/`parallel`, so the tests see which
  agents were called (label, model, effort, prompt) and what the script returned. Nothing here calls a real model.

What this cannot see: whether a Haiku/Opus agent obeys its prompt (for example that the patch id it returns is
really `git patch-id --verbatim` of the diff). It pins what the prompt says and what the script does with the answer.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / ".claude" / "workflows" / "build-item.js"
SRC = SCRIPT.read_text(encoding="utf-8")

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")

HEAD = "0123456789abcdef0123456789abcdef01234567"
PID_A = "a" * 40
PID_B = "b" * 40
WT = "/root/wt/hc-e-1"
BR = "feat/e-1-thing"


def _fn(name: str) -> str:
    m = re.search(rf"^function {name}\b.*?^}}", SRC, re.S | re.M)
    assert m, f"function {name} not found in build-item.js"
    return m.group(0)


def _node(expr: str, *names: str):
    js = "\n".join(_fn(n) for n in names) + f"\nprocess.stdout.write(JSON.stringify({expr}))"
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


# --------------------------------------------------------------------------- the stubbed run

RUNNER = r"""
const fs = require('fs')
const cfg = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))
const src = fs.readFileSync(cfg.src, 'utf8').replace(/^export const meta/m, 'const meta')
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const calls = []
const used = {}
const agent = async (prompt, opts) => {
  calls.push({ label: opts.label, model: opts.model, effort: opts.effort, prompt })
  const i = cfg.responses.findIndex((r) => new RegExp(r.re).test(opts.label))
  if (i < 0) throw new Error('no stub for agent label ' + opts.label)
  const r = cfg.responses[i]
  used[i] = (used[i] || 0) + 1
  return r.seq[Math.min(used[i], r.seq.length) - 1]
}
const parallel = (thunks) => Promise.all(thunks.map((t) => t()))
new AsyncFunction('args', 'agent', 'parallel', 'phase', 'log', src)(cfg.args, agent, parallel, () => {}, () => {})
  .then((result) => process.stdout.write(JSON.stringify({ result, calls })))
  .catch((e) => process.stdout.write(JSON.stringify({ error: String(e && e.message || e), calls })))
"""

SAFE_PACK = {
    "found": True,
    "repo_root": "/root/wt/hc-e-1",
    "kind": "CODE",
    "runtime": "claude",
    "depends_on": "none",
    "gates": "none",
    "ask_first": "none",
    "est_h": "2",
    "files": ["src/backend/modules/foo.py", "src/backend/tests/test_foo.py"],
    "spec_paths": ["docs/plans/x.md#a"],
    "acceptance_commands": ["pytest tests/test_foo.py -q"],
    "contracts": [],
    "architectural": False,
    "security_sensitive": False,
    "notes": "",
}


def _pack(**kw):
    p = copy.deepcopy(SAFE_PACK)
    p.update(kw)
    return p


def _resp(re_: str, *seq):
    return {"re": re_, "seq": list(seq)}


def _default_responses(**over):
    """Stubs for a run that reaches Verify with every reviewer PASS. `over` replaces a stub by its key."""
    plan = {
        "go": True, "stop_reasons": [], "worktree": WT, "branch": BR, "pr_number": 5,
        "resume_verified": True, "brief": "BRIEF-FROM-TASK0", "skipped_tasks": [], "gates_quoted": [],
        "start_count": "6451",
    }
    table = {
        "explore": _resp(r"^explore ", _pack()),
        "task0": _resp(r"^task0\+claim ", plan),
        "resume": _resp(r"^resume-check ", {
            **plan, "on_branch": True, "clean": True, "head_sha": HEAD, "brief": "REMAINING-TASKS", "row": _pack(),
        }),
        "implement": _resp(r"^implement ", {
            "status": "done", "files_changed": ["src/backend/tests/test_foo.py"], "commits": ["c1"],
            "red_green_output": "", "report": "REPORT",
        }),
        "scope": _resp(r"^scope ", {"exit_code": 0, "output": "docs_only=false\nbackend=false\nfrontend=false\nmods=false"}),
        "test": _resp(r"^test ", {"all_passed": True, "runs": [], "failures": [], "collected_line": "6451 tests", "patch_id": PID_A}),
        "review_code": _resp(r"^review .* code-reviewer$", {"verdict": "PASS", "findings": []}),
        "review_sec": _resp(r"^review .* security-reviewer$", {"verdict": "PASS", "findings": []}),
        "block": _resp(r"^block ", "blocked"),
        "escalate": _resp(r"^escalate ", "escalated"),
        "verify": _resp(r"^verify\+PR ", "https://example/pr/5 READY"),
    }
    table.update(over)
    return list(table.values())


def _run(tmp_path: Path, args: dict, src: Path = SCRIPT, **over):
    cfg = {"src": str(src), "args": args, "responses": _default_responses(**over)}
    (tmp_path / "cfg.json").write_text(json.dumps(cfg), encoding="utf-8")
    (tmp_path / "run.js").write_text(RUNNER, encoding="utf-8")
    out = subprocess.run(["node", str(tmp_path / "run.js"), str(tmp_path / "cfg.json")],
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _labels(run) -> list[str]:
    return [c["label"] for c in run["calls"]]


def _call(run, prefix: str) -> dict:
    hits = [c for c in run["calls"] if c["label"].startswith(prefix)]
    assert hits, f"no agent call labelled {prefix!r}; calls were {_labels(run)}"
    return hits[0]


def _count(run, pattern: str) -> int:
    return sum(1 for c in run["calls"] if re.search(pattern, c["label"]))


# --------------------------------------------------------------------------- T1: ticket pack


def _bad_packs():
    yield "not an object", "a string"
    yield "an array", []
    for key in ("found", "repo_root", "kind", "runtime", "files", "spec_paths", "acceptance_commands",
                "architectural", "security_sensitive"):
        p = _pack()
        del p[key]
        yield f"missing {key}", p
    yield "found not boolean", _pack(found="yes")
    yield "files not strings", _pack(files=[1, 2])
    yield "files not an array", _pack(files="a.py")
    yield "architectural not boolean", _pack(architectural="no")
    yield "security_sensitive null", _pack(security_sensitive=None)
    yield "repo_root relative", _pack(repo_root="relative/path")
    yield "repo_root with ..", _pack(repo_root="/root/../etc")
    yield "ask_first not a string", _pack(ask_first=3)
    yield "contracts not an array", _pack(contracts="I-1")


BAD_PACKS = list(_bad_packs())


@needs_node
def test_hc_biv2_001_pack_error_accepts_a_good_pack_and_rejects_each_bad_shape() -> None:
    assert _node(f"packError({json.dumps(SAFE_PACK)})", "packError") == ""
    for name, bad in BAD_PACKS:
        why = _node(f"packError({json.dumps(bad)})", "packError")
        assert isinstance(why, str) and why != "", f"packError accepted a bad pack: {name}"


@needs_node
@pytest.mark.parametrize("name,bad", BAD_PACKS, ids=[n for n, _ in BAD_PACKS])
def test_hc_biv2_002_bad_args_pack_throws_before_any_agent_runs(tmp_path, name, bad) -> None:
    run = _run(tmp_path, {"id": "E-1", "pack": bad})
    assert "error" in run and "args.pack" in run["error"], run
    assert run["calls"] == []


@needs_node
def test_hc_biv2_003_a_pack_skips_explore_and_the_row_reading_half_of_task_0(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1", "pack": _pack()})
    assert run["result"].startswith("https://example/pr/5"), run
    assert _count(run, r"^explore ") == 0
    t0 = _call(run, "task0+claim")["prompt"]
    assert "queue_cli.py get" not in t0 and "ROW_READ" not in t0
    assert "Read its row" not in t0 and "read the row" not in t0.lower()
    assert "Haiku explorer" not in t0
    assert "ticket pack" in t0 and "docs/plans/x.md#a" in t0  # the pack is the spec
    assert "BRIEF-FROM-TASK0" in _call(run, "implement")["prompt"]


@needs_node
def test_hc_biv2_004_without_a_pack_explore_and_the_opus_task_0_are_unchanged(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1"})
    assert _call(run, "explore")["model"] == "haiku"
    t0 = _call(run, "task0+claim")
    assert t0["model"] == "opus" and t0["effort"] == "high"
    assert "L1 (Opus)" in t0["prompt"]


def _base_script(tmp_path: Path) -> Path:
    """The build-item.js this branch forked from (merge-base with origin/main), or skip when git cannot give it.

    Skips in the Backend Tests CI job (shallow checkout, ci.yml fetch-depth, no origin/main), and retires itself once this
    change is on origin/main: when the base script already has packNeedsOpus, a later row that edits the non-pack Task 0 text
    must not have to edit this test outside its own file list.
    """
    def git(*a):
        return subprocess.run(["git", "-C", str(REPO_ROOT), *a], capture_output=True, text=True, timeout=30)
    base = git("merge-base", "origin/main", "HEAD")
    if base.returncode != 0 or not base.stdout.strip():
        pytest.skip("no origin/main merge-base in this checkout")
    shown = git("show", f"{base.stdout.strip()}:.claude/workflows/build-item.js")
    if shown.returncode != 0:
        pytest.skip("build-item.js not readable at the merge-base")
    if "function packNeedsOpus" in shown.stdout:
        pytest.skip("v2 is already on the base; this byte-identity check has done its job")
    out = tmp_path / "base-build-item.js"
    out.write_text(shown.stdout, encoding="utf-8")
    return out


@needs_node
@pytest.mark.parametrize("args", [{"id": "E-1"}, {"id": "E-1", "fast": True}, {"id": "E-1", "resume_pr": 5}],
                         ids=["plain", "fast", "resume_pr"])
def test_hc_biv2_004b_the_non_pack_task_0_prompt_is_byte_identical_to_the_base_script(tmp_path, args) -> None:
    base = _base_script(tmp_path)
    mine = _call(_run(tmp_path, args), "task0+claim")
    theirs = _call(_run(tmp_path, args, src=base), "task0+claim")
    assert (mine["model"], mine["effort"]) == (theirs["model"], theirs["effort"])
    assert mine["prompt"] == theirs["prompt"], "v2 must not change the Task 0 text of a row that has no pack"


@needs_node
def test_hc_biv2_005_a_pack_that_must_not_be_built_is_refused_before_any_claim(tmp_path) -> None:
    for bad in (
        _pack(found=False),
        _pack(runtime="claude (model machine)"),
        _pack(runtime="owner"),
        _pack(kind="OWNER-WORK"),
    ):
        run = _run(tmp_path, {"id": "E-1", "pack": bad})
        assert run["result"].startswith("STOPPED E-1:"), run
        assert run["calls"] == [], "a refused pack must not reach Task 0 or a claim"


@needs_node
def test_hc_biv2_006_a_docs_pack_is_noslot_before_the_claim(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1", "pack": _pack(kind="DOCS")})
    t0 = _call(run, "task0+claim")["prompt"]
    assert 'NOSLOT=":noslot"' in t0
    assert "if the row's kind starts with DOCS" not in t0  # no hedge: the script decided
    run2 = _run(tmp_path, {"id": "E-1", "pack": _pack()})
    t0b = _call(run2, "task0+claim")["prompt"]
    assert 'NOSLOT=":noslot"' not in t0b


SAFETY_PACKS = {
    "ask_first set": _pack(ask_first="modules/interpret_safety.py"),
    "security_sensitive": _pack(security_sensitive=True),
    "architectural": _pack(architectural=True),
    "safety file": _pack(files=["src/backend/modules/redaction.py", "src/backend/tests/test_r.py"]),
    # fastLane's own KIND_RE treats these kinds as safety even when the files look harmless and the flags say false.
    "kind SAFETY": _pack(kind="SAFETY (dose guard)", files=["src/backend/modules/dose_guard.py", "src/backend/tests/test_dose_guard.py"]),
    "kind privacy": _pack(kind="privacy"),
    "kind audit": _pack(kind="Audit trail"),
    "kind HARNESS": _pack(kind="HARNESS"),
    "kind RSI": _pack(kind="RSI"),
    "kind ask-first": _pack(kind="ask-first"),
    "runtime mentions Codex": _pack(runtime="any (Codex ok)"),
    "owner gate": _pack(gates="Owner 2026-12-09 AGENT-ARCH-Q3 \"Yes\" (verbatim)"),
    # A cell that starts with merge-only but carries an owner gate or answer is still a gate (review round 2): Task 0 check 3 must not infer it.
    "merge-only plus an owner gate": _pack(gates="merge-only; owner AGENT-X must sign before step 3"),
    "real queue cell OCR-COPY-TEXT": _pack(gates='merge-only **OCR-COPY-TEXT** answered 2026-11-07: "Approve proposed copy (Recommended)", then "Approved strings + table fills gaps (Recommended)"'),
    "real queue cell EXTRACT-LB-DIFF": _pack(gates="merge-only gate **EXTRACT-LB-DIFF** (drafted in the plan; asked at merge, EXTRACT-NL-DIFF precedent)"),
    "merge-only with an owner parenthetical": _pack(gates="merge-only (owner approved 2026-12-01)"),
    "merge-only with a quoted parenthetical": _pack(gates='merge-only ("Yes")'),
}


@needs_node
def test_hc_biv2_007_pack_needs_opus_for_ask_first_and_safety_rows_only() -> None:
    assert _node(f"packNeedsOpus({json.dumps(SAFE_PACK)})", "fastLane", "packNeedsOpus") is False
    for name, p in SAFETY_PACKS.items():
        assert _node(f"packNeedsOpus({json.dumps(p)})", "fastLane", "packNeedsOpus") is True, name
    for empty in ("", "none", "None", "-", "\u2014", None):
        p = _pack(ask_first=empty)
        assert _node(f"packNeedsOpus({json.dumps(p)})", "fastLane", "packNeedsOpus") is False, empty
    for gate in ("", "none", "None", "-", "\u2014", "merge-only", "Merge-only (Opus review, CI green)", None):
        p = _pack(gates=gate)
        assert _node(f"packNeedsOpus({json.dumps(p)})", "fastLane", "packNeedsOpus") is False, gate
    for odd in (None, "x", 5, []):
        assert _node(f"packNeedsOpus({json.dumps(odd)})", "fastLane", "packNeedsOpus") is True, odd


@needs_node
def test_hc_biv2_008_a_plain_pack_runs_task_0_on_haiku_xhigh_and_a_safety_pack_keeps_opus(tmp_path) -> None:
    plain = _call(_run(tmp_path, {"id": "E-1", "pack": _pack()}), "task0+claim")
    assert (plain["model"], plain["effort"]) == ("haiku", "xhigh")
    assert "L1 (Opus)" not in plain["prompt"]
    for name, p in SAFETY_PACKS.items():
        t0 = _call(_run(tmp_path, {"id": "E-1", "pack": p}), "task0+claim")
        assert (t0["model"], t0["effort"]) == ("opus", "high"), name
        assert "L1 (Opus)" in t0["prompt"], name


@needs_node
def test_hc_biv2_009_fast_with_a_pack_still_reads_no_row_and_keeps_the_pack_as_spec(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1", "pack": _pack(), "fast": True})
    assert _count(run, r"^explore ") == 0
    t0 = _call(run, "task0+claim")["prompt"]
    assert "queue_cli.py get" not in t0 and "FAST LANE" not in t0


@needs_node
def test_hc_biv2_010_a_safety_pack_gets_the_security_lens_even_if_the_pack_says_false(tmp_path) -> None:
    p = _pack(files=["src/backend/modules/redaction.py", "src/backend/tests/test_r.py"], security_sensitive=False)
    run = _run(tmp_path, {"id": "E-1", "pack": p})
    assert _count(run, r"review .* security-reviewer$") == 1
    quiet = _run(tmp_path, {"id": "E-1", "pack": _pack()})
    assert _count(quiet, r"review .* security-reviewer$") == 0


# --------------------------------------------------------------------------- T2: resume after a ruling

GOOD_RESUME = {"worktree": WT, "head_sha": HEAD[:12], "ruling": "L0 ruling: resume at the builder."}


def _bad_resumes():
    yield "not an object", "x"
    yield "an array", []
    for key in ("worktree", "head_sha", "ruling"):
        r = dict(GOOD_RESUME)
        del r[key]
        yield f"missing {key}", r
    yield "worktree relative", {**GOOD_RESUME, "worktree": "wt/hc-e-1"}
    yield "worktree with ..", {**GOOD_RESUME, "worktree": "/root/wt/../hc-e-1"}
    yield "worktree for another item", {**GOOD_RESUME, "worktree": "/root/wt/hc-e-2"}
    yield "worktree prefix only", {**GOOD_RESUME, "worktree": "/root/wt/hc-e-12"}
    yield "worktree with shell chars", {**GOOD_RESUME, "worktree": "/root/wt/hc-e-1; rm -rf /"}
    yield "head_sha too short", {**GOOD_RESUME, "head_sha": "abc123"}
    yield "head_sha too long", {**GOOD_RESUME, "head_sha": "a" * 41}
    yield "head_sha upper case", {**GOOD_RESUME, "head_sha": "ABCDEF0123"}
    yield "head_sha not hex", {**GOOD_RESUME, "head_sha": "xyz1234567"}
    yield "ruling not a string", {**GOOD_RESUME, "ruling": 5}
    yield "ruling blank", {**GOOD_RESUME, "ruling": "   "}


BAD_RESUMES = list(_bad_resumes())


@needs_node
def test_hc_biv2_011_resume_error_accepts_a_good_resume_and_rejects_each_bad_shape() -> None:
    assert _node(f"resumeError({json.dumps(GOOD_RESUME)}, 5, 'E-1')", "worktreeOk", "resumeError") == ""
    assert _node(f"resumeError({json.dumps(GOOD_RESUME)}, 0, 'E-1')", "worktreeOk", "resumeError") != ""
    assert "resume_pr" in _node(f"resumeError({json.dumps(GOOD_RESUME)}, 0, 'E-1')", "worktreeOk", "resumeError")
    ok_long = {**GOOD_RESUME, "worktree": "/root/wt/hc-e-1-retry", "head_sha": "f" * 40}
    assert _node(f"resumeError({json.dumps(ok_long)}, 5, 'E-1')", "worktreeOk", "resumeError") == ""
    for name, bad in BAD_RESUMES:
        why = _node(f"resumeError({json.dumps(bad)}, 5, 'E-1')", "worktreeOk", "resumeError")
        assert isinstance(why, str) and why != "", f"resumeError accepted: {name}"


@needs_node
@pytest.mark.parametrize("name,bad", BAD_RESUMES, ids=[n for n, _ in BAD_RESUMES])
def test_hc_biv2_012_bad_args_resume_throws_before_any_agent_runs(tmp_path, name, bad) -> None:
    run = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": bad})
    assert "error" in run and "args.resume" in run["error"], run
    assert run["calls"] == []


@needs_node
def test_hc_biv2_013_resume_without_resume_pr_throws(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1", "resume": GOOD_RESUME})
    assert "error" in run and "args.resume" in run["error"] and "resume_pr" in run["error"], run
    assert run["calls"] == []


@needs_node
def test_hc_biv2_014_the_worktree_shape_rule_is_one_helper_used_by_task_0_and_resume() -> None:
    assert _node("worktreeOk('/root/wt/hc-e-1', 'E-1')", "worktreeOk") is True
    assert _node("worktreeOk('/root/wt/hc-e-1-retry', 'E-1')", "worktreeOk") is True
    assert _node("worktreeOk('/root/wt/hc-e-12', 'E-1')", "worktreeOk") is False
    assert _node("worktreeOk('/root/wt/../hc-e-1', 'E-1')", "worktreeOk") is False
    assert _node("worktreeOk(undefined, 'E-1')", "worktreeOk") is False
    assert "worktreeOk(plan.worktree, ID)" in SRC  # Task 0's shape rule did not fork


@needs_node
def test_hc_biv2_015_resume_goes_straight_to_the_builder_with_the_ruling_in_the_brief(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": GOOD_RESUME})
    assert run["result"].startswith("https://example/pr/5"), run
    labels = _labels(run)
    assert not any(l.startswith(("explore", "task0+claim")) for l in labels), labels
    check = _call(run, "resume-check")
    assert check["model"] == "opus"
    cp = check["prompt"]
    assert GOOD_RESUME["head_sha"] in cp and "rev-parse HEAD" in cp
    assert "[claim:claude" in cp and "resume_verified" in cp
    assert "never remove, reset or clean" in cp
    assert labels.index(check["label"]) < labels.index(_call(run, "implement")["label"])
    impl = _call(run, "implement")["prompt"]
    assert GOOD_RESUME["ruling"] in impl and "REMAINING-TASKS" in impl
    assert impl.count("L0 ruling: resume at the builder.") >= 1


@needs_node
def test_hc_biv2_035_every_git_c_on_the_resume_worktree_is_quoted_so_a_space_in_the_path_is_not_a_false_stop(tmp_path) -> None:
    wt = "/root/wt/hc-e-1-my copy"
    run = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": {**GOOD_RESUME, "worktree": wt}},
               resume=_resp(r"^resume-check ", {
                   "go": True, "stop_reasons": [], "worktree": wt, "branch": BR, "pr_number": 5, "resume_verified": True,
                   "on_branch": True, "clean": True, "head_sha": HEAD, "brief": "REMAINING-TASKS", "row": _pack(),
               }))
    cp = _call(run, "resume-check")["prompt"]
    assert f'git -C "{wt}" branch --show-current' in cp
    assert f'git -C "{wt}" status --porcelain' in cp
    assert f'git -C "{wt}" rev-parse HEAD' in cp
    assert not re.search(r"git -C (?!\"|<repo_root>)", cp), "every git -C path in the resume check must be quoted"


@needs_node
def test_hc_biv2_016_resume_with_a_pack_reads_no_row_and_without_one_the_check_reads_it(tmp_path) -> None:
    with_pack = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": GOOD_RESUME, "pack": _pack()})
    assert "queue_cli.py get" not in _call(with_pack, "resume-check")["prompt"]
    without = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": GOOD_RESUME})
    assert "queue_cli.py get" in _call(without, "resume-check")["prompt"]


@needs_node
def test_hc_biv2_017_resume_ruling_is_capped_at_2000_chars(tmp_path) -> None:
    long = {**GOOD_RESUME, "ruling": "R" * 3000}
    run = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": long})
    impl = _call(run, "implement")["prompt"]
    assert "R" * 2000 in impl and "R" * 2001 not in impl


MISMATCHES = {
    "head differs": {"head_sha": "f" * 40},
    "head blank": {"head_sha": ""},
    "head not hex": {"head_sha": "not-a-sha"},
    "dirty worktree": {"clean": False},
    "wrong branch": {"on_branch": False},
    "worktree path differs": {"worktree": "/root/wt/hc-e-1-other"},
    "clean unreported": {"clean": None},
}


@needs_node
@pytest.mark.parametrize("name", list(MISMATCHES))
def test_hc_biv2_018_any_mismatch_stops_through_block_and_never_reaches_the_builder(tmp_path, name) -> None:
    plan = {"go": True, "stop_reasons": [], "worktree": WT, "branch": BR, "pr_number": 5, "resume_verified": True,
            "on_branch": True, "clean": True, "head_sha": HEAD, "brief": "REMAINING-TASKS", "row": _pack()}
    plan.update(MISMATCHES[name])
    run = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": GOOD_RESUME}, resume=_resp(r"^resume-check ", plan))
    assert run["result"].startswith("STOPPED E-1 (PR #5, retitled [blocked:claude])"), run
    assert _count(run, r"^implement ") == 0
    blk = _call(run, "block")["prompt"]
    assert "blocked: tell L0" in blk and "[blocked:claude]" in blk


@needs_node
def test_hc_biv2_019_a_head_that_extends_the_short_sha_matches_only_by_prefix() -> None:
    chk = {"worktree": WT, "on_branch": True, "clean": True, "head_sha": HEAD, "pr_number": 5}
    ok = {**GOOD_RESUME, "head_sha": HEAD[:7]}
    assert _node(f"resumeMismatch({json.dumps(chk)}, {json.dumps(ok)}, 5)", "resumeMismatch") == ""
    full = {**GOOD_RESUME, "head_sha": HEAD}
    assert _node(f"resumeMismatch({json.dumps(chk)}, {json.dumps(full)}, 5)", "resumeMismatch") == ""
    off_by_one = {**GOOD_RESUME, "head_sha": HEAD[:6] + "0"}
    assert _node(f"resumeMismatch({json.dumps(chk)}, {json.dumps(off_by_one)}, 5)", "resumeMismatch") != ""
    other_pr = {**chk, "pr_number": 6}
    assert _node(f"resumeMismatch({json.dumps(other_pr)}, {json.dumps(ok)}, 5)", "resumeMismatch") != ""


@needs_node
def test_hc_biv2_020_resume_identity_failure_does_not_block_a_pr_it_never_verified(tmp_path) -> None:
    plan = {"go": False, "stop_reasons": ["PR #5 is not this item's draft"], "resume_verified": False, "pr_number": 5}
    run = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": GOOD_RESUME}, resume=_resp(r"^resume-check ", plan))
    assert run["result"].startswith("STOPPED E-1 at Task 0:"), run
    assert _count(run, r"^(implement|block) ") == 0


@needs_node
def test_hc_biv2_021_resume_refuses_a_row_that_must_not_be_built(tmp_path) -> None:
    owner_row = _pack(runtime="owner")
    plan = {"go": True, "stop_reasons": [], "worktree": WT, "branch": BR, "pr_number": 5, "resume_verified": True,
            "on_branch": True, "clean": True, "head_sha": HEAD, "brief": "B", "row": owner_row}
    run = _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": GOOD_RESUME}, resume=_resp(r"^resume-check ", plan))
    assert run["result"].startswith("STOPPED E-1 (PR #5"), run
    assert _count(run, r"^implement ") == 0


# --------------------------------------------------------------------------- T3: patch-id lens skip


@needs_node
def test_hc_biv2_022_reusable_verdict_fails_closed_on_a_missing_or_blank_patch_id() -> None:
    prior = {"patch_id": PID_A, "review": {"verdict": "PASS", "findings": []}}
    pj = json.dumps(prior)
    names = ("cleanPatchId", "reusableVerdict")
    assert _node(f"reusableVerdict({pj}, '{PID_A}')", *names) == prior["review"]
    for blank in ("", "   ", None, "short", "g" * 40, "A" * 40, PID_B):
        r = _node(f"reusableVerdict({pj}, {json.dumps(blank)})", *names)
        assert r is None, f"patch id {blank!r} must not reuse a verdict"
    blank_prior = {"patch_id": "", "review": {"verdict": "PASS", "findings": []}}
    assert _node(f"reusableVerdict({json.dumps(blank_prior)}, '')", *names) is None
    assert _node(f"reusableVerdict(undefined, '{PID_A}')", *names) is None
    revise = {"patch_id": PID_A, "review": {"verdict": "REVISE", "findings": ["[MAJOR] x"]}}
    assert _node(f"reusableVerdict({json.dumps(revise)}, '{PID_A}')", *names) is None, "only a PASS is reused"


def _tests_with(*pids):
    return _resp(r"^test ", *[
        {"all_passed": True, "runs": [], "failures": [], "collected_line": "6451 tests", "patch_id": p} for p in pids
    ])


REVISE = {"verdict": "REVISE", "findings": ["[MAJOR] f.py:1 — x — y"]}
PASS = {"verdict": "PASS", "findings": []}
SEC_PACK = _pack(security_sensitive=True)


@needs_node
def test_hc_biv2_023_a_lens_that_passed_the_same_patch_id_is_skipped_and_its_verdict_reused(tmp_path) -> None:
    run = _run(
        tmp_path, {"id": "E-1", "pack": SEC_PACK},
        test=_tests_with(PID_A, PID_A),
        review_code=_resp(r"^review .* code-reviewer$", REVISE, PASS),
        review_sec=_resp(r"^review .* security-reviewer$", PASS),
    )
    assert run["result"].startswith("https://example/pr/5"), run
    assert _count(run, r"review E-1 r1 code-reviewer") == 1 and _count(run, r"review E-1 r1 security-reviewer") == 1
    assert _count(run, r"review E-1 r2 code-reviewer") == 1
    assert _count(run, r"review E-1 r2 security-reviewer") == 0, _labels(run)


@needs_node
@pytest.mark.parametrize("second", ["", "   ", "not-a-patch-id", PID_B], ids=["blank", "spaces", "malformed", "different"])
def test_hc_biv2_024_a_blank_malformed_or_changed_patch_id_never_skips_a_lens(tmp_path, second) -> None:
    run = _run(
        tmp_path, {"id": "E-1", "pack": SEC_PACK},
        test=_tests_with(PID_A, second),
        review_code=_resp(r"^review .* code-reviewer$", REVISE, PASS),
        review_sec=_resp(r"^review .* security-reviewer$", PASS),
    )
    assert _count(run, r"review E-1 r2 security-reviewer") == 1, _labels(run)


@needs_node
def test_hc_biv2_025_a_missing_patch_id_field_never_skips_a_lens(tmp_path) -> None:
    no_pid = _resp(r"^test ", {"all_passed": True, "runs": [], "failures": []})
    run = _run(
        tmp_path, {"id": "E-1", "pack": SEC_PACK}, test=no_pid,
        review_code=_resp(r"^review .* code-reviewer$", REVISE, PASS),
        review_sec=_resp(r"^review .* security-reviewer$", PASS),
    )
    assert _count(run, r"review E-1 r2 security-reviewer") == 1, _labels(run)


@needs_node
def test_hc_biv2_026_a_revise_verdict_is_never_reused_so_the_reviewer_sees_the_fix_again(tmp_path) -> None:
    run = _run(
        tmp_path, {"id": "E-1", "pack": SEC_PACK},
        test=_tests_with(PID_A, PID_A),
        review_code=_resp(r"^review .* code-reviewer$", PASS),
        review_sec=_resp(r"^review .* security-reviewer$", REVISE, PASS),
    )
    assert run["result"].startswith("https://example/pr/5"), run
    assert _count(run, r"review E-1 r2 security-reviewer") == 1
    assert _count(run, r"review E-1 r2 code-reviewer") == 0  # its PASS on the same patch is reused


@needs_node
def test_hc_biv2_027_the_test_runner_returns_the_patch_id_from_git_patch_id_verbatim(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1", "pack": _pack()})
    prompt = _call(run, "test E-1")["prompt"]
    assert "git diff origin/main...HEAD | git patch-id --verbatim" in prompt
    # --stable strips whitespace, so two Python diffs that differ only in indentation share an id: never use it.
    assert "--stable" not in prompt and "--unstable" not in prompt
    assert "patch_id" in prompt
    schema = re.search(r"^const TEST_SCHEMA = \{.*?^\}", SRC, re.S | re.M).group(0)
    assert re.search(r"patch_id: \{ type: 'string'", schema)
    assert "--verbatim" in schema and "--stable" not in schema
    required = re.search(r"required: \[([^\]]*)\]", schema).group(1)
    assert "patch_id" not in required, "a runner that cannot compute it must still return; blank fails closed"
    assert "--stable" not in _fn("cleanPatchId") + re.search(r"^// A patch id as.*$", SRC, re.M).group(0)


@needs_node
def test_hc_biv2_027b_git_patch_id_verbatim_tells_apart_diffs_that_differ_only_in_indentation(tmp_path) -> None:
    """The reason for --verbatim, shown on a real scratch repo (not a stub)."""
    if shutil.which("git") is None:
        pytest.skip("git not on PATH")
    def git(*a, **kw):
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t", *a],
                              capture_output=True, text=True, check=True, timeout=30, **kw)
    def patch_id(mode):
        diff = git("diff", "base...HEAD").stdout
        out = subprocess.run(["git", "patch-id", mode], input=diff, capture_output=True, text=True, check=True, timeout=30)
        return out.stdout.split()[0]
    git("init", "-q", "-b", "main")
    (tmp_path / "f.py").write_text("if x:\n    a()\nb()\n", encoding="utf-8")
    git("add", "f.py"); git("commit", "-qm", "base"); git("tag", "base")
    git("checkout", "-q", "-b", "one")
    (tmp_path / "f.py").write_text("if x:\n    a()\n    c()\nb()\n", encoding="utf-8")
    git("commit", "-qam", "inside")
    inside = {m: patch_id(m) for m in ("--stable", "--verbatim")}
    git("checkout", "-q", "main"); git("checkout", "-q", "-b", "two")
    (tmp_path / "f.py").write_text("if x:\n    a()\nc()\nb()\n", encoding="utf-8")
    git("commit", "-qam", "after")
    after = {m: patch_id(m) for m in ("--stable", "--verbatim")}
    assert inside["--verbatim"] != after["--verbatim"]
    assert re.fullmatch(r"[0-9a-f]{40,64}", inside["--verbatim"])
    assert _node(f"cleanPatchId('{inside['--verbatim']}')", "cleanPatchId") == inside["--verbatim"]


@needs_node
def test_hc_biv2_036_a_reused_lens_verdict_is_recorded_for_the_pr_body(tmp_path) -> None:
    run = _run(
        tmp_path, {"id": "E-1", "pack": SEC_PACK},
        test=_tests_with(PID_A, PID_A),
        review_code=_resp(r"^review .* code-reviewer$", REVISE, PASS),
        review_sec=_resp(r"^review .* security-reviewer$", PASS),
    )
    body = _call(run, "verify+PR")["prompt"]
    assert "security-reviewer" in body and PID_A in body and "round 2" in body and "reused" in body.lower()
    assert "Review lens verdicts reused" in body
    assert "in the PR body" in body and "escalation comment" not in body
    plain = _call(_run(tmp_path, {"id": "E-1", "pack": _pack()}), "verify+PR")["prompt"]
    assert "Review lens verdicts reused" not in plain, "no reuse, no line"


@needs_node
def test_hc_biv2_036b_an_escalation_with_a_reuse_records_it_in_the_escalation_comment_not_the_pr_body(tmp_path) -> None:
    """The escalation agent posts a comment and 'changes nothing else': a PR-body instruction there would be dropped or break that rule."""
    run = _run(
        tmp_path, {"id": "E-1", "pack": SEC_PACK},
        test=_tests_with(PID_A, PID_A, PID_A),
        review_code=_resp(r"^review .* code-reviewer$", REVISE),
        review_sec=_resp(r"^review .* security-reviewer$", PASS),
    )
    assert run["result"].startswith("ESCALATED E-1 after 3 REVISE rounds"), run
    esc = _call(run, "escalate")["prompt"]
    assert "Review lens verdicts reused" in esc and "security-reviewer" in esc and PID_A in esc
    assert "escalation comment" in esc
    assert "PR body" not in esc, "the escalation agent must not be told to edit the PR body"
    plain = _run(tmp_path, {"id": "E-1", "pack": _pack()}, review_code=_resp(r"^review .* code-reviewer$", REVISE))
    assert "Review lens verdicts reused" not in _call(plain, "escalate")["prompt"]


@needs_node
def test_hc_biv2_028_a_reviewer_that_returns_nothing_still_blocks_not_passes(tmp_path) -> None:
    run = _run(
        tmp_path, {"id": "E-1", "pack": SEC_PACK},
        review_sec=_resp(r"^review .* security-reviewer$", None),
    )
    assert run["result"].startswith("STOPPED E-1 (PR #5"), run
    assert "a reviewer returned nothing" in run["result"]


# --------------------------------------------------------------------------- T4: invariants


def test_hc_biv2_029_every_agent_call_names_a_literal_model_on_its_label_line() -> None:
    calls = list(re.finditer(r"\bagent\(", SRC))
    assert len(calls) >= 12
    for call in calls:
        line_no = SRC.count("\n", 0, call.start()) + 1
        opts = re.search(r"\blabel:[^\n]*", SRC[call.end():])
        assert opts and re.search(r"\bmodel:\s*'(haiku|sonnet|opus)'", opts.group(0)), f"build-item.js:{line_no}"


@needs_node
def test_hc_biv2_030_every_stubbed_agent_call_in_every_lane_names_a_model(tmp_path) -> None:
    runs = [
        _run(tmp_path, {"id": "E-1"}),
        _run(tmp_path, {"id": "E-1", "pack": _pack()}),
        _run(tmp_path, {"id": "E-1", "pack": SEC_PACK}),
        _run(tmp_path, {"id": "E-1", "resume_pr": 5, "resume": GOOD_RESUME}),
        _run(tmp_path, {"id": "E-1", "pack": SEC_PACK}, test=_tests_with(PID_A, PID_A),
             review_code=_resp(r"^review .* code-reviewer$", REVISE, PASS)),
    ]
    for run in runs:
        assert run["calls"]
        for c in run["calls"]:
            assert c["model"] in ("haiku", "sonnet", "opus"), c["label"]


def test_hc_biv2_031_no_review_was_removed_max_rounds_and_both_lenses_stay() -> None:
    assert re.search(r"^const MAX_ROUNDS = 3$", SRC, re.M)
    assert "agentType: 'code-reviewer'" in SRC
    assert "if (spec.security_sensitive) lenses.push({ lens: 'security: PHI leaks, redaction, auth, audit logging', agentType: 'security-reviewer' })" in SRC
    assert "reviews.every((r) => r.verdict === 'PASS')" in SRC


@needs_node
def test_hc_biv2_032_three_revise_rounds_still_escalate_after_exactly_three_reviews(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1", "pack": _pack()},
               review_code=_resp(r"^review .* code-reviewer$", REVISE))
    assert run["result"].startswith("ESCALATED E-1 after 3 REVISE rounds"), run
    assert _count(run, r"^review ") == 3
    assert _count(run, r"^implement ") == 1 + 2  # first build + a fix after rounds 1 and 2


def test_hc_biv2_033_when_to_use_documents_pack_and_resume() -> None:
    m = re.search(r"whenToUse: '((?:\\.|[^'\\])*)'", SRC)
    assert m
    text = m.group(1)
    assert "pack" in text and "resume?:" in text and "head_sha" in text and "ruling" in text
    assert "patch id" in text.lower()
    # Every reason that keeps the Opus Task 0 is listed (review round 2): a reader must not think a Codex row or a gate runs on Haiku.
    for reason in ("ask_first", "security_sensitive", "architectural", "safety list", "safety-ish kind", "Codex runtime", "owner gate", "bare merge-only"):
        assert reason in text, reason
    plan_check = re.search(r"title: 'Plan check', detail: '((?:\\.|[^'\\])*)'", SRC)
    assert plan_check and "haiku" in plan_check.group(1) and "ticket pack" in plan_check.group(1)
    for kept in ("resume_pr", "fast"):
        assert kept in text


def test_hc_biv2_034_existing_pins_are_untouched() -> None:
    assert "Evidence head:" in SRC
    assert "timeout 260" in SRC and "270000" in SRC and "exit 124 only means not yet" in SRC
    for name in ("fullSuiteStep", "ciBackendRule"):
        assert re.search(rf"^function {name}\b", SRC, re.M)
