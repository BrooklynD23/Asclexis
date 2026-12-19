# Architecture decision records

An ADR here records one decision that is hard to reverse, surprising without context, and a real trade-off, so a later reader or agent does not re-argue it. Every ADR so far records a decision the owner has already made in the owner-decisions file. An ADR quotes that decision; it never restates or shortens it.

## Where the owner-decisions file stands

The owner-decisions file (`docs/capstone-report/owner-decisions-2026-09-27.md`) is the ledger. If an ADR and that file differ in any way, the owner-decisions file wins and the ADR is wrong.

## Numbering and names

Files are `NNNN-slug.md`, numbered 0001, 0002, ... in the order they are added. Find the highest number in this folder and add one. A number is never reused.

## What each ADR holds

- A title.
- A status line: `proposed`, `accepted`, `deprecated`, or `superseded by ADR-NNNN`.
- The owner-decisions row id and the owner's choice and the option text, quoted verbatim.
- One to three sentences on what was decided and why.
- A line saying the owner-decisions file wins on any difference.

## Index

| ADR | Decision | Owner-decisions row |
|---|---|---|
| [0001](0001-llm-calls-go-through-modelrunner.md) | Every LLM call goes through ModelRunner; one named exception | D7, D12 |
| [0002](0002-export-redaction-scope.md) | Only the patient's own CSV and JSON exports are exempt from redaction | D3 |
| [0003](0003-import-layers-by-ast-test.md) | Backend import layers are enforced by an AST test | AGENTIC-UP-Q2 |
