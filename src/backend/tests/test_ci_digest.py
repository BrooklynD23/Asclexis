"""scripts/ci_digest.py: capped CI wait and wave digest (dev tool).

HC-CID-001  wait: every check SUCCESS or SKIPPED is green (exit 0)
HC-CID-002  wait: a FAILURE / CANCELLED / TIMED_OUT / unknown final state is red (exit 1)
HC-CID-003  wait: still-pending checks after the limit report pending (exit 2)
HC-CID-004  wait: --max 600 is clamped to 270 and the clamp is printed to stderr
HC-CID-005  wait: an empty check list is never green
HC-CID-006  wait: a gh error or unparsable output is error (exit 3), never green
HC-CID-007  wait: polls again after a pending result, then reports green
HC-CID-008  wait: total sleep never exceeds the limit
HC-CID-009  wait prints exactly one JSON line
HC-CID-010  digest: output order is by PR number, whatever order --prs gives
HC-CID-011  digest: at most 60 lines, with a final "... N more" line
HC-CID-012  digest: events count waiting PRs and owner questions
HC-CID-013  digest: --since filters merged PRs; a gh error is listed, not dropped
HC-CID-014  wait: slow or hanging gh calls cannot push one wait past the wall-clock budget
HC-CID-015  wait: a gh timeout counts as pending, never error
HC-CID-016  wait: no_checks tells "no checks registered" from slow pending checks
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[3] / "scripts" / "ci_digest.py"


def _load():
    spec = importlib.util.spec_from_file_location("ci_digest_under_test", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cd = _load()


def _checks(*pairs):
    return json.dumps([{"name": n, "state": s} for n, s in pairs])


class FakeGh:
    """Replaces the gh runner. responses: list of (rc, stdout) for `pr checks`,
    consumed in order; the last one repeats. views: pr -> (rc, stdout)."""

    def __init__(self, checks=None, views=None):
        self.checks = checks if isinstance(checks, dict) else list(checks or [])
        self.views = views or {}
        self.calls = []
        self.check_calls = {}

    def __call__(self, args, timeout=None):
        self.calls.append(list(args))
        if args[:2] == ["pr", "checks"]:
            pr = int(args[2])
            if isinstance(self.checks, dict):
                seq = self.checks[pr]
                n = self.check_calls.get(pr, 0)
                self.check_calls[pr] = n + 1
                rc, out = seq[min(n, len(seq) - 1)]
                return rc, out, ""
            rc, out = self.checks.pop(0) if len(self.checks) > 1 else self.checks[0]
            return rc, out, ""
        if args[:2] == ["pr", "view"]:
            rc, out = self.views[int(args[2])]
            return rc, out, ""
        return 1, "", "unexpected call"


class Clock:
    def __init__(self):
        self.now = 0.0
        self.sleeps = []

    def time(self):
        return self.now

    def sleep(self, s):
        self.sleeps.append(s)
        self.now += s


def _wait(gh, max_s=270, clock=None):
    clock = clock or Clock()
    result = cd.wait_for_checks(7, max_s, runner=gh, sleep=clock.sleep, clock=clock.time)
    return result, clock


def test_hc_cid_001_green():
    gh = FakeGh([(0, _checks(("a", "SUCCESS"), ("b", "SKIPPED")))])
    result, _ = _wait(gh)
    assert result == {
        "pr": 7,
        "status": "green",
        "failing": [],
        "pending": [],
        "no_checks": False,
    }
    assert cd.EXIT_CODES["green"] == 0


def test_hc_cid_002_red():
    gh = FakeGh(
        [
            (
                1,
                _checks(
                    ("z-fail", "FAILURE"),
                    ("a-cancel", "CANCELLED"),
                    ("t-out", "TIMED_OUT"),
                    ("weird", "NEUTRAL"),
                    ("ok", "SUCCESS"),
                ),
            )
        ]
    )
    result, _ = _wait(gh)
    assert result["status"] == "red"
    assert result["failing"] == ["a-cancel", "t-out", "weird", "z-fail"]
    assert result["pending"] == []
    assert cd.EXIT_CODES["red"] == 1


def test_hc_cid_003_pending_after_limit():
    gh = FakeGh([(8, _checks(("a", "SUCCESS"), ("slow", "IN_PROGRESS"), ("q", "QUEUED")))])
    result, clock = _wait(gh, max_s=60)
    assert result["status"] == "pending"
    assert result["pending"] == ["q", "slow"]
    assert cd.EXIT_CODES["pending"] == 2
    assert clock.sleeps  # it did poll more than once


def test_hc_cid_004_cap_clamps_600_to_270(capsys):
    assert cd.clamp_max(600) == 270
    assert cd.clamp_max(270) == 270
    assert cd.clamp_max(30) == 30
    assert cd.clamp_max(-5) == 0
    err = capsys.readouterr().err
    assert "270" in err and "600" in err
    gh = FakeGh([(8, _checks(("slow", "PENDING")))])
    clock = Clock()
    cd.main(
        ["wait", "7", "--max", "600"],
        runner=gh,
        sleep=clock.sleep,
        clock=clock.time,
    )
    assert sum(clock.sleeps) <= 270
    assert "clamp" in capsys.readouterr().err.lower()


def test_hc_cid_005_empty_checks_never_green():
    gh = FakeGh([(0, "[]")])
    result, _ = _wait(gh)
    assert result["status"] != "green"
    assert result["status"] in ("error", "pending")
    assert cd.EXIT_CODES[result["status"]] != 0


def test_hc_cid_006_gh_error_is_error():
    result, _ = _wait(FakeGh([(1, "")]))
    assert result["status"] == "error"
    result, _ = _wait(FakeGh([(0, "not json at all")]))
    assert result["status"] == "error"
    result, _ = _wait(FakeGh([(0, '{"unexpected": "shape"}')]))
    assert result["status"] == "error"
    assert cd.EXIT_CODES["error"] == 3

    def boom(args, timeout=None):
        raise OSError("gh missing")

    clock = Clock()
    result = cd.wait_for_checks(7, 30, runner=boom, sleep=clock.sleep, clock=clock.time)
    assert result["status"] == "error"


def test_hc_cid_007_polls_until_green():
    gh = FakeGh(
        [
            (8, _checks(("a", "IN_PROGRESS"))),
            (8, _checks(("a", "IN_PROGRESS"))),
            (0, _checks(("a", "SUCCESS"))),
        ]
    )
    result, clock = _wait(gh)
    assert result["status"] == "green"
    assert len(clock.sleeps) == 2
    assert len([c for c in gh.calls if c[:2] == ["pr", "checks"]]) == 3


def test_hc_cid_008_total_sleep_within_limit():
    gh = FakeGh([(8, _checks(("a", "PENDING")))])
    result, clock = _wait(gh, max_s=50)
    assert result["status"] == "pending"
    assert 0 < sum(clock.sleeps) <= 50


def test_hc_cid_009_prints_exactly_one_json_line(capsys):
    gh = FakeGh([(0, _checks(("a", "SUCCESS")))])
    clock = Clock()
    code = cd.main(["wait", "7"], runner=gh, sleep=clock.sleep, clock=clock.time)
    out = capsys.readouterr().out
    assert code == 0
    assert out.count("\n") == 1
    assert json.loads(out) == {
        "pr": 7,
        "status": "green",
        "failing": [],
        "pending": [],
        "no_checks": False,
    }
    # keys in the documented order
    assert list(json.loads(out)) == ["pr", "status", "failing", "pending", "no_checks"]


class SlowGh:
    """A gh runner that spends fake wall-clock time. delays: seconds each
    `pr checks` call takes, consumed in order, the last repeats. A call whose
    delay reaches its timeout burns the whole timeout and reports rc 124, as
    gh_runner does. hang_after: from this fake time on every call hangs."""

    def __init__(self, clock, delays, out, hang_after=None):
        self.clock, self.delays, self.out = clock, list(delays), out
        self.hang_after = hang_after
        self.timeouts = []

    def __call__(self, args, timeout=None):
        limit = timeout if timeout is not None else 60
        self.timeouts.append(limit)
        delay = self.delays.pop(0) if len(self.delays) > 1 else self.delays[0]
        if self.hang_after is not None and self.clock.now >= self.hang_after:
            delay = float("inf")
        if delay >= limit:
            self.clock.now += limit
            return 124, "", "gh timed out"
        self.clock.now += delay
        return 8, self.out, ""


def test_hc_cid_014_wall_clock_budget_with_slow_gh(capsys):
    clock = Clock()
    pending = _checks(("a", "IN_PROGRESS"))
    # slow calls, then gh hangs from t=200 so a call starts near the deadline
    gh = SlowGh(clock, [30], pending, hang_after=200)
    code = cd.main(["wait", "7"], runner=gh, sleep=clock.sleep, clock=clock.time)
    out = capsys.readouterr().out
    assert cd.WAIT_BUDGET_S <= 255 < 270
    assert clock.now <= cd.WAIT_BUDGET_S  # nothing runs past the budget
    assert clock.now < 270 - 10  # and a caller's `timeout 270` keeps a margin
    assert out.count("\n") == 1
    result = json.loads(out)
    assert result["status"] == "pending"
    assert code == cd.EXIT_CODES["pending"]
    assert min(gh.timeouts) >= 1  # every call got a real, bounded timeout
    assert max(gh.timeouts) <= cd.GH_TIMEOUT_S


def test_hc_cid_015_gh_timeout_is_pending_not_error():
    clock = Clock()
    pending = _checks(("a", "IN_PROGRESS"))
    gh = SlowGh(clock, [float("inf"), 1], pending)  # first call hangs, then fine
    result = cd.wait_for_checks(7, 270, runner=gh, sleep=clock.sleep, clock=clock.time)
    assert result["status"] == "pending"
    assert result["pending"] == ["a"]
    # a hang on every call still ends as pending, not error
    clock = Clock()
    gh = SlowGh(clock, [float("inf")], pending)
    result = cd.wait_for_checks(7, 270, runner=gh, sleep=clock.sleep, clock=clock.time)
    assert result["status"] == "pending"
    assert clock.now <= cd.WAIT_BUDGET_S


def test_hc_cid_016_no_checks_flag():
    result, _ = _wait(FakeGh([(0, "[]")]), max_s=30)
    assert result["status"] == "pending"
    assert result["no_checks"] is True
    result, _ = _wait(FakeGh([(8, _checks(("a", "QUEUED")))]), max_s=30)
    assert result["status"] == "pending"
    assert result["no_checks"] is False


def _view(pr, state="OPEN", merged_at=None, title=None):
    return (
        0,
        json.dumps(
            {
                "number": pr,
                "title": title or f"PR {pr}",
                "state": state,
                "mergedAt": merged_at,
            }
        ),
    )


def test_hc_cid_010_digest_order_by_pr_number():
    gh = FakeGh(
        checks={
            30: [(1, _checks(("lint", "FAILURE")))],
            10: [(1, _checks(("unit", "FAILURE"), ("e2e", "FAILURE")))],
            20: [(0, _checks(("x", "SUCCESS")))],
        },
        views={
            30: _view(30, "MERGED", "2026-12-08T10:00:00Z"),
            10: _view(10),
            20: _view(20, "MERGED", "2026-12-08T09:00:00Z"),
        },
    )
    a = cd.build_digest([30, 10, 20], runner=gh)
    gh2 = FakeGh(checks=gh.checks, views=gh.views)
    b = cd.build_digest([20, 30, 10, 10], runner=gh2)
    assert a == b
    text = "\n".join(a)
    assert text.index("#20") < text.index("#30")  # merged section ordered
    assert "#10" in text and "e2e, unit" in text  # failing names, sorted
    # merged PRs are not reported red
    assert "#30" in text and "lint" not in text


def test_hc_cid_011_sixty_line_cap():
    prs = list(range(1, 101))
    gh = FakeGh(
        checks={p: [(1, _checks(("job", "FAILURE")))] for p in prs},
        views={p: _view(p) for p in prs},
    )
    lines = cd.build_digest(prs, runner=gh)
    assert len(lines) == 60
    assert lines[-1].startswith("... ") and lines[-1].endswith(" more")
    hidden = int(lines[-1].split()[1])
    shown_prs = sum(1 for ln in lines if ln.startswith("- #") and ln.endswith(": job"))
    assert shown_prs > 0
    assert shown_prs + hidden >= 100  # nothing silently lost
    # short digests are not padded or truncated
    short = cd.build_digest(
        [1], runner=FakeGh(checks={1: [(1, _checks(("j", "FAILURE")))]}, views={1: _view(1)})
    )
    assert len(short) < 60 and not short[-1].startswith("... ")


def test_hc_cid_012_events_counting(tmp_path):
    events = tmp_path / "events.jsonl"
    events.write_text(
        "\n".join(
            [
                json.dumps({"kind": "needs_review", "pr": 12}),
                json.dumps({"kind": "needs_ruling", "pr": 11}),
                json.dumps({"kind": "needs_review", "pr": 12}),
                json.dumps({"kind": "owner_question", "id": "q1"}),
                json.dumps({"kind": "owner_question", "id": "q2"}),
                json.dumps({"kind": "owner_question", "id": "q3"}),
                json.dumps({"kind": "other", "pr": 99}),
                "{not json",
                "",
            ]
        )
        + "\n"
    )
    ev = cd.read_events(str(events))
    assert ev["waiting"] == {11: "needs_ruling", 12: "needs_review"}
    assert ev["owner_questions"] == 3
    assert ev["skipped"] == 1
    gh = FakeGh(
        checks={11: [(8, _checks(("a", "PENDING")))], 12: [(0, _checks(("a", "SUCCESS")))]},
        views={11: _view(11), 12: _view(12)},
    )
    text = "\n".join(cd.build_digest([11, 12], runner=gh, events=ev))
    assert "Owner inbox: 3" in text
    assert "#11" in text and "needs_ruling" in text
    assert "#12" in text and "needs_review" in text


def test_hc_cid_013_since_filter_and_gh_error(tmp_path, capsys):
    gh = FakeGh(
        checks={
            1: [(0, _checks(("a", "SUCCESS")))],
            2: [(0, _checks(("a", "SUCCESS")))],
            3: [(1, "")],
        },
        views={
            1: _view(1, "MERGED", "2026-12-01T00:00:00Z", title="old one"),
            2: _view(2, "MERGED", "2026-12-08T12:00:00Z", title="new one"),
            3: (1, ""),
        },
    )
    text = "\n".join(cd.build_digest([1, 2, 3], runner=gh, since="2026-12-08T00:00:00Z"))
    assert "new one" in text and "old one" not in text
    assert "#3" in text and "gh error" in text.lower()

    out = tmp_path / "digest.md"
    code = cd.main(
        ["digest", "--prs", "2,1", "--since", "2026-12-08T00:00:00Z", "--out", str(out)],
        runner=FakeGh(checks=gh.checks, views=gh.views),
    )
    assert code == 0
    assert "new one" in out.read_text()
    assert capsys.readouterr().out == ""
