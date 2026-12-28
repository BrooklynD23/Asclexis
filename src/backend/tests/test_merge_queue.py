"""scripts/merge_queue.py: deterministic merge queue encoding the auto-merge policy (ORCH-MERGE-QUEUE).

HC-MQ-001  happy path merges with the exact argv (--merge --match-head-commit, never --admin/--auto)
HC-MQ-002  --dry-run decides and logs but makes no merge call
HC-MQ-003  one test per refusal reason (no-queue-row, row-not-ready, giant, ask-first, migration,
           dependency, windows-gate, gate-change, head-moved, checks-pending, checks-failed,
           specific-tests-missing, verdict-*, not-clean, draft, bad-input, gh-error)
HC-MQ-004  BATCH .md-only PR needs a verdict like any other; a BATCH PR with a non-.md file is refused
HC-MQ-005  loop: transient refusals are re-evaluated with sleeps of at most 270 s; --once never loops
HC-MQ-006  fail closed: gh error, unparsable output, missing field and unknown conclusion all refuse
HC-MQ-007  the script never names the queue file path literally
HC-MQ-040  file list comes from the pulls files API (paginated); renames are classified by both names
HC-MQ-043  a merge is recorded only after gh confirms state MERGED at the pinned head
HC-MQ-050  Codex second review (eight inputs that merged and must refuse), see the last section
HC-MQ-045  gate files, ask-first files, row ask-first and owner-merge cells, WIN-WAIVE boundaries
HC-MQ-060  MERGEQ-BEHIND: the compare API decides "behind main" even when GitHub says CLEAN; fail closed
HC-MQ-061  MERGEQ-HUMAN-FILES: five more security and backup files are on the human list (ask-first)
HC-MQ-062  MERGEQ-HUMAN-DOCS: agent rules, the harness doc, CODEOWNERS and test configs are human-merge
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
OWNER_PATH = "docs/capstone-report/" + "owner-decisions-" + "2026-09-27" + ".md"
PR = 101
COMMENT_ID = 4001
VERDICT_URL = f"https://github.com/acme/asclexis/pull/{PR}#issuecomment-{COMMENT_ID}"
SUCCESS = {"__typename": "CheckRun", "workflowName": "CI", "status": "COMPLETED", "conclusion": "SUCCESS"}
FETCH = ["git", "fetch", "--no-tags", "origin", "main"]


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
        self.confirm: dict = {}  # overrides for the post-merge confirmation read
        self.owner_text = (FIX / "owner_decisions_table.txt").read_text(encoding="utf-8")
        self.prs = prs or {}
        self.comments = comments or {}
        self.queue_text = (FIX / "queue_table.txt").read_text(encoding="utf-8") if queue_text is None else queue_text
        self.repo = repo
        self.fail = tuple(fail)  # substrings of the joined argv that return rc=1
        self.raw = raw or {}  # joined-argv substring -> raw stdout override
        self.calls: list[list[str]] = []
        self.merged: list[int] = []
        self.behind_by: list = [0]  # compare API behind_by, one value per call; the last one repeats

    def __call__(self, argv):
        self.calls.append(list(argv))
        joined = " ".join(argv)
        if any(f in joined for f in self.fail):
            return 1, "boom"
        for sub, out in self.raw.items():
            if sub in joined:
                return 0, out
        if argv[:3] == ["gh", "pr", "view"] and argv[5] == "state,mergeCommit,headRefOid":
            n = int(argv[3])
            head = self.prs[n][-1] if isinstance(self.prs[n], list) else self.prs[n]
            out = {"state": "MERGED" if n in self.merged else "OPEN", "mergeCommit": {"oid": "c" * 40},
                   "headRefOid": head["headRefOid"]}
            out.update(self.confirm)
            return 0, json.dumps(out)
        if argv[:3] == ["gh", "api", "--paginate"] and "/pulls/" in argv[3]:
            data = self.prs[int(argv[3].split("/pulls/")[1].split("/")[0])]
            data = data[-1] if isinstance(data, list) else data
            return 0, json.dumps(data["files"])
        if argv[:3] == ["gh", "pr", "view"]:
            data = self.prs[int(argv[3])]
            if isinstance(data, list):  # one state per call; the last one repeats
                data = data.pop(0) if len(data) > 1 else data[0]
            return 0, json.dumps(data)
        if argv[:2] == ["gh", "api"] and "/issues/comments/" in argv[2]:
            cid = int(argv[2].rsplit("/", 1)[1])
            return 0, json.dumps(self.comments[cid])
        if argv[:3] == ["gh", "repo", "view"]:
            return 0, json.dumps({"nameWithOwner": self.repo})
        if argv[:2] == ["gh", "api"] and "/compare/" in argv[2]:
            n = self.behind_by.pop(0) if len(self.behind_by) > 1 else self.behind_by[0]
            return 0, json.dumps({"status": "behind" if n else "ahead", "ahead_by": 1, "behind_by": n})
        if argv == FETCH:
            return 0, ""
        if argv[:2] == ["git", "ls-tree"]:
            return 0, QUEUE_PATH + "\n" + OWNER_PATH + "\nREADME.txt\n"
        if "show" in argv and argv[-1] == "origin/main:" + QUEUE_PATH:
            return 0, self.queue_text
        if "show" in argv and argv[-1] == "origin/main:" + OWNER_PATH:
            return 0, self.owner_text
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
        {"filename": f, "status": "modified", "additions": 1, "deletions": 0} if isinstance(f, str) else
        {"filename": f[0], "status": "modified", "additions": f[1], "deletions": f[2]}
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
            "headRefOid,baseRefName,mergeStateStatus,isDraft,title,statusCheckRollup"] in r.calls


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
        "src/backend/core/sqlcipher_driver.py",
        "src/backend/core/token_revocation.py",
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
        "src/backend/requirements.in",
        "src/backend/constraints-ci.txt",
        "Pipfile",
        "Pipfile.lock",
        "setup.py",
        "setup.cfg",
        "yarn.lock",
        "pnpm-lock.yaml",
        "vendor/anything.lock",
    ],
)
def test_hc_mq_007_dependency(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert r.merge_calls() == [] and "dependency" in codes(recs[-1])


@pytest.mark.parametrize("row", ["ROW-WIN-GATE", "ROW-WIN-NOT-WAIVED", "ROW-WIN-FAKE", "ROW-GATES-COL"])
def test_hc_mq_008_windows_gate_refused(tmp_path, row):
    """No WIN-WAIVE-<ID> token that is a row id in the owner decisions: refused ("not waived" or a bare word is not enough)."""
    rc, recs, r = run(tmp_path, ok_runner(pr(title=f"feat: {row}")))
    assert r.merge_calls() == [] and "windows-gate" in codes(recs[-1])


@pytest.mark.parametrize("row", ["ROW-WIN-WAIVED", "ROW-GATES-COL-OK"])
def test_hc_mq_008b_windows_gate_waived_by_a_real_owner_row(tmp_path, row):
    rc, recs, r = run(tmp_path, ok_runner(pr(title=f"feat: {row}")))
    assert rc == 0 and len(r.merge_calls()) == 1


def test_hc_mq_008c_owner_decisions_unreadable_is_a_refusal(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-WIN-WAIVED"), fail=["show origin/main:" + OWNER_PATH]))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


@pytest.mark.parametrize(
    "path",
    [
        "scripts/merge_queue.py",
        "scripts/pr_licence_gate.py",
        "scripts/queue_drift.py",
        "scripts/change_scope.py",
        ".github/workflows/ci.yml",
        ".github/workflows/new.yaml",
    ],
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

def comment(**over):
    c = fx("comment_approve.json")
    c.update(over)
    return c


def test_hc_mq_015_no_verdict(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(), [entry(url="")])
    assert r.merge_calls() == [] and "no-verdict" in codes(recs[-1])


@pytest.mark.parametrize(
    "body",
    [
        f"VERDICT: BLOCK {SHA}",
        f"VERDICT: FIX-THEN-MERGE {SHA}",  # a fixed head needs a fresh APPROVE
        f"VERDICT: NOT APPROVE {SHA}",
        f"VERDICT: APPROVE {SHA} and more words",
        f"Review: VERDICT: APPROVE {SHA}",
        f"verdict: approve {SHA}",
        f"VERDICT: APPROVE {SHA[:12]}",
        f"Looks fine to me\nVERDICT: APPROVE {SHA}",  # the verdict must be line one
        f"APPROVE\n{SHA}",  # SHA only in the body
        f"VERDICT: BLOCK\nVERDICT: APPROVE {SHA}",
        "",
    ],
)
def test_hc_mq_015b_only_an_exact_first_line_passes(tmp_path, body):
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(body=body)))
    assert r.merge_calls() == [] and "verdict-not-approve" in codes(recs[-1]), body


def test_hc_mq_015b2_first_line_with_a_trailing_lf_only_is_fine(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(body=f"VERDICT: APPROVE {SHA}\nbody")))
    assert rc == 0 and len(r.merge_calls()) == 1


def test_hc_mq_015c_verdict_wrong_sha(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(body=f"VERDICT: APPROVE {OTHER_SHA}")))
    assert r.merge_calls() == [] and "verdict-wrong-sha" in codes(recs[-1])


def test_hc_mq_015d_verdict_wrong_pr(tmp_path):
    c = comment(issue_url="https://api.github.com/repos/acme/asclexis/issues/999")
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


def test_hc_mq_015e2_repo_name_mismatch_with_matching_issue_url(tmp_path):
    """The URL and the comment agree with each other but not with this repo."""
    rc, recs, r = run(tmp_path, ok_runner(repo="acme/some-other-repo"))
    assert r.merge_calls() == [] and "verdict-wrong-pr" in codes(recs[-1])


@pytest.mark.parametrize("assoc", ["NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", None])
def test_hc_mq_015f_verdict_from_untrusted_author(tmp_path, assoc):
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(author_association=assoc)))
    assert r.merge_calls() == [] and "verdict-untrusted" in codes(recs[-1])


@pytest.mark.parametrize("assoc", ["OWNER", "MEMBER", "COLLABORATOR"])
def test_hc_mq_015f2_trusted_authors_pass(tmp_path, assoc):
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(author_association=assoc)))
    assert rc == 0


def test_hc_mq_015g_malformed_verdict_url(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(), [entry(url="https://example.com/not-a-comment")])
    assert r.merge_calls() == [] and "no-verdict" in codes(recs[-1])


@pytest.mark.parametrize(
    "stamps",
    [
        {"updated_at": "2026-12-09T11:00:00Z"},
        {"updated_at": None},
        {"created_at": None, "updated_at": None},
    ],
)
def test_hc_mq_015h_edited_comment_refused(tmp_path, stamps):
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(**stamps)))
    assert r.merge_calls() == [] and "verdict-edited" in codes(recs[-1])


def test_hc_mq_016_unedited_approve_merges(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner())
    assert rc == 0 and "verdict-edited" not in codes(recs[-1])


# ---- merge state ---------------------------------------------------------------------------------

@pytest.mark.parametrize("state", ["DIRTY", "BLOCKED", "UNSTABLE", "UNKNOWN", "HAS_HOOKS"])
def test_hc_mq_017_not_clean(tmp_path, state):
    rc, recs, r = run(tmp_path, ok_runner(pr(mergeStateStatus=state)), None, "--once")
    assert r.merge_calls() == [] and "not-clean" in codes(recs[-1])


def test_hc_mq_017a_behind_is_a_permanent_refusal_with_update_branch_advice(tmp_path, capsys):
    rc, recs, r = run(tmp_path, ok_runner(pr(mergeStateStatus="BEHIND")))
    assert r.merge_calls() == [] and "behind" in codes(recs[-1])
    assert recs[-1]["decision"] == "refused" and len(recs) == 1 and r.sleeps == []
    assert "gh pr update-branch" in capsys.readouterr().out


def test_hc_mq_017b_draft(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(isDraft=True)))
    assert r.merge_calls() == [] and "draft" in codes(recs[-1])


@pytest.mark.parametrize("base", ["develop", "release", ""])
def test_hc_mq_017c_wrong_base(tmp_path, base):
    rc, recs, r = run(tmp_path, ok_runner(pr(baseRefName=base)))
    assert r.merge_calls() == [] and "wrong-base" in codes(recs[-1])


# ---- BATCH ---------------------------------------------------------------------------------------

def test_hc_mq_018_batch_md_only_with_verdict_is_human_merge(tmp_path):
    """L0 ruling: every BATCH PR is an owner-answer batch and the owner merges it."""
    rc, recs, r = run(tmp_path, ok_runner(pr("pr_batch_md.json")))
    assert rc != 0 and r.merge_calls() == [] and "batch-human" in codes(recs[-1])


def test_hc_mq_018a_batch_md_only_without_verdict_is_refused(tmp_path):
    """A BATCH PR can flip a row to READY or add a waiver, so it needs a review verdict too."""
    rc, recs, r = run(tmp_path, ok_runner(pr("pr_batch_md.json")), [entry(url="")])
    assert r.merge_calls() == [] and "no-verdict" in codes(recs[-1])


def test_hc_mq_018b_batch_with_non_md_file_refused_even_with_a_verdict(tmp_path):
    d = pr("pr_batch_md.json")
    d["files"].append({"filename": "scripts/helper.py", "status": "added", "additions": 3, "deletions": 0})
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "batch-human" in codes(recs[-1])


OWNER_FILE = "docs/capstone-report/owner-decisions-2026-09-27.md"


def test_hc_mq_018e_batch_touching_owner_decisions_is_refused(tmp_path, capsys):
    """OWNER-ROWS-HUMAN: no queue merges the owner-decisions file, not even a .md-only BATCH PR with a verdict."""
    d = pr("pr_batch_md.json")
    d["files"] = [{"filename": f, "status": "modified", "additions": 1, "deletions": 0}
                  for f in (OWNER_FILE, "docs/INDEX.md")]
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "owner-decisions" in codes(recs[-1])
    assert "OWNER-ROWS-HUMAN" in capsys.readouterr().out


def test_hc_mq_018f_batch_touching_only_queue_md_is_human_merge(tmp_path):
    d = pr("pr_batch_md.json")
    d["files"] = [{"filename": QUEUE_PATH, "status": "modified", "additions": 1, "deletions": 0}]
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "batch-human" in codes(recs[-1])


def test_hc_mq_018g_row_pr_touching_owner_decisions_is_refused(tmp_path):
    d = with_files(files=[OWNER_FILE], title="docs: ROW-READY-ONE owner answer")
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "owner-decisions" in codes(recs[-1])


@pytest.mark.parametrize("status", ["renamed", "removed"])
def test_hc_mq_018h_rename_or_removal_of_owner_decisions_is_refused(tmp_path, status):
    d = with_files(files=["docs/capstone-report/archive.md"], title="docs: ROW-READY-ONE move")
    d["files"][0]["status"] = status
    d["files"][0]["previous_filename"] = OWNER_FILE
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "owner-decisions" in codes(recs[-1])


def test_hc_mq_018c_batch_md_still_needs_clean_green_head(tmp_path):
    d = pr("pr_batch_md.json", headRefOid=OTHER_SHA)
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "head-moved" in codes(recs[-1])


def test_hc_mq_018d_md_only_non_batch_needs_a_ready_row_and_a_verdict(tmp_path):
    d = with_files(files=["docs/plans/x-plan.md"], title="docs: ROW-READY-ONE plan")
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert rc == 0 and len(r.merge_calls()) == 1
    rc, recs, r = run(tmp_path, ok_runner(d), [entry(url="")])
    assert r.merge_calls() == [] and "no-verdict" in codes(recs[-1])
    d = with_files(files=["docs/plans/x-plan.md"], title="docs: some plan")
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "no-queue-row" in codes(recs[-1])


@pytest.mark.parametrize(
    "title",
    ["docs: notBATCH-1299Z answers", "docs: xBATCH-1299Z", "docs: _BATCH-1299Z", "docs: BATCH-1299Zx", "docs: BATCH-1299Z_"],
)
def test_hc_mq_018e_batch_boundaries(tmp_path, title):
    rc, recs, r = run(tmp_path, ok_runner(pr("pr_batch_md.json", title=title)))
    assert r.merge_calls() == [] and "no-queue-row" in codes(recs[-1])


@pytest.mark.parametrize(
    "title",
    ["feat: xROW-READY-ONEy", "feat: ROW-READY-ONE-2", "feat: ROW-READY-ONEX", "feat: 1ROW-READY-ONE", "feat: ROW-READY-ONE_x", "feat: _ROW-READY-ONE"],
)
def test_hc_mq_018f_row_id_boundaries(tmp_path, title):
    rc, recs, r = run(tmp_path, ok_runner(pr(title=title)))
    assert r.merge_calls() == [] and "no-queue-row" in codes(recs[-1])


def test_hc_mq_018g_row_id_followed_by_punctuation_matches(tmp_path):
    for title in ("feat(x): ROW-READY-ONE: thing", "feat: (ROW-READY-ONE)", "feat: ROW-READY-ONE."):
        rc, recs, r = run(tmp_path, ok_runner(pr(title=title)))
        assert len(r.merge_calls()) == 1, title


def test_hc_mq_018h_duplicate_row_ids_must_all_be_ready(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-DUP")))
    assert r.merge_calls() == [] and "row-not-ready" in codes(recs[-1])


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


@pytest.mark.parametrize("field", ["headRefOid", "baseRefName", "mergeStateStatus", "isDraft", "title", "statusCheckRollup"])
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
    assert rc == 0 and len(views_101) == 3  # evaluation, re-read before merging, confirmation after it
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


# ---- check identity, baseline, freshness, re-read ------------------------------------------------

def rollup(**changes):
    """The backend fixture's rollup with some checks replaced (name -> dict or None to drop)."""
    out = []
    for c in fx("pr_backend_ok.json")["statusCheckRollup"]:
        ch = changes.get(c["name"], c)
        if ch is not None:
            out.append(ch)
    return out


