"""HC-USAGE-001..: numbers-only usage ledger built from Claude Code transcripts (ORCH-USAGE-LEDGER).

scripts/usage_ledger.py is loaded by path. Every transcript under fixtures/usage_ledger/ is synthetic; the
token, cost and PR figures asserted below were worked out by hand from those files (see the comments).
Each fixture message, prompt, tool input and tool result carries the canary CANARY-SECRET-7f3a, so the
privacy test can see any leak into the ledger, the report or the statusline.
What this cannot see: the shape of transcripts written by a Claude Code version newer than the fixtures
(the real-data run in the PR body is the only check of that), and whether the audit's regexes classify every
real command the way a person would.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
FIX = Path(__file__).parent / "fixtures" / "usage_ledger" / "projects"
HOSTILE = Path(__file__).parent / "fixtures" / "usage_ledger" / "hostile"
CANARY = "CANARY-SECRET-7f3a"
SESSION = "11111111-aaaa-4bbb-8ccc-000000000001"
NOW = "2026-12-08T12:00:00Z"


def _sid(i):
    """A well-formed session id; the ledger skips session files whose names are not UUIDs."""
    return f"aaaaaaaa-0000-4000-8000-{i:012d}"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


ul = _load("usage_ledger")


def _read(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()]


@pytest.fixture()
def ingested(tmp_path):
    ledger = tmp_path / "ledger.jsonl"
    summary = ul.ingest(FIX, ledger)
    rows = {r["agent_id"]: r for r in _read(ledger)}
    return ledger, summary, rows


# ---- parsing: tokens, cost, turns ----------------------------------------------------------------

def test_hc_usage_001_main_transcript_token_sums_are_exact(ingested):
    # Six API messages, each streamed once per content block (the first copy has a partial output count),
    # so the sums take the max of each field per message id. A <synthetic> message and a message with no id
    # sit in the file with large counts and must not be counted.
    # input 100+10+5+1+0+10, cache read 1000+3000+3000+3000+250000+5000,
    # cache write 2000+0+500+0+100+60000, output 50+20+100+10+200+30.
    _, _, rows = ingested
    m = rows[f"main-{SESSION}"]
    assert m["session_id"] == SESSION
    assert m["input_tokens"] == 126
    assert m["cache_read_tokens"] == 265000
    assert m["cache_write_tokens"] == 62600
    assert m["output_tokens"] == 410
    assert m["turns"] == 6
    assert m["model"] == "claude-opus-5-5"
    assert m["first_ts"] == "2026-12-01T10:00:00Z"
    assert m["last_ts"] == "2026-12-01T11:30:30Z"
    assert m["wall_s"] == 5430
    assert m["effort"] is None


def test_hc_usage_002_cost_uses_audit_price_table(ingested):
    # Opus 5.5 main session (1-hour cache write = 2x input): 126*4 + 410*20 + 265000*0.20 + 62600*4*2 = 562504 microdollars.
    # Sonnet 5.5 subagent (5-minute write = 1.25x): 58*2 + 200*10 + 20200*0.10 + 10200*2*1.25 = 29636 microdollars.
    # Haiku 5.5 subagent, prompt under 100k: 1000*0.10 + 100*0.50 = 150 microdollars.
    _, _, rows = ingested
    assert rows[f"main-{SESSION}"]["est_cost_usd"] == pytest.approx(0.562504, abs=1e-9)
    assert rows["a0b1"]["est_cost_usd"] == pytest.approx(0.029636, abs=1e-9)
    assert rows["a0c2"]["est_cost_usd"] == pytest.approx(0.00015, abs=1e-9)


def test_hc_usage_003_subagent_meta_effort_and_nested_workflow_agents(ingested):
    _, summary, rows = ingested
    s = rows["a0b1"]
    assert s["role"] == "general-purpose"
    assert "description" not in s  # the spawning model writes descriptions: never stored
    assert s["model"] == "claude-sonnet-5-5"
    assert s["effort"] == "high"
    assert (s["input_tokens"], s["cache_read_tokens"], s["cache_write_tokens"], s["output_tokens"]) == (58, 20200, 10200, 200)
    assert s["turns"] == 3
    assert s["wall_s"] == 370  # 08:59:50 -> 09:06:00
    # agent under subagents/workflows/wf_*/ is found; journal.jsonl and the usage-less session are not agents
    assert rows["a0c2"]["role"] is None
    assert rows[f"main-{SESSION}"]["role"] == "main"
    assert rows["a0c2"]["turns"] == 1
    assert set(rows) == {f"main-{SESSION}", "a0b1", "a0c2"}
    assert summary["agents"] == 3 and summary["appended"] == 3 and summary["skipped"] == 0
    assert summary["total_tokens"] == 328136 + 30658 + 1100


def test_hc_usage_004_tool_calls_counted_by_name_once_per_tool_use(ingested):
    # Main: Bash in m1, m2, m3, m6; Read in m3, m4. Subagent: Bash in s1 and s2.
    _, _, rows = ingested
    assert rows[f"main-{SESSION}"]["tool_calls"] == {"Bash": 4, "Read": 2}
    assert rows["a0b1"]["tool_calls"] == {"Bash": 2}
    assert rows["a0c2"]["tool_calls"] == {}


# ---- wait turns -----------------------------------------------------------------------------------

def test_hc_usage_005_wait_turns_follow_the_audit_classifier(ingested):
    # m1 `gh pr view 101 --json state` is a peek, m2 is an `until ... do sleep` loop: both are wait/peek-only turns.
    # m3 mixes a merge (work) with a doc read, m6 comments on a PR (work), m4 is a doc lookup, m5 has no tool.
    _, _, rows = ingested
    m = rows[f"main-{SESSION}"]
    assert m["wait_turns"] == 2
    assert m["waste"]["wait"] == {"turns": 2, "tokens": 6180, "usd": pytest.approx(0.01864, abs=1e-9)}
    assert rows["a0b1"]["wait_turns"] == 1  # `gh pr checks 201`; `pytest -q` is work


@pytest.mark.parametrize(
    "cmd, kind",
    [
        ("gh pr checks 12", "peek"),
        ("tail -5 /tmp/x/run.log", "peek"),
        ("timeout 260 bash -c 'until grep -q ^EXIT= f; do sleep 5; done'", "wait"),
        ("gh run watch 99", "wait"),
        ("pytest -q && gh pr checks 12", "work"),
        ("git commit -m x", "work"),
        ("", "work"),
    ],
)
def test_hc_usage_006_bash_kind_matches_audit_definitions(cmd, kind):
    assert ul.bash_kind(cmd) == kind


def test_hc_usage_007_other_waste_fields_hand_computed(ingested):
    _, _, rows = ingested
    w = rows[f"main-{SESSION}"]["waste"]
    # m5 is the only turn with a prompt over 200k (0 + 250000 + 100 = 250100): tokens add its 200 output.
    assert w["big_ctx"] == {"turns": 1, "tokens": 250300, "usd": pytest.approx(0.0548, abs=1e-9)}
    # m6 re-writes 60000 of a 65010 prompt (>= 60%, >= 30k): extra over a cache hit = 60000 * (4*2 - 0.20) microdollars.
    assert w["cache_rewrite"] == {"turns": 1, "tokens": 60000, "usd": pytest.approx(0.468, abs=1e-9)}
    # m4 only reads queue.md (a harness document).
    assert w["lookup"] == {"turns": 1, "tokens": 3011, "usd": pytest.approx(0.000804, abs=1e-9)}
    assert rows[f"main-{SESSION}"]["max_prompt_tokens"] == 250100


# ---- PR numbers -----------------------------------------------------------------------------------

def test_hc_usage_008_pr_numbers_come_from_tool_arguments_as_ints(ingested):
    # main: `gh pr view 101`, `gh pr merge 102`, `/pull/103`, `gh pr comment 104 ... #105`; subagent: `gh pr checks 201`.
    _, _, rows = ingested
    assert rows[f"main-{SESSION}"]["prs"] == [101, 102, 103, 104, 105]
    assert rows["a0b1"]["prs"] == [201]
    assert rows["a0c2"]["prs"] == []


@pytest.mark.parametrize(
    "cmd, prs",
    [
        ("gh pr view 7 --json state", [7]),
        ("gh pr merge 8 --squash", [8]),
        ("echo https://github.com/o/r/pull/9", [9]),
        ("gh pr comment 10 --body 'see #11'", [10, 11]),
        ("echo issue #12", []),  # a bare #N outside a gh command is not a PR reference
        ("ls /tmp/pull-requests/13", []),
    ],
)
def test_hc_usage_009_pr_regexes(cmd, prs):
    assert ul.prs_in_command(cmd) == prs


# ---- idempotency ----------------------------------------------------------------------------------

def test_hc_usage_010_second_run_appends_nothing(tmp_path):
    ledger = tmp_path / "l.jsonl"
    first = ul.ingest(FIX, ledger)
    before = ledger.read_text()
    second = ul.ingest(FIX, ledger)
    assert first["appended"] == 3
    assert second["appended"] == 0 and second["skipped"] == 3
    assert ledger.read_text() == before
    assert len(before.splitlines()) == 3


def test_hc_usage_011_grown_transcript_appends_a_new_snapshot_and_report_uses_latest(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    f = proj / f"{_sid(1)}.jsonl"
    rec = lambda ts, mid, inp: json.dumps(  # noqa: E731
        {"type": "assistant", "timestamp": ts, "message": {"id": mid, "model": "claude-opus-5-5",
         "content": [], "usage": {"input_tokens": inp, "output_tokens": 0}}}) + "\n"
    f.write_text(rec("2026-12-07T10:00:00Z", "a", 1000))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    with f.open("a") as fh:
        fh.write(rec("2026-12-07T11:00:00Z", "b", 500))
    again = ul.ingest(proj, ledger)
    assert again["appended"] == 1
    assert len(_read(ledger)) == 2
    rep = ul.build_report(ledger, NOW)
    assert rep["this_week"]["tokens"] == 1500  # the latest snapshot only, not 1000 + 1500


def test_hc_usage_012_dry_run_writes_nothing(tmp_path):
    ledger = tmp_path / "l.jsonl"
    summary = ul.ingest(FIX, ledger, dry_run=True)
    assert summary["appended"] == 3 and summary["total_tokens"] == 328136 + 30658 + 1100
    assert not ledger.exists()


def test_hc_usage_013_descriptions_are_never_stored_and_the_option_is_gone(tmp_path):
    proj = tmp_path / "proj"
    (proj / SESSION / "subagents").mkdir(parents=True)
    (proj / SESSION / "subagents" / "agent-a9.jsonl").write_text(json.dumps(
        {"type": "assistant", "timestamp": "2026-12-07T10:00:00Z", "message": {"id": "a", "model": "claude-opus-5-5",
         "content": [], "usage": {"input_tokens": 1, "output_tokens": 1}}}) + "\n")
    (proj / SESSION / "subagents" / "agent-a9.meta.json").write_text(json.dumps({"description": CANARY + " " + "x" * 200}))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    assert "description" not in _read(ledger)[0] and CANARY not in ledger.read_text()
    with pytest.raises(SystemExit):
        ul.main(["--projects-dir", str(proj), "--ledger", str(tmp_path / "l2.jsonl"), "--with-descriptions"])


# ---- report ---------------------------------------------------------------------------------------

def _line(agent_id, last_ts, tokens, cost, turns, wait, prs, waste=None):
    return {
        "session_id": "s", "agent_id": agent_id, "role": None, "model": "claude-opus-5-5", "effort": None,
        "input_tokens": tokens, "cache_read_tokens": 0, "cache_write_tokens": 0, "output_tokens": 0,
        "est_cost_usd": cost, "turns": turns, "tool_calls": {}, "wait_turns": wait, "wall_s": 0,
        "first_ts": last_ts, "last_ts": last_ts, "prs": prs, "max_prompt_tokens": 0, "waste": waste or {},
    }


def _w(turns, tokens, usd):
    return {"turns": turns, "tokens": tokens, "usd": usd}


def _write_ledger(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


@pytest.fixture()
def report_ledger(tmp_path):
    # NOW is 2026-12-08T12:00Z: this week is (12-01T12:00, 12-08T12:00], the previous four weeks (11-03T12:00, 12-01T12:00].
    rows = [
        _line("A", "2026-12-06T00:00:00Z", 400_000, 0.80, 40, 4, [1]),  # superseded snapshot of A: must be ignored
        _line("A", "2026-12-07T00:00:00Z", 1_000_000, 2.00, 100, 10, [1, 2],
              {"wait": _w(10, 100_000, 0.20), "big_ctx": _w(5, 400_000, 0.80),
               "cache_rewrite": _w(1, 50_000, 0.40), "lookup": _w(2, 20_000, 0.04)}),
        _line("B", "2026-12-05T00:00:00Z", 500_000, 1.00, 50, 0, [2, 3], {"big_ctx": _w(2, 200_000, 0.40)}),
        _line("C", "2026-11-20T00:00:00Z", 3_000_000, 6.00, 200, 40, [10],
              {"wait": _w(40, 600_000, 1.20), "cache_rewrite": _w(3, 150_000, 1.00), "lookup": _w(4, 40_000, 0.10)}),
        _line("D", "2026-11-10T00:00:00Z", 1_000_000, 2.00, 100, 10, [11, 12], {"wait": _w(10, 100_000, 0.20)}),
        _line("E", "2026-10-01T00:00:00Z", 9_000_000, 99.0, 900, 900, [99], {"wait": _w(900, 9_000_000, 99.0)}),
    ]
    p = tmp_path / "ledger.jsonl"
    _write_ledger(p, rows)
    return p


def test_hc_usage_014_report_numbers_derived_merged_prs(report_ledger):
    # This week: A (1,000,000) + B (500,000) = 1,500,000 tokens, $3.00, 150 turns, 10 wait turns -> 6.67%.
    #   PRs present: {1, 2, 3} -> 3, so 500,000 tokens and $1.00 per PR.
    # Previous 4 weeks: C + D = 4,000,000 tokens, $8.00, 300 turns, 50 wait turns -> 16.67%.
    #   PRs present: {10, 11, 12} -> 3, so 1,333,333 tokens and $2.67 per PR. E is older than 35 days.
    rep = ul.build_report(report_ledger, NOW)
    tw, pv = rep["this_week"], rep["previous_4_weeks"]
    assert (tw["agents"], tw["tokens"], tw["cost_usd"], tw["turns"], tw["wait_turns"]) == (2, 1_500_000, pytest.approx(3.0), 150, 10)
    assert tw["wait_share"] == pytest.approx(10 / 150)
    assert (tw["prs"], tw["tokens_per_pr"], tw["cost_per_pr"]) == (3, 500_000, pytest.approx(1.0))
    assert (pv["agents"], pv["tokens"], pv["cost_usd"], pv["turns"], pv["wait_turns"]) == (2, 4_000_000, pytest.approx(8.0), 300, 50)
    assert pv["wait_share"] == pytest.approx(50 / 300)
    assert (pv["prs"], pv["tokens_per_pr"], pv["cost_per_pr"]) == (3, 1_333_333, pytest.approx(8 / 3))
    assert rep["pr_source"] == "derived from PR numbers present in the ledger" and rep["pr_label"] == "PRs touched"


def test_hc_usage_015_report_with_merged_prs_file(report_ledger, tmp_path):
    # Merged set {1, 3, 10, 500}: this week 1 and 3 are present (PR 500 appears nowhere) -> 2 PRs, 750,000 tokens each.
    # Previous four weeks: only 10 -> 1 PR, 4,000,000 tokens, $8.00.
    mf = tmp_path / "merged.json"
    mf.write_text(json.dumps([1, 3, 10, 500]))
    rep = ul.build_report(report_ledger, NOW, merged_prs=ul.load_merged_prs(mf))
    assert (rep["this_week"]["prs"], rep["this_week"]["tokens_per_pr"]) == (2, 750_000)
    assert (rep["previous_4_weeks"]["prs"], rep["previous_4_weeks"]["tokens_per_pr"]) == (1, 4_000_000)
    assert rep["previous_4_weeks"]["cost_per_pr"] == pytest.approx(8.0)
    assert rep["pr_source"] == "merged-prs file" and rep["pr_label"] == "merged PRs"


def test_hc_usage_016_top_waste_patterns_ordered_by_cost(report_ledger):
    # Over the five-week window (A, B, C, D; E and the old A snapshot are out):
    #   long-running agents (non-main, >= 60 turns): A, C, D = 3 agents, 5,000,000 tokens, $10.00
    #   wait/peek-only turns: 10+40+10 = 60 turns, 800,000 tokens, $1.60
    #   cache rewrites: 1+3 = 4, 200,000 tokens, $1.40
    #   large-context turns: 5+2 = 7, 600,000 tokens, $1.20
    #   harness lookup turns: 2+4 = 6, 60,000 tokens, $0.14
    rep = ul.build_report(report_ledger, NOW)
    got = [(p["pattern"], p["count"], p["tokens"], round(p["usd"], 6)) for p in rep["waste"]]
    assert got == [
        ("long_running_agents", 3, 5_000_000, 10.0),
        ("wait_peek_turns", 60, 800_000, 1.6),
        ("cache_rewrites", 4, 200_000, 1.4),
        ("large_context_turns", 7, 600_000, 1.2),
        ("harness_lookup_turns", 6, 60_000, 0.14),
    ]
    assert {p["pattern"]: p["definition"] for p in rep["waste"]}["large_context_turns"] == (
        "turns with a prompt over 200k tokens (adapted from audit W1)"
    )


def test_hc_usage_017_report_text_is_deterministic(report_ledger):
    a = ul.format_report(ul.build_report(report_ledger, NOW))
    b = ul.format_report(ul.build_report(report_ledger, NOW))
    assert a == b
    assert "this week" in a and "previous 4 weeks" in a
    assert a.index("long_running_agents") < a.index("wait_peek_turns") < a.index("harness_lookup_turns")
    assert "500000" in a and "6.7%" in a and "16.7%" in a
    assert "PRs touched" in a and "merged" not in a  # no merged-PR list was given, so nothing may say "merged"


def test_hc_usage_018_report_on_empty_or_missing_ledger(tmp_path):
    rep = ul.build_report(tmp_path / "none.jsonl", NOW)
    assert rep["this_week"]["tokens"] == 0 and rep["this_week"]["tokens_per_pr"] is None
    assert rep["waste"] == [] or all(p["count"] == 0 for p in rep["waste"])
    assert "n/a" in ul.format_report(rep)


# ---- statusline -----------------------------------------------------------------------------------

def test_hc_usage_019_statusline_format(report_ledger):
    # Add one agent that finished today: 200,000 tokens, $0.50. Today = 2026-12-08 (UTC).
    # tokens per merged PR over the last 7 days = (1,500,000 + 200,000) / 3 PRs = 566,667 -> "566.7k".
    rows = _read(report_ledger) + [_line("T", "2026-12-08T08:00:00Z", 200_000, 0.50, 10, 0, [])]
    _write_ledger(report_ledger, rows)
    assert ul.statusline(report_ledger, NOW) == "usage: today 200.0k tok $0.50 | 566.7k tok per PR touched (7d)"


def test_hc_usage_020_statusline_without_prs_or_ledger(tmp_path):
    assert ul.statusline(tmp_path / "none.jsonl", NOW) == "usage: today 0 tok $0.00 | n/a tok per PR touched (7d)"


# ---- privacy --------------------------------------------------------------------------------------

def test_hc_usage_021_canary_never_reaches_ledger_report_statusline_or_stderr(tmp_path, capsys):
    # FIX has the canary in messages, prompts, tool inputs and results; HOSTILE also has it in model, effort,
    # tool name, and the meta agentType, description, model and effort fields (values the allow-lists reject).
    ledger = tmp_path / "l.jsonl"
    seen_out = seen_err = ""
    for proj in (FIX, HOSTILE):
        assert ul.main(["--projects-dir", str(proj), "--ledger", str(ledger)]) == 0
        assert ul.main(["--projects-dir", str(proj), "--ledger", str(tmp_path / "d.jsonl"), "--dry-run"]) == 0
        cap = capsys.readouterr()
        seen_out += cap.out
        seen_err += cap.err
    for argv in (["--report", "--now", "2026-12-08T00:00:00Z"], ["--statusline", "--now", "2026-12-02T12:00:00Z"]):
        assert ul.main(["--ledger", str(ledger)] + argv) == 0
        cap = capsys.readouterr()
        seen_out += cap.out
        seen_err += cap.err
    text = ledger.read_text()
    assert text.strip() and "a0b1" in text and "ae1" in text
    for blob in (text, seen_out, seen_err):
        assert CANARY not in blob
        assert "subagent brief" not in blob and "thinking aloud" not in blob and "prompt text" not in blob


def test_hc_usage_022_ledger_lines_hold_only_whitelisted_numeric_fields(ingested):
    ledger, _, _ = ingested
    allowed = {
        "session_id", "agent_id", "role", "model", "effort", "input_tokens", "cache_read_tokens",
        "cache_write_tokens", "output_tokens", "est_cost_usd", "turns", "tool_calls", "wait_turns", "wall_s",
        "first_ts", "last_ts", "prs", "max_prompt_tokens", "waste", "days",
    }
    for row in _read(ledger):
        assert set(row) == allowed
        assert all(isinstance(p, int) for p in row["prs"])
        assert all(isinstance(k, str) and isinstance(v, int) for k, v in row["tool_calls"].items())


def test_hc_usage_023_default_ledger_path_is_outside_the_repo():
    assert ul.DEFAULT_LEDGER.name == "ledger.jsonl"
    assert REPO_ROOT not in ul.DEFAULT_LEDGER.parents


# ---- untrusted fields -----------------------------------------------------------------------------

def test_hc_usage_024_untrusted_model_effort_tool_and_role_fall_back_to_other(tmp_path):
    # Hostile main session: a model with a space, a dict model, a bare-canary model, a string and a dict effort,
    # a tool named with a space, with an int, and with the bare canary. Hostile subagent: no model or effort on its lines, junk in meta.
    ledger = tmp_path / "l.jsonl"
    ul.ingest(HOSTILE, ledger)
    rows = {r["agent_id"]: r for r in _read(ledger)}
    m = rows["main-33333333-cccc-4ddd-8eee-000000000003"]
    assert (m["model"], m["effort"]) == ("other", "other")
    assert m["tool_calls"] == {"other": 3}
    assert m["est_cost_usd"] == 0.0 and m["turns"] == 3 and m["input_tokens"] == 60
    s = rows["ae1"]
    assert (s["model"], s["effort"], s["role"]) == ("other", "other", "other")
    assert "description" not in s


@pytest.mark.parametrize("raw, want", [
    ("claude-opus-5-5", "claude-opus-5-5"), ("claude-opus-5-5[1m]", "claude-opus-5-5"),
    ("claude-future-model-9.1", "other"), ("claude-hunter2-password-0123abcd", "other"),
    ("a b", "other"), ("x" * 65, "other"), ({"a": 1}, "other"), (7, "other"), (None, None),
    ("CANARY-SECRET-7f3a", "other"), ("claude-CANARY-SECRET-7f3a", "other"), ("claude-x[a b]", "other"),
])
def test_hc_usage_025_model_allow_list(raw, want):
    assert ul.clean_model(raw) == want


@pytest.mark.parametrize("raw, want", [("low", "low"), ("xhigh", "xhigh"), ("MAX", "other"), ({"a": 1}, "other"), (None, None)])
def test_hc_usage_026_effort_allow_list(raw, want):
    assert ul.clean_effort(raw) == want


@pytest.mark.parametrize("raw, want", [
    ("general-purpose", "general-purpose"), ("Explore", "Explore"), ("codex:codex-rescue", "codex:codex-rescue"),
    ("windows-bootstrap-engineer", "windows-bootstrap-engineer"), ("workflow-subagent", "workflow-subagent"),
    ("CANARY-SECRET-7f3a", "other"), ("general-purpose x", "other"), ({"a": 1}, "other"), (None, None),
])
def test_hc_usage_037_role_allow_list(raw, want):
    assert ul.clean_role(raw) == want


@pytest.mark.parametrize("raw, want", [
    ("Bash", "Bash"), ("SubagentHandback", "SubagentHandback"), ("mcp__claude-artifacts__get_artifact", "mcp"),
    ("CANARY-SECRET-7f3a", "other"), ("mcp__x", "other"), ("mcp__" + "a" * 41 + "__b", "other"), (123, "other"), (None, "other"),
    ("mcp__Patient_JaneDoe__chartnote", "mcp"),
])
def test_hc_usage_038_tool_allow_list(raw, want):
    assert ul.clean_tool(raw) == want


def test_hc_usage_027_cost_of_non_string_model_is_zero_not_a_crash():
    assert ul.cost_usd({"x": 1}, 10, 10, 10, 10, False) == 0.0


def _usage_line(model="claude-opus-5-5", tools=None):
    return json.dumps({"type": "assistant", "timestamp": "2026-12-07T10:00:00Z", "message": {
        "id": "m1", "model": model, "content": [{"type": "tool_use", "id": f"t{i}", "name": n, "input": {}} for i, n in enumerate(tools or [])],
        "usage": {"input_tokens": 1, "output_tokens": 1}}}) + "\n"


def test_hc_usage_040_session_and_agent_ids_from_file_names_are_kept_only_when_well_formed(tmp_path):
    proj = tmp_path / "proj"
    (proj / "my-private-note" / "subagents").mkdir(parents=True)
    (proj / "my-private-note.jsonl").write_text(_usage_line())
    (proj / "my-private-note" / "subagents" / "agent-aok1.jsonl").write_text(_usage_line())
    (proj / SESSION / "subagents").mkdir(parents=True)
    (proj / f"{SESSION}.jsonl").write_text(_usage_line())
    for name in ("agent-secretname", "agent-a0b1-secret", "agent-AEF", "agent-a" + "0" * 33, "notanagent"):
        (proj / SESSION / "subagents" / f"{name}.jsonl").write_text(_usage_line())
    (proj / SESSION / "subagents" / "agent-a0b1.jsonl").write_text(_usage_line())
    ledger = tmp_path / "l.jsonl"
    summary = ul.ingest(proj, ledger)
    rows = _read(ledger)
    assert sorted((r["session_id"], r["agent_id"]) for r in rows) == [(SESSION, "a0b1"), (SESSION, f"main-{SESSION}")]
    assert summary["appended"] == 2
    text = ledger.read_text()
    for leak in ("my-private-note", "secretname", "aok1", "notanagent", "agent-AEF"):
        assert leak not in text


def test_hc_usage_041_model_and_mcp_tool_names_with_secrets_are_not_stored(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / f"{SESSION}.jsonl").write_text(
        _usage_line("claude-hunter2-password-0123abcd", ["mcp__Patient_JaneDoe__chartnote", "Bash"]))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    row = _read(ledger)[0]
    assert row["model"] == "other" and row["tool_calls"] == {"mcp": 1, "Bash": 1}
    text = ledger.read_text()
    for leak in ("hunter2", "JaneDoe", "Patient_", "chartnote"):
        assert leak not in text


def test_hc_usage_042_meta_model_with_a_secret_is_not_stored(tmp_path):
    proj = tmp_path / "proj"
    (proj / SESSION / "subagents").mkdir(parents=True)
    line = json.loads(_usage_line())
    del line["message"]["model"]
    (proj / SESSION / "subagents" / "agent-a1.jsonl").write_text(json.dumps(line) + "\n")
    (proj / SESSION / "subagents" / "agent-a1.meta.json").write_text(json.dumps({"model": "claude-hunter2-password-0123abcd"}))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    assert _read(ledger)[0]["model"] == "other" and "hunter2" not in ledger.read_text()


# ---- per-day buckets and windows -------------------------------------------------------------------

def _msg(ts, mid, inp, cc=0, cr=0, tools=None, model="claude-opus-5-5"):
    return json.dumps({"type": "assistant", "timestamp": ts, "message": {
        "id": mid, "model": model, "content": tools or [],
        "usage": {"input_tokens": inp, "cache_read_input_tokens": cr, "cache_creation_input_tokens": cc, "output_tokens": 0}}}) + "\n"


def test_hc_usage_028_multi_day_session_is_split_by_message_day(tmp_path):
    # One main session with a message on 2026-11-20 (1000 tokens) and one on 2026-12-07 (500 tokens).
    # At 2026-12-08 the first is in the previous four weeks and the second is this week; today (12-08) is empty.
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / f"{_sid(1)}.jsonl").write_text(_msg("2026-11-20T10:00:00Z", "a", 1000) + _msg("2026-12-07T10:00:00Z", "b", 500))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    row = _read(ledger)[0]
    assert set(row["days"]) == {"2026-11-20", "2026-12-07"}
    assert row["days"]["2026-11-20"]["tokens"] == 1000 and row["days"]["2026-12-07"]["turns"] == 1
    rep = ul.build_report(ledger, NOW)
    assert rep["this_week"]["tokens"] == 500 and rep["this_week"]["turns"] == 1
    assert rep["previous_4_weeks"]["tokens"] == 1000
    assert ul.statusline(ledger, NOW).startswith("usage: today 0 tok $0.00")
    assert ul.statusline(ledger, "2026-12-07T23:00:00Z").startswith("usage: today 500 tok $")


def test_hc_usage_029_window_edges_use_whole_utc_days(tmp_path):
    # NOW = 2026-12-08T12:00Z. This week = days 12-02..12-08; previous four weeks = 11-04..12-01.
    # 12-01 is the last previous-window day, 12-02 the first this-week day, 11-03 is out, 12-09 is the future.
    proj = tmp_path / "proj"
    proj.mkdir()
    days = ["2026-11-03", "2026-11-04", "2026-12-01", "2026-12-02", "2026-12-08", "2026-12-09"]
    for i, d in enumerate(days):
        (proj / f"{_sid(i)}.jsonl").write_text(_msg(f"{d}T10:00:00Z", f"m{i}", 10 ** i))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    rep = ul.build_report(ledger, NOW)
    assert rep["previous_4_weeks"]["tokens"] == 10 + 100  # 11-04, 12-01
    assert rep["this_week"]["tokens"] == 1000 + 10000  # 12-02, 12-08


def test_hc_usage_030_naive_timestamps_are_utc(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / f"{_sid(1)}.jsonl").write_text(_msg("2026-12-07T23:30:00", "a", 100) + _msg("2026-12-08T00:30:00", "b", 50))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    row = _read(ledger)[0]
    assert row["wall_s"] == 3600 and set(row["days"]) == {"2026-12-07", "2026-12-08"}
    # naive --now behaves like the same instant with a Z; naive merged_at likewise
    assert ul.build_report(ledger, "2026-12-08T12:00:00") == ul.build_report(ledger, NOW)
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps([{"number": 5, "merged_at": "2026-12-08T01:00:00"}]))
    rep = ul.build_report(ledger, "2026-12-08T12:00:00", merged_prs=ul.load_merged_prs(mf))
    assert rep["this_week"]["prs"] == 1 and rep["this_week"]["tokens_per_pr"] == 150


def test_hc_usage_031_latest_snapshot_is_keyed_by_session_and_agent(tmp_path):
    rows = [_line("same", "2026-12-07T00:00:00Z", 100, 1.0, 1, 0, []), _line("same", "2026-12-06T00:00:00Z", 900, 1.0, 1, 0, [])]
    other = _line("same", "2026-12-05T00:00:00Z", 7, 1.0, 1, 0, [])
    other["session_id"] = "other-session"
    rows.append(other)
    p = tmp_path / "l.jsonl"
    _write_ledger(p, rows)
    assert ul.build_report(p, NOW)["this_week"]["tokens"] == 100 + 7


def test_hc_usage_032_statusline_with_merged_file_says_merged(report_ledger, tmp_path):
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps([1, 3]))
    line = ul.statusline(report_ledger, NOW, merged_prs=ul.load_merged_prs(mf))
    assert line == "usage: today 0 tok $0.00 | 750.0k tok per merged PR (7d)"
    assert "merged PRs" in ul.format_report(ul.build_report(report_ledger, NOW, ul.load_merged_prs(mf)))


# ---- pricing and turn rules -------------------------------------------------------------------------

def test_hc_usage_033_haiku_price_jumps_fivefold_above_100k_prompt():
    assert ul.cost_usd("claude-haiku-5-5", 100_000, 0, 0, 0, False) == pytest.approx(0.01)
    assert ul.cost_usd("claude-haiku-5-5", 100_001, 0, 0, 0, False) == pytest.approx(5 * 100_001 * 0.10 / 1e6)
    assert ul.cost_usd("claude-haiku-5-5", 60_000, 0, 50_000, 0, False) == pytest.approx(5 * (60_000 * 0.10 + 50_000 * 0.01) / 1e6)


def test_hc_usage_034_first_turn_is_never_a_cache_rewrite(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / f"{_sid(1)}.jsonl").write_text(_msg("2026-12-07T10:00:00Z", "a", 0, cc=60000))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    assert _read(ledger)[0]["waste"]["cache_rewrite"]["turns"] == 0
    (proj / f"{_sid(1)}.jsonl").write_text(_msg("2026-12-07T10:00:00Z", "a", 0, cc=60000) + _msg("2026-12-07T10:05:00Z", "b", 0, cc=60000))
    ledger2 = tmp_path / "l2.jsonl"
    ul.ingest(proj, ledger2)
    assert _read(ledger2)[0]["waste"]["cache_rewrite"]["turns"] == 1


def test_hc_usage_035_repeated_tool_use_id_counts_once(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    blk = [{"type": "tool_use", "id": "tu_1", "name": "Read", "input": {"file_path": "/x"}}]
    (proj / f"{_sid(1)}.jsonl").write_text(_msg("2026-12-07T10:00:00Z", "a", 1, tools=blk) + _msg("2026-12-07T10:00:01Z", "a", 1, tools=blk))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    assert _read(ledger)[0]["tool_calls"] == {"Read": 1} and _read(ledger)[0]["turns"] == 1


def test_hc_usage_036_lookup_probe_uses_only_the_first_non_empty_key(tmp_path):
    # Audit: path = file_path or path or pattern ...; a Grep whose pattern names queue.md but whose path is set
    # is not a harness lookup, a Read of queue.md is.
    proj = tmp_path / "proj"
    proj.mkdir()
    grep = [{"type": "tool_use", "id": "t1", "name": "Grep", "input": {"path": "/src", "pattern": "READY.*queue.md"}}]
    read = [{"type": "tool_use", "id": "t2", "name": "Read", "input": {"file_path": "/docs/queue.md"}}]
    (proj / f"{_sid(1)}.jsonl").write_text(_msg("2026-12-07T10:00:00Z", "a", 1, tools=grep) + _msg("2026-12-07T10:00:01Z", "b", 1, tools=read))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    assert _read(ledger)[0]["waste"]["lookup"]["turns"] == 1


def test_hc_usage_039_offset_now_is_converted_to_utc_before_taking_the_day(tmp_path):
    # 2026-12-09T01:00+05:00 is 2026-12-08T20:00Z. UTC days: this week = 12-02..12-08, today = 12-08.
    # 12-01 is previous-window, 12-09 (UTC) is the future. Taking the day in the offset zone would shift every edge.
    proj = tmp_path / "proj"
    proj.mkdir()
    for i, d in enumerate(["2026-12-01", "2026-12-02", "2026-12-08", "2026-12-09"]):
        (proj / f"{_sid(i)}.jsonl").write_text(_msg(f"{d}T10:00:00Z", f"m{i}", 10 ** i))
    ledger = tmp_path / "l.jsonl"
    ul.ingest(proj, ledger)
    now = "2026-12-09T01:00:00+05:00"
    rep = ul.build_report(ledger, now)
    assert rep["this_week"]["tokens"] == 10 + 100  # 12-02 (10) and 12-08 (100); 12-09 (1000) is the future
    assert rep["previous_4_weeks"]["tokens"] == 1
    assert rep["now"] == "2026-12-08T20:00:00Z"
    assert ul.statusline(ledger, now).startswith("usage: today 100 tok $")
