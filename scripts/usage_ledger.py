#!/usr/bin/env python3
"""Numbers-only usage ledger built from Claude Code session and subagent transcripts (ORCH-USAGE-LEDGER).

    usage_ledger.py [--projects-dir DIR] [--ledger FILE] [--dry-run]     ingest: append one line per agent
    usage_ledger.py --report [--ledger FILE] [--merged-prs-file F] [--now ISO]
    usage_ledger.py --statusline [--ledger FILE] [--merged-prs-file F] [--now ISO]

Privacy rule: the ledger holds numbers and allow-listed labels only. Message text, prompts, tool inputs, tool
results and file contents are read in memory to classify a turn or find a PR number and are never stored or
printed. Model, effort, tool name and agent role are kept only when they equal a known value, else "other"; an MCP
tool is stored as "mcp". session_id must be a UUID and agent_id must look like agent-a<hex>, else the transcript is
skipped. The agent description in .meta.json is written by the spawning model and is never read or stored.

Ported from the agent-architecture audit scripts (common.py, ingest.py, a2_waste.py, a4_savings.py in
~/hc-quiet-logs/agent-arch-2026-12-08/): the price table, the wait/peek/work classifier, and the waste
definitions W3 (cache-expiry rewrite), W4 (wait/peek-only turns), W5 (harness-doc lookup turns), W6
(long-running subagents), plus W1 adapted (the audit measured L0 prompt size; here any agent's turn with a
prompt over 200k tokens). W2 (L0 wake triggers), W7 (L1 parents), W8 (workflow loops),
W9 (rework/review yield) and W10 (tool errors) need data the ledger does not hold and are not ported.

Ledger semantics: one line per (agent_id, last_ts). A transcript that grows gets a new, cumulative snapshot
line; the report uses the latest snapshot of each (session_id, agent_id). Each line also carries per-UTC-day
buckets keyed by message timestamp, and report windows are whole UTC days summed from those buckets, so a
multi-day session is split correctly. Timestamps without a zone are read as UTC. Standard library only, Python 3.11.
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DEFAULT_PROJECTS = Path.home() / ".claude" / "projects" / "-mnt-e-Programming-Github-Repo-HealthCentral"
DEFAULT_LEDGER = Path.home() / "hc-quiet-logs" / "usage" / "ledger.jsonl"

# API list prices, USD per MTok (audit common.py; claude-api skill, cached 2026-11-03; shared/models.md + prompt-caching.md).
# Cache read: Opus 5.5 $0.20, Sonnet 5.5 $0.10, Fable 5.2 $0.20; Haiku 5.5 not stated -> 0.1x base assumed.
# Cache write: 1.25x input for the 5-minute TTL, 2x for the 1-hour TTL. Haiku 5.5: $0.10/$0.50 up to a 100K
# prompt, five times that beyond. The session authenticates with OAuth, so these dollars are relative weights,
# not the bill.
PRICE = {
    "claude-opus-5-5": {"inp": 4.0, "out": 20.0, "cr": 0.20},
    "claude-sonnet-5-5": {"inp": 2.0, "out": 10.0, "cr": 0.10},
    "claude-fable-5-2": {"inp": 8.0, "out": 40.0, "cr": 0.20},
    "claude-haiku-5-5": {"inp": 0.10, "out": 0.50, "cr": 0.01},
}
HAIKU = "claude-haiku-5-5"

# --- audit common.py: Bash wait / peek / work classification ------------------------------------------
WAIT = re.compile(
    r"\buntil\b[^\n]*?\bdo\b[^\n]*?\bsleep\b|\bwhile\b[^\n]*?\bdo\b[^\n]*?\bsleep\b|(^|[;&]\s*)sleep\s+\d{2,}|--watch\b|gh run watch"
)
PEEK = re.compile(
    r"gh pr checks|gh run (view|list)|statusCheckRollup|mergeStateStatus|\bpgrep\b|\buptime\b|loadavg|nvidia-smi|"
    r"\b(tail|cat|head|grep)\b[^|;&\n]*\.(log|out|output)\b|/tasks/\w+\.output|"
    r"gh pr view \d+ [^|;&]*--json (state|isDraft|mergedAt)"
)
WORK = re.compile(
    r"pytest|playwright|vitest|npm (run|test|ci)|git (commit|push|rebase|merge|add|checkout|worktree)|"
    r"gh pr (create|edit|comment|merge|ready)|python3? (?!-c)|ruff|mypy|tsc\b|apply_patch|sed -i|cat >|tee "
)
NONBASH_WAIT = {"ScheduleWakeup", "Monitor", "TaskOutput"}
# audit a2_waste.py W5: turns that only look up harness documents
LOOK = re.compile(
    r"queue\.md|owner-decisions|RUNBOOK\.md|recurring-failures\.md|\b(AGENT|CLAUDE)\.md|contracts\.md|"
    r"lane-[a-z0-9-]+\.md|subagent-output\.md|opencode-auto\.flag|HANDOFF-|MEMORY\.md|/memory/"
)

BIG_CTX = 200_000  # W1: prompt tokens per turn above which a turn counts as large-context
REWRITE_MIN_PROMPT = 30_000  # W3: a turn re-writes the cache when >= 60% of a >= 30k prompt is cache-write
REWRITE_FRACTION = 0.6
LONG_AGENT_TURNS = 60  # W6: subagents with this many requests or more

PR_PATTERNS = (
    re.compile(r"\bgh\s+pr\s+\w+\s+(\d+)\b"),
    re.compile(r"/pull/(\d+)\b"),
)
PR_HASH = re.compile(r"(?<![\w&])#(\d+)\b")
PR_MAX = 99_999
MCP_TOOL_OK = re.compile(r"^mcp__[A-Za-z0-9_-]{1,40}__[A-Za-z0-9_-]{1,60}$")  # stored as "mcp", never by name
# Names of files and directories are untrusted too: a session is a UUID, a subagent is "a" plus lowercase hex (real
# ones are 17 characters, a + 16 hex). Anything else is not read.
SESSION_OK = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
AGENT_OK = re.compile(r"^a[0-9a-f]{1,32}$")
# Allow-lists by known value: a value outside them is stored as "other", so no free text can ride in a label.
KNOWN_ROLES = {
    "general-purpose", "Explore", "Plan", "claude", "statusline-setup", "claude-code-guide", "codex:codex-rescue",
    "web-fetch", "main", "workflow", "workflow-subagent",
    # the five agents in .claude/agents/
    "agentic-roadmap-researcher", "dependency-policy-auditor", "docs-consistency-scanner", "verification-engineer",
    "windows-bootstrap-engineer",
}
KNOWN_TOOLS = {
    "Bash", "bash", "Read", "Edit", "Write", "Grep", "Glob", "Agent", "SendMessage", "Skill", "ToolSearch", "TaskStop",
    "Monitor", "WebFetch", "WebSearch", "NotebookEdit", "ScheduleWakeup", "TaskOutput", "Workflow", "SubagentHandback",
    "StructuredOutput", "EnterWorktree", "ExitWorktree",
    # built-ins seen in the real transcripts
    "AskUserQuestion", "PushNotification", "ExitPlanMode", "EnterPlanMode", "ListAgents", "Artifact", "SendFeedback", "TodoWrite",
}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
PROBE_KEYS = ("file_path", "path", "pattern", "skill", "name", "scriptPath")

WASTE_KEYS = ("wait", "big_ctx", "cache_rewrite", "lookup")
PATTERN_NAMES = {
    "long_running_agents": "subagents with >= 60 turns (audit W6)",
    "wait_peek_turns": "turns that only wait or peek at status (audit W4)",
    "cache_rewrites": "prompt cache expired, whole context re-written (audit W3)",
    "large_context_turns": "turns with a prompt over 200k tokens (adapted from audit W1)",
    "harness_lookup_turns": "turns that only look up harness documents (audit W5)",
}


def bash_kind(cmd):
    """'wait' = blocks on something else finishing; 'peek' = pure status look; 'work' = anything else."""
    if not cmd:
        return "work"
    w = bool(WAIT.search(cmd))
    p = bool(PEEK.search(cmd))
    k = bool(WORK.search(cmd))
    if w and not k:
        return "wait"
    if p and not k and len(cmd) < 700:
        return "peek"
    return "work"


def prs_in_command(cmd):
    """PR numbers named by a shell command, as a sorted list of ints."""
    found = set()
    for pat in PR_PATTERNS:
        found.update(int(n) for n in pat.findall(cmd))
    if re.search(r"\bgh\b", cmd):
        found.update(int(n) for n in PR_HASH.findall(cmd))
    return sorted(n for n in found if 0 < n <= PR_MAX)


def clean_model(x):
    """Price-table model id (a trailing "[1m]"-style suffix is dropped); anything else is "other"; None stays None."""
    if x is None:
        return None
    return _canon(x) or "other"


def clean_effort(x):
    if x is None:
        return None
    return x if isinstance(x, str) and x in EFFORTS else "other"


def clean_role(x):
    """Agent type kept only when it is a known agent type; None stays None."""
    if x is None:
        return None
    return x if isinstance(x, str) and x in KNOWN_ROLES else "other"


def clean_tool(x):
    """Tool name kept only when it is a known built-in tool; a well-formed MCP tool is "mcp"; else "other"."""
    if isinstance(x, str):
        if x in KNOWN_TOOLS:
            return x
        if MCP_TOOL_OK.match(x):
            return "mcp"
    return "other"


def _canon(model):
    """Price-table key for a model id (a trailing "[...]" context suffix is ignored), or None."""
    if not isinstance(model, str):
        return None
    base = model.split("[")[0]
    return base if base in PRICE else None


def _tier(key, prompt):
    return 5.0 if key == HAIKU and prompt > 100_000 else 1.0


def cost_usd(model, inp, out, cr, cc, is_main):
    """API-list-price equivalent of one request. The main session writes cache at the 1h TTL (2x), subagents at 5m (1.25x)."""
    key = _canon(model)
    if key is None:
        return 0.0
    p = PRICE[key]
    w = 2.0 if is_main else 1.25
    return _tier(key, inp + cr + cc) * (inp * p["inp"] + out * p["out"] + cr * p["cr"] + cc * p["inp"] * w) / 1e6


def _rewrite_extra(model, inp, cr, cc, is_main):
    """Extra cost of writing cc tokens to the cache instead of reading them (audit a2_waste.py: extra())."""
    key = _canon(model)
    if key is None:
        return 0.0
    p = PRICE[key]
    return _tier(key, inp + cr + cc) * cc * (p["inp"] * (2.0 if is_main else 1.25) - p["cr"]) / 1e6


def _ts(s):
    """Parse an ISO time; a time without a zone is read as UTC."""
    if not s:
        return None
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _int(x):
    return x if isinstance(x, int) and not isinstance(x, bool) else 0


def _msg_kind(tools):
    """Audit mkind: 'wait' / 'peek' when every tool call waits or peeks, 'no-tool', else 'work'."""
    if not tools:
        return "no-tool"
    kinds = [t[1] for t in tools.values()]
    if all(k == "wait" for k in kinds):
        return "wait"
    if all(k in ("wait", "peek") for k in kinds):
        return "peek"
    return "work"


def parse_transcript(path, is_main):
    """Fold one transcript into a numbers-only dict (no text kept), or None when it holds no usage."""
    msgs = {}
    order = []
    prs = set()
    first = last = None
    anon = 0
    with open(path, "rb") as fh:
        for raw in fh:
            try:
                r = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(r, dict):
                continue
            t = r.get("type")
            if t not in ("assistant", "user", "system"):
                continue
            ts = r.get("timestamp")
            if isinstance(ts, str):
                try:
                    d = _ts(ts)
                except ValueError:
                    d = None
                if d is not None:
                    if first is None or d < first[0]:
                        first = (d, ts)
                    if last is None or d >= last[0]:
                        last = (d, ts)
            m = r.get("message")
            if t != "assistant" or not isinstance(m, dict):
                continue
            mid = m.get("id")
            if not isinstance(mid, str):
                continue
            rec = msgs.get(mid)
            if rec is None:
                raw_model = m.get("model")
                rec = msgs[mid] = {
                    "synthetic": raw_model == "<synthetic>",
                    "model": clean_model(raw_model),
                    "effort": clean_effort(r.get("effort")),
                    "ts": ts if isinstance(ts, str) else None,
                    "u": [0, 0, 0, 0],
                    "tools": {},
                }
                order.append(mid)
            u = m.get("usage") if isinstance(m.get("usage"), dict) else {}
            for i, key in enumerate(("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens", "output_tokens")):
                rec["u"][i] = max(rec["u"][i], _int(u.get(key)))
            content = m.get("content")
            for b in content if isinstance(content, list) else []:
                if not (isinstance(b, dict) and b.get("type") == "tool_use"):
                    continue
                raw_name = b.get("name")
                name = clean_tool(raw_name)
                inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                cmd = inp.get("command") if isinstance(inp.get("command"), str) else None
                if raw_name in ("Bash", "bash"):
                    kind = bash_kind(cmd)
                    if cmd:
                        prs.update(prs_in_command(cmd))
                else:
                    kind = "wait" if raw_name in NONBASH_WAIT else "work"
                # audit ingest.py: the first non-empty of these keys is the call's path
                probe = next((str(inp[k]) for k in PROBE_KEYS if inp.get(k)), "")
                look = bool(LOOK.search((cmd or "") + " " + probe))
                tid = b.get("id") if isinstance(b.get("id"), str) else f"anon{anon}"
                anon += 1
                rec["tools"][tid] = (name, kind, look)
    mids = [i for i in order if not msgs[i]["synthetic"]]
    if not mids or first is None:
        return None
    return _fold(msgs, mids, prs, first, last, is_main)


def _fold(msgs, mids, prs, first, last, is_main):
    tot = [0, 0, 0, 0]
    cost = 0.0
    tool_calls = collections.Counter()
    waste = _new_waste()
    days = {}
    models = collections.Counter()
    efforts = collections.Counter()
    max_prompt = 0
    prev = False
    for mid in mids:
        rec = msgs[mid]
        inp, cr, cc, out = rec["u"]
        model = rec["model"]
        prompt = inp + cr + cc
        tokens = prompt + out
        c = cost_usd(model, inp, out, cr, cc, is_main)
        try:
            day = _ts(rec["ts"]).astimezone(timezone.utc).date().isoformat()
        except (ValueError, AttributeError):
            day = first[0].astimezone(timezone.utc).date().isoformat()
        bucket = days.setdefault(day, {"tokens": 0, "cost_usd": 0.0, "turns": 0, "wait_turns": 0, "waste": _new_waste()})
        for i, v in enumerate(rec["u"]):
            tot[i] += v
        cost += c
        bucket["tokens"] += tokens
        bucket["cost_usd"] += c
        bucket["turns"] += 1
        models[model] += 1
        if rec["effort"]:
            efforts[rec["effort"]] += 1
        for name, _kind, _look in rec["tools"].values():
            tool_calls[name] += 1
        max_prompt = max(max_prompt, prompt)
        kind = _msg_kind(rec["tools"])
        for w in (waste, bucket["waste"]):
            if kind in ("wait", "peek"):
                _add(w["wait"], tokens, c)
            if rec["tools"] and all(t[2] for t in rec["tools"].values()):
                _add(w["lookup"], tokens, c)
            if prompt > BIG_CTX:
                _add(w["big_ctx"], tokens, c)
            if prev and prompt >= REWRITE_MIN_PROMPT and cc >= REWRITE_FRACTION * prompt:
                slot = w["cache_rewrite"]
                slot[0] += 1
                slot[1] += cc
                slot[2] += _rewrite_extra(model, inp, cr, cc, is_main)
        if kind in ("wait", "peek"):
            bucket["wait_turns"] += 1
        prev = True
    return {
        "input_tokens": tot[0],
        "cache_read_tokens": tot[1],
        "cache_write_tokens": tot[2],
        "output_tokens": tot[3],
        "est_cost_usd": round(cost, 6),
        "turns": len(mids),
        "tool_calls": dict(sorted(tool_calls.items())),
        "wait_turns": waste["wait"][0],
        "wall_s": int(round((last[0] - first[0]).total_seconds())),
        "first_ts": first[1],
        "last_ts": last[1],
        "prs": sorted(prs),
        "max_prompt_tokens": max_prompt,
        "waste": _waste_out(waste),
        "days": {
            d: {**{k: (round(v, 6) if k == "cost_usd" else v) for k, v in b.items() if k != "waste"}, "waste": _waste_out(b["waste"])}
            for d, b in sorted(days.items())
        },
        "model": models.most_common(1)[0][0] if models else None,
        "effort": efforts.most_common(1)[0][0] if efforts else None,
    }


def _new_waste():
    return {k: [0, 0, 0.0] for k in WASTE_KEYS}


def _waste_out(w):
    return {k: {"turns": v[0], "tokens": v[1], "usd": round(v[2], 6)} for k, v in w.items()}


def _add(slot, tokens, c):
    slot[0] += 1
    slot[1] += tokens
    slot[2] += c


def _agents(projects_dir):
    """Yield (session_id, agent_id, transcript, meta_path_or_None, is_main), sorted for a stable order."""
    root = Path(projects_dir)
    if not root.is_dir():
        return
    sids = sorted({p.stem for p in root.glob("*.jsonl")} | {p.name for p in root.iterdir() if p.is_dir()})
    for sid in sids:
        if not SESSION_OK.match(sid):
            continue
        main = root / f"{sid}.jsonl"
        if main.exists():
            yield sid, f"main-{sid}", main, None, True
        for sub in sorted((root / sid / "subagents").rglob("*.jsonl")):
            if sub.name == "journal.jsonl":
                continue
            aid = sub.stem[len("agent-"):] if sub.stem.startswith("agent-") else sub.stem
            if not AGENT_OK.match(aid):
                continue
            meta = sub.with_suffix(".meta.json")
            yield sid, aid, sub, meta if meta.exists() else None, False


def _meta(meta_path):
    if meta_path is None:
        return {}
    try:
        j = json.loads(meta_path.read_text())
    except (OSError, ValueError):
        return {}
    return j if isinstance(j, dict) else {}


def _load_ledger(path):
    rows = []
    p = Path(path)
    if not p.exists():
        return rows
    for line in p.read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and isinstance(r.get("agent_id"), str) and isinstance(r.get("last_ts"), str):
            rows.append(r)
    return rows


def ingest(projects_dir, ledger_path, dry_run=False):
    """Append one ledger line per agent not already recorded at the same (agent_id, last_ts). Returns counts only."""
    seen = {(r.get("session_id"), r["agent_id"], r["last_ts"]) for r in _load_ledger(ledger_path)}
    new = []
    agents = skipped = 0
    for sid, aid, path, meta_path, is_main in _agents(projects_dir):
        parsed = parse_transcript(path, is_main)
        if parsed is None:
            continue
        agents += 1
        if (sid, aid, parsed["last_ts"]) in seen:
            skipped += 1
            continue
        meta = _meta(meta_path)
        model = parsed.pop("model") or clean_model(meta.get("model"))
        effort = parsed.pop("effort") or clean_effort(meta.get("effort"))
        role = "main" if is_main else clean_role(meta.get("agentType"))
        line = {"session_id": sid, "agent_id": aid, "role": role, "model": model, "effort": effort}
        line.update(parsed)
        new.append(line)
    if new and not dry_run:
        p = Path(ledger_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a") as fh:
            for line in new:
                fh.write(json.dumps(line, sort_keys=False) + "\n")
    total = sum(r["input_tokens"] + r["cache_read_tokens"] + r["cache_write_tokens"] + r["output_tokens"] for r in new)
    return {"agents": agents, "appended": len(new), "skipped": skipped, "total_tokens": total}


# ---- report ----------------------------------------------------------------------------------------

def _tokens(r):
    return r["input_tokens"] + r["cache_read_tokens"] + r["cache_write_tokens"] + r["output_tokens"]


def _latest(rows):
    """Latest snapshot per (session_id, agent_id): greatest last_ts, the later ledger line winning a tie."""
    best = {}
    for r in rows:
        try:
            d = _ts(r["last_ts"])
        except ValueError:
            continue
        key = (r.get("session_id"), r["agent_id"])
        cur = best.get(key)
        if cur is None or d >= cur[0]:
            best[key] = (d, r)
    return [best[k][1] for k in sorted(best, key=lambda k: (str(k[0]), k[1]))]


def load_merged_prs(path):
    """Read a JSON list of merged PRs: ints, or objects {"number": N, "merged_at": ISO}. Returns {number: datetime|None}."""
    out = {}
    for item in json.loads(Path(path).read_text()):
        if isinstance(item, dict) and isinstance(item.get("number"), int):
            m = item.get("merged_at")
            out[item["number"]] = _ts(m) if isinstance(m, str) else None
        elif isinstance(item, int) and not isinstance(item, bool):
            out[item] = None
    return out


def _buckets(r):
    """(date, bucket) pairs of a ledger line. A line without per-day buckets counts wholly on its last_ts day."""
    days = r.get("days")
    if isinstance(days, dict):
        return [(date.fromisoformat(d), b) for d, b in sorted(days.items()) if isinstance(b, dict)]
    try:
        d = _ts(r["last_ts"]).astimezone(timezone.utc).date()
    except (ValueError, AttributeError):
        return []
    return [(d, {"tokens": _tokens(r), "cost_usd": r.get("est_cost_usd", 0.0), "turns": r.get("turns", 0),
                 "wait_turns": r.get("wait_turns", 0), "waste": r.get("waste") or {}})]


def _utc_day(dt):
    return dt.astimezone(timezone.utc).date()


def _in(d, lo, hi):
    """Whole UTC days: lo's day is excluded, hi's day is included (7 days for hi = now, lo = now - 7 d)."""
    return _utc_day(lo) < d <= _utc_day(hi)


def _select(snaps, lo, hi):
    """[(line, [buckets inside the window])] for lines with at least one bucket in the window."""
    out = []
    for r in snaps:
        try:
            bs = [b for d, b in _buckets(r) if _in(d, lo, hi)]
        except ValueError:
            continue
        if bs:
            out.append((r, bs))
    return out


def _window(snaps, lo, hi, merged):
    sel = _select(snaps, lo, hi)
    prs = {int(p) for r, _ in sel for p in r.get("prs", []) if isinstance(p, int)}
    if merged is None:
        n = len(prs)
    else:
        n = sum(1 for p, at in merged.items() if (_in(at.astimezone(timezone.utc).date(), lo, hi) if at else p in prs))
    bs = [b for _, group in sel for b in group]
    tokens = sum(b.get("tokens", 0) for b in bs)
    cost = sum(b.get("cost_usd", 0.0) for b in bs)
    turns = sum(b.get("turns", 0) for b in bs)
    wait = sum(b.get("wait_turns", 0) for b in bs)
    return {
        "agents": len(sel),
        "tokens": tokens,
        "cost_usd": cost,
        "turns": turns,
        "wait_turns": wait,
        "wait_share": (wait / turns) if turns else None,
        "prs": n,
        "tokens_per_pr": int(round(tokens / n)) if n else None,
        "cost_per_pr": (cost / n) if n else None,
    }


def _waste(snaps, lo, hi):
    agg = {k: [0, 0, 0.0] for k in PATTERN_NAMES}
    mapping = {"wait": "wait_peek_turns", "big_ctx": "large_context_turns", "cache_rewrite": "cache_rewrites", "lookup": "harness_lookup_turns"}
    for r, bs in _select(snaps, lo, hi):
        for b in bs:
            for key, name in mapping.items():
                w = (b.get("waste") or {}).get(key) or {}
                agg[name][0] += w.get("turns", 0)
                agg[name][1] += w.get("tokens", 0)
                agg[name][2] += w.get("usd", 0.0)
        if not str(r["agent_id"]).startswith("main-") and r.get("turns", 0) >= LONG_AGENT_TURNS:
            agg["long_running_agents"][0] += 1
            agg["long_running_agents"][1] += sum(b.get("tokens", 0) for b in bs)
            agg["long_running_agents"][2] += sum(b.get("cost_usd", 0.0) for b in bs)
    rows = [{"pattern": k, "definition": PATTERN_NAMES[k], "count": v[0], "tokens": v[1], "usd": round(v[2], 6)} for k, v in agg.items() if v[0]]
    rows.sort(key=lambda x: (-x["usd"], x["pattern"]))
    return rows[:5]


def build_report(ledger_path, now, merged_prs=None):
    now_d = _ts(now) if isinstance(now, str) else now
    snaps = _latest(_load_ledger(ledger_path))
    wk, wk4 = now_d - timedelta(days=7), now_d - timedelta(days=35)
    return {
        "now": now_d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pr_source": "merged-prs file" if merged_prs is not None else "derived from PR numbers present in the ledger",
        "pr_label": "merged PRs" if merged_prs is not None else "PRs touched",
        "this_week": _window(snaps, wk, now_d, merged_prs),
        "previous_4_weeks": _window(snaps, wk4, wk, merged_prs),
        "waste": _waste(snaps, wk4, now_d),
    }


def _num(x, fmt):
    return "n/a" if x is None else fmt.format(x)


def format_report(rep):
    label = rep["pr_label"]
    out = [
        f"usage report as of {rep['now']} (latest snapshot per agent; windows are whole UTC days from per-day buckets)",
        f"PR count source: {rep['pr_source']}",
    ]
    for key, name in (("this_week", "this week"), ("previous_4_weeks", "previous 4 weeks")):
        w = rep[key]
        out.append(
            f"{name}: agents {w['agents']}, tokens {w['tokens']}, cost ${w['cost_usd']:.2f}, turns {w['turns']}, "
            f"wait turns {w['wait_turns']} ({_num(None if w['wait_share'] is None else 100 * w['wait_share'], '{:.1f}')}%), "
            f"{label} {w['prs']}, tokens/PR {_num(w['tokens_per_pr'], '{}')}, cost/PR ${_num(w['cost_per_pr'], '{:.2f}')}"
        )
    out.append("top waste patterns, last 5 weeks (by cost):")
    for i, p in enumerate(rep["waste"], 1):
        out.append(f"{i}. {p['pattern']}: {p['count']} x, {p['tokens']} tokens, ${p['usd']:.2f} - {p['definition']}")
    if not rep["waste"]:
        out.append("none recorded")
    return "\n".join(out)


def _human(n):
    if n >= 1_000_000:
        return f"{n / 1e6:.2f}M"
    if n >= 1_000:
        return f"{n / 1e3:.1f}k"
    return str(n)


def statusline(ledger_path, now, merged_prs=None):
    now_d = _ts(now) if isinstance(now, str) else now
    snaps = _latest(_load_ledger(ledger_path))
    # the window (now - 1 day, now] in whole UTC days is exactly today
    today = [b for _, group in _select(snaps, now_d - timedelta(days=1), now_d) for b in group]
    tok = sum(b.get("tokens", 0) for b in today)
    usd = sum(b.get("cost_usd", 0.0) for b in today)
    per = _window(snaps, now_d - timedelta(days=7), now_d, merged_prs)["tokens_per_pr"]
    what = "merged PR" if merged_prs is not None else "PR touched"
    return f"usage: today {_human(tok)} tok ${usd:.2f} | {'n/a' if per is None else _human(per)} tok per {what} (7d)"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Numbers-only usage ledger from Claude Code transcripts.")
    ap.add_argument("--projects-dir", type=Path, default=DEFAULT_PROJECTS)
    ap.add_argument("--ledger", type=Path, default=DEFAULT_LEDGER)
    ap.add_argument("--dry-run", action="store_true", help="count what would be appended; write nothing")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--statusline", action="store_true")
    ap.add_argument("--merged-prs-file", type=Path, help="JSON list of merged PR numbers (or {number, merged_at} objects)")
    ap.add_argument("--now", help="ISO time to treat as now (tests); a time without a zone is UTC")
    a = ap.parse_args(argv)
    now = _ts(a.now) if a.now else datetime.now(timezone.utc)
    merged = load_merged_prs(a.merged_prs_file) if a.merged_prs_file else None
    if a.report or a.statusline:
        if a.report:
            print(format_report(build_report(a.ledger, now, merged)))
        if a.statusline:
            print(statusline(a.ledger, now, merged))
        return 0
    s = ingest(a.projects_dir, a.ledger, dry_run=a.dry_run)
    print(f"{'dry-run ' if a.dry_run else ''}ledger: agents={s['agents']} appended={s['appended']} skipped={s['skipped']} total_tokens={s['total_tokens']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