def test_hc_mq_030_status_context_cannot_stand_in_for_a_required_check(tmp_path):
    fake = {"__typename": "StatusContext", "context": "Backend Tests", "state": "SUCCESS"}
    d = with_checks("pr_backend_ok.json", rollup(**{"Backend Tests": fake}))
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "specific-tests-missing" in codes(recs[-1])


def test_hc_mq_030b_check_from_another_workflow_does_not_count(tmp_path):
    other = dict(SUCCESS, name="Backend Tests", workflowName="Nightly")
    d = with_checks("pr_backend_ok.json", rollup(**{"Backend Tests": other}))
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "specific-tests-missing" in codes(recs[-1])


def test_hc_mq_030c_check_without_workflow_name_does_not_count(tmp_path):
    nameless = {k: v for k, v in SUCCESS.items() if k != "workflowName"} | {"name": "Backend Tests"}
    d = with_checks("pr_backend_ok.json", rollup(**{"Backend Tests": nameless}))
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "specific-tests-missing" in codes(recs[-1])


@pytest.mark.parametrize(
    "bad",
    [
        {"name": "Odd", "status": "COMPLETED", "conclusion": "SUCCESS", "workflowName": "CI"},  # no __typename
        {"__typename": "Other", "name": "Odd", "status": "COMPLETED", "conclusion": "SUCCESS"},
        {"__typename": "CheckRun", "name": "Odd", "conclusion": "SUCCESS", "workflowName": "CI"},  # no status
        {"__typename": "CheckRun", "name": "Odd", "status": "COMPLETED", "workflowName": "CI"},  # no conclusion
        {"__typename": "StatusContext", "context": "Odd"},  # no state
        {"__typename": "StatusContext", "context": "Odd", "state": None},
        "not-an-object",
    ],
)
def test_hc_mq_031_bad_check_shape(tmp_path, bad):
    d = with_checks("pr_backend_ok.json", rollup() + [bad])
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "bad-check-shape" in codes(recs[-1])


