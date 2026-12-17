#!/usr/bin/env python3
"""Look up owner-decision rows without printing the whole file (DOCS-QUEUE-CLI). Read-only, stdlib only.

Usage (run from the repo root):
    python3 scripts/decisions.py find TEXT [--ref R] [--full]   matching rows as path:line: row, each cut to 1500 characters
    python3 scripts/decisions.py get ID [--ref R]               the full row whose first cell starts with ID

Everything is read with `git ls-tree` and `git show REF:path` (default ref origin/main). Nothing is written, no
network call is made. The owner-decisions files are found by the licence gate's glob and every match is read.
Only table rows are searched, case-insensitively.

Exit codes: 0 found; 1 not found, or the ref cannot be read.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # read-only: do not leave __pycache__ beside the scripts

import argparse
import fnmatch
import os
import re
import signal
import subprocess
from typing import NoReturn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pr_licence_gate as gate  # noqa: E402  OWNER_GLOB: one copy of the owner-decisions glob
from queue_drift import cells  # noqa: E402

ROW_CAP = 1500


def die(msg: str) -> NoReturn:
    print(f"decisions.py: {msg}", file=sys.stderr)
    raise SystemExit(1)


def table_rows(ref: str) -> list[tuple[str, int, str]]:
    """(path, 1-based line, row text) for every table row of every owner-decisions file."""
    try:
        names = gate._git(".", "ls-tree", "-r", "--name-only", ref).splitlines()
    except (subprocess.CalledProcessError, OSError) as e:
        die(f"cannot read ref {ref}: {getattr(e, 'stderr', '') or e}".strip())
    paths = sorted(n for n in names if fnmatch.fnmatchcase(n, gate.OWNER_GLOB))
    if not paths:
        die(f"no owner-decisions file found at {ref}")
    return [
        (p, n, line)
        for p in paths
        for n, line in enumerate((gate._show(".", ref, p) or "").splitlines(), 1)
        if line.startswith("|")
    ]


def cmd_find(a) -> int:
    needle = a.text.lower()
    hits = [(p, n, row) for p, n, row in table_rows(a.ref) if needle in row.lower()]
    if not hits:
        die(f"no decision row contains {a.text!r} at {a.ref}")
    for p, n, row in hits:
        print(f"{p}:{n}: {row if a.full or len(row) <= ROW_CAP else row[:ROW_CAP - 3] + '...'}")
    return 0


def cmd_get(a) -> int:
    rx = re.compile(rf"^{re.escape(a.id)}(?![A-Za-z0-9-])")
    hits = [(p, n, row) for p, n, row in table_rows(a.ref) if rx.match(re.sub(r"[`*~]", "", cells(row)[0]).strip())]
    if not hits:
        die(f"{a.id}: no such decision row at {a.ref}")
    for p, n, row in hits:
        print(f"{p}:{n}: {row}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ref = argparse.ArgumentParser(add_help=False)
    ref.add_argument("--ref", default="origin/main", help="git ref to read (default origin/main)")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("find", parents=[ref])
    f.add_argument("text")
    f.add_argument("--full", action="store_true", help="do not cut rows at 1500 characters")
    f.set_defaults(fn=cmd_find)
    g = sub.add_parser("get", parents=[ref])
    g.add_argument("id")
    g.set_defaults(fn=cmd_get)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # `| head` ends quietly
    raise SystemExit(main())
