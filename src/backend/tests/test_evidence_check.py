"""HC-EVH-001..017: PR-body evidence claims versus CI (AGENTIC-EVAL-EVIDENCE, recording only; AGU-PR-TPL).

scripts/evidence_check.py is pure (text in, dicts out); it is loaded by path. The scorecard wiring is driven by
fake gh runners replaying synthetic JSON. Bodies and logs under tests/fixtures/evidence_check/ are synthetic.
What this cannot see: whether real CI log lines or real PR bodies carry shapes the synthetic ones lack; the one
live scorecard run in the PR body is the only check of that.
HC-EVH-008..: the "Evidence bundle" section of a PR body versus the artifacts a CI run uploaded. Bodies are inline and
synthetic and `uploaded` is a hand-built list shaped like the GitHub artifacts API. What this cannot see: the real
artifact names AGU-VERIFY-CI will upload (that row is not built yet), and whether the caller passes the real list.
Nothing here wires the check into harness_scorecard.py.
"""

from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).parent / "fixtures" / "evidence_check"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


ev = _load("evidence_check")
hs = _load("harness_scorecard")
BODY = (FIX / "pr_body_full.md").read_text()
BACKEND_LOG = (FIX / "ci_backend_log.txt").read_text()
FRONTEND_LOG = (FIX / "ci_frontend_log.txt").read_text()
CHECKS = {"Backend Tests": "SUCCESS", "Frontend Tests": "SUCCESS", "Security Scan": "SUCCESS"}


def ci_data():
    return {
        "backend": ev.parse_pytest_summary(BACKEND_LOG),
        "frontend": ev.parse_vitest_summary(FRONTEND_LOG),
        "checks": dict(CHECKS),
    }


def find(claims, kind, n=None, scope=None):
    hit = [c for c in claims if c["kind"] == kind and (n is None or c.get("n") == n) and (scope is None or c["scope"] == scope)]
    assert len(hit) == 1, (kind, n, scope, claims)
    return hit[0]


def test_hc_evh_001_ansi_stripped_claims_parsed_and_scope_tagged():
    assert ev.strip_ansi("\x1b[32m12 passed\x1b[0m in 1s") == "12 passed in 1s"
    claims = ev.parse_claims(BODY)
    assert find(claims, "passed", 12)["scope"] == "local-focused"       # command names one test file
    assert find(claims, "passed", 5164)["scope"] == "local-full"        # pytest tests/ with no file or -k
    assert find(claims, "skipped", 3)["scope"] == "local-full"
    assert find(claims, "collected", 5167)["scope"] == "local-full"
    assert find(claims, "passed", 5170)["scope"] == "ci-quoted"
    v = find(claims, "vitest", 412)
    assert v["total"] == 412 and v["scope"] == "local-full"
    assert find(claims, "vitest", 5)["scope"] == "local-focused"        # vitest run <file>
    assert find(claims, "ci_success")["scope"] == "ci-quoted"
    assert find(claims, "red") and find(claims, "green")
    # warnings are not a claim kind; "Tests passed locally somehow" carries no number so no claim
    assert not [c for c in claims if c.get("n") == 1732]
    assert len([c for c in claims if c["kind"] == "passed"]) == 3        # RED block's "3 failed" is dropped, not a claim
    assert not [c for c in claims if c["kind"] == "failed"]
    # a bare count with no command or keyword context is unknown
    assert ev.parse_claims("we got 7 passed overall")[0]["scope"] == "unknown"
    # a CI word far from the count does not make it CI's; PR refs and ratios are not counts
    far = ev.parse_claims("Backend GREEN: `64 passed, 9 skipped` (-rs); the lane runs under CI later on, see the notes below it")
    assert [c["scope"] for c in far] == ["unknown", "unknown"]
    assert not ev.parse_claims("see #621 failed earlier; 10/10 failed in the span")
    assert ev.parse_claims("5164 passed in CI Backend Tests")[0]["scope"] == "ci-quoted"
    # claims carry no body text
    assert all(set(c) <= {"kind", "n", "total", "scope", "target", "checks", "line"} for c in claims)