@pytest.mark.parametrize("state", ["ERROR", "FAILURE", "SOMETHING"])
def test_hc_mq_031b_status_context_not_success(tmp_path, state):
    d = with_checks("pr_backend_ok.json", rollup() + [{"__typename": "StatusContext", "context": "ci/x", "state": state}])
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "checks-failed" in codes(recs[-1])


def test_hc_mq_031c_status_context_success_and_pending(tmp_path):
    ok = rollup() + [{"__typename": "StatusContext", "context": "ci/x", "state": "SUCCESS"}]
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_backend_ok.json", ok)))
    assert rc == 0
    for st in ("PENDING", "EXPECTED"):
        pend = rollup() + [{"__typename": "StatusContext", "context": "ci/x", "state": st}]
        rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_backend_ok.json", pend)), None, "--once")
        assert recs[-1]["decision"] == "pending" and "checks-pending" in codes(recs[-1])


def test_hc_mq_031d_unknown_check_status_is_a_failure_not_pending(tmp_path):
    odd = dict(SUCCESS, name="Odd", status="SOMETHING_NEW", conclusion=None)
    rc, recs, r = run(tmp_path, ok_runner(with_checks("pr_backend_ok.json", rollup() + [odd])), None, "--once")
    assert recs[-1]["decision"] == "refused" and "checks-failed" in codes(recs[-1])


