#!/usr/bin/env python3
"""Agent lint: ruff with the agent rule codes, a baseline, and agent-actionable text.

AGU-LINT-PY. Stdlib only, Python 3.11. AGU-LINT-E722 adds E722 (bare `except:`), which BLE001
does not flag. AGU-LINT-E712 adds E712 (`column == True` / `== False` in SQLAlchemy filters).
E712 ignores noqa entirely: no comment hides it, only a baseline entry or the `.is_()` fix.

Two ruff runs over the backend tree (default src/backend):

1. The project config over the whole tree, exactly what the old CI step
   (`ruff check .` in src/backend) did. Every finding fails; there is no baseline
   for these (the project selects F/I/W and passes today).
2. The agent codes (BLE001, S110, E722, E712) over all of the backend tree except its
   top-level tests, migrations and data directories (ruff's own defaults already
   skip virtualenv, cache and node_modules dirs), with `--isolated`, so no
   per-file-ignores or global ignore in pyproject.toml can hide a site. A
   `# noqa: BLE001 - <reason>` comment is still honoured (E712 excepted: no noqa hides it). Findings are matched
   against scripts/baselines/ruff.json by (path, code, stripped source line)
   with a count; line numbers are not part of the key.

A baseline entry whose count exceeds the sites found is stale and also fails: the
baseline only shrinks. Baseline growth inside a PR is caught by AGU-BASELINE-RATCHET,
not here.

Exit 0 clean, 1 any non-baselined finding or stale baseline entry, 2 usage error, ruff missing, ruff
failed or its JSON could not be parsed (fail closed).
"""

from __future__ import annotations

import argparse
import glob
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

# Top-level directories of the backend tree that are not product code. Anchored to the root so a
# product package that happens to contain a "tests" directory is still linted.
NON_PRODUCT_DIRS = ("tests", "migrations", "data")
AGENT_CODES = ("BLE001", "S110", "E722", "E712")
# Codes a reasoned noqa may exempt. E712 is deliberately absent: the fix is column.is_(True), so
# no reason justifies "# noqa: E712".
NOQA_EXEMPTABLE = frozenset({"BLE001", "S110", "E722"})
RUFF_ENV = "AGENT_LINT_RUFF"
# A site is exempt only when its own line names the code in a noqa comment and gives a reason:
# "# noqa: BLE001 - <reason>". Blanket noqa, reasonless noqa and file-level "ruff: noqa" never exempt.
_REASONED_NOQA = (
    r"#\s*noqa:\s*(?:[A-Z]+\d+\s*,\s*)*{code}\b(?:\s*,\s*[A-Z]+\d+)*\s+-\s*\S"
)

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
    "E722": (
        "E722 bare except in product code. Why banned: a bare except also catches "
        "KeyboardInterrupt and SystemExit and hides real failures, and in audit or redaction "
        "paths it silently breaks a hard repo invariant. Fix: catch the specific exception you "
        "expect, or let it propagate. If a catch-all really is the product decision, write "
        '"except Exception:" with "# noqa: BLE001 - <reason degrading is safe>"; reviewers check '
        "the reason. Do not add the file to per-file-ignores and do not add a baseline entry."
    ),
    "E712": (
        "E712 in a SQLAlchemy filter. Why banned: comparing a column to True or False with == "
        "is the wrong spelling for a boolean test. Fix: write column.is_(True) or column.is_(False). Do not add "
        '"# noqa: E712"; the old pyproject comment saying SQLAlchemy needs == True was wrong. '
        "Check the column is NOT NULL: is_(True) emits IS 1, which differs from = 1 for NULL. "
        "Do not add the file to per-file-ignores and do not add a baseline entry."
    ),
}


STALE_TEXT = (
    "Why: the baseline only shrinks, and a stale allowance could be reused by a new site. "
    "Fix: lower the count / delete the entry in scripts/baselines/ruff.json."
)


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
    # --ignore-noqa: ruff must not honour any noqa itself; reasoned ones are filtered below.
    agent_args = ["--isolated", "--ignore-noqa", "--target-version", "py311",
                  "--select", ",".join(AGENT_CODES)]
    for name in NON_PRODUCT_DIRS:  # absolute patterns: a bare "tests" would also match nested dirs
        agent_args += ["--extend-exclude", glob.escape(str(root / name))]
    found = _normalise(run_ruff(ruff, root, [*agent_args, "."]), root)
    # Syntax errors come from the project pass; here only the agent codes count.
    agent = [
        f for f in found
        if f["code"] in AGENT_CODES
        and not (
            f["code"] in NOQA_EXEMPTABLE
            and re.search(_REASONED_NOQA.format(code=f["code"]), f["text"])
        )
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


def apply_baseline(agent: list[dict], baseline: Counter) -> tuple[list[dict], list[tuple]]:
    """Drop findings matched by the baseline (up to the count).

    Returns (remaining findings, stale entries as (key, baseline count, found count)).
    """
    found = Counter(_key(f) for f in agent)
    remaining_budget = Counter(baseline)
    remaining = []
    for finding in agent:  # already sorted, so the earliest sites are the ones matched
        key = _key(finding)
        if remaining_budget[key] > 0:
            remaining_budget[key] -= 1
        else:
            remaining.append(finding)
    stale = [
        (key, baseline[key], found[key]) for key in sorted(baseline) if found[key] < baseline[key]
    ]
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
        help="regenerate the baseline from the current tree (AGU-LINT-PY and AGU-LINT-E712 only; the ratchet refuses growth)",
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
    for (path, code, line), had, now in stale:
        print(f"Baseline entry no longer matches: {path} {code} '{line}' (count {had}, found {now}).")
        print(f"    {STALE_TEXT}")
    total = len(project) + len(new) + len(stale)
    if total:
        print(
            f"agent_lint: {total} finding(s) ({len(project)} project, {len(new)} agent-code, "
            f"{len(stale)} stale baseline)"
        )
        return 1
    print(f"agent_lint: ok ({len(agent)} baselined site(s) tolerated)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