def test_hc_evh_002_ci_summary_parsed_and_comparable_claims_match_or_mismatch():
    s = ev.parse_pytest_summary(BACKEND_LOG)
    assert s["passed"] == 5164 and s["skipped"] == 3
    assert ev.parse_pytest_summary("no summary here\n") is None
    assert ev.parse_vitest_summary(FRONTEND_LOG) == {"passed": 412, "total": 412}
    res = ev.compare(ev.parse_claims(BODY), ci_data())
    by = {(r["kind"], r.get("n")): r["status"] for r in res}
    assert by[("passed", 5164)] == "match"
    assert by[("skipped", 3)] == "match"
    assert by[("collected", 5167)] == "match"                           # 5164 + 3 skipped, no collected line in CI -q
    assert by[("vitest", 412)] == "match"
    assert by[("passed", 5170)] == "mismatch"                           # CI-quoted claim differs from the CI line
    # collected sums every outcome kind, including xfailed, xpassed and errors
    ci = {"backend": {"passed": 10, "failed": 1, "skipped": 2, "xfailed": 3, "xpassed": 4, "errors": 5}, "checks": {}}
    r = ev.compare([{"kind": "collected", "n": 25, "scope": "local-full"}], ci)
    assert r[0]["status"] == "match"
    r = ev.compare([{"kind": "collected", "n": 24, "scope": "local-full"}], ci)
    assert r[0]["status"] == "mismatch"
    # vitest total differing is a mismatch
    r = ev.compare([{"kind": "vitest", "n": 412, "total": 413, "scope": "local-full"}], ci_data())
    assert r[0]["status"] == "mismatch"
    # no CI data for the head: not comparable, not a mismatch
    r = ev.compare([{"kind": "passed", "n": 5, "scope": "ci-quoted"}], {"backend": None, "checks": {}})
    assert r[0]["status"] == "no-ci-data"


def test_hc_evh_003_red_unverifiable_focused_and_unknown_never_compared():
    res = ev.compare(ev.parse_claims(BODY), ci_data())
    by = {(r["kind"], r.get("n")): r["status"] for r in res}
    assert by[("red", None)] == "unverifiable"
    assert by[("green", None)] == "non-comparable"                      # focused GREEN
    assert by[("passed", 12)] == "non-comparable"
    assert by[("vitest", 5)] == "non-comparable"
    unknown = ev.compare([{"kind": "passed", "n": 7, "scope": "unknown"}], ci_data())
    assert unknown[0]["status"] == "non-comparable"
    summary = ev.summarize(res)
    assert summary["n"] == len(res) == 10
    assert summary["comparable"] == 6 and summary["match"] == 5 and summary["mismatch"] == 1
    assert summary["unverifiable"] == 1 and summary["non_comparable"] == 3
    assert summary["comparable"] == summary["match"] + summary["mismatch"]
    assert summary["comparable_ci_quoted"] == 2 and summary["mismatch_ci_quoted"] == 1   # 5170 passed (mismatch), CI SUCCESS
    assert ev.evidence_cell(summary, stale=False, head_source="final") == "6 comparable, 5 match, 1 mismatch (n=10)"
    assert "stale body" in ev.evidence_cell(summary, stale=True, head_source="final")
    assert "stamped head" in ev.evidence_cell(summary, stale=False, head_source="stamped")
    assert ev.evidence_cell(ev.summarize([]), stale=False, head_source="final") == "no claims (n=0)"


def test_hc_evh_004_ci_green_claim_vs_check_conclusions():
    claim = [{"kind": "ci_success", "scope": "ci-quoted", "checks": []}]
    ok = {"checks": {"Backend Tests": "SUCCESS", "Docs": "SKIPPED"}}
    assert ev.compare(claim, ok)[0]["status"] == "match"
    bad = {"checks": {"Backend Tests": "SUCCESS", "Frontend Tests": "FAILURE"}}
    assert ev.compare(claim, bad)[0]["status"] == "mismatch"
    pending = {"checks": {"Backend Tests": "SUCCESS", "Frontend Tests": None}}
    assert ev.compare(claim, pending)[0]["status"] == "no-ci-data"
    assert ev.compare(claim, {"checks": {}})[0]["status"] == "no-ci-data"
    # a claim that names one check is judged on that check alone
    named = ev.parse_claims("Backend Tests SUCCESS on the head")
    assert named[0]["kind"] == "ci_success" and named[0]["checks"] == ["Backend Tests"]
    assert ev.compare(named, bad)[0]["status"] == "match"
    named_f = ev.parse_claims("Frontend Tests SUCCESS on the head")
    assert ev.compare(named_f, bad)[0]["status"] == "mismatch"


