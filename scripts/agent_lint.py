#!/usr/bin/env python3
"""Agent lint: ruff with the agent rule codes, a baseline, and agent-actionable text.

AGU-LINT-PY. Stdlib only, Python 3.11.

Two ruff runs over the backend tree (default src/backend):

1. The project config over the whole tree, exactly what the old CI step
   (`ruff check .` in src/backend) did. Every finding fails; there is no baseline
   for these (the project selects F/I/W and passes today).
2. The agent codes (BLE001, S110) over backend product code only (api, core,
   models, modules, monitoring, security, main.py) with `--isolated`, so no
   per-file-ignores or global ignore in pyproject.toml can hide a site. A
   `# noqa: BLE001 - <reason>` comment is still honoured. Findings are matched
   against scripts/baselines/ruff.json by (path, code, stripped source line)
   with a count; line numbers are not part of the key.

Exit 0 clean, 1 any non-baselined finding, 2 usage error, ruff missing, ruff
failed or its JSON could not be parsed (fail closed).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO_ROOT / "src" / "backend"
DEFAULT_BASELINE = Path(__file__).resolve().parent / "baselines" / "ruff.json"

PRODUCT_PATHS = ("api", "core", "models", "modules", "monitoring", "security", "main.py")
AGENT_CODES = ("BLE001", "S110")
RUFF_ENV = "AGENT_LINT_RUFF"
# A site is exempt only when its own line names the code in a noqa comment and gives a reason:
# "# noqa: BLE001 - <reason>". Blanket noqa, reasonless noqa and file-level "ruff: noqa" never exempt.
_REASONED_NOQA = r"#\s*noqa:[^#]*\b{code}\b[^#]*\s-\s*\S"

_COMMON_FIX = (
    'If degrading really is the product decision, write "# noqa: {code} - <reason degrading is '
    'safe>"; reviewers check the reason. Do not add the file to per-file-ignores and do not add '
    "a baseline entry."
)
AGENT_TEXT = {
    "BLE001": (
        "BLE001 broad except in product code. Why banned: a swallowed exception hides real "
        "failures, and in audit or redaction paths it silently breaks a hard repo invariant. "
        "Fix: catch the specific exception you expect, or let it propagate. For audit writes "
        "use core.audit.audit_and_commit (fails closed). " + _COMMON_FIX.format(code="BLE001")
    ),
    "S110": (
        "S110 try-except-pass in product code. Why banned: a silently swallowed exception hides "
        "real failures, and in audit or redaction paths it silently breaks a hard repo invariant. "
        "Fix: catch the specific exception you expect and handle or log it, or let "
        "it propagate. For audit writes use core.audit.audit_and_commit (fails closed). "
        + _COMMON_FIX.format(code="S110")
    ),
}


class LintError(Exception):
    """Usage or tool failure: the wrapper exits 2."""


def find_ruff(explicit: str | None) -> str:
    candidate = explicit or os.environ.get(RUFF_ENV) or shutil.which("ruff")
    if not candidate:
        raise LintError(f"ruff not found: pass --ruff, set {RUFF_ENV}, or put ruff on PATH")
    return candidate


def run_ruff(ruff: str, root: Path, args: list[str]) -> list[dict]:
    cmd = [ruff, "check", *args, "--output-format", "json", "--no-cache"]
    try:
        proc = subprocess.run(cmd, cwd=root, capture_output=True, text=True, check=False)
    except OSError as exc:
        raise LintError(f"cannot run ruff ({ruff}): {exc}") from exc
    if proc.returncode not in (0, 1):
        raise LintError(f"ruff exited {proc.returncode}: {proc.stderr.strip() or proc.stdout.strip()}")
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise LintError(f"ruff output is not JSON ({exc}): {proc.stdout[:200]!r}") from exc
    if not isinstance(data, list):
        raise LintError("ruff JSON output is not a list")
    return data


def _normalise(raw: list[dict], root: Path) -> list[dict]:
    """Reduce ruff JSON to path (relative to root, posix), line, col, code, message, text."""
    cache: dict[str, list[str]] = {}
    out = []
    for item in raw:
        try:
            filename = Path(item["filename"])
            row = int(item["location"]["row"])
            col = int(item["location"]["column"])
            code = item.get("code") or "SYNTAX"
            message = item["message"]
        except (KeyError, TypeError, ValueError) as exc:
            raise LintError(f"unexpected ruff JSON entry: {item!r}") from exc
        try:
            rel = filename.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            rel = filename.as_posix()
        if rel not in cache:
            try:
                cache[rel] = filename.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                cache[rel] = []
        lines = cache[rel]
        text = lines[row - 1].strip() if 0 < row <= len(lines) else ""
        out.append(
            {"path": rel, "line": row, "col": col, "code": code, "message": message, "text": text}
        )
    out.sort(key=lambda f: (f["path"], f["line"], f["col"], f["code"]))
    return out


def collect(ruff: str, root: Path) -> tuple[list[dict], list[dict]]:
    """Return (project findings, agent-code findings)."""
    project = _normalise(run_ruff(ruff, root, ["."]), root)
    paths = [p for p in PRODUCT_PATHS if (root / p).exists()]
    agent: list[dict] = []
    if paths:
        # --ignore-noqa: ruff must not honour any noqa itself; reasoned ones are filtered below.
        agent_args = [
            "--isolated", "--ignore-noqa", "--target-version", "py311",
            "--select", ",".join(AGENT_CODES), *paths,
        ]
        found = _normalise(run_ruff(ruff, root, agent_args), root)
        # Syntax errors come from the project pass; here only the agent codes count.
        agent = [
            f for f in found
            if f["code"] in AGENT_CODES and not re.search(_REASONED_NOQA.format(code=f["code"]), f["text"])
        ]
    return project, agent


def _key(finding: dict) -> tuple[str, str, str]:
    return (finding["path"], finding["code"], finding["text"])


def load_baseline(path: Path) -> Counter:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return Counter(
            {(e["path"], e["code"], e["line"]): int(e["count"]) for e in data["entries"]}
        )
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise LintError(f"cannot read baseline {path}: {exc}") from exc


def write_baseline(path: Path, agent: list[dict]) -> int:
    counts = Counter(_key(f) for f in agent)
    entries = [
        json.dumps({"path": p, "code": c, "line": t, "count": n}, ensure_ascii=False)
        for (p, c, t), n in sorted(counts.items())
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    body = '{"version": 1, "entries": [\n' + ",\n".join(entries) + ("\n" if entries else "") + "]}\n"
    path.write_text(body, encoding="utf-8")
    return len(entries)


def apply_baseline(agent: list[dict], baseline: Counter) -> tuple[list[dict], int]:
    """Drop findings matched by the baseline (up to the count). Returns (remaining, stale)."""
    remaining_budget = Counter(baseline)
    remaining = []
    for finding in agent:  # already sorted, so the earliest sites are the ones matched
        key = _key(finding)
        if remaining_budget[key] > 0:
            remaining_budget[key] -= 1
        else:
            remaining.append(finding)
    stale = sum(v for v in remaining_budget.values() if v > 0)
    return remaining, stale


def _escape_data(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_property(value: str) -> str:
    return _escape_data(value).replace(":", "%3A").replace(",", "%2C")


def _annotation_path(root: Path, rel: str) -> str:
    base = Path(os.environ.get("GITHUB_WORKSPACE") or os.getcwd())
    try:
        return (root / rel).resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return rel


def report(findings: list[dict], root: Path, with_agent_text: bool) -> None:
    gha = bool(os.environ.get("GITHUB_ACTIONS"))
    for f in findings:
        print(f"{f['path']}:{f['line']}:{f['col']} {f['code']} {f['message']}")
        if with_agent_text and f["code"] in AGENT_TEXT:
            print(f"    {AGENT_TEXT[f['code']]}")
        if gha:
            text = f"{f['code']} {f['message']}"
            if with_agent_text and f["code"] in AGENT_TEXT:
                text += "\n" + AGENT_TEXT[f["code"]]
            file = _escape_property(_annotation_path(root, f["path"]))
            print(f"::error file={file},line={f['line']},col={f['col']}::{_escape_data(text)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="backend directory")
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--ruff", help=f"ruff executable (default: ${RUFF_ENV} or PATH)")
    parser.add_argument(
        "--write-baseline", action="store_true",
        help="regenerate the baseline from the current tree (AGU-LINT-PY only; the ratchet refuses growth)",
    )
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        root = args.root.resolve()
        if not root.is_dir():
            raise LintError(f"--root is not a directory: {root}")
        ruff = find_ruff(args.ruff)
        project, agent = collect(ruff, root)
        if args.write_baseline:
            n = write_baseline(args.baseline, agent)
            print(f"wrote {n} baseline entries ({len(agent)} sites) to {args.baseline}")
            return 0
        baseline = load_baseline(args.baseline)
    except LintError as exc:
        print(f"agent_lint: error: {exc}", file=sys.stderr)
        return 2

    new, stale = apply_baseline(agent, baseline)
    report(project, root, with_agent_text=False)
    report(new, root, with_agent_text=True)
    if stale:
        print(f"note: {stale} baseline site(s) no longer exist; delete them from the baseline")
    total = len(project) + len(new)
    if total:
        print(f"agent_lint: {total} finding(s) ({len(project)} project, {len(new)} agent-code)")
        return 1
    print(f"agent_lint: ok ({len(agent)} baselined site(s) tolerated)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
