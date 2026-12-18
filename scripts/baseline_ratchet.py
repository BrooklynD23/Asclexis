#!/usr/bin/env python3
"""Baselines only shrink (AGU-BASELINE-RATCHET, owner AGENTIC-UP-Q1 and Q5).

Compares every scripts/baselines/*.json and src/frontend/eslint-suppressions.json at the PR head with
the same file at the MERGE BASE of --base-ref and --head. It never compares with the current tip of
main: when another PR adds baseline entries to main after this PR branched, this PR must stay green.
If the merge base cannot be computed (shallow history, bad ref) it exits 2. It never falls back to the tip.

Each file becomes a {key: count} multiset:
  - an object with an `entries` list (ruff.json, layers.json): key = the canonical JSON of the entry
    minus `count`, count = entry["count"] if present else 1, equal keys are summed; other top-level keys
    (version, description) are ignored;
  - otherwise a nested object whose leaves are ints (route_direct_calls.json, eslint-suppressions.json):
    key = the leaf's key path joined with " > ", count = the int;
  - anything else (bool or non-int leaf, a list outside `entries`, invalid JSON) exits 2.
Every head file is parsed even when it did not change, so a PR that introduces an unsupported shape fails
in that same PR.

A key that is new at head, or a count above base, fails with the line printed by `report` below.
Removed entries, lowered counts, deleted files and identical files pass.

A file that is new at head passes only when no tracked check reads it yet. "Reads it" means: at the merge
base, `git grep` under scripts/, src/ and .github/ finds the file's repo path in some other file. Then
every key of the new file counts as new (old = 0). The row that adds a baseline and its checker shows the
checker's own planted-violation test instead.

Exit codes: 0 no growth, 1 growth, 2 usage error, git error or unparseable file (fail closed).
Stdlib and git only (Python 3.11).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys

ESLINT_SUPPRESSIONS = "src/frontend/eslint-suppressions.json"
BASELINES_DIR = "scripts/baselines"
READER_PATHSPECS = ("scripts", "src", ".github")

WHY = (
    "Why banned: baselines hold old violations so they can be paid down; a new entry hides a new "
    "violation. Fix: fix the new site instead. The baseline may only shrink."
)


class RatchetError(Exception):
    """Anything that must fail closed (exit 2)."""


def git(root: str, *args: str, ok: tuple[int, ...] = (0,)) -> subprocess.CompletedProcess[bytes]:
    try:
        proc = subprocess.run(["git", "-C", root, *args], capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RatchetError(f"cannot run git: {exc}") from exc
    if proc.returncode not in ok:
        detail = proc.stderr.decode("utf-8", "replace").strip()
        raise RatchetError(f"git {' '.join(args)} failed ({proc.returncode}): {detail}")
    return proc


def resolve(root: str, ref: str) -> str:
    out = git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", ok=(0, 1))
    sha = out.stdout.decode().strip()
    if out.returncode != 0 or not sha:
        raise RatchetError(f"cannot resolve ref {ref!r} to a commit")
    return sha


def merge_base(root: str, base_sha: str, head_sha: str) -> str:
    out = git(root, "merge-base", base_sha, head_sha, ok=(0, 1))
    sha = out.stdout.decode().strip()
    if out.returncode != 0 or not sha:
        raise RatchetError(
            f"cannot compute the merge base of {base_sha[:12]} and {head_sha[:12]} "
            "(shallow history? run `git fetch --unshallow`). Not falling back to the tip of the base ref."
        )
    return sha


def is_baseline_path(path: str) -> bool:
    if path == ESLINT_SUPPRESSIONS:
        return True
    return bool(re.fullmatch(re.escape(BASELINES_DIR) + r"/[^/]+\.json", path))


def baseline_paths(root: str, sha: str) -> list[str]:
    out = git(root, "ls-tree", "-r", "--name-only", "-z", sha, "--", BASELINES_DIR, ESLINT_SUPPRESSIONS)
    paths = out.stdout.decode("utf-8").split("\0")
    return sorted(p for p in paths if p and is_baseline_path(p))


def read_json(root: str, sha: str, path: str) -> object:
    raw = git(root, "show", f"{sha}:{path}").stdout
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise RatchetError(f"{path} at {sha[:12]} is not valid JSON: {exc}") from exc


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def normalise(data: object, label: str) -> dict[str, int]:
    """Turn one parsed baseline file into {key: count}. Raises RatchetError on any unsupported shape."""
    if not isinstance(data, dict):
        raise RatchetError(f"{label}: unsupported shape (top level is {type(data).__name__}, not an object)")
    counts: dict[str, int] = {}
    if "entries" in data:
        entries = data["entries"]
        if not isinstance(entries, list):
            raise RatchetError(f"{label}: unsupported shape ('entries' is not a list)")
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict):
                raise RatchetError(f"{label}: entries[{i}] is not an object")
            count = entry.get("count", 1)
            if not _is_int(count):
                raise RatchetError(f"{label}: entries[{i}] count is not an int: {count!r}")
            rest = {k: v for k, v in entry.items() if k != "count"}
            key = json.dumps(rest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            counts[key] = counts.get(key, 0) + count
        return counts

    def walk(node: object, path: tuple[str, ...]) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, (*path, k))
        elif _is_int(node) and path:
            counts[" > ".join(path)] = node
        else:
            where = " > ".join(path) or "(top level)"
            raise RatchetError(f"{label}: unsupported value at {where}: {node!r} (only ints and objects)")

    walk(data, ())
    return counts


def readers_at(root: str, sha: str, path: str) -> list[str]:
    """Tracked files under scripts/, src/ and .github/ at `sha` that name `path` (the file itself excluded)."""
    out = git(root, "grep", "-F", "-l", "-e", path, sha, "--", *READER_PATHSPECS, ok=(0, 1))
    found = []
    for line in out.stdout.decode("utf-8", "replace").splitlines():
        name = line.split(":", 1)[1] if ":" in line else line
        if name != path:
            found.append(name)
    return sorted(found)


def report(path: str, key: str, old: int, new: int) -> str:
    return f"Baseline grew: {path} {key} ({old} to {new}). {WHY}"


def check(root: str, base_ref: str, head_ref: str) -> list[str]:
    head_sha = resolve(root, head_ref)
    base_sha = merge_base(root, resolve(root, base_ref), head_sha)
    head_paths = baseline_paths(root, head_sha)
    base_paths = set(baseline_paths(root, base_sha))

    # Parse everything first so an unsupported shape fails closed even when nothing grew.
    head_counts = {p: normalise(read_json(root, head_sha, p), p) for p in head_paths}
    base_counts = {p: normalise(read_json(root, base_sha, p), p) for p in sorted(base_paths)}

    lines: list[str] = []
    for path in head_paths:
        new_file = path not in base_paths
        old_counts = base_counts.get(path, {})
        readers = readers_at(root, base_sha, path) if new_file else []
        if new_file and readers:
            old_counts = {}
        elif new_file:
            continue
        grown = [
            report(path, key, old_counts.get(key, 0), new)
            for key, new in head_counts[path].items()
            if new > old_counts.get(key, 0)
        ]
        if new_file and not grown:
            grown = [report(path, "(new file, no entries)", 0, 0)]
        lines.extend(grown)
        if new_file:
            lines.append(
                f"{path} is new in this PR and is already read by tracked files at the merge base "
                f"({', '.join(readers)}), so every entry counts as new."
            )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fail when a baseline file grows against the merge base.")
    parser.add_argument("--repo-root", default=".", help="git checkout to compare in (default: .)")
    parser.add_argument("--base-ref", default="origin/main", help="the branch the PR merges into (default: origin/main)")
    parser.add_argument("--head", default="HEAD", help="the PR head (default: HEAD)")
    args = parser.parse_args(argv)  # a usage error exits 2 by itself
    try:
        lines = check(args.repo_root, args.base_ref, args.head)
    except RatchetError as exc:
        print(f"baseline_ratchet: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - fail closed on anything unforeseen
        print(f"baseline_ratchet: unexpected {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(line)
    return 1 if lines else 0


if __name__ == "__main__":
    sys.exit(main())
