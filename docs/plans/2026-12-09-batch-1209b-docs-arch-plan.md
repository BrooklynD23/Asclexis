# BATCH-1209B: docs architecture (queue CLI, archive, changelog split, transcripts out)

**Last Updated:** 2026-12-14 (BATCH-1214A: the queue CLI is scripts/queue_cli.py, not scripts/queue.py, which shadows the stdlib queue module; owner QUEUE-CLI-NAME-Q "Rename to queue_cli.py (Recommended)"; the DOCS-ARCH-Q3 option text quoted in owner-decisions is unchanged)
**Owner:** PM-DOCS (L1), for L0
**Refresh Trigger:** a merge of any row below, or an owner answer that changes DOCS-ARCH-Q1 to DOCS-ARCH-Q4.

Source: the docs-architecture recommendation of 2026-12-09 (measured on `origin/main` @ `234959f4`; kept off-repo by L0). Owner answers of 2026-12-09: DOCS-ARCH-Q1 to DOCS-ARCH-Q4 in [owner-decisions](../capstone-report/owner-decisions-2026-09-27.md), verbatim. Build order, from savings divided by effort: transcripts out, CLI, gate, then the moves, then the rules index and the size lint. Sonnet implements (effort high), Haiku (effort medium) runs tests only, Opus reviews.

Measured cost today, from the recommendation (tokens estimated at 4 bytes per token):

| Lookup | Today (median) | After the CLI and the moves |
|---|---|---|
| Grep one queue row id | about 14.6k tokens (58 KB) | `queue_cli.py get` about 200 |
| Grep one owner decision | about 6.6k (26 KB) | `decisions.py find` about 120 |
| build-item reads its row (`git show` the whole queue) | about 254k, truncated | about 200 |
| Builder start-up rules reading | about 33.5k | about 8.5k |

Rules for every row here:
- Every gate or lint change is shown failing on a planted violation and passing on the real tree, with the command output in the PR body.
- No row rewrites git history. Every move is verbatim, and git history keeps the old bytes.
- New scripts find the queue, archive and owner-decisions files by glob and never name them (HC-SLG-012, `scripts/change_scope.py`).

## A. DOCS-TRANSCRIPTS-OUT

Owner DOCS-ARCH-Q2 "Off-repo, private (Recommended)".
- Delete the 10 RSI telemetry logs `docs/agentic/rsi-runs/*/rsi-log.jsonl` and `docs/agentic/rsi-runs/*/session-log.jsonl` (10,449,136 bytes). A private copy with `SHA256SUMS` stays off-repo in the owner's quiet-log folder.
- Commit only `docs/archive/evidence-manifest.md` (path, bytes, lines, sha256). Update `docs/agentic/rsi-runs/README.md` so new runs commit only `summary.json`. Add one line to `docs/archive/README.md`.
- rsi-loop.js already reads only the committed `summary.json` files, so no workflow change is needed.
- Add docs_lint rule DOC-014 to `scripts/docs_lint.py`, with tests in `src/backend/tests/test_docs_lint.py`: no `.jsonl`, `.log` or `.gz` under docs/agentic/, and no file there over 200,000 bytes.
- Scan result before removal: the deterministic regex scan found 0 hits of any type (passwords, tokens, API keys, emails, phones, SSN shapes, names after "Patient"). The logs hold fixed metadata fields only.
- Whether to rewrite git history is a separate owner decision, and this row does not do it.

## B. DOCS-QUEUE-CLI

Owner DOCS-ARCH-Q3 "Markdown + archive + CLI (Recommended)".
- Add `scripts/queue_cli.py`, read-only and stdlib only. It reads from a git ref (default `origin/main`) and parses rows with queue_drift.parse; it has no second parser. It reads the queue file plus every queue-archive-*.md file in the same folder, found by glob.
  - `get ID [--ref R] [--json]`: the row's cells plus its source file and line.
  - `ready`: open rows whose status is READY, one line each (id, lane, est h, kind cut to 80 characters).
  - `plan ID`: the linked plan sections only.
  - `licence ID`: the expanded licence tokens. It reuses licence_tokens and expand from the licence gate script by import, without editing the gate.
  - `search TEXT`: matching ids with 200-character snippets.
- Add `scripts/decisions.py`, also read-only:
  - `find TEXT [--full]`: matching decision rows, each capped at 1,500 characters, with line numbers.
  - `get ID`.