@pytest.mark.parametrize("name", ["Change Scope", "Documentation Lint", "Security Scan", "Agent Eval Gate"])
def test_hc_mq_032_baseline_check_absent(tmp_path, name):
    d = with_checks("pr_backend_ok.json", rollup(**{name: None}))
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "checks-missing" in codes(recs[-1])


@pytest.mark.parametrize("name", ["Backend Tests", "Frontend Tests"])
def test_hc_mq_032b_baseline_check_absent_even_when_not_specific(tmp_path, name):
    d = with_files(files=["scripts/x.py"])
    d["statusCheckRollup"] = rollup(**{name: None})
    rc, recs, r = run(tmp_path, ok_runner(d), None, "--once")
    assert r.merge_calls() == [] and "checks-missing" in codes(recs[-1])


def test_hc_mq_032c_baseline_skipped_is_fine_and_names_are_in_the_message(tmp_path, capsys):
    d = with_checks("pr_backend_ok.json", rollup(**{"Security Scan": None, "Agent Eval Gate": None}))
    run(tmp_path, ok_runner(d), None, "--once")
    out = capsys.readouterr().out
    assert "Security Scan" in out and "Agent Eval Gate" in out


def test_hc_mq_033_fetch_runs_before_any_read_each_round(tmp_path):
    runner = ok_runner()
    runner.prs[PR] = [_pending(), pr()]
    rc, recs, r = run(tmp_path, runner)
    fetches = [i for i, c in enumerate(r.calls) if c == FETCH]
    views = [i for i, c in enumerate(r.calls) if c[:3] == ["gh", "pr", "view"]]
    assert len(fetches) == 2 and fetches[0] < views[0] and fetches[1] > views[0]
    assert fetches[1] < views[1]


def test_hc_mq_033b_fetch_failure_is_a_refusal_for_the_round(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(fail=["git fetch"]), None, "--once")
    assert rc != 0 and r.merge_calls() == [] and "queue-stale" in codes(recs[-1])
    assert not [c for c in r.calls if c[:3] == ["gh", "pr", "view"]]


def test_hc_mq_033c_fetch_failure_in_the_loop_is_retried(tmp_path):
    class Flaky(FakeRunner):
        n = 0

        def __call__(self, argv):
            if argv == FETCH:
                self.calls.append(list(argv))
                Flaky.n += 1
                return (1, "net down") if Flaky.n == 1 else (0, "")
            return super().__call__(argv)

    runner = Flaky(prs={PR: pr()}, comments={COMMENT_ID: fx("comment_approve.json")})
    rc, recs, r = run(tmp_path, runner)
    assert [x["decision"] for x in recs] == ["pending", "merged"] and rc == 0


def test_hc_mq_034_pr_and_verdict_are_read_again_right_before_merging(tmp_path):
    runner = ok_runner()
    rc, recs, r = run(tmp_path, runner)
    i_merge = next(i for i, c in enumerate(r.calls) if c[:3] == ["gh", "pr", "merge"])
    before = r.calls[:i_merge]
    assert len([c for c in before if c[:3] == ["gh", "pr", "view"]]) == 2
    assert len([c for c in before if c[:2] == ["gh", "api"] and "/issues/comments/" in c[2]]) == 2
    assert len([c for c in before if c == FILES_CALL]) == 2  # the file list is re-read too
    assert r.calls[i_merge - 1][:2] == ["gh", "api"]


def test_hc_mq_034b_state_change_between_the_two_reads_blocks_the_merge(tmp_path):
    runner = ok_runner()
    runner.prs[PR] = [pr(), pr(headRefOid=OTHER_SHA)]
    rc, recs, r = run(tmp_path, runner)
    assert r.merge_calls() == [] and rc != 0
    assert recs[-1]["decision"] == "refused" and "head-moved" in codes(recs[-1])


def test_hc_mq_034c_verdict_edited_between_the_two_reads_blocks_the_merge(tmp_path):
    class Edits(FakeRunner):
        def __call__(self, argv):
            out = super().__call__(argv)
            if argv[:2] == ["gh", "api"]:
                self.comments[COMMENT_ID] = comment(updated_at="2026-12-09T12:00:00Z")
            return out

    runner = Edits(prs={PR: pr()}, comments={COMMENT_ID: fx("comment_approve.json")})
    rc, recs, r = run(tmp_path, runner)
    assert r.merge_calls() == [] and "verdict-edited" in codes(recs[-1])


def test_hc_mq_034d_second_read_failure_blocks_the_merge(tmp_path):
    class DiesOnSecondView(FakeRunner):
        views = 0

        def __call__(self, argv):
            if argv[:3] == ["gh", "pr", "view"]:
                self.views += 1
                if self.views == 2:
                    return 1, "boom"
            return super().__call__(argv)

    runner = DiesOnSecondView(prs={PR: pr()}, comments={COMMENT_ID: fx("comment_approve.json")})
    rc, recs, r = run(tmp_path, runner)
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


def test_hc_mq_034e_dry_run_does_not_read_twice_or_merge(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(), None, "--dry-run")
    assert len([c for c in r.calls if c[:3] == ["gh", "pr", "view"]]) == 1 and r.merge_calls() == []


