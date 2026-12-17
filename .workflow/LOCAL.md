# Local settings for this repo

<!-- kit-map (read by install.py; one "key: path" per line, paths from the repo root)
agent-file: CLAUDE.md
status: .workflow/STATUS.md
parking: .workflow/PARKING_LOT.md
moves: .workflow/MOVES.md
ledger: docs/capstone-report/owner-decisions-2026-09-27.md
-->

## Where things live

- Status: `.workflow/STATUS.md` (your own notes; the build queue and its RUNBOOK stay the record of build work)
- Parking lot: `.workflow/PARKING_LOT.md`
- Moves log: `.workflow/MOVES.md`
- Ledger: the owner-decisions record, `docs/capstone-report/owner-decisions-2026-09-27.md`. Agents add to it only in the owner's own words, as before.

## Local exceptions

- Everything in `CLAUDE.md` and `AGENT.md` wins over the kit: ask-first files, the licence gate,
  the merge queue and the model routing are unchanged.
- The kit never touches `.claude/`. Workflows and subagents that run without the owner present skip
  the load check; only a session talking with the owner runs `SESSION.md`.
- "Verify before stating" here means the repo's own bar: report the command and its actual output.