def test_hc_evh_005_stale_body_and_stamped_head():
    assert ev.is_stale("2026-11-12T10:00:00Z", "2026-11-12T10:05:00Z") is True    # edited before the last push
    assert ev.is_stale("2026-11-12T10:05:00Z", "2026-11-12T10:00:00Z") is False
    assert ev.is_stale("2026-11-12T10:00:00Z", None) is False
    assert ev.is_stale(None, "2026-11-12T10:00:00Z") is False
    assert ev.stamped_head(BODY) == "abc1234def"
    assert ev.stamped_head("no stamp") is None
    assert ev.stamped_head("Evidence head: not-a-sha") is None
    assert ev.choose_head(BODY, "f" * 40) == ("abc1234def", "stamped")
    assert ev.choose_head("nothing", "f" * 40) == ("f" * 40, "final")
    assert ev.same_sha("abc1234def", "abc1234def" + "0" * 30)
    assert not ev.same_sha("abc1234def", "bbb1234def")


def _evidence_runners(head="a1b2c3d4e5f6"):
    """Fake gh for the evidence stage only: PR graphql, run list, run view, job logs."""
    calls = []

    def runner(args):
        calls.append(args)
        if args[:2] == ["api", "graphql"]:
            return {"data": {"repository": {"pullRequest": {
                "body": BODY.replace("abc1234def", head),
                "createdAt": "2026-11-05T08:00:00Z",
                "lastEditedAt": "2026-11-05T09:00:00Z",
                "headRefOid": head,
                "commits": {"nodes": [{"commit": {"oid": head, "committedDate": "2026-11-05T08:30:00Z"}}]},
            }}}}
        if args[0] == "run" and args[1] == "list":
            return [{"databaseId": 77, "headSha": head, "conclusion": "success", "status": "completed",
                     "createdAt": "2026-11-05T08:31:00Z"}]
        if args[:2] == ["run", "view"]:
            return {"jobs": [
                {"name": "Backend Tests", "conclusion": "success", "status": "completed", "databaseId": 501},
                {"name": "Frontend Tests", "conclusion": "success", "status": "completed", "databaseId": 502},
            ]}
        raise AssertionError(f"unexpected gh call {args}")

    def text(args):
        calls.append(args)
        return BACKEND_LOG if args[-1].endswith("/501/logs") else FRONTEND_LOG

    return runner, text, calls


def _rec(number=101, branch="feat/a"):
    return {"number": number, "branch": branch, "merged": "2026-11-06T09:00:00Z", "first_ci": "green", "pushes": 0,
            "corrections": 0, "correction_classes": [], "cosign_heuristic": 0, "retitles": 0, "reverted": False,
            "truncated": False, "no_detail": False}


