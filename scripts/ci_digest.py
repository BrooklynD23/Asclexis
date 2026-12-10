#!/usr/bin/env python3
"""Capped CI wait and wave digest for the agent harness (dev tool).

Usage:
    python3 scripts/ci_digest.py wait <pr> [--max N]
    python3 scripts/ci_digest.py digest --prs 12,13 [--events f.jsonl] [--since ISO] [--out f.md]

wait: polls `gh pr checks <pr>` about every 20 s until every check has
completed or the limit passes, then prints exactly one JSON line:
    {"pr": n, "status": "pending|green|red|error", "failing": [...],
     "pending": [...], "no_checks": false}
N defaults to 270 and can never exceed 270 (a larger value is clamped and the
clamp is printed to stderr); a caller that needs longer calls it again.
The wait is capped on wall-clock time, not just sleep time: it works to an
internal budget of 255 s (WAIT_BUDGET_S), each gh call gets a timeout of
min(60 s, time left), and no call starts with under 5 s left. So the JSON line
prints well inside a caller's `timeout 270`. A gh call that times out counts
as pending, not error.
no_checks is true when the last successful poll found no checks registered
yet (status stays pending); false means checks exist and are slow, or gh
timed out before any poll answered.
green means at least one check exists and every check is SUCCESS or SKIPPED.
Any other completed state is red. An empty check list stays pending and a gh
error is error: neither is ever green.
Exit codes: 0 green, 1 red, 2 pending, 3 error.

digest: at most 60 lines of markdown, in PR-number order: merged PRs (since
--since), red PRs with their failing check names, PRs whose checks are still
pending, PRs waiting on review or ruling (events of kind needs_review /
needs_ruling), and the owner inbox count (events of kind owner_question).
Events are JSON lines such as {"kind": "needs_review", "pr": 12}. Over 60 lines
the last line is "... N more". Written to --out when given, else stdout.

Every gh call goes through one runner (args -> (rc, stdout, stderr)), so tests
replace it. Standard library only. Nothing is written except --out.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import UTC, datetime

MAX_WAIT_S = 270
WAIT_BUDGET_S = 255  # internal wall-clock budget; leaves 15 s under MAX_WAIT_S
POLL_S = 20
MIN_CALL_S = 5  # never start a gh call with less than this left in the budget
GH_TIMEOUT_S = 60
GH_TIMEOUT_RC = 124
TIMED_OUT = "gh timed out"
MAX_LINES = 60

EXIT_CODES = {"green": 0, "red": 1, "pending": 2, "error": 3}

_GREEN_STATES = {"SUCCESS", "SKIPPED"}
_PENDING_STATES = {
    "PENDING",
    "IN_PROGRESS",
    "QUEUED",
    "WAITING",
    "REQUESTED",
    "EXPECTED",
}
_BUCKET_TO_STATE = {
    "pass": "SUCCESS",
    "skipping": "SKIPPED",
    "pending": "PENDING",
    "fail": "FAILURE",
    "cancel": "CANCELLED",
}


def gh_runner(args, timeout=GH_TIMEOUT_S):
    """Run `gh <args>`; return (returncode, stdout, stderr). Never raises."""
    try:
        proc = subprocess.run(
            ["gh", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return GH_TIMEOUT_RC, "", TIMED_OUT
    except OSError as exc:
        return 127, "", f"gh could not run: {exc}"
    return proc.returncode, proc.stdout, proc.stderr


def clamp_max(value):
    """Limit the wait to 0..270 s; say so on stderr when it is lowered."""
    if value > MAX_WAIT_S:
        print(
            f"ci_digest: --max {value} clamped to {MAX_WAIT_S} (call wait again for longer)",
            file=sys.stderr,
        )
        return MAX_WAIT_S
    return max(value, 0)


def fetch_checks(pr, runner, timeout=GH_TIMEOUT_S):
    """Return ([(name, state)], None) or (None, error message).
    A gh timeout returns the error message TIMED_OUT."""
    try:
        rc, out, err = runner(
            ["pr", "checks", str(pr), "--json", "name,state,bucket"], timeout=timeout
        )
    except subprocess.TimeoutExpired:
        return None, TIMED_OUT
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return None, f"gh runner failed: {exc}"
    if not out.strip():
        if rc == GH_TIMEOUT_RC:
            return None, TIMED_OUT
        if "no checks reported" in (err or "").lower():
            return [], None
        return None, f"gh exit {rc}: {(err or '').strip()[:200] or 'no output'}"
    try:
        data = json.loads(out)
    except ValueError:
        return None, "gh output was not JSON"
    if not isinstance(data, list):
        return None, "gh output was not a list"
    checks = []
    for item in data:
        if not isinstance(item, dict):
            return None, "gh output had a non-object entry"
        state = str(item.get("state") or "").upper()
        if not state:
            state = _BUCKET_TO_STATE.get(
                str(item.get("bucket") or "").lower(), "UNKNOWN"
            )
        checks.append((str(item.get("name") or "?"), state))
    return checks, None


def classify(checks):
    """Return (status, failing, pending) for a list of (name, state)."""
    failing = sorted(n for n, s in checks if s not in _GREEN_STATES | _PENDING_STATES)
    pending = sorted(n for n, s in checks if s in _PENDING_STATES)
    if pending or not checks:
        return "pending", failing, pending
    if failing:
        return "red", failing, pending
    return "green", failing, pending


def wait_for_checks(
    pr, max_s, runner=gh_runner, sleep=time.sleep, clock=time.monotonic
):
    """Poll until all checks complete or the budget passes. Returns the result.

    The budget is min(max_s, WAIT_BUDGET_S) of wall-clock time. The first call
    always runs; later calls only start with MIN_CALL_S or more left.
    """
    start = clock()
    deadline = start + min(max_s, WAIT_BUDGET_S)
    failing, pending, no_checks = [], [], False
    first = True
    while True:
        remaining = deadline - clock()
        if not first and remaining < MIN_CALL_S:
            break
        timeout = min(GH_TIMEOUT_S, max(remaining, MIN_CALL_S if first else 0))
        first = False
        checks, error = fetch_checks(pr, runner, timeout=timeout)
        if error is None:
            status, failing, pending = classify(checks)
            no_checks = not checks
            if status != "pending":
                return _result(pr, status, failing, pending, no_checks)
        elif error != TIMED_OUT:
            return _result(pr, "error", [], [], False)
        # a timed-out call keeps the last known lists and counts as pending
        wait = min(POLL_S, deadline - clock() - MIN_CALL_S)
        if wait <= 0:
            break
        sleep(wait)
    return _result(pr, "pending", failing, pending, no_checks)


def _result(pr, status, failing, pending, no_checks):
    return {
        "pr": pr,
        "status": status,
        "failing": failing,
        "pending": pending,
        "no_checks": no_checks,
    }


def _parse_time(text):
    when = datetime.fromisoformat(text)  # 3.11 reads a trailing Z
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def read_events(path):
    """Read a JSONL events file: waiting PRs, owner question count, bad lines."""
    waiting, questions, skipped = {}, 0, 0
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            if not raw.strip():
                continue
            try:
                event = json.loads(raw)
                kind = event.get("kind")
            except (ValueError, AttributeError):
                skipped += 1
                continue
            if kind in ("needs_review", "needs_ruling"):
                pr = event.get("pr")
                if isinstance(pr, int) and not isinstance(pr, bool):
                    waiting[pr] = kind
            elif kind == "owner_question":
                questions += 1
    return {"waiting": waiting, "owner_questions": questions, "skipped": skipped}


def _view(pr, runner):
    try:
        _rc, out, _ = runner(
            ["pr", "view", str(pr), "--json", "number,title,state,mergedAt"]
        )
        data = json.loads(out)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def build_digest(prs, runner=gh_runner, events=None, since=None):
    """Return the digest as a list of at most 60 lines."""
    since_dt = _parse_time(since) if since else None
    merged, red, pending, errors = [], [], [], []
    for pr in sorted(set(prs)):
        view = _view(pr, runner)
        if view is None:
            errors.append(f"- #{pr}: gh error, status unknown")
            continue
        title = " ".join(str(view.get("title") or "").split())
        state = str(view.get("state") or "").upper()
        if state == "MERGED":
            merged_at = view.get("mergedAt")
            try:
                recent = since_dt is None or (
                    bool(merged_at) and _parse_time(merged_at) >= since_dt
                )
            except ValueError:
                recent = True  # an unreadable merge time is shown, not hidden
            if recent:
                merged.append(f"- #{pr} {title}")
            continue
        if state != "OPEN":
            continue
        checks, error = fetch_checks(pr, runner)
        if error is not None:
            errors.append(f"- #{pr}: gh error, checks unknown")
            continue
        status, failing, waiting = classify(checks)
        if status == "red":
            red.append(f"- #{pr} {title}: {', '.join(failing)}")
        elif status == "pending":
            pending.append(f"- #{pr} {title}: {', '.join(waiting) or 'no checks yet'}")

    lines = ["# CI digest" + (f" (since {since})" if since else "")]
    if events is None:
        lines.append("Owner inbox: unknown (no --events)")
    else:
        lines.append(f"Owner inbox: {events['owner_questions']}")
        if events["skipped"]:
            lines.append(f"Events skipped (bad lines): {events['skipped']}")
    sections = [("Merged", merged), ("Red", red), ("Checks pending", pending)]
    if events is not None:
        waiting_lines = [f"- #{p} {k}" for p, k in sorted(events["waiting"].items())]
        sections.append(("Waiting on review or ruling", waiting_lines))
    sections.append(("gh errors", errors))
    for name, body in sections:
        if body:
            lines.append(f"## {name} ({len(body)})")
            lines.extend(body)
    if len(lines) > MAX_LINES:
        hidden = len(lines) - (MAX_LINES - 1)
        lines = lines[: MAX_LINES - 1] + [f"... {hidden} more"]
    return lines


def _pr_list(text):
    try:
        return [int(p) for p in text.split(",") if p.strip()]
    except ValueError:
        raise argparse.ArgumentTypeError("--prs must be comma-separated PR numbers")


def main(argv=None, runner=gh_runner, sleep=time.sleep, clock=time.monotonic):
    parser = argparse.ArgumentParser(description="Capped CI wait and wave digest.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    wait_p = sub.add_parser("wait", help="wait for a PR's checks (at most 270 s)")
    wait_p.add_argument("pr", type=int)
    wait_p.add_argument("--max", type=int, default=MAX_WAIT_S, dest="max_s")
    dig_p = sub.add_parser("digest", help="write a digest of at most 60 lines")
    dig_p.add_argument("--prs", type=_pr_list, required=True)
    dig_p.add_argument("--events")
    dig_p.add_argument("--since")
    dig_p.add_argument("--out")
    args = parser.parse_args(argv)

    if args.cmd == "wait":
        result = wait_for_checks(
            args.pr, clamp_max(args.max_s), runner=runner, sleep=sleep, clock=clock
        )
        print(json.dumps(result))
        return EXIT_CODES[result["status"]]

    try:
        events = read_events(args.events) if args.events else None
        lines = build_digest(args.prs, runner=runner, events=events, since=args.since)
    except (OSError, ValueError) as exc:
        print(f"ci_digest: {exc}", file=sys.stderr)
        return 3
    text = "\n".join(lines) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
