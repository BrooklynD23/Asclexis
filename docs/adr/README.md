# Architecture decision records

An ADR here records one decision that is hard to reverse, surprising without context, and a real trade-off, so a later reader or agent does not re-argue it. An ADR that records an owner decision quotes that decision's row verbatim and never restates or shortens it. A proposed ADR (status `proposed`) says "the owner has not decided this" and quotes nothing. `docs/INDEX.md` lists the ADRs.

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