def test_hc_evh_006_scorecard_evidence_column_filled_with_counts_only():
    rec = _rec()
    runner, text, calls = _evidence_runners()
    hs.collect_evidence([rec], runner, text)
    e = rec["evidence"]
    assert e["comparable"] == 6 and e["match"] == 5 and e["mismatch"] == 1 and e["n"] == 10
    assert e["stale"] is False and e["head_source"] == "stamped"
    assert any(a[:2] == ["run", "view"] for a in calls)
    text_out = hs.render([rec], hs.parse_ts("2026-11-05"), hs.parse_ts("2026-11-12"), [])
    row = next(ln for ln in text_out.splitlines() if ln.startswith("| #101"))
    assert "6 comparable, 5 match, 1 mismatch (n=10)" in row
    assert "Evidence:" in text_out and "5164" not in text_out and "pyslot" not in text_out   # metadata only
    # a stale body is flagged
    stale_rec = _rec()

    def stale_runner(args):
        d = runner(args)
        if args[:2] == ["api", "graphql"]:
            d["data"]["repository"]["pullRequest"]["lastEditedAt"] = "2026-11-05T08:00:00Z"
        return d

    hs.collect_evidence([stale_rec], stale_runner, text)
    assert stale_rec["evidence"]["stale"] is True
    # a PR whose CI cannot be found keeps its claims but reports no CI data, never a false mismatch
    none_rec = _rec()

    def no_runs(args):
        return [] if args[:2] == ["run", "list"] else runner(args)

    hs.collect_evidence([none_rec], no_runs, text)
    assert none_rec["evidence"]["mismatch"] == 0 and none_rec["evidence"]["no_ci_data"] > 0
    # existing behaviour: no evidence key renders an empty cell (HC-HSC-007 keeps this)
    plain = hs.render([_rec(9)], hs.parse_ts("2026-11-05"), hs.parse_ts("2026-11-12"), [])
    assert next(ln for ln in plain.splitlines() if ln.startswith("| #9")).endswith("|  |")


def test_hc_evh_007_build_item_stamps_evidence_head_and_script_stays_pure():
    js = (REPO_ROOT / ".claude" / "workflows" / "build-item.js").read_text(encoding="utf-8")
    assert "Evidence head:" in js
    assert "git rev-parse HEAD" in js[js.index("Evidence head:") - 400: js.index("Evidence head:") + 400]
    src = (REPO_ROOT / "scripts" / "evidence_check.py").read_text(encoding="utf-8")
    imported = {n.names[0].name.split(".")[0] for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import)}
    imported |= {n.module.split(".")[0] for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom)}
    assert imported <= {"re", "datetime", "__future__"}                 # no subprocess, no network, no files
    # change_scope trap: no new script or test may name the build queue file
    queue = "queue" + ".md"
    for p in (REPO_ROOT / "scripts" / "evidence_check.py", Path(__file__)):
        assert queue not in p.read_text(encoding="utf-8"), p


RUN_URL = "https://github.com/o/r/actions/runs/123/artifacts/"


def _body(artifact=None, path=None, tail=""):
    lines = ["## What changed", "- a thing", "", "## Evidence bundle"]
    if artifact is not None:
        lines.append(f"- CI artifact: {artifact}")
    if path is not None:
        lines.append(f"- Committed path: {path}")
    return "\n".join(lines) + "\n" + tail


def test_hc_evh_008_bundle_section_parsed_by_name_link_and_path():
    got = ev.parse_bundle_section(_body("verify-bundle, other_bundle", "docs/evidence/AGU-X/"))
    assert got == {"artifacts": ["verify-bundle", "other_bundle"], "paths": ["docs/evidence/AGU-X/"]}
    # a link carries the artifact id; its label is not a name
    got = ev.parse_bundle_section(_body(f"[the bundle]({RUN_URL}4242)"))
    assert got["artifacts"] == [4242]
    # a bare URL, names in backticks, and a body with no such section
    assert ev.parse_bundle_section(_body(f"`b1`, {RUN_URL}7"))["artifacts"] == ["b1", 7]       # one entry per , or ;
    assert ev.parse_bundle_section(_body(f"b1; {RUN_URL}7"))["artifacts"] == ["b1", 7]
    assert ev.parse_bundle_section("## What changed\n- CI artifact: stray\n") == {"artifacts": [], "paths": []}
    # the section ends at the next heading; fields after it are not read
    tail = "## Checks skipped and why\n- CI artifact: not-this-one\n"
    assert ev.parse_bundle_section(_body("a1", None, tail))["artifacts"] == ["a1"]
    # a field line inside an HTML comment is not a claim
    assert ev.parse_bundle_section(_body(None, None, "<!--\n- CI artifact: ghost\n-->")) == {"artifacts": [], "paths": []}