def test_hc_mq_035_empty_files_list_is_a_gh_error(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(pr(files=[])))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


@pytest.mark.parametrize("bad", [
    {"filename": "a.py", "status": "added", "additions": True, "deletions": 0},
    {"filename": "a.py", "status": "added", "additions": "5", "deletions": 0},
    {"filename": "a.py", "status": "added", "additions": 1},
    {"status": "added", "additions": 1, "deletions": 0},
    {"filename": 7, "status": "added", "additions": 1, "deletions": 0},
    "a.py",
])
def test_hc_mq_035b_malformed_file_entry_is_a_gh_error(tmp_path, bad):
    rc, recs, r = run(tmp_path, ok_runner(pr(files=[bad])))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


def _bounded_sleep(limit):
    """A sleep stub that raises after `limit` calls, so a loop that fails to stop fails the test instead of hanging."""
    calls: list[float] = []

    def sleep(sec):
        calls.append(sec)
        if len(calls) > limit:
            raise AssertionError("loop kept sleeping past max_rounds")

    sleep.calls = calls
    return sleep


def test_hc_mq_036_max_rounds_ends_the_loop(tmp_path):
    mod = _load()
    runner = ok_runner(_pending())
    sleep = _bounded_sleep(2)
    ok = mod.run_queue([entry()], runner, dry_run=False, once=False, interval=5, log=None, sleep=sleep, max_rounds=3)
    views = [c for c in runner.calls if c[:3] == ["gh", "pr", "view"]]
    assert ok is False and len(views) == 3 and sleep.calls == [5, 5]


def test_hc_mq_036b_sleep_is_never_below_one_second_or_above_270(tmp_path):
    mod = _load()
    for interval, expect in ((0, 1), (-5, 1), (270, 270), (271, 270), (10**6, 270)):
        sleeps: list[float] = []
        mod.run_queue([entry()], ok_runner(_pending()), dry_run=False, once=False, interval=interval,
                      log=None, sleep=sleeps.append, max_rounds=2)
        assert sleeps == [expect]


# ---- file list from the pulls API, renames -------------------------------------------------------

def api_file(name, status="modified", prev=None, add=1, dele=0):
    d = {"filename": name, "status": status, "additions": add, "deletions": dele}
    if prev is not None:
        d["previous_filename"] = prev
    return d


def with_api_files(files, **over):
    d = pr(**over)
    d["files"] = files
    return d


FILES_CALL = ["gh", "api", "--paginate", "repos/acme/asclexis/pulls/101/files"]


def test_hc_mq_040_file_list_comes_from_the_paginated_files_api(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner())
    assert FILES_CALL in r.calls
    assert not any("files" in c[-1].split(",") for c in r.calls if c[:3] == ["gh", "pr", "view"])


def test_hc_mq_040b_concatenated_pages_are_all_read(tmp_path):
    page1 = [api_file(f"src/backend/modules/a{i}.py") for i in range(20)]
    page2 = [api_file(f"src/backend/modules/b{i}.py") for i in range(6)]
    raw = {"pulls/101/files": json.dumps(page1) + "\n" + json.dumps(page2)}
    rc, recs, r = run(tmp_path, ok_runner(raw=raw))
    assert r.merge_calls() == [] and "giant" in codes(recs[-1])  # 26 files across two pages


def test_hc_mq_040c_files_api_error_is_a_refusal(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(fail=["pulls/101/files"]))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


@pytest.mark.parametrize("raw", ["", "not json", json.dumps({"filename": "a"}), json.dumps([1]) + "garbage"])
def test_hc_mq_040d_unparsable_files_output_is_a_refusal(tmp_path, raw):
    rc, recs, r = run(tmp_path, ok_runner(raw={"pulls/101/files": raw}))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


@pytest.mark.parametrize(
    ("old", "code"),
    [
        ("src/backend/modules/interpret_safety.py", "ask-first"),
        ("src/backend/core/auth.py", "ask-first"),
        ("src/backend/migrations/master/versions/0001_x.py", "migration"),
        ("src/backend/migrations/profile/versions/0001_x.py", "migration"),
        ("scripts/merge_queue.py", "gate-change"),
        (".github/workflows/ci.yml", "gate-change"),
        ("src/backend/requirements.txt", "dependency"),
    ],
)
def test_hc_mq_041_renamed_away_from_a_protected_path(tmp_path, old, code):
    d = with_api_files([api_file("src/backend/modules/harmless.py", "renamed", prev=old)])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and code in codes(recs[-1])


def test_hc_mq_041b_renamed_onto_a_protected_path(tmp_path):
    d = with_api_files([api_file("src/backend/core/auth.py", "renamed", prev="src/backend/modules/harmless.py")])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "ask-first" in codes(recs[-1])


def test_hc_mq_041c_rename_of_md_file_to_non_md_is_not_md_only(tmp_path):
    d = with_api_files([api_file("docs/x.md", "renamed", prev="docs/y.md"),
                        api_file("docs/z.md", "renamed", prev="scripts/z.py")], title="docs: BATCH-1299Z answers")
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "batch-human" in codes(recs[-1])


@pytest.mark.parametrize("status", ["added", "modified", "removed", "changed"])
def test_hc_mq_041d_known_statuses_pass(tmp_path, status):
    d = with_api_files([api_file("src/backend/modules/x.py", status)])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert rc == 0, status


def test_hc_mq_041e_renamed_with_previous_name_passes(tmp_path):
    d = with_api_files([api_file("src/backend/modules/x.py", "renamed", prev="src/backend/modules/w.py")])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert rc == 0


@pytest.mark.parametrize(
    "bad",
    [
        api_file("src/backend/modules/x.py", "renamed"),  # no previous_filename
        api_file("src/backend/modules/x.py", "copied", prev="src/backend/modules/w.py"),
        api_file("src/backend/modules/x.py", "copied"),
        api_file("src/backend/modules/x.py", "unchanged"),
        api_file("src/backend/modules/x.py", None),
        {"filename": "src/backend/modules/x.py", "additions": 1, "deletions": 0},  # no status
        api_file("src/backend/modules/x.py", "renamed", prev=""),
    ],
)
def test_hc_mq_042_bad_file_shape(tmp_path, bad):
    rc, recs, r = run(tmp_path, ok_runner(with_api_files([bad])))
    assert r.merge_calls() == [] and "bad-file-shape" in codes(recs[-1])


# ---- merge confirmation --------------------------------------------------------------------------

