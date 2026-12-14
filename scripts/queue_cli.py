#!/usr/bin/env python3
"""Read one build-program queue row without printing the whole queue (DOCS-QUEUE-CLI). Read-only, stdlib only.

Usage (run from the repo root):
    python3 scripts/queue_cli.py get ID [--ref R] [--json]   the row's cells plus its source file and line
    python3 scripts/queue_cli.py ready [--ref R]             READY rows: id, lane, est h, kind cut to 80 characters
    python3 scripts/queue_cli.py plan ID [--ref R]           the plan sections the row links to, nothing else
    python3 scripts/queue_cli.py licence ID [--ref R]        the row's expanded licence tokens
    python3 scripts/queue_cli.py search TEXT [--ref R]       matching ids, file:line and a 200-character snippet

Everything is read with `git ls-tree` and `git show REF:path` (default ref origin/main). Nothing is written,
no network call is made. The queue file and the owner-decisions files are found by the licence gate's globs,
and every queue-archive file in the queue's folder is read too (not just the last-sorted one). Rows come from
queue_drift.parse; licence tokens come from pr_licence_gate. Output is tab-separated, one row per line.

Exit codes: 0 found; 1 not found, or the ref or queue cannot be read.
"""
from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # read-only: do not leave __pycache__ beside the scripts

import argparse
import fnmatch
import json
import os
import posixpath
import re
import signal
import subprocess
from typing import NoReturn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pr_licence_gate as gate  # noqa: E402  QUEUE_GLOB, licence_tokens, expand: one copy of the licence rules
from queue_drift import bucket, cells, parse  # noqa: E402  the only queue parser

ARCHIVE_GLOB = "queue-archive-*.md"
KIND_CAP, SNIPPET_CAP = 80, 200
LINK = re.compile(r"\]\(([^)#\s]+\.md)#([^)\s]+)\)")


def die(msg: str) -> NoReturn:
    print(f"queue_cli.py: {msg}", file=sys.stderr)
    raise SystemExit(1)


def show(ref: str, path: str) -> str | None:
    return gate._show(".", ref, path)


def queue_files(ref: str) -> list[str]:
    """Every queue file, then every archive file in the same folder, each group sorted."""
    try:
        names = gate._git(".", "ls-tree", "-r", "--name-only", ref).splitlines()
    except (subprocess.CalledProcessError, OSError) as e:
        die(f"cannot read ref {ref}: {getattr(e, 'stderr', '') or e}".strip())
    queues = sorted(n for n in names if fnmatch.fnmatchcase(n, gate.QUEUE_GLOB))
    if not queues:
        die(f"no build queue found at {ref}")
    folders = {posixpath.dirname(q) for q in queues}
    archives = sorted(
        n for n in names
        if posixpath.dirname(n) in folders and fnmatch.fnmatchcase(posixpath.basename(n), ARCHIVE_GLOB)
    )
    return queues + archives


def clean_id(cell: str) -> str:
    return re.sub(r"[`*~]", "", cell).strip()


def load_rows(ref: str) -> list[dict]:
    """parse() rows from every queue and archive file, each with its file and 1-based line."""
    out: list[dict] = []
    for path in queue_files(ref):
        text = show(ref, path) or ""
        lines, at = text.splitlines(), 0
        for r in parse(text):
            while at < len(lines):  # parse() yields rows in file order, so one forward scan finds each line
                cs = cells(lines[at]) if lines[at].startswith("|") else []
                at += 1
                if cs and clean_id(cs[0]) == r["i"] and r["t"] in cs:
                    r["line"] = at
                    break
            out.append({**r, "file": path, "line": r.get("line", 0)})
    return out


def describe(r: dict) -> dict:
    return {"at": f"{r['file']}:{r['line']}", "status": r["t"][:KIND_CAP]}