- Tests go in `src/backend/tests/test_queue_cli.py`, on fixture files in a temporary git repo. They cover: an unknown id exits non-zero; a row in the archive file is found; output is capped; the CLIs write nothing.
- In `.claude/workflows/build-item.js`, change only the `ROW_READ` text, to `python3 scripts/queue_cli.py get ${ID} --ref origin/main --json`, so the builder stops printing the whole queue.
- Owner merge (harness file).

## C. DOCS-GATE-ARCHIVE

Owner DOCS-ARCH-Q4 "Yes, all three (Recommended)". `pr_licence_gate.py` and `test_pr_licence_gate.py` are ask-first (owner 1e), so the owner merges this row.
- In `scripts/pr_licence_gate.py`, `_find` (it returns `sorted(names)[-1]`, so today it silently reads only the last-sorted match) becomes `_find_all`.
- `load_live` reads the queue file plus every `queue-archive-*.md` from the live ref, never from the PR head, and keeps section headings. It reads every owner-decisions match.
- `scripts/queue_drift.py` takes several queue paths.
- Tests go in `src/backend/tests/test_pr_licence_gate.py` and `src/backend/tests/test_queue_drift.py`, using `tmp_path` fixtures, with no new files under the fixtures folder. They must show:
  - a row in the archive file still licenses its PR;
  - a duplicate id across queue and archive gives a WARN;
  - a file named like a changelog is never the one chosen;
  - **a PR cannot license itself**: a row added only on the PR head, in either the queue or an archive file, licenses nothing.
- Acceptance: `python3 scripts/pr_licence_gate.py --backtest 50` gives identical verdicts before and after. Paste both outputs in the PR.

## D. DOCS-CHANGELOG-SPLIT

Owner DOCS-ARCH-Q1 "Yes (Recommended)". Runs after DOCS-GATE-ARCHIVE is merged, in a quiet window with no open docs batch.
- Move verbatim, each under a "Historical Reference" banner (DOC-013):
  - queue.md line 3 ("Last Updated", about 51k characters) and the dated preamble bullets, to `docs/archive/changelogs/queue-2026.md`;
  - owner-decisions line 3 (about 26k characters), to `docs/archive/changelogs/owner-decisions-2026.md`.
- Each "Last Updated" becomes one dated line under 300 characters that links the changelog file.
- The changelogs sit outside both gate globs on purpose.
- Before and after: for every open PR, the licence gate gives the same verdict (a script loop, output in the PR).
- Human merge, because it touches owner-decisions.

## E. DOCS-QUEUE-ARCHIVE

Owner DOCS-ARCH-Q3. Runs only after DOCS-GATE-ARCHIVE is on main.
- Move done rows, fully done sections and the preamble status history from `queue.md` to `docs/plans/2026-10-15-build-program/queue-archive-2026.md`, verbatim and with section headings kept. Leave a one-line stub heading per archived section, so `queue.md#...` anchors still land.
- Verify with a script that the multiset of table rows before equals queue plus archive after.
- Verify that the gate gives every open PR the same licence verdict before and after. Show both runs in the PR body.

## F. DOCS-RULES-INDEX

Owner DOCS-ARCH-Q4 (AGENTS.md stub and CLAUDE.md pointer).
- Add a root `AGENTS.md` stub of 10 lines or fewer, saying "read AGENT.md and CLAUDE.md". Codex auto-loads only `AGENTS.md`.
- Add an index table at the top of `docs/agentic/recurring-failures.md`: one line per mode, with its trigger and recheck.
- Add a by-role table of contents at the top of `docs/plans/2026-10-15-build-program/RUNBOOK.md`.
- In `CLAUDE.md`, change only the recurring-failures pointer: read the index, then the modes your change touches. Fix the mode count to the measured number of sections.
- Add `docs/plans/2026-10-15-build-program/CLAUDE.md` and `docs/plans/2026-10-15-build-program/AGENTS.md`, 3 lines each: never print the queue file; use `scripts/queue_cli.py get ID`.
- Depends on DOCS-QUEUE-CLI, because the stubs name the CLI.
- Owner merge (harness file).

## G. DOCS-SIZE-LINT

- Add size budgets to `scripts/docs_lint.py`, with tests in `src/backend/tests/test_docs_lint.py`:
  - any doc under docs/ over 150 KB fails, unless it is on a named allow-list;
  - any line over 4 KB in the queue, queue-archive or owner-decisions files fails;
  - a "Last Updated" line over 300 characters fails.
- Each rule is shown failing on a planted violation and passing on the real tree.
- Depends on DOCS-CHANGELOG-SPLIT and DOCS-QUEUE-ARCHIVE being merged, or it fails at once. It touches the same files as DOCS-TRANSCRIPTS-OUT, so it waits for that row.
