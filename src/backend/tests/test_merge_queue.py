"""scripts/merge_queue.py: deterministic merge queue encoding the auto-merge policy (ORCH-MERGE-QUEUE).

HC-MQ-001  happy path merges with the exact argv (--merge --match-head-commit, never --admin/--auto)
HC-MQ-002  --dry-run decides and logs but makes no merge call
HC-MQ-003  one test per refusal reason (no-queue-row, row-not-ready, giant, ask-first, migration,
           dependency, windows-gate, gate-change, head-moved, checks-pending, checks-failed,
           specific-tests-missing, verdict-*, not-clean, draft, bad-input, gh-error)
HC-MQ-004  BATCH .md-only PR merges without a verdict; a BATCH PR with a non-.md file is refused
HC-MQ-005  loop: transient refusals are re-evaluated with sleeps of at most 270 s; --once never loops
HC-MQ-006  fail closed: gh error, unparsable output, missing field and unknown conclusion all refuse
HC-MQ-007  the script never names the queue file path literally
"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = ROOT / "scripts" / "merge_queue.py"
FIX = Path(__file__).resolve().parent / "fixtures" / "merge_queue"
SHA = "a" * 40
OTHER_SHA = "b" * 40
QUEUE_PATH = "docs/plans/2026-10-15-build-program/" + "queue" + ".md"
PR = 101
COMMENT_ID = 4001
VERDICT_URL = f"https://github.com/acme/asclexis/pull/{PR}#issuecomment-{COMMENT_ID}"
SUCCESS = {"__typename": "CheckRun", "status": "COMPLETED", "conclusion": "SUCCESS"}


def _load():
    spec = importlib.util.spec_from_file_location("merge_queue_under_test", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def mq():
    return _load()


def fx(name: str):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class FakeRunner:
    """Replaces gh and git: returns fixture JSON and records every argv."""

    def __init__(self, prs=None, comments=None, queue_text=None, repo="acme/asclexis", fail=(), raw=None):
        self.prs = prs or {}
        self.comments = comments or {}
        self.queue_text = (FIX / "queue_table.txt").read_text(encoding="utf-8") if queue_text is None else queue_text
        self.repo = repo
        self.fail = tuple(fail)  # substrings of the joined argv that return rc=1
        self.raw = raw or {}  # joined-argv substring -> raw stdout override
        self.calls: list[list[str]] = []
        self.merged: list[int] = []

    def __call__(self, argv):
        self.calls.append(list(argv))
        joined = " ".join(argv)
        if any(f in joined for f in self.fail):
            return 1, "boom"
        for sub, out in self.raw.items():
            if sub in joined:
                return 0, out
        if argv[:3] == ["gh", "pr", "view"]:
            data = self.prs[int(argv[3])]
            if isinstance(data, list):  # one state per call; the last one repeats
                data = data.pop(0) if len(data) > 1 else data[0]
            return 0, json.dumps(data)
        if argv[:2] == ["gh", "api"]:
            cid = int(argv[2].rsplit("/", 1)[1])
            return 0, json.dumps(self.comments[cid])
        if argv[:3] == ["gh", "repo", "view"]:
            return 0, json.dumps({"nameWithOwner": self.repo})
        if argv[:2] == ["git", "ls-tree"]:
            return 0, QUEUE_PATH + "\nREADME.txt\n"
        if "show" in argv and argv[-1].startswith("origin/main:"):
            return 0, self.queue_text
        if argv[:3] == ["gh", "pr", "merge"]:
            self.merged.append(int(argv[3]))
            return 0, ""
        raise AssertionError(f"unexpected call {argv}")

    def merge_calls(self):
        return [c for c in self.calls if c[:3] == ["gh", "pr", "merge"]]


def pr(base="pr_backend_ok.json", **over):
    d = fx(base)
    d.update(over)
    return d


def with_files(base="pr_backend_ok.json", files=(), **over):
    """PR whose changed files are `files` (path or (path, additions, deletions))."""
    d = pr(base, **over)
    d["files"] = [
        {"path": f, "additions": 1, "deletions": 0} if isinstance(f, str) else
        {"path": f[0], "additions": f[1], "deletions": f[2]}
        for f in files
    ]
    return d


def with_checks(base, checks):
    d = pr(base)
    d["statusCheckRollup"] = checks
    return d


def ok_runner(pr_data=None, comment=None, **kw):
    return FakeRunner(prs={PR: pr_data or pr()}, comments={COMMENT_ID: comment or fx("comment_approve.json")}, **kw)


def entry(pr_n=PR, sha=SHA, url=VERDICT_URL):
    return {"pr": pr_n, "head_sha": sha, "verdict_url": url}


def run(tmp_path, runner, entries=None, *flags, sleep=None):
    """Run main() against a queue file; return (rc, decision records, runner)."""
    mod = _load()
    qf = tmp_path / "entries.jsonl"
    entries = [entry()] if entries is None else entries
    qf.write_text("\n".join(e if isinstance(e, str) else json.dumps(e) for e in entries) + "\n", encoding="utf-8")
    log = tmp_path / "decisions.jsonl"
    sleeps: list[float] = []
    rc = mod.main(
        ["--queue-file", str(qf), "--log", str(log), *flags],
        runner=runner,
        sleep=sleep or sleeps.append,
    )
    recs = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    runner.sleeps = sleeps
    return rc, recs, runner


def codes(rec):
    return set(rec["reasons"])


# ---- HC-MQ-001 / 002 ---------------------------------------------------------------------------

def test_hc_mq_001_happy_path_merges_with_exact_argv(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner())
    assert rc == 0
    assert recs[-1]["decision"] == "merged" and recs[-1]["pr"] == PR and recs[-1]["sha"] == SHA
    assert r.merge_calls() == [["gh", "pr", "merge", str(PR), "--merge", "--match-head-commit", SHA]]
    flat = [a for c in r.calls for a in c]
    assert "--admin" not in flat and "--auto" not in flat
    assert ["gh", "pr", "view", str(PR), "--json",
            "headRefOid,mergeStateStatus,isDraft,title,files,additions,deletions,statusCheckRollup"] in r.calls


def test_hc_mq_002_dry_run_makes_no_merge_call(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(), None, "--dry-run")
    assert r.merge_calls() == [] and r.merged == []
    assert recs[-1]["decision"] == "dry-run-would-merge"
    assert rc == 0


def test_hc_mq_002b_dry_run_refusal_still_logged_no_write(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(headRefOid=OTHER_SHA)), None, "--dry-run")
    assert rc != 0 and r.merge_calls() == []
    assert recs[-1]["decision"] == "refused"


# ---- queue-row refusals --------------------------------------------------------------------------

def test_hc_mq_003_no_queue_row(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(title="fix: something out of the blue")))
    assert rc != 0 and r.merge_calls() == []
    assert "no-queue-row" in codes(recs[-1])


def test_hc_mq_003b_row_not_ready(tmp_path):
    for title in ("feat: ROW-INFLIGHT thing", "feat: ROW-STRUCK thing"):
        rc, recs, r = run(tmp_path, ok_runner(pr(title=title)))
        assert r.merge_calls() == [], title
        assert "row-not-ready" in codes(recs[-1]), title


def test_hc_mq_003c_all_named_rows_must_be_ready(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-READY-ONE and ROW-INFLIGHT")))
    assert r.merge_calls() == [] and "row-not-ready" in codes(recs[-1])


def test_hc_mq_003d_ready_row_with_decoration_merges(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-READY-TWO")))
    assert rc == 0 and len(r.merge_calls()) == 1


def test_hc_mq_003e_queue_read_from_origin_main(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner())
    shows = [c for c in r.calls if "show" in c]
    assert shows and shows[0][-1] == "origin/main:" + QUEUE_PATH


# ---- human-verification refusals -----------------------------------------------------------------

def test_hc_mq_004_giant_by_lines(tmp_path):
    d = with_files(files=[("src/backend/modules/big.py", 801, 0)])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "giant" in codes(recs[-1])


def test_hc_mq_004b_giant_by_file_count(tmp_path):
    d = with_files(files=[f"src/backend/modules/m{i}.py" for i in range(26)])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "giant" in codes(recs[-1])


def test_hc_mq_004c_tests_and_lockfiles_do_not_count_toward_lines(tmp_path):
    d = with_files(files=[
        ("src/backend/modules/small.py", 700, 100),  # exactly 800: not giant
        ("src/backend/tests/test_big.py", 5000, 0),
        ("src/frontend/src/foo.test.ts", 5000, 0),
    ])
    d["statusCheckRollup"] = fx("pr_frontend_ok.json")["statusCheckRollup"]
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert "giant" not in codes(recs[-1])


@pytest.mark.parametrize(
    "path",
    [
        "src/backend/modules/interpret_safety.py",
        "src/backend/modules/redaction.py",
        "src/backend/modules/faithfulness.py",
        "src/backend/modules/verifier_agent.py",
        "src/backend/core/auth.py",
        "src/backend/core/security.py",
        "src/backend/core/document_crypto.py",
        "src/backend/security/input_validator.py",
        "src/backend/core/audit.py",
        "src/backend/core/profile_database.py",
    ],
)
def test_hc_mq_005_ask_first_always_refused(tmp_path, path):
    d = with_files(files=[path, "src/backend/tests/test_x.py"])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "ask-first" in codes(recs[-1])


@pytest.mark.parametrize(
    "path",
    [
        "src/backend/migrations/master/versions/0099_x.py",
        "src/backend/migrations/profile/versions/0099_y.py",
    ],
)
def test_hc_mq_006_migration(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert r.merge_calls() == [] and "migration" in codes(recs[-1])


@pytest.mark.parametrize(
    "path",
    [
        "src/backend/requirements.txt",
        "src/backend/requirements-dev.txt",
        "pyproject.toml",
        "src/frontend/package.json",
        "src/frontend/package-lock.json",
        "src/backend/poetry.lock",
        "uv.lock",
    ],
)
def test_hc_mq_007_dependency(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert r.merge_calls() == [] and "dependency" in codes(recs[-1])


def test_hc_mq_008_windows_gate_and_waiver(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-WIN-GATE")))
    assert r.merge_calls() == [] and "windows-gate" in codes(recs[-1])
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-WIN-WAIVED")))
    assert "windows-gate" not in codes(recs[-1]) and len(r.merge_calls()) == 1


@pytest.mark.parametrize(
    "path",
    ["scripts/merge_queue.py", "scripts/pr_licence_gate.py", ".github/workflows/ci.yml", ".github/workflows/new.yaml"],
)
def test_hc_mq_009_gate_change(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert r.merge_calls() == [] and "gate-change" in codes(recs[-1])


def test_hc_mq_009b_each_refusal_has_an_actionable_message(tmp_path, capsys):
    run(tmp_path, ok_runner(with_files(files=["src/backend/core/auth.py"])))
    out = capsys.readouterr().out
    assert "ask-first" in out and "PR #101" in out and "L0" in out


# ---- automatic refusals --------------------------------------------------------------------------

def test_hc_mq_010_head_moved(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(headRefOid=OTHER_SHA)))
    assert r.merge_calls() == [] and "head-moved" in codes(recs[-1])


@pytest.mark.parametrize(
    "check",
    [
        {"__typename": "CheckRun", "name": "Backend Tests", "status": "IN_PROGRESS", "conclusion": None},
        {"__typename": "CheckRun", "name": "Backend Tests", "status": "QUEUED", "conclusion": ""},
        {"__typename": "StatusContext", "context": "ci/x", "state": "PENDING"},
    ],
)
def test_hc_mq_011_checks_pending(tmp_path, check):
    d = with_checks("pr_backend_ok.json", [dict(SUCCESS, name="docs-lint"), check])
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "checks-pending" in codes(recs[-1])
    assert recs[-1]["decision"] == "pending"


def test_hc_mq_011b_empty_rollup_is_pending(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_backend_ok.json", [])), None, "--once")
    assert r.merge_calls() == [] and "checks-pending" in codes(recs[-1])


@pytest.mark.parametrize(
    "conclusion",
    ["FAILURE", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE", "STALE", "NEUTRAL", "SOMETHING_NEW", None],
)
def test_hc_mq_012_checks_failed_names_the_checks(tmp_path, conclusion, capsys):
    checks = fx("pr_backend_ok.json")["statusCheckRollup"] + [
        {"__typename": "CheckRun", "name": "lint-job", "status": "COMPLETED", "conclusion": conclusion}
    ]
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_backend_ok.json", checks)), None, "--once")
    assert r.merge_calls() == [] and "checks-failed" in codes(recs[-1])
    assert "lint-job" in capsys.readouterr().out


def test_hc_mq_012b_status_context_failure(tmp_path):
    checks = fx("pr_backend_ok.json")["statusCheckRollup"] + [
        {"__typename": "StatusContext", "context": "ci/legacy", "state": "FAILURE"}
    ]
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_backend_ok.json", checks)), None, "--once")
    assert r.merge_calls() == [] and "checks-failed" in codes(recs[-1])


def test_hc_mq_013_backend_tests_missing(tmp_path):
    checks = [c for c in fx("pr_backend_ok.json")["statusCheckRollup"] if c["name"] != "Backend Tests"]
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_backend_ok.json", checks)), None, "--once")
    assert r.merge_calls() == [] and "specific-tests-missing" in codes(recs[-1])


def test_hc_mq_013b_backend_tests_skipped_is_not_enough(tmp_path):
    checks = [dict(c, conclusion="SKIPPED") if c["name"] == "Backend Tests" else c
              for c in fx("pr_backend_ok.json")["statusCheckRollup"]]
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_backend_ok.json", checks)), None, "--once")
    assert r.merge_calls() == [] and "specific-tests-missing" in codes(recs[-1])


def test_hc_mq_014_frontend_happy_path(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr("pr_frontend_ok.json")))
    assert rc == 0 and len(r.merge_calls()) == 1


@pytest.mark.parametrize("name", ["E2E Shard 1/4", "E2E Shard 3/4", "E2E Smoke Tests", "Frontend Tests"])
def test_hc_mq_014b_frontend_required_check_skipped_refused(tmp_path, name):
    checks = [dict(c, conclusion="SKIPPED") if c["name"] == name else c
              for c in fx("pr_frontend_ok.json")["statusCheckRollup"]]
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_frontend_ok.json", checks)), None, "--once")
    assert r.merge_calls() == [] and "specific-tests-missing" in codes(recs[-1])


def test_hc_mq_014c_frontend_required_check_absent_refused(tmp_path):
    checks = [c for c in fx("pr_frontend_ok.json")["statusCheckRollup"] if c["name"] != "E2E Shard 4/4"]
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_frontend_ok.json", checks)), None, "--once")
    assert r.merge_calls() == [] and "specific-tests-missing" in codes(recs[-1])


# ---- verdict -------------------------------------------------------------------------------------

def test_hc_mq_015_no_verdict(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(), [entry(url="")])
    assert r.merge_calls() == [] and "no-verdict" in codes(recs[-1])


def test_hc_mq_015b_verdict_block_or_unknown(tmp_path):
    for body in (f"{SHA}\nVerdict: BLOCK", f"{SHA}\nLooks fine to me", f"{SHA}\nAPPROVE\nBLOCK on the second file"):
        c = fx("comment_approve.json")
        c["body"] = body
        rc, recs, r = run(tmp_path, ok_runner(comment=c))
        assert r.merge_calls() == [], body
        assert "verdict-not-approve" in codes(recs[-1]), body


def test_hc_mq_015c_verdict_wrong_sha(tmp_path):
    c = fx("comment_approve.json")
    c["body"] = f"Reviewed {OTHER_SHA}\nAPPROVE"
    rc, recs, r = run(tmp_path, ok_runner(comment=c))
    assert r.merge_calls() == [] and "verdict-wrong-sha" in codes(recs[-1])


def test_hc_mq_015d_verdict_wrong_pr(tmp_path):
    c = fx("comment_approve.json")
    c["issue_url"] = "https://api.github.com/repos/acme/asclexis/issues/999"
    rc, recs, r = run(tmp_path, ok_runner(comment=c))
    assert r.merge_calls() == [] and "verdict-wrong-pr" in codes(recs[-1])
    # the URL itself names another PR
    rc, recs, r = run(
        tmp_path, ok_runner(), [entry(url="https://github.com/acme/asclexis/pull/999#issuecomment-4001")]
    )
    assert r.merge_calls() == [] and "verdict-wrong-pr" in codes(recs[-1])


def test_hc_mq_015e_verdict_from_another_repo(tmp_path):
    url = f"https://github.com/evil/fork/pull/{PR}#issuecomment-{COMMENT_ID}"
    rc, recs, r = run(tmp_path, ok_runner(), [entry(url=url)])
    assert r.merge_calls() == [] and "verdict-wrong-pr" in codes(recs[-1])


def test_hc_mq_015f_verdict_from_untrusted_author(tmp_path):
    c = fx("comment_approve.json")
    c["author_association"] = "NONE"
    rc, recs, r = run(tmp_path, ok_runner(comment=c))
    assert r.merge_calls() == [] and "verdict-untrusted" in codes(recs[-1])


def test_hc_mq_015g_malformed_verdict_url(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(), [entry(url="https://example.com/not-a-comment")])
    assert r.merge_calls() == [] and "no-verdict" in codes(recs[-1])


def test_hc_mq_016_fix_then_merge_is_accepted(tmp_path):
    c = fx("comment_approve.json")
    c["body"] = f"{SHA}\nVerdict: FIX-THEN-MERGE (fixes pushed)"
    rc, recs, r = run(tmp_path, ok_runner(comment=c))
    assert rc == 0 and len(r.merge_calls()) == 1


# ---- merge state ---------------------------------------------------------------------------------

@pytest.mark.parametrize("state", ["DIRTY", "BEHIND", "BLOCKED", "UNSTABLE", "UNKNOWN", "HAS_HOOKS"])
def test_hc_mq_017_not_clean(tmp_path, state):
    rc, recs, r = run(tmp_path, ok_runner(pr(mergeStateStatus=state)), None, "--once")
    assert r.merge_calls() == [] and "not-clean" in codes(recs[-1])


def test_hc_mq_017b_draft(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(isDraft=True)))
    assert r.merge_calls() == [] and "draft" in codes(recs[-1])


# ---- BATCH ---------------------------------------------------------------------------------------

def test_hc_mq_018_batch_md_only_merges_without_verdict(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr("pr_batch_md.json")), [entry(url="")])
    assert rc == 0 and r.merge_calls() == [["gh", "pr", "merge", str(PR), "--merge", "--match-head-commit", SHA]]
    assert not [c for c in r.calls if c[:2] == ["gh", "api"]]


def test_hc_mq_018b_batch_with_non_md_file_refused(tmp_path):
    d = pr("pr_batch_md.json")
    d["files"].append({"path": "scripts/helper.py", "additions": 3, "deletions": 0})
    rc, recs, r = run(tmp_path, ok_runner(d), [entry(url="")])
    assert r.merge_calls() == []
    assert codes(recs[-1]) & {"no-queue-row", "no-verdict"}


def test_hc_mq_018c_batch_md_still_needs_clean_green_head(tmp_path):
    d = pr("pr_batch_md.json", headRefOid=OTHER_SHA)
    rc, recs, r = run(tmp_path, ok_runner(d), [entry(url="")])
    assert r.merge_calls() == [] and "head-moved" in codes(recs[-1])


def test_hc_mq_018d_md_only_non_batch_needs_a_ready_row_but_no_verdict(tmp_path):
    d = with_files(files=["docs/plans/x-plan.md"], title="docs: ROW-READY-ONE plan")
    rc, recs, r = run(tmp_path, ok_runner(d), [entry(url="")])
    assert rc == 0 and len(r.merge_calls()) == 1
    d = with_files(files=["docs/plans/x-plan.md"], title="docs: some plan")
    rc, recs, r = run(tmp_path, ok_runner(d), [entry(url="")])
    assert r.merge_calls() == [] and "no-queue-row" in codes(recs[-1])


# ---- bad input / gh errors (fail closed) ---------------------------------------------------------

@pytest.mark.parametrize(
    "line",
    [
        "not json",
        json.dumps({"head_sha": SHA, "verdict_url": VERDICT_URL}),
        json.dumps({"pr": "101", "head_sha": SHA, "verdict_url": VERDICT_URL}),
        json.dumps({"pr": True, "head_sha": SHA, "verdict_url": VERDICT_URL}),
        json.dumps({"pr": PR, "head_sha": "abc123", "verdict_url": VERDICT_URL}),
        json.dumps({"pr": PR, "head_sha": SHA}),
        json.dumps([1, 2]),
    ],
)
def test_hc_mq_019_bad_input(tmp_path, line):
    rc, recs, r = run(tmp_path, ok_runner(), [line])
    assert rc != 0 and r.merge_calls() == []
    assert "bad-input" in codes(recs[-1])


def test_hc_mq_019b_bad_line_does_not_stop_good_lines(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(), ["garbage", entry()])
    assert rc != 0
    assert len(r.merge_calls()) == 1
    assert {x["decision"] for x in recs} == {"refused", "merged"}


def test_hc_mq_019c_missing_queue_file_is_an_error_exit(tmp_path):
    mod = _load()
    rc = mod.main(["--queue-file", str(tmp_path / "nope.jsonl")], runner=FakeRunner(), sleep=lambda s: None)
    assert rc != 0


def test_hc_mq_020_gh_pr_view_error(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(fail=["gh pr view"]))
    assert rc != 0 and r.merge_calls() == [] and "gh-error" in codes(recs[-1])


def test_hc_mq_020b_unparsable_pr_output(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(raw={"gh pr view": "<html>rate limited</html>"}))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


@pytest.mark.parametrize("field", ["headRefOid", "mergeStateStatus", "isDraft", "title", "files", "statusCheckRollup"])
def test_hc_mq_020c_missing_field(tmp_path, field):
    d = pr()
    del d[field]
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


def test_hc_mq_020d_comment_fetch_error(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(fail=["gh api"]))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


def test_hc_mq_020e_queue_read_error(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(fail=["origin/main:"]))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


def test_hc_mq_020f_merge_call_failure_is_a_refusal(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(fail=["gh pr merge"]))
    assert rc != 0
    assert recs[-1]["decision"] == "refused" and "gh-error" in codes(recs[-1])


def test_hc_mq_020g_any_exception_is_a_refusal(tmp_path):
    class Boom(FakeRunner):
        def __call__(self, argv):
            if argv[:3] == ["gh", "pr", "view"]:
                raise RuntimeError("kaboom")
            return super().__call__(argv)

    rc, recs, r = run(tmp_path, Boom(prs={PR: pr()}, comments={COMMENT_ID: fx("comment_approve.json")}))
    assert rc != 0 and r.merge_calls() == [] and "gh-error" in codes(recs[-1])


# ---- loop, --once, interval, log -----------------------------------------------------------------

def _pending():
    return with_checks("pr_backend_ok.json", [
        {"__typename": "CheckRun", "name": "Backend Tests", "status": "IN_PROGRESS", "conclusion": None}
    ])


def test_hc_mq_021_loop_waits_for_pending_then_merges(tmp_path):
    runner = ok_runner()
    runner.prs[PR] = [_pending(), _pending(), pr()]
    rc, recs, r = run(tmp_path, runner)
    assert rc == 0 and len(r.merge_calls()) == 1
    assert [x["decision"] for x in recs] == ["pending", "pending", "merged"]
    assert r.sleeps and all(0 < s <= 270 for s in r.sleeps)


def test_hc_mq_021b_once_evaluates_once(tmp_path):
    runner = ok_runner()
    runner.prs[PR] = [_pending(), pr()]
    rc, recs, r = run(tmp_path, runner, None, "--once")
    assert rc != 0 and r.merge_calls() == [] and r.sleeps == []
    assert len(recs) == 1


def test_hc_mq_021c_permanent_refusal_is_not_retried(tmp_path):
    runner = ok_runner(pr(headRefOid=OTHER_SHA))
    rc, recs, r = run(tmp_path, runner)
    assert rc != 0 and len(recs) == 1 and r.sleeps == []


def test_hc_mq_021d_interval_is_capped_at_270(tmp_path):
    runner = ok_runner()
    runner.prs[PR] = [_pending(), pr()]
    rc, recs, r = run(tmp_path, runner, None, "--interval", "9999")
    assert rc == 0 and r.sleeps and max(r.sleeps) <= 270


def test_hc_mq_021e_not_clean_unknown_is_transient_but_dirty_is_not(tmp_path):
    runner = ok_runner()
    runner.prs[PR] = [pr(mergeStateStatus="UNKNOWN"), pr()]
    rc, recs, r = run(tmp_path, runner)
    assert rc == 0 and [x["decision"] for x in recs] == ["pending", "merged"]
    (tmp_path / "dirty").mkdir()
    runner = ok_runner(pr(mergeStateStatus="DIRTY"))
    rc, recs, r = run(tmp_path / "dirty", runner)
    assert rc != 0 and len(recs) == 1 and r.sleeps == []


def test_hc_mq_021f_blocked_with_green_checks_is_permanent(tmp_path):
    runner = ok_runner(pr(mergeStateStatus="BLOCKED"))
    rc, recs, r = run(tmp_path, runner)
    assert rc != 0 and len(recs) == 1 and r.sleeps == []


def test_hc_mq_021g_blocked_with_pending_checks_is_transient(tmp_path):
    runner = ok_runner()
    runner.prs[PR] = [dict(_pending(), mergeStateStatus="BLOCKED"), pr()]
    rc, recs, r = run(tmp_path, runner)
    assert rc == 0 and [x["decision"] for x in recs] == ["pending", "merged"]


def _two_prs(second):
    """Fake runner with PR 101 (good) and PR 102 (`second` states), each with its own verdict comment."""
    c2 = fx("comment_approve.json")
    c2["issue_url"] = "https://api.github.com/repos/acme/asclexis/issues/102"
    runner = FakeRunner(prs={PR: pr(), 102: second}, comments={COMMENT_ID: fx("comment_approve.json"), 4002: c2})
    entries = [entry(), entry(pr_n=102, url="https://github.com/acme/asclexis/pull/102#issuecomment-4002")]
    return runner, entries


def test_hc_mq_021h_merged_entry_is_not_evaluated_again(tmp_path):
    runner, entries = _two_prs([_pending(), pr()])
    rc, recs, r = run(tmp_path, runner, entries)
    views_101 = [c for c in r.calls if c[:4] == ["gh", "pr", "view", "101"]]
    assert rc == 0 and len(views_101) == 1
    assert r.merged == [101, 102]


def test_hc_mq_022_log_line_shape(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(headRefOid=OTHER_SHA)))
    rec = recs[-1]
    assert set(rec) >= {"ts", "pr", "sha", "decision", "reasons"}
    assert rec["pr"] == PR and rec["sha"] == SHA and isinstance(rec["reasons"], list)
    assert re.match(r"\d{4}-\d{2}-\d{2}T", rec["ts"])


def test_hc_mq_022b_log_appends(tmp_path):
    run(tmp_path, ok_runner(pr(headRefOid=OTHER_SHA)))
    run(tmp_path, ok_runner(pr(headRefOid=OTHER_SHA)))
    log = tmp_path / "decisions.jsonl"
    assert len(log.read_text(encoding="utf-8").splitlines()) == 2


def test_hc_mq_023_exit_code_zero_only_when_all_merged(tmp_path):
    runner, entries = _two_prs(pr(headRefOid=OTHER_SHA))
    rc, recs, r = run(tmp_path, runner, entries)
    assert rc != 0 and r.merged == [101]


# ---- hygiene -------------------------------------------------------------------------------------

def test_hc_mq_024_script_is_stdlib_only_and_never_admin_or_auto():
    text = SCRIPT_PATH.read_text(encoding="utf-8")
    # the only merge argv is the pinned one
    assert text.count('"--match-head-commit"') >= 1
    assert '"--auto"' not in text and '"--admin"' not in text
    assert not re.search(r"^\s*(import|from)\s+(requests|yaml|click|httpx)\b", text, re.M)


def test_hc_mq_025_script_does_not_name_the_queue_file_path():
    """A tracked script naming a docs file stops docs-only PRs taking the docs-only CI path."""
    text = SCRIPT_PATH.read_text(encoding="utf-8")
    assert not re.search(r"build-program/queue\.md", text)
    assert not re.search(r"harness\.md|owner-decisions", text)


def test_hc_mq_026_reuses_the_queue_drift_parser():
    text = SCRIPT_PATH.read_text(encoding="utf-8")
    assert re.search(r"from queue_drift import parse", text)