def test_hc_evh_009_planted_violation_claimed_artifact_missing_from_ci():
    uploaded = [{"id": 1, "name": "other"}]
    by_name = ev.check_bundle_claim(_body("verify-bundle"), uploaded)
    assert by_name["status"] == "missing-artifact"
    by_id = ev.check_bundle_claim(_body(f"{RUN_URL}999"), uploaded)
    assert by_id["status"] == "missing-artifact"
    # a CI run that uploaded nothing is still data: the claim is missing, not unknown
    assert ev.check_bundle_claim(_body("verify-bundle"), [])["status"] == "missing-artifact"
    # one claimed, one present: the missing one alone is reported
    both = ev.check_bundle_claim(_body("other, verify-bundle"), uploaded)
    assert both["status"] == "missing-artifact" and len(both["findings"]) == 1 and "verify-bundle" in both["findings"][0]
    msg = by_name["findings"][0]
    assert "verify-bundle" in msg and "other" in msg                    # what is wrong, and what CI did upload
    for part in ("Why:", "Fix:", "Do not"):                             # agent-actionable: why, fix, what not to do
        assert part in msg, msg
    assert "upload" in msg and "delete the claim" in msg
    assert "999" in by_id["findings"][0]


def test_hc_evh_010_baseline_match_no_claim_and_no_ci_data():
    uploaded = [{"id": 5, "name": "verify-bundle"}, {"id": 6, "name": "trace"}]
    for body in (_body("verify-bundle"), _body(f"{RUN_URL}5"), _body(f"verify-bundle, {RUN_URL}6")):
        got = ev.check_bundle_claim(body, uploaded)
        assert got["status"] == "match" and got["findings"] == [], got
    # a name followed by a comment is still that name, not one claimed artifact per word
    for note in ("verify-bundle (uploaded by Frontend Tests)", "**verify-bundle** - uploaded by CI",
                 "`verify-bundle` \u2014 from the backend job"):
        got = ev.check_bundle_claim(_body(note), uploaded)
        assert got == {"status": "match", "findings": []}, (note, got)
    assert ev.parse_bundle_section(_body("verify-bundle (uploaded by Frontend Tests)"))["artifacts"] == ["verify-bundle"]
    # a free-text note is never read as one claimed artifact per word: it is "unreadable", with its own advice
    for note in ("verify-bundle from the frontend job", "verify-bundle; see the run", "verify-bundle, no other",
                 "uploaded by CI", "TBD"):
        got = ev.check_bundle_claim(_body(note), uploaded)
        assert got["status"] == "unreadable", (note, got)
        msg = got["findings"][0]
        for part in ("Why:", "Fix:", "Do not delete the claim", "(...)"):
            assert part in msg, (note, msg)
    assert ev.parse_bundle_section(_body("verify-bundle from the frontend job"))["artifacts"] == []
    assert ev.parse_bundle_section(_body("verify-bundle; see the run"))["artifacts"] == ["verify-bundle"]
    assert "see the run" in ev.check_bundle_claim(_body("verify-bundle; see the run"), uploaded)["findings"][0]
    # unreadable is reported even with no CI data; a missing claimed artifact outranks it and both are listed
    assert ev.check_bundle_claim(_body("uploaded by CI"), None)["status"] == "unreadable"
    both = ev.check_bundle_claim(_body("ghost; see the run"), uploaded)
    assert both["status"] == "missing-artifact" and len(both["findings"]) == 2
    assert ev.check_bundle_claim("no section at all", uploaded) == {"status": "no-claim", "findings": []}
    assert ev.check_bundle_claim("no section at all", None)["status"] == "no-claim"
    # no CI data is never a mismatch, but it still says what to do
    got = ev.check_bundle_claim(_body("verify-bundle"), None)
    assert got["status"] == "no-ci-data" and len(got["findings"]) == 1
    for part in ("Why:", "Fix:", "Do not"):
        assert part in got["findings"][0]