def test_hc_mq_043_merge_is_recorded_only_after_confirmation(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner())
    assert rc == 0 and recs[-1]["decision"] == "merged"
    i_merge = next(i for i, c in enumerate(r.calls) if c[:3] == ["gh", "pr", "merge"])
    assert r.calls[i_merge + 1] == ["gh", "pr", "view", str(PR), "--json", "state,mergeCommit,headRefOid"]


@pytest.mark.parametrize(
    "confirm",
    [
        {"state": "OPEN"},  # a native merge queue or auto-merge took it
        {"state": "CLOSED"},
        {"state": "MERGED", "headRefOid": OTHER_SHA},
        {"state": None},
    ],
)
def test_hc_mq_043b_unconfirmed_merge_is_refused(tmp_path, confirm, capsys):
    runner = ok_runner()
    runner.confirm = confirm
    rc, recs, r = run(tmp_path, runner)
    assert rc != 0 and recs[-1]["decision"] == "refused" and "merge-not-confirmed" in codes(recs[-1])
    assert "by hand" in capsys.readouterr().out
    assert len(r.merge_calls()) == 1  # the one merge call, never retried
    assert "--auto" not in [a for c in r.calls for a in c]


def test_hc_mq_043c_confirmation_read_error_is_not_confirmed(tmp_path):
    class NoConfirm(FakeRunner):
        def __call__(self, argv):
            if argv[:3] == ["gh", "pr", "view"] and argv[5] == "state,mergeCommit,headRefOid":
                self.calls.append(list(argv))
                return 1, "boom"
            return super().__call__(argv)

    runner = NoConfirm(prs={PR: pr()}, comments={COMMENT_ID: fx("comment_approve.json")})
    rc, recs, r = run(tmp_path, runner)
    assert rc != 0 and "merge-not-confirmed" in codes(recs[-1])


def test_hc_mq_043d_unparsable_confirmation_is_not_confirmed(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(raw={"state,mergeCommit,headRefOid": "<html>"}))
    assert rc != 0 and "merge-not-confirmed" in codes(recs[-1])


def test_hc_mq_043e_unconfirmed_entry_is_not_retried_in_the_loop(tmp_path):
    runner = ok_runner()
    runner.confirm = {"state": "OPEN"}
    rc, recs, r = run(tmp_path, runner)
    assert len(r.merge_calls()) == 1 and r.sleeps == []


# ---- gate files, ask-first additions, waiver boundary, row cells ---------------------------------