def find_row(ref: str, row_id: str) -> dict:
    """The row for an id. An id can appear twice (done early, READY later): return the single row that is not
    done, with the others listed under "duplicates". With 0 or 2+ open rows there is no safe pick: report every hit."""
    hits = [r for r in load_rows(ref) if r["i"] == row_id]
    if not hits:
        die(f"{row_id}: no such row at {ref}")
    open_rows = [r for r in hits if bucket(r, {}) != "done"]
    if len(hits) > 1 and len(open_rows) != 1:
        listing = "".join(f"\n  {h['file']}:{h['line']}  {h['t'][:KIND_CAP]}" for h in hits)
        die(f"{row_id}: ambiguous, {len(hits)} rows and {len(open_rows)} not done at {ref}:{listing}")
    chosen = open_rows[0] if len(hits) > 1 else hits[0]
    return {**chosen, "duplicates": [describe(h) for h in hits if h is not chosen]}


def cmd_get(a) -> int:
    r = find_row(a.ref, a.id)
    if a.json:
        print(json.dumps({"id": r["i"], "file": r["file"], "line": r["line"], "section": r["s"], "cells": r["c"], "duplicates": r["duplicates"]}, indent=2))
        return 0
    print(f"{r['i']}\t{r['file']}:{r['line']}\nsection: {r['s']}")
    for d in r["duplicates"]:
        print(f"also: {d['at']}  {d['status']}")
    for header, cell in r["c"].items():
        print(f"{header}: {cell}")
    return 0


def cmd_ready(a) -> int:
    for r in load_rows(a.ref):
        if bucket(r, {}) == "ready":
            print("\t".join([r["i"], r["l"], r["c"].get("est h", ""), r["k"][:KIND_CAP]]))
    return 0


def cmd_plan(a) -> int:
    r = find_row(a.ref, a.id)
    seen, printed = set(), 0
    for cell in r["c"].values():
        for rel, anchor in LINK.findall(cell):
            path = posixpath.normpath(posixpath.join(posixpath.dirname(r["file"]), rel))
            if (path, anchor) in seen:
                continue
            seen.add((path, anchor))
            section = gate._section(show(a.ref, path) or "", anchor)
            if not section:
                print(f"queue_cli.py: WARN {path}#{anchor} not found at {a.ref}", file=sys.stderr)
                continue
            print(f"== {path}#{anchor} ==\n{section}")
            printed += 1
    if not printed:
        die(f"{a.id}: no plan section linked from the row")
    return 0


def cmd_licence(a) -> int:
    r = find_row(a.ref, a.id)
    out: list[str] = []
    for raw in gate.licence_tokens(r, r["file"], lambda p: show(a.ref, p)):
        out += [t for t in gate.expand(raw) if t not in out]
    print("\n".join(out))
    return 0


def cmd_search(a) -> int:
    needle, found = a.text.lower(), 0
    for r in load_rows(a.ref):
        flat = " | ".join(r["c"].values())
        at = flat.lower().find(needle)
        if at >= 0:
            print("\t".join([r["i"], f"{r['file']}:{r['line']}", flat[max(0, at - 60):][:SNIPPET_CAP]]))
            found += 1
    if not found:
        die(f"no row contains {a.text!r} at {a.ref}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ref = argparse.ArgumentParser(add_help=False)
    ref.add_argument("--ref", default="origin/main", help="git ref to read (default origin/main)")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("get", parents=[ref])
    g.add_argument("id")
    g.add_argument("--json", action="store_true")
    g.set_defaults(fn=cmd_get)
    sub.add_parser("ready", parents=[ref]).set_defaults(fn=cmd_ready)
    for name, fn in (("plan", cmd_plan), ("licence", cmd_licence)):
        p = sub.add_parser(name, parents=[ref])
        p.add_argument("id")
        p.set_defaults(fn=fn)
    s = sub.add_parser("search", parents=[ref])
    s.add_argument("text")
    s.set_defaults(fn=cmd_search)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)  # `| head` ends quietly
    raise SystemExit(main())