def test_hc_evh_011_placeholder_answers_are_no_claim():
    for answer in ("none", "None", "n/a", "N/A", "", "-", "<!-- name or link -->", "<artifact name or link>",
                   "<artifact name or link, or none>", "none <!-- no bundle for this row -->"):
        for uploaded in ([], [{"id": 1, "name": "x"}], None):
            got = ev.check_bundle_claim(_body(answer, answer), uploaded)
            assert got == {"status": "no-claim", "findings": []}, (answer, uploaded, got)
        assert ev.parse_bundle_section(_body(answer, answer)) == {"artifacts": [], "paths": []}, answer
    # an honest "no bundle" with a note or markup is still no claim (never a missing artifact)
    for answer in ("none (docs-only row)", "n/a (backend only)", "none \u2014 no frontend change", "**none**", "No bundle",
                   "`none`", "__none__", "N/A - backend only", "none, see the PR body", "n/a: backend only",
                   "_none_", "*none*", "_n/a_", "Nothing", "_none_ (docs-only row)"):
        for uploaded in ([], [{"id": 1, "name": "x"}], None):
            got = ev.check_bundle_claim(_body(answer, answer), uploaded)
            assert got == {"status": "no-claim", "findings": []}, (answer, uploaded, got)
        assert ev.parse_bundle_section(_body(answer, answer)) == {"artifacts": [], "paths": []}, answer


def test_hc_evh_015_markdown_around_a_real_claim_is_still_a_claim():
    uploaded = [{"id": 1, "name": "other"}]
    for line in ("- **CI artifact:** ghost", "- **CI artifact**: ghost", "* __CI artifact:__ ghost", "**CI artifact:** ghost"):
        body = "## Evidence bundle\n" + line + "\n"
        assert ev.parse_bundle_section(body)["artifacts"] == ["ghost"], line
        assert ev.check_bundle_claim(body, uploaded)["status"] == "missing-artifact", line
    # an autolink is a link, not template text
    auto = _body(f"<{RUN_URL}5>")
    assert ev.parse_bundle_section(auto)["artifacts"] == [5]
    assert ev.check_bundle_claim(auto, uploaded)["status"] == "missing-artifact"
    assert ev.check_bundle_claim(auto, [{"id": 5, "name": "x"}])["status"] == "match"
    # but <...> template text is still a placeholder
    assert ev.parse_bundle_section(_body("<artifact name or link>")) == {"artifacts": [], "paths": []}


def test_hc_evh_016_only_real_headings_end_the_section_and_fences_are_skipped():
    # '#123' is not a heading: it does not end the section
    body = "## Evidence bundle\nSee #123 for context\n- CI artifact: ghost\n"
    assert ev.parse_bundle_section(body)["artifacts"] == ["ghost"]
    # a fenced comment line starting with '#' does not end the section either
    body = "## Evidence bundle\n```\n# a comment\n```\n- CI artifact: ghost\n"
    assert ev.parse_bundle_section(body)["artifacts"] == ["ghost"]
    # a fenced example of the section is not the real section
    fenced = "## What changed\n```\n## Evidence bundle\n- CI artifact: ghost\n```\n"
    assert ev.parse_bundle_section(fenced) == {"artifacts": [], "paths": []}
    assert ev.check_bundle_claim(fenced, [])["status"] == "no-claim"
    # a field line inside a fence in the real section is not a claim; one after the fence is
    body = "## Evidence bundle\n~~~\n- CI artifact: example\n~~~\n- CI artifact: real\n"
    assert ev.parse_bundle_section(body)["artifacts"] == ["real"]
    # a heading with a row id, closing hashes or a number still opens the section; a longer word does not
    for heading in ("## Evidence bundle (AGU-X)", "## Evidence bundle ##", "## 4. Evidence bundle", "### 4) Evidence bundle",
                    "## evidence bundle (AGU-X) ##"):
        body = heading + "\n- CI artifact: ghost\n"
        assert ev.parse_bundle_section(body)["artifacts"] == ["ghost"], heading
        assert ev.check_bundle_claim(body, [])["status"] == "missing-artifact", heading
    assert ev.parse_bundle_section("## Evidence bundles\n- CI artifact: ghost\n")["artifacts"] == []
    # a real heading still ends the section
    assert ev.parse_bundle_section("## Evidence bundle\n## Next\n- CI artifact: x\n")["artifacts"] == []