@pytest.mark.parametrize(
    "path",
    [
        "scripts/security_gate.py",
        "scripts/agent_eval_gate.py",
        "scripts/legacy_eval_gate.py",
        "scripts/run-backend-tests.sh",
        "scripts/docs_lint.py",
        "scripts/generate_docs_index.py",
        "scripts/feature_list_lint.py",
        "scripts/repo_hygiene_check.py",
        "scripts/time_source_lint.py",
        "scripts/harness_drift_check.py",
        "src/frontend/scripts/check-bundle.mjs",
        ".claude/workflows/build-item.js",
        ".claude/hooks/pre-commit.sh",
        ".claude/settings.json",
        ".claude/mods/x/index.js",
        ".claude/skills/tdd/SKILL.md",
        ".claude/agents/nested/x.md",
        ".claude/agents/x.json",
        ".claude/agents/row-builder.md",
    ],
)
def test_hc_mq_045_more_gate_files(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert r.merge_calls() == [] and "gate-change" in codes(recs[-1])


@pytest.mark.parametrize("path", ["src/backend/core/vault_conversion.py", "src/backend/api/profiles.py"])
def test_hc_mq_045c_more_ask_first_files(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert r.merge_calls() == [] and "ask-first" in codes(recs[-1])


def test_hc_mq_046_waiver_token_needs_a_right_boundary(tmp_path):
    q = (FIX / "queue_table.txt").read_text(encoding="utf-8").replace(
        "| ROW-WIN-FAKE |", "| ROW-WIN-SUFFIX | E | HARNESS | none | Windows check; WIN-WAIVE-9001_suffix | none | `s` | 1 | claude | **READY** |\n| ROW-WIN-FAKE |")
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-WIN-SUFFIX"), queue_text=q))
    assert r.merge_calls() == [] and "windows-gate" in codes(recs[-1])


@pytest.mark.parametrize("row", ["ROW-ASKFIRST", "ROW-ASK-WORDS"])
def test_hc_mq_047_row_ask_first_cell_refused(tmp_path, row):
    rc, recs, r = run(tmp_path, ok_runner(pr(title=f"feat: {row}")))
    assert r.merge_calls() == [] and "row-ask-first" in codes(recs[-1])


@pytest.mark.parametrize("row", ["ROW-ASK-EMDASH", "ROW-ASK-HYPHEN", "ROW-ASK-NONE-NOTE", "ROW-ASK-EMPTY", "ROW-READY-ONE"])
def test_hc_mq_047b_row_ask_first_cell_empty_like_passes(tmp_path, row):
    rc, recs, r = run(tmp_path, ok_runner(pr(title=f"feat: {row}")))
    assert "row-ask-first" not in codes(recs[-1]) and rc == 0, row


@pytest.mark.parametrize("row", ["ROW-OWNER-MERGE", "ROW-NEVER-AGENT"])
def test_hc_mq_048_row_marked_owner_merge_or_never_agent(tmp_path, row):
    rc, recs, r = run(tmp_path, ok_runner(pr(title=f"feat: {row}")))
    assert r.merge_calls() == [] and "row-owner-merge" in codes(recs[-1])


def test_hc_mq_049_verdict_with_a_different_sha_then_the_pinned_sha_below(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(body=f"VERDICT: APPROVE {OTHER_SHA}\n{SHA}")))
    assert r.merge_calls() == [] and "verdict-wrong-sha" in codes(recs[-1])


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
    assert not re.search(r"harness\.md|owner-decisions-\d|capstone-report/owner", text)


def test_hc_mq_026_reuses_the_queue_drift_parser():
    text = SCRIPT_PATH.read_text(encoding="utf-8")
    assert re.search(r"from queue_drift import parse", text)


# ---- HC-MQ-050: Codex second review, eight fail-closed findings ----------------------------------

def test_hc_mq_050_row_flipped_by_an_earlier_merge_is_re_read(tmp_path):
    """Finding 1: the queue is re-read from origin/main after every merge, before the next decision."""
    flipped = (FIX / "queue_table.txt").read_text(encoding="utf-8").replace(
        "| ROW-READY-ONE | E | HARNESS | none | none | none | `scripts/x.py` | 2 | claude | **READY** (BATCH-1) |",
        "| ROW-READY-ONE | E | HARNESS | none | none | none | `scripts/x.py` | 2 | claude | **in flight** (#102) |")
    assert "in flight** (#102)" in flipped

    class Flips(FakeRunner):
        def __call__(self, argv):
            out = super().__call__(argv)
            if argv[:3] == ["gh", "pr", "merge"] and argv[3] == "101":
                self.queue_text = flipped  # what origin/main shows once PR #101 has landed
            return out

    runner = Flips(prs={101: pr(title="feat: ROW-READY-TWO"), 102: pr(title="feat: ROW-READY-ONE")},
                   comments={4001: fx("comment_approve.json"),
                             4002: comment(issue_url="https://api.github.com/repos/acme/asclexis/issues/102")})
    entries = [entry(), entry(102, SHA, "https://github.com/acme/asclexis/pull/102#issuecomment-4002")]
    rc, recs, r = run(tmp_path, runner, entries, "--once")
    assert [c[3] for c in r.merge_calls()] == ["101"]
    assert recs[-1]["pr"] == 102 and "row-not-ready" in codes(recs[-1])


@pytest.mark.parametrize("header", ["| id | status |", "| id | owner gates | gates | status |", "| id | owner gates | status |",
                                    "| id | ask-first | status |"])
def test_hc_mq_051_missing_safety_columns_refuse(tmp_path, header):
    """Finding 2: a queue table without ask-first or owner gates must not default to safe."""
    cols = header.count("|") - 1
    q = f"## T\n\n{header}\n|{'---|' * cols}\n| ROW-BARE |" + " x |" * (cols - 2) + " **READY** |\n"
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-BARE"), queue_text=q))
    assert r.merge_calls() == [] and "row-incomplete" in codes(recs[-1])


@pytest.mark.parametrize("title", ["docs: BATCH-DOES-NOT-EXIST answers", "docs: ROW-READY-ONE BATCH-1209A"])
def test_hc_mq_052_every_batch_pr_is_human_merge(tmp_path, title):
    """Finding 3: BATCH PRs are owner-answer batches; no queue row or verdict makes them agent-mergeable."""
    d = with_files(files=["docs/x.md"], title=title)
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "batch-human" in codes(recs[-1])


@pytest.mark.parametrize("path", [".claude/agents/row-builder.md", ".claude/agents/x.md", ".claude/CLAUDE.md"])
def test_hc_mq_053_every_claude_dir_change_is_human_merge(tmp_path, path):
    """Finding 4: no exemption for .claude/agents/*.md."""
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert r.merge_calls() == [] and "gate-change" in codes(recs[-1])


@pytest.mark.parametrize("old,new", [("src/backend/modules/big.py", "src/backend/tests/test_big.py"),
                                     ("src/backend/tests/test_big.py", "src/backend/modules/big.py")])
def test_hc_mq_054_rename_between_test_and_non_test_counts_as_non_test(tmp_path, old, new):
    """Finding 5: a rename must not hide 801 deleted lines behind a tests/ destination."""
    d = with_api_files([api_file(new, "renamed", prev=old, add=0, dele=801)])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "giant" in codes(recs[-1])


@pytest.mark.parametrize("gates", ["WIN-CHECK-WEEKLY", "win-check-weekly", "owner runs WIN-TEST-BUNDLE first", "WIN-WAIVE-7777"])
def test_hc_mq_055_win_id_without_a_matching_waiver_refuses(tmp_path, gates):
    """Finding 6: the Windows gate is keyed on WIN- ids too, not only the word 'windows'."""
    q = (FIX / "queue_table.txt").read_text(encoding="utf-8").replace(
        "| ROW-WIN-FAKE |", f"| ROW-WIN-ID | E | HARNESS | none | {gates} | none | `s` | 1 | claude | **READY** |\n| ROW-WIN-FAKE |")
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-WIN-ID"), queue_text=q))
    assert r.merge_calls() == [] and "windows-gate" in codes(recs[-1])


def test_hc_mq_055b_win_id_with_a_real_waiver_merges(tmp_path):
    q = (FIX / "queue_table.txt").read_text(encoding="utf-8").replace(
        "| ROW-WIN-FAKE |", "| ROW-WIN-ID | E | HARNESS | none | WIN-CHECK-WEEKLY; WIN-WAIVE-9001 | none | `s` | 1 | claude | **READY** |\n| ROW-WIN-FAKE |")
    rc, recs, r = run(tmp_path, ok_runner(pr(title="feat: ROW-WIN-ID"), queue_text=q))
    assert rc == 0 and len(r.merge_calls()) == 1


@pytest.mark.parametrize("tail", [" ", "  ", "\t", "\r", "\r\nbody", "\u00a0", "\u2028body", "\x0cbody"])
def test_hc_mq_056_verdict_first_line_must_be_exact(tmp_path, tail):
    """Finding 7: no trailing whitespace of any kind, and a trailing CR is refused."""
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(body=f"VERDICT: APPROVE {SHA}{tail}")))
    assert r.merge_calls() == [] and "verdict-not-approve" in codes(recs[-1]), repr(tail)


@pytest.mark.parametrize("stamp", ["yesterday", "", "2026-12-09", "not-a-date", 1765274400, True, ["2026-12-09T10:00:00Z"]])
def test_hc_mq_057_malformed_equal_timestamps_are_not_unedited(tmp_path, stamp):
    """Finding 8a: equal but unparseable created_at/updated_at must not count as 'never edited'."""
    rc, recs, r = run(tmp_path, ok_runner(comment=comment(created_at=stamp, updated_at=stamp)))
    assert r.merge_calls() == [] and "verdict-edited" in codes(recs[-1]), repr(stamp)


@pytest.mark.parametrize("add,dele", [(1000, -1000), (-5, 5), (-1, 0), (0, -1), (801, True), (1.5, 0), ("3", 0)])
def test_hc_mq_058_malformed_line_counts_refuse(tmp_path, add, dele):
    """Finding 8b: negative or non-int additions/deletions must not cancel out or slip under the giant bound."""
    d = with_api_files([api_file("src/backend/modules/x.py", add=add, dele=dele)])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "gh-error" in codes(recs[-1])


# ---- MERGEQ-BEHIND: compare API (HC-MQ-060) ---------------------------------------------------------

COMPARE_CALL = ["gh", "api", f"repos/acme/asclexis/compare/main...{SHA}"]


def test_hc_mq_060_clean_pr_behind_main_is_refused(tmp_path, capsys):
    """GitHub reports CLEAN for a branch behind main when the branch rule does not require up-to-date."""
    r = ok_runner()
    r.behind_by = [3]
    rc, recs, r = run(tmp_path, r)
    assert rc != 0 and r.merge_calls() == []
    assert recs[-1]["decision"] == "refused" and recs[-1]["reasons"] == ["behind"] and r.sleeps == []
    assert COMPARE_CALL in r.calls
    assert "gh pr update-branch" in capsys.readouterr().out


