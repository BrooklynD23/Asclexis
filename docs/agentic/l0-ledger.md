# L0 ledger and automatic rollover

**Status:** 2026-12-08, queue row ORCH-L0-LEDGER. Owner answers AGENT-ARCH-Q1 "Yes, automatically (Recommended)" and AGENT-ARCH-Q4 "Yes (Recommended)" (2026-12-08, [owner-decisions](../capstone-report/owner-decisions-2026-09-27.md)). It adds to [orchestration.md](orchestration.md) §6; it does not replace it.

L0 is the main Claude Code session. A long context costs money on every turn and can end without warning. So L0 keeps a small ledger file, and starts a fresh context from it before the old one gets too large. The empty ledger is [l0-ledger-template.md](l0-ledger-template.md).

## 1. Where the ledger lives

The ledger lives outside the repository, in the quiet-box state folder: ~/hc-quiet-logs/state/ledger.md. L0 copies the template there once and edits that copy. It is not committed. Plan-level facts (rows, gates, owner answers) stay in the queue and owner-decisions; the ledger holds only what L0 needs to carry on.

## 2. Ledger format

Headings, in this order. The template has each one.

| Heading | What goes in it |
|---|---|
| Resume point | One short paragraph: what L0 was doing and the very next action. Written last, before any rollover. |
| Open PRs | One row per open PR: number, row id, full 40-hex head SHA, state (draft, CI running, red, waiting review, ready to merge). |
| Running agents and workflows | One row per agent or workflow: id, what it does, its worktree, when it started, what L0 does when it finishes. |
| Open rulings | One row per ruling still in force: id, PR-comment link, one line of what it decides. |
| Owner inbox | Non-blocking questions held for the next digest: one line each, with the PR or row it concerns. |
| Merge-queue entries | The entries L0 has given the merge queue script, once merge_queue.py is on main: PR, pinned SHA, verdict comment link, last decision. |
| Last usage figures | The figures from the usage ledger script, once usage_ledger.py is on main, with the date and the moment they were taken (wave boundary or rollover). |

Rules for the ledger:

- Full SHAs, never short ones. A short SHA cannot be pinned for a merge.
- Links, not copies. Point to the PR comment, queue row or file; do not paste its text.
- Replace stale lines. A row for a merged or closed PR is removed when L0 next edits the file.

## 3. Rollover rule (AGENT-ARCH-Q1)

L0 writes the ledger and starts a fresh context by itself, with no owner prompt, when either holds:

1. The context reaches about 120k tokens.
2. L0 is about to start a wait it expects to exceed 45 minutes.

Steps:

1. Run the pre-rollover check (section 4).
2. Run the usage ledger script with --report and record the figures (section 7).
3. Write the Resume point last, so it names the next action.
4. Start the fresh context. Its first act is to read the ledger, then `git fetch`, then re-check each open PR, agent and workflow against the ledger. The ledger is a claim; the repository and `gh` are the evidence.

Waiting never needs a rollover by itself. The wait rule (section 6) keeps short waits cheap.

## 4. Pre-rollover check

Before the old context is dropped, L0 lists every one of these and confirms each is in the ledger:

- every open PR it opened or is responsible for;
- every running agent and workflow, with its id and worktree;
- every open question, ruling and held owner question;
- every merge-queue entry.

If one is missing, L0 adds it first. It does not drop the old context with a gap. Say in the Resume point what the check found.

## 5. Rulings and digests

**Rulings.** A ruling lives in a comment on the PR it concerns, and the first line of the comment is "L0 ruling". A ruling that exists only in conversation is lost at rollover. The ledger holds the link, not the text.

**Digest rule (AGENT-ARCH-Q4).**

- No single-event reports. L0 does not message the owner for each merge, each green check or each finished agent.
- L0 publishes one digest at each wave boundary.
- Non-blocking owner questions are held in the Owner inbox until three are queued or the wave ends, then asked together.
- Blocking questions go out at once. A question blocks when no other row can move without the answer, or when the next step is a merge or an ask-first file that the owner must sign.

## 6. Wait rule

No wait is longer than 270 s. A longer wait is done by a script, not by L0. Why: the prompt cache lasts about 5 minutes; a longer wait forces the whole context to be written again on the next turn. This repeats the wait rule in [recurring-failures.md](recurring-failures.md) (queue row ORCH-WAIT-270).

## 7. Usage figures

At every wave boundary and at every rollover, L0 runs the usage ledger script (usage_ledger.py, once on main) with --report and writes the figures into Last usage figures. Until that script is on main, L0 writes "not measured" there. It does not estimate.

The merge queue script (merge_queue.py) and the CI digest script (ci_digest.py) are separate queue rows. Each is named here only so L0 knows where its entries go; once on main, L0 uses them as their own docs say.
