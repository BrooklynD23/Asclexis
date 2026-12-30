# BATCH-1224A plan: doctor-facing text prints the range low-to-high

**Last Updated:** 2026-12-24
**Owner:** repository owner
**Status:** PROPOSED (BATCH-1224A). The owner approves it by merging this batch; until then the row is not buildable.
**Base measured:** origin/main @ `0ba0a063` (the merge of #821).
**Refresh Trigger:** any commit to modules/export.py, modules/reference_range.py or tests/test_reference_range.py after `0ba0a063`.
**Authority:** owner RPO-EXPORT-Q "Separate small row (Recommended)" (2026-12-20, verbatim in owner-decisions).

## RANGE-EXPORT-PRINT-ORDER

**Goal.** The doctor summary and the visit-prep packet print a range stored upside down low-to-high: "(ref: 70.0-99.0)", not "(ref: 99.0-70.0)". Nothing stored changes.

**Design.** Both texts get the range from one helper, `_ref_text` in modules/export.py (callers `_format_abnormal_values` and `compose_visit_prep_packet`). The helper reads its pair through `modules.reference_range.ordered_range`, as #821 did for the assistant and the RAG context. One import line and one changed line.

**Out of scope.** `export_csv` and the JSON export stay as stored (owner D3), and so does the FHIR export. modules/redaction.py is not touched. For bounds with up to 2 decimals strict redaction behaves as before (safety review, 200,000 random inverted pairs, 0 changed). With 3 or more decimals the `phone` rule can match the digits of a range, so swapping the pair can change whether part of it is masked; the result is what main already prints for the same range stored in order. That rule is an ask-first file and is parked, not changed here.

**Files.**

| Path | new/edit | Scope |
|---|---|---|
| `src/backend/modules/export.py` | edit | one import line and the first line of `_ref_text` |
| `src/backend/tests/test_reference_range.py` | edit | the `_ref_text` READERS entry becomes "delegate"; the "print" kind text drops this row |
| `src/backend/tests/test_range_export_print_order.py` | new | HC-RXP-001..004 |

**Tests first.**

| ID | Assertion | What it would catch |
|---|---|---|
| HC-RXP-001 | doctor summary, stored 99.0/70.0: "(ref: 70.0-99.0)", never "99.0-70.0" | the summary not fixed |
| HC-RXP-002 | visit packet, the same: "(ref 70.0-99.0)" | the packet not fixed |
| HC-RXP-003 | ordered pair, 0.0/0.0, one bound, text only, nothing: identical to main | the fix leaking into another branch |
| HC-RXP-004 | the CSV export of 99.0/70.0 still holds 99.0 before 70.0 | the fix reaching the full-fidelity export |

**Prototype result.** Run in a scratch worktree on `0ba0a063` and not committed. Before the fix, HC-RXP-001 and -002 failed and the other 7 cases passed (`2 failed, 7 passed`). After the fix, the acceptance command below gave `221 passed`, and ruff was clean on the two edited files.

**Acceptance (from src/backend).** `python -m pytest tests/test_range_export_print_order.py tests/test_reference_range.py tests/test_export_ref_text.py tests/test_visit_prep_packet.py tests/test_export_redaction.py tests/test_export_api.py tests/test_layer_boundaries.py tests/test_function_size.py -q -p no:cacheprovider` passes, with HC-RXP-001 and -002 seen failing first.

**What a green suite could miss.** A third text that prints the pair without `_ref_text`. The reader census (HC-RDM-024) lists every function that names the pair, so a new one fails there.

**Gate.** No ask-first file, no migration, no dependency. Merge gate: Opus safety review (the text goes to a third party), CI green. Estimate 0.5 h. Never beside another open PR that edits tests/test_reference_range.py: #820 does, so build after #820 merges.