def test_hc_mq_060b_clean_pr_level_with_main_merges_after_two_compare_reads(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner())
    assert rc == 0 and len(r.merge_calls()) == 1
    assert r.calls.count(COMPARE_CALL) == 2  # first decision and the re-read right before the merge


def test_hc_mq_060c_compare_call_failure_is_a_refusal(tmp_path):
    rc, recs, r = run(tmp_path, ok_runner(fail=["/compare/"]))
    assert rc != 0 and r.merge_calls() == [] and "gh-error" in codes(recs[-1])


@pytest.mark.parametrize("raw", ["", "not json", "[]", "3", "{}", '{"behind_by": null}', '{"behind_by": "0"}',
                                 '{"behind_by": false}', '{"behind_by": -1}', '{"behind_by": 0.0}'])
def test_hc_mq_060d_unreadable_compare_output_is_a_refusal(tmp_path, raw):
    rc, recs, r = run(tmp_path, ok_runner(raw={"/compare/": raw}))
    assert rc != 0 and r.merge_calls() == [] and "gh-error" in codes(recs[-1]), raw


def test_hc_mq_060e_main_moving_between_the_two_reads_is_a_refusal(tmp_path):
    r = ok_runner()
    r.behind_by = [0, 1]
    rc, recs, r = run(tmp_path, r)
    assert rc != 0 and r.merge_calls() == [] and recs[-1]["reasons"] == ["behind"]


def test_hc_mq_060f_behind_state_and_behind_by_give_one_reason(tmp_path):
    r = ok_runner(pr(mergeStateStatus="BEHIND"))
    r.behind_by = [2]
    rc, recs, r = run(tmp_path, r)
    assert r.merge_calls() == [] and recs[-1]["reasons"] == ["behind"]


def test_hc_mq_060g_dry_run_also_refuses_a_branch_behind_main(tmp_path):
    r = ok_runner()
    r.behind_by = [1]
    rc, recs, r = run(tmp_path, r, None, "--dry-run")
    assert rc != 0 and recs[-1]["decision"] == "refused" and "behind" in codes(recs[-1])


# ---- MERGEQ-HUMAN-FILES (HC-MQ-061) -----------------------------------------------------------------

HUMAN_FILES = [
    "src/backend/core/denial_audit.py",
    "src/backend/core/rate_limiter.py",
    "src/backend/security/audit_middleware.py",
    "src/backend/security/rate_limit_middleware.py",
    "src/backend/api/backup.py",
]


@pytest.mark.parametrize("path", HUMAN_FILES)
def test_hc_mq_061_security_and_backup_files_are_human_merge(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert rc != 0 and r.merge_calls() == [] and recs[-1]["reasons"] == ["ask-first"]
    assert path in recs[-1]["messages"][0]


@pytest.mark.parametrize("path", HUMAN_FILES)
def test_hc_mq_061b_rename_away_from_a_human_file_is_refused(tmp_path, path):
    d = with_api_files([api_file("src/backend/modules/moved.py", "renamed", prev=path)])
    rc, recs, r = run(tmp_path, ok_runner(d))
    assert r.merge_calls() == [] and "ask-first" in codes(recs[-1])


@pytest.mark.parametrize("path", ["src/backend/api/backup_helpers.py", "src/backend/core/rate_limiter_x.py",
                                  "src/backend/modules/my_denial_audit.py"])
def test_hc_mq_061c_look_alike_names_are_not_on_the_human_list(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert rc == 0 and len(r.merge_calls()) == 1


# ---- MERGEQ-HUMAN-DOCS (HC-MQ-062) ------------------------------------------------------------------

HUMAN_DOCS = [
    "CLAUDE.md",
    "AGENT.md",
    "docs/agentic/harness.md",
    ".github/CODEOWNERS",
    "src/frontend/playwright.config.ts",
    "src/frontend/vitest.config.ts",
]


@pytest.mark.parametrize("path", HUMAN_DOCS)
def test_hc_mq_062_rules_docs_codeowners_and_test_configs_are_human_merge(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files("pr_frontend_ok.json", files=[path])))
    assert rc != 0 and r.merge_calls() == [] and recs[-1]["reasons"] == ["human-doc"]
    assert path in recs[-1]["messages"][0] and "MERGEQ-HUMAN-DOCS" in recs[-1]["messages"][0]


@pytest.mark.parametrize("path", HUMAN_DOCS)
def test_hc_mq_062b_rename_or_removal_of_a_human_doc_is_refused(tmp_path, path):
    for files in ([api_file("docs/moved.md", "renamed", prev=path)], [api_file(path, "removed", add=0, dele=1)]):
        rc, recs, r = run(tmp_path, ok_runner(with_api_files(files, **{k: v for k, v in fx("pr_frontend_ok.json").items() if k != "files"})))
        assert r.merge_calls() == [] and "human-doc" in codes(recs[-1]), files


@pytest.mark.parametrize("path", ["docs/plans/2026-10-15-build-program/CLAUDE.md", "src/backend/AGENT.md", "CODEOWNERS",
                                  "docs/CODEOWNERS", "claude.md", "src/frontend/vitest.config.mts",
                                  "src/frontend/vitest.workspace.ts", "src/frontend/playwright.config.js",
                                  "src/frontend/playwright.ci.config.ts",
                                  "src/frontend/playwright-ct.config.ts", "src/frontend/vitest-setup.ts"])
def test_hc_mq_062c_other_spellings_and_locations_are_refused_too(tmp_path, path):
    """Fail closed: a nested rules file, a CODEOWNERS in any of GitHub's three places, another config extension."""
    rc, recs, r = run(tmp_path, ok_runner(with_files("pr_frontend_ok.json", files=[path])))
    assert r.merge_calls() == [] and "human-doc" in codes(recs[-1])


@pytest.mark.parametrize("path", ["docs/agentic/harness-notes.md", "docs/CLAUDE-notes.md", "docs/agentic/recurring-failures.md"])
def test_hc_mq_062d_other_docs_are_not_on_the_human_list(tmp_path, path):
    rc, recs, r = run(tmp_path, ok_runner(with_files(files=[path])))
    assert rc == 0 and len(r.merge_calls()) == 1


def test_hc_mq_060h_dirty_and_behind_reports_both(tmp_path):
    r = ok_runner(pr(mergeStateStatus="DIRTY"))
    r.behind_by = [4]
    rc, recs, r = run(tmp_path, r, None, "--once")
    assert r.merge_calls() == [] and {"behind", "not-clean"} <= codes(recs[-1])