def test_hc_evh_017_api_artifact_url_gives_the_id_and_free_text_is_never_a_name():
    api = "https://api.github.com/repos/o/r/actions/artifacts/"
    uploaded = [{"id": 5, "name": "verify-bundle"}]
    for url in (f"{api}5", f"{api}5/zip", f"[bundle]({api}5/zip)", f"<{api}5>"):
        got = ev.parse_bundle_section(_body(url))
        assert got["artifacts"] == [5], (url, got)
        assert ev.check_bundle_claim(_body(url), uploaded) == {"status": "match", "findings": []}, url
    got = ev.check_bundle_claim(_body(f"{api}9/zip"), uploaded)
    assert got["status"] == "missing-artifact" and "id 9" in got["findings"][0] and "/zip" not in got["findings"][0]
    # only an artifact URL or a plain name can be claimed: other shapes are dropped, never reported as missing
    assert ev.parse_bundle_section(_body("https://example.com/x/y"))["artifacts"] == []
    assert ev.parse_bundle_section(_body("verify-bundle, https://example.com/x/y"))["artifacts"] == ["verify-bundle"]
    # ... but they are reported as unreadable, never silently dropped and never as a missing artifact
    for text in ("https://example.com/x/y", "verify-bundle, https://example.com/x/y", "verify-bundle from the frontend job",
                 "verify-bundle, see the run", "verify-bundle; no other"):
        got = ev.check_bundle_claim(_body(text), uploaded)
        assert got["status"] == "unreadable" and len(got["findings"]) == 1, (text, got)
        assert "missing" not in got["findings"][0].split("Why:")[0], got


TEMPLATE = REPO_ROOT / ".github" / "pull_request_template.md"
TEMPLATE_HEADINGS = [
    "Row id",
    "What changed",
    "Test-first evidence",
    "Real summary lines and collected-count delta",
    "New checks: planted violation and baseline",
    "Baseline delta",
    "Evidence bundle",
    "Ask-first files touched",
    "Checks skipped and why",
]


def test_hc_evh_012_pr_template_has_every_section_and_unfilled_is_no_claim():
    text = TEMPLATE.read_text(encoding="utf-8")
    headings = [ln[3:].strip() for ln in text.splitlines() if ln.startswith("## ")]
    assert headings == TEMPLATE_HEADINGS                                 # all sections, in this order
    # the template as shipped claims nothing, whatever CI uploaded
    assert ev.parse_bundle_section(text) == {"artifacts": [], "paths": []}
    for uploaded in (None, [], [{"id": 1, "name": "x"}]):
        assert ev.check_bundle_claim(text, uploaded) == {"status": "no-claim", "findings": []}
    # the optional stamp line is there and unfilled does not stamp; a filled one does
    assert "Evidence head:" in text and ev.stamped_head(text) is None
    assert ev.stamped_head(text.replace("Evidence head: <", "Evidence head: abc1234def <")) == "abc1234def"


def test_hc_evh_013_pr_template_field_names_are_what_the_parser_reads():
    text = TEMPLATE.read_text(encoding="utf-8")
    lines = text.splitlines()
    art = [i for i, ln in enumerate(lines) if ln.lstrip("-* ").startswith("CI artifact:")]
    pth = [i for i, ln in enumerate(lines) if ln.lstrip("-* ").startswith("Committed path:")]
    assert len(art) == 1 and len(pth) == 1
    lines[art[0]] = f"- CI artifact: {RUN_URL}42"
    lines[pth[0]] = "- Committed path: docs/evidence/AGU-X/"
    filled = "\n".join(lines)
    assert ev.parse_bundle_section(filled) == {"artifacts": [42], "paths": ["docs/evidence/AGU-X/"]}
    assert ev.check_bundle_claim(filled, [{"id": 41, "name": "x"}])["status"] == "missing-artifact"
    assert ev.check_bundle_claim(filled, [{"id": 42, "name": "x"}])["status"] == "match"


def test_hc_evh_014_pr_template_names_no_md_path():
    # change_scope trap: a tracked file under .github/ that names a docs path as a literal substring makes every
    # PR touching that path non-skippable. The template names the evidence folder only.
    text = TEMPLATE.read_text(encoding="utf-8")
    assert not re.search(r"\.md\b", text, re.I), re.findall(r"\S*\.md\b", text, re.I)
    assert "docs/evidence/<ROW-ID>/" in text
