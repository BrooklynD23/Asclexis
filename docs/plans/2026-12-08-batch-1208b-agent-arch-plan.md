# BATCH-1208B — agent-architecture phase 1 rows

**Date:** 2026-12-08. **Source:** the Fable 5.2 agent-architecture audit (proposal and benchmark kept outside the repository, in the owner's quiet-box log folder `agent-arch-2026-12-08`), owner answers AGENT-ARCH-Q1 to AGENT-ARCH-Q4 and the owner instruction AUTO-MERGE-1208 (owner-decisions, 2026-12-08). Audit question Q5 (batched weekly Windows checks) is **not answered**; nothing here builds it.

**Rank.** Rows are ordered by the proposal's savings ÷ effort (its §8). The savings are the proposal's model, not a measurement; ORCH-USAGE-LEDGER is the row that measures them.

| Rank | Row | Modelled saving | Effort (days) | Saving per day |
|---|---|---|---|---|
| 1 | ORCH-WAIT-270 | 5.9% of cost (cache re-writes after 580 s waits) | 0.1 | 59 |
| 2 | ORCH-L0-LEDGER | 15.2% (L0 prompt capped near 100k) | 1 | 15 |
| 3 | ORCH-MERGE-QUEUE | part of 11.6% (no model babysits merges) | 1.5 | about 6 |
| 4 | ORCH-CI-DIGEST | 5.4% plus owner attention | 1 | 5 |
| 5 | ORCH-USAGE-LEDGER | none by itself; it is the measure for every other row | 1 | - |
| 6 | ORCH-AGENTS-BUILD, ORCH-AGENTS-REVIEW | enables ticket packs and build-item v2; ends hand-written briefs | 1.5 | - |
| 7 | ORCH-BUILD-ITEM-V2 | 2.5% plus the L1 overhead on single rows | 2 | 1 |

**Rules for every row.** Test-first (pytest `HC-XXX-NNN` names in the backend test folder). Standard library plus `gh` and `git` only. No row touches a CI workflow, the licence gate, an ask-first file or a test bound. Each PR title names its row id. Each PR runs `python3 scripts/generate_docs_index.py --check` and `python3 scripts/docs_lint.py` when it changes docs. Paths in `docs/agentic/*.md` are checked by the harness drift check, so a doc names a script with backticks only once the script is on main.

## A. ORCH-WAIT-270

The 580 s wait outlasts the 5-minute prompt cache: every wait re-writes the whole context (87 re-writes, about $36 in the baseline).

- `.claude/workflows/build-item.js`: the STYLE "HOW TO WAIT" sentence becomes a foreground Bash call with timeout 270000 and an inner `timeout 260 bash -c 'until grep -q "^EXIT=" <file>; do sleep 5; done'`; "exit 124 only means not yet" stays. No other change to the script.
- `docs/agentic/recurring-failures.md`: mode 15's description of the HOW TO WAIT rule and its recheck say 260/270 s, with one sentence on why (cache TTL; owner AGENT-ARCH-Q1 to Q4 record, 2026-12-08).
- Test: a new test asserts the STYLE text contains no wait above 270 s (no `timeout` value above 270 and no Bash timeout above 270000) in any `.claude/workflows/*.js` file: `src/backend/tests/test_wait_rule_270.py`.
- Outside the repository: L0 updates its memory note on text-only turns to the same numbers. Not part of the PR.

## B. ORCH-L0-LEDGER

Owner AGENT-ARCH-Q1 "Yes, automatically (Recommended)" and AGENT-ARCH-Q4 "Yes (Recommended)".

- `docs/agentic/l0-ledger.md` (new): the ledger format (resume point, open PRs with head SHA, running agents and workflows, open rulings, owner inbox, merge-queue entries, last usage figures); the rollover rule (L0 writes the ledger and starts a fresh context by itself at about 120k tokens, and before any wait it expects to exceed 45 minutes; no owner prompt); the pre-rollover check (list every open PR, running agent and open question, and confirm each is in the ledger before the old context is dropped); rulings live in PR comments whose first line is "L0 ruling", never only in conversation; the digest rule (no single-event reports; a digest at each wave boundary; non-blocking owner questions held until three are queued or the wave ends; blocking questions go at once); the wait rule (no wait above 270 s, or a script waits); L0 runs the usage ledger script (row E) at every wave boundary and at every rollover once it is on main.
- `docs/agentic/l0-ledger-template.md` (new): the empty ledger with every heading, for L0 to copy to its state folder outside the repository.
- `docs/agentic/orchestration.md`: one pointer line in §6 "Reports and records" to the two new files.

## C. ORCH-MERGE-QUEUE

Owner AGENT-ARCH-Q2 "Yes (Recommended)" and AUTO-MERGE-1208 (policy in `docs/agentic/harness.md` "Auto-merge policy"). Adds no merge authority beyond those rows; if the auto-mode classifier refuses the launch, L0 gives the owner one `!` line and never works around it.

Files: `scripts/merge_queue.py`, `src/backend/tests/test_merge_queue.py`, `src/backend/tests/fixtures/merge_queue/` (mocked `gh` JSON), `docs/agentic/harness.md` (the policy section names the script by path once it exists).

Behaviour:
1. Input: a JSON-lines file, one entry per PR: `pr`, `head_sha` (full 40 hex), `verdict_url` (an issue-comment URL on that PR; may be empty only for a `.md`-only BATCH PR). Only L0 writes the file.
2. For each entry it reads `gh pr view <n> --json headRefOid,mergeStateStatus,isDraft,title,files,additions,deletions,statusCheckRollup` and the verdict comment through `gh api`, and the queue from `git show origin/main:<queue glob>` with the existing queue parser (no second parser).
3. It merges, with `gh pr merge <n> --merge --match-head-commit <sha>`, only when every condition of the auto-merge policy holds. Any other state is a refusal with a reason code and a message an agent can act on; it never merges on a refusal, a missing field or an error from `gh` (fail closed).
4. `--dry-run` prints the decision for each entry and calls nothing that writes. Every decision is logged as one JSON line (time, pr, sha, decision, reasons) to a log path given by `--log`.
5. `--once` evaluates each entry once; the default loop re-evaluates pending entries with sleeps of at most 270 s and exits when every entry is merged or refused.
6. Tests cover every refusal reason in the policy, the merge path, dry run (no write call made) and a `gh` error, with `gh` replaced by a fake that returns fixture JSON and records its calls.

Review: Opus (lens: could this ever merge something that is not fully green or reviewed?), plus a Codex read-only second review. By its own policy a change to this script needs human verification: L0 or the owner merges this PR by hand.

## D. ORCH-CI-DIGEST

Owner AGENT-ARCH-Q4 "Yes (Recommended)".

Files: `scripts/ci_digest.py`, `src/backend/tests/test_ci_digest.py`.

- `wait <pr> [--max 270]`: polls `gh pr checks` until every check has completed or the limit passes, then prints one JSON line (`pending`, `green`, `red` with the failing check names, or `error`). The limit can never be set above 270 s; a caller that needs longer calls it again.
- `digest --prs <n,...> [--events <file>]`: writes a digest of at most 60 lines: merged since the last digest, red PRs with the failing job, PRs waiting on a review or a ruling, and the owner inbox count. Deterministic output order.
- Tests use a fake `gh` with fixture JSON.

## E. ORCH-USAGE-LEDGER

Owner instruction of 2026-12-08, relayed by L0: record tokens, performance and usage continuously so the work can keep being optimised.

Files: `scripts/usage_ledger.py`, `src/backend/tests/test_usage_ledger.py`, `src/backend/tests/fixtures/usage_ledger/` (synthetic transcripts only).

- Parses Claude Code session and subagent transcripts (the project's session JSONL files, the subagent JSONL files and their meta files) into **numbers only**: never message text, prompts, tool inputs or file contents, because transcripts can hold sensitive text. PR numbers are taken from tool-call arguments by pattern and stored as integers only.
- Per agent: session id, agent id, description or role, model, effort, input, cache-read, cache-write and output tokens, estimated cost, turns, tool calls by tool name, wait or poll turns (the audit's definitions), wall time, PR numbers.
- Appends one JSON line per agent to a ledger file outside the repository (default under the quiet-box log folder, `usage/ledger.jsonl`). Idempotent: a line is skipped when the same agent id and last timestamp are already in the ledger.
- `--report`: tokens per merged PR, cost per PR and wait share, this week against the previous four weeks, and the top five waste patterns as the audit defines them.
- `--statusline`: one line with today's tokens and cost and tokens per merged PR.
- Built on the audit's own scripts (ingest, waste and savings scripts in the audit folder), ported into one standard-library script; their price table and waste definitions are copied with a source note.
- A test proves that a fixture containing a secret-looking string in a message, a prompt and a tool input leaves no trace of it in the ledger line or the report.

## F. ORCH-AGENTS-BUILD and ORCH-AGENTS-REVIEW

Both rows need an owner gate before they start (see the escalation in the queue section): the agent-definition test pins exactly the five agents of owner decision D1 and does not allow an `effort` frontmatter key, so adding agents changes a test that encodes an owner decision.

- ORCH-AGENTS-BUILD: row-builder, pr-fixer, licence-gate-fixer, test-runner, repo-explorer, docs-clerk, as the proposal's §3 defines them. Files: `.claude/agents/row-builder.md`, `.claude/agents/pr-fixer.md`, `.claude/agents/licence-gate-fixer.md`, `.claude/agents/test-runner.md`, `.claude/agents/repo-explorer.md`, `.claude/agents/docs-clerk.md`, `src/backend/tests/test_claude_agent_definitions.py`, `docs/agentic/harness.md`.
- ORCH-AGENTS-REVIEW: reviewer-safety, reviewer-code, reviewer-ui, pm-lane, pr-sweeper, flake-diagnostician. Files: `.claude/agents/reviewer-safety.md`, `.claude/agents/reviewer-code.md`, `.claude/agents/reviewer-ui.md`, `.claude/agents/pm-lane.md`, `.claude/agents/pr-sweeper.md`, `.claude/agents/flake-diagnostician.md`, `src/backend/tests/test_claude_agent_definitions.py`, `docs/agentic/harness.md`. The proposal's reviewer hook in the settings file is **not** in this row (owner HOOKS-COMMIT licenses one hook only).

## G. ORCH-BUILD-ITEM-V2

Owner AGENT-ARCH-Q3 "Yes (Recommended)".

Files: `.claude/workflows/build-item.js`, `src/backend/tests/test_build_item_v2.py`.

- Accept a ticket pack in `args.pack` and skip Explore and the row-reading half of Task 0; keep an Opus Task 0 for ask-first and safety rows only.
- Accept `args.resume = {worktree, head_sha, ruling}` and continue at the builder instead of restarting.
- Return `pr_open` after the push; the CI poll in Verify goes (the merge queue waits instead).
- Reviews run in parallel by lens; a lens with a verdict for the same patch id is skipped.
- Every `agent()` call still names its model (harness drift check); no review is removed.
