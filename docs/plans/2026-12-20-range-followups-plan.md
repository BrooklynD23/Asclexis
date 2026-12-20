# BATCH-1220A plan: range print order and stale-flag repair

**Last Updated:** 2026-12-20 (owner answers recorded)
**Owner:** repository owner
**Status:** APPROVED by the owner on 2026-12-20 (owner-decisions RSF-PLAN-Q, "Approve the plan (Recommended)"); the five owner questions are answered (see "Owner answers"). RANGE-PRINT-ORDER and RANGE-STALE-FLAG-REPAIR are READY; RANGE-STALE-FLAG-CONFIRM-UI is PLANNED (after the repair row); RANGE-EXPORT-PRINT-ORDER needs a plan. RANGE-STALE-FLAG-REPAIR's merge is the owner's. Earlier status: PROPOSED (BATCH-1220A).
**Base measured:** origin/main @ `c322b07e` (the merge of #818). Every path, line, symbol and date below was read or measured there, with the command named, or is marked unverified.
**Refresh Trigger:** any commit to modules/reference_range.py, api/observations.py, api/documents.py, api/assistant.py, modules/rag.py or modules/interpret.py after `c322b07e`; an owner answer to any question in "Owner questions"; draft #264 leaving draft (it edits api/assistant.py and modules/rag.py).
**Authority:** owner answers RANGE-STALE-FLAG-Q "Plan a repair row (Recommended)" and RANGE-PRINT-ORDER-Q "Add a small row (Recommended)" (BATCH-1219D), and RSF-PLAN-Q, RSF-TRIGGER-Q, RSF-UNPROVEN-Q, RSF-CARDS-Q and RPO-EXPORT-Q of 2026-12-20 (BATCH-1220A), all verbatim in owner-decisions.

## Summary

| # | Row | What it does | est h | Depends on | Merge gate | Status |
|---|---|---|---|---|---|---|
| 1 | RANGE-PRINT-ORDER | the assistant's knowledge-fallback block and the RAG context print a stored range low-to-high | 1.5 | #804, #818 merged (met) | Opus safety review, CI green | READY |
| 2 | RANGE-STALE-FLAG-REPAIR | an explicit, audited, profile-scoped repair clears an L or H flag that the old raw recalculation wrote for a value inside an upside-down stored range: where the row proves the lab printed no L or H, or (RSF-UNPROVEN-Q) where the row has no record of the printed flag and its flag is exactly the old formula's; it deletes the saved cards and panels of repaired rows | 3.5 | #815 merged (met); owner answers (met) | owner merge | READY |
| 3 | RANGE-STALE-FLAG-CONFIRM-UI | the app shows the dry-run counts and a button that runs the repair (RSF-TRIGGER-Q) | 1.5 | RANGE-STALE-FLAG-REPAIR merged | Opus review, reviewer-ui, CI green | PLANNED |
| 4 | RANGE-EXPORT-PRINT-ORDER | the doctor summary and visit-prep packet print the range low-to-high (RPO-EXPORT-Q) | not planned | RANGE-PRINT-ORDER merged | set by its plan | needs a plan |

Total 6.5 h for rows 1-3. No row is over 4 h. No row edits an ask-first file. The design for row 2 adds no migration.

**What I am not sure of (read this before approving):**
- Which code each patient's computer ran, and when. The app is local-first, so a merge date on main is not the date a patient's install changed. Row 2 therefore decides from what each row stores, never from a date.
- How many rows are affected. No patient data was opened for this plan. The dry run of row 2 is the first count anyone will see.
- The saved-card finding in row 2 ("Saved explanation cards") is from reading modules/interpret.py, not from a run. HC-RSF-012 is the run that proves or disproves it.
- RSF-UNPROVEN-Q was answered against the recommendation: rows with no record of the printed flag are repaired when the flag matches the old formula. On code from 2026-11-03 to 2026-11-11 a lab-printed "L" or "H" was kept by a plain Verify, so such a row can be cleared when the lab's flag happens to equal the formula's. The owner accepted that; each such change is audited with the basis "formula_match", so it can be found and restored.

## Measurements and evidence

All at origin/main `c322b07e`, 2026-12-20, from the repo root unless a row says src/backend. The full clone was unshallowed for the history rows (`git fetch --unshallow`).

| Fact | Evidence | Command |
|---|---|---|
| The range helpers live in one module: ordered_range :12, value_side :25, NORMAL_FLAGS :50, observation_range_status :55, recalc_verified_flag :87, keeps_flag :99 | modules/reference_range.py | `git grep -n -E "^def \|^NORMAL_FLAGS\|keeps_flag =" -- src/backend/modules/reference_range.py` |
| Print site 1: the knowledge-fallback block prints the stored pair raw | api/assistant.py:1895-1896 (`ref_str = f"{obs.ref_low}–{obs.ref_high}"`), printed at :1936 | `git grep -n -E "ref_str = f|Reference range:" -- src/backend/api/assistant.py` |
| Print site 2: the RAG context prints the stored pair raw | modules/rag.py:429-431 (`ref_str = f"{latest.ref_low}–{latest.ref_high}{unit_sfx}"`) | `git grep -n "ref_str = f" -- src/backend/modules/rag.py` |
| The fallback function is at its size ceiling | _build_knowledge_fallback is 201 lines (:1797-1997); baseline count 201 | stdlib ast span; scripts/baselines/function_size.json entry 1 |
| The RAG function has headroom | RAGModule._get_observation_chunks is 183 lines (:335-517); baseline count 187 | the same |
| The reader census pins both print sites | tests/test_reference_range.py:844 and :887, kind "print"; READER_KINDS "print" at :835 says "(RANGE-PRINT-ORDER, parked)" | `git grep -n '"print"' -- src/backend/tests/test_reference_range.py` |
| No value-against-bound compare is allowed outside the range module | HC-RDM-022 scans api/ and modules/, skipping modules/reference_range.py | tests/test_reference_range.py:778-790 |
| Every function that names ref_low or ref_high is counted | HC-RDM-024: a new or changed function fails until READERS lists it | tests/test_reference_range.py:918-928 |
| The only writers of original_value_json | api/observations.py:499 (single Verify), api/documents.py:1376 (Verify all); nothing else writes it | `git grep -n -E "original_value_json\s*=" -- src/backend ':!src/backend/tests'` |
| Import never computes a flag | the stored flag at import is the printed one: api/documents.py:711 and :828, modules/extract.py:672-674 and :806 | `git grep -n -E "flag=" -- src/backend/api/documents.py src/backend/modules/extract.py` |
| The snapshot gained "flag" and "is_abnormal" on 2026-11-11 | commit `bdc5501b` (FLAG-OLD-ON-REWRITE), merged by #620 `89c3811e` | `git log -S'"flag": observation.flag' -- src/backend/api/observations.py` |
| A plain Verify kept a non-normal flag from 2026-11-03 | commit `3e6048b7` (VERIFY-KEEPS-FLAG), merged by #463 `049d26f6`; before it every Verify with a value recalculated raw (7253319b:src/backend/api/observations.py:281-290) | `git log -S'keeps_flag'`; `git show 7253319b:src/backend/api/observations.py` |
| Verify all recalculates from 2026-12-06 | #679 `e78c2d7b` (VERIFY-ALL-RECALC) | `git log --grep=verify-all-recalc` |
| Inverted pairs are swapped at store time from 2026-11-10 | #558 `d590f703` | `git log --grep="Merge pull request #558"` |
| The recalculation reads the pair low-to-high from 2026-12-19 | #804 `7bfb15ff` | `git log --grep="Merge pull request #804"` |
| The only stored tables keyed by an observation id | lab_interpretations.observation_id, panel_interpretations.observation_ids_json | `git grep -n -E "observation_id\|observation_ids" -- src/backend/models` |
| A template card built under "disagrees" holds only the disagree sentence | modules/interpret.py:1040-1041 | read |
| Once the status reads "within", the stale check does not look for the disagree sentence | modules/interpret.py:741 (only when the status is "disagrees"), :777-782 (the wrong claims for "within" are outside, above, below) | read |
| A saved panel skips a member that has no saved card | modules/interpret.py:845-846 | read |
| Audit detail keys allowed (AUDIT-PHI-001) | "reason", "trigger", "status" (strings), "changed_fields", "observation_ids" (id lists), "observation_count", "skipped_count" (counts) | core/audit.py:72-115 |
| Fail-closed started/completed audit pair exists | audit_intent | core/audit.py:522-540 |
| Open PRs that edit these files | draft #264 edits api/assistant.py (hunk at its :1318) and modules/rag.py (hunks at its :12-23, :134, :1290-1390); none edits modules/reference_range.py, api/observations.py or tests/test_reference_range.py | `gh api repos/BrooklynD23/Asclexis/pulls/264/files` |
| Free test-id prefixes | HC-RPO and HC-RSF appear only in the queue and owner-decisions text | `git grep -l -E "HC-(RSF\|RPO)-" origin/main` |

## Recommended build order

1. RANGE-PRINT-ORDER now: it is READY and shares no product file with row 2 (row 2 edits api/observations.py and modules/reference_range.py; this row edits api/assistant.py and modules/rag.py). Both rows edit tests/test_reference_range.py (different READERS lines), so the second to merge rebases.
2. RANGE-STALE-FLAG-REPAIR beside it (READY; plan approved by RSF-PLAN-Q; owner merge).
3. RANGE-STALE-FLAG-CONFIRM-UI after RANGE-STALE-FLAG-REPAIR merges.
4. RANGE-EXPORT-PRINT-ORDER: a planner writes its plan first; build after RANGE-PRINT-ORDER merges.

## Not planned here (candidates only, no row)

- **The doctor summary and visit-prep packet.** modules/export.py:71-79 (_ref_text) prints a stored pair as stored; it is called at :218 (doctor summary) and :645 (visit-prep packet). Kept out of RANGE-PRINT-ORDER. Owner RPO-EXPORT-Q "Separate small row (Recommended)": queue row RANGE-EXPORT-PRINT-ORDER, which needs its own plan. That text goes to a third party and is redacted at strict, so its plan changes only the print order and never modules/redaction.py.
- **A disagree card that outlives its disagreement, outside the repair.** The same stale-check gap as in row 2 (the "within", "above" and "below" checks never look for the disagree sentence) should also hit a row whose number the patient corrects after its card was built under "disagrees". Read from the code, not reproduced. Candidate row KEPT-FLAG-CARD-STALE: one more clause in the stale check, its own tests. It is in modules/interpret.py, so it would need the Opus safety review.
- **The FHIR export** prints the stored pair as two fields (modules/fhir_export.py:134-137), so a legacy inverted row yields a low above its high. It is a full-fidelity structured export, not text; no row proposed.
- **A general rule that Verify recalculates a flag the app itself wrote.** That changes the owner-ruled Verify rule (VERIFY-KEEPS-FLAG) for every row, not only this leftover. Not proposed.

---

## RANGE-PRINT-ORDER

**Goal.** The two patient-facing print sites that still print a stored pair raw print it low-to-high, as their own HIGH or LOW labels and every other reader already read it. A row stored as 99/70 prints "70.0–99.0", not "99.0–70.0". Nothing stored changes.

**Why now.** RANGE-ORDER-BACKEND-Q3 had the agent draft print low-to-high (draft.py:167). RANGE-PRINT-ORDER-Q extends the same reasoning to these sites.

**Every print-only site that names a stored pair** (`git grep -n -E "\{[^}]*ref_(low|high)[^}]*\}|ref_low=|ref_high=|\"ref_low\"" -- src/backend ':!src/backend/tests' ':!src/backend/migrations'`, the same for `\{(low|high)\}`, and `git grep -n -E "(ref_low|refLow|low)\}?\s*(–|-|to)\s*\$?\{" -- src/frontend/src`, each hit read):

| Site | What it prints | Scope |
|---|---|---|
| api/assistant.py:1895-1896 (_build_knowledge_fallback), printed at :1936 | "Reference range: 99.0–70.0" in the patient-facing fallback | **in** |
| modules/rag.py:429-431 (RAGModule._get_observation_chunks) | the pair in the model's "YOUR RESULTS" context | **in** |
| modules/export.py:71-79 (_ref_text), callers :218 and :645 | the doctor summary and the visit-prep packet | **out** (brief; owner question RPO-EXPORT-Q, non-blocking) |
| modules/interpret.py:81 (prompt template), filled at :1357-1363 | the model prompt | out: already ordered at :1357 (#804) |
| modules/interpret.py:1016-1019 | the card's range sentence | out: already ordered (#804) |
| modules/agent/nodes/draft.py:167-168 | the agent's range sentence | out: already ordered (RANGE-ORDER-BACKEND-Q3) |
| modules/export.py:320-321 (export_csv), api/export.py:397 | the patient's full-fidelity CSV and JSON export | out: owner D3, exported as stored |
| modules/fhir_export.py:134-137 | FHIR low and high fields | out: structured export, as stored (candidate note above) |
| modules/extract.py:886 | builds ref_range_text from the printed strings at extraction | out: not a stored pair |
| modules/rag.py:561 | the knowledge base's ref_range_adult text | out: not a stored pair |
| api/observations.py:140-141, :934-935; api/pinboards.py:390; modules/agent/tools/query_observations.py:138-139 | response and tool payloads | out: data, not print; the frontend orders them |
| frontend: SourceTrace.tsx:133-136, VerificationWorkbench.tsx:198-200 (and :69, a side check), RangeRibbon.tsx:292 and :308/:318 (captions :501-513) | the pair on screen | out: already read through orderedRange |
| frontend: ReferenceRangeComparison.tsx:26 then :40 | the pair on screen | out: an inverted pair renders nothing (RANGE-ORDER-SINGLE) |

**Design.**
- api/assistant.py: line 1896 becomes one line of the same count that formats ordered_range(obs.ref_low, obs.ref_high), for example `ref_str = "{}–{}".format(*ordered_range(obs.ref_low, obs.ref_high))`. ordered_range is imported at module level beside the existing first-party imports. The function is at its size ceiling (201 of 201), so the edit may not add a line to it; an in-function import would. The in-function value_side import at :1906 is not touched.
- modules/rag.py: line 431 formats ordered_range(latest.ref_low, latest.ref_high) the same way, unit suffix kept. ordered_range joins the existing import at :46.
- tests/test_reference_range.py: the READERS entries at :844 and :887 change kind from "print" to "delegate" and their reason text to name ordered_range. Their counts stay 3, because the edited lines still name the pair once each. The "print" text at :835 drops "(RANGE-PRINT-ORDER, parked)" and says the doctor-summary helper is the remaining print reader.
- The one-bound and text-only branches (:1898-1899, :432-433) are unchanged: one bound cannot be upside down.

**Files.**

| Path | new/edit | Scope |
|---|---|---|
| `src/backend/api/assistant.py` | edit | line 1896 and one module-level import line; nothing else |
| `src/backend/modules/rag.py` | edit | line 431 and the import at line 46; nothing else |
| `src/backend/tests/test_reference_range.py` | edit | lines 835, 844 and 887 (text and kind only) |
| `src/backend/tests/test_range_print_order.py` | new | HC-RPO-001..006 |

Read, not edited: modules/reference_range.py, modules/export.py, scripts/baselines/function_size.json.

**Tests first (HC-RPO, in the new file).** The fallback and the RAG chunk builder are called the way tests/test_reference_range.py's HC-RDM-021 assistant test and tests/test_rag_trend_units.py call them, with a real profile database. No route is asserted on, so route_client is not needed.

| ID | Assertion | What it would catch |
|---|---|---|
| HC-RPO-001 | fallback block, stored 99.0/70.0, value 85: the text holds "Reference range: 70.0–99.0", never "99.0–70.0" | site 1 not fixed |
| HC-RPO-002 | fallback block, stored 70.0/99.0 with unit: the line is byte-identical to main's | the fix changing an ordered pair or the unit suffix |
| HC-RPO-003 | RAG chunk, stored 99.0/70.0 with unit "mg/dL": the chunk holds "70.0–99.0 mg/dL", never "99.0–70.0" | site 2 not fixed |
| HC-RPO-004 | RAG chunk, stored 70.0/99.0: byte-identical to main's | the same as 002 for site 2 |
| HC-RPO-005 | both sites, one bound only and text-only range: output identical to main's | the fix leaking into the one-bound or text branch |
| HC-RPO-006 | both sites, inverted pair: the HIGH or LOW label (fallback) and the flag word (RAG) are the same as on main | the print fix changing a label |

HC-RPO-002, -004, -005 and -006 are characterization: written and run GREEN on main's code first, then kept.

**Acceptance (from src/backend).**
1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_range_print_order.py tests/test_reference_range.py tests/test_biomarker_assistant.py tests/test_rag_trend_units.py tests/test_function_size.py tests/test_layer_boundaries.py -q -p no:cacheprovider` passes, output pasted.
2. HC-RPO-001 and -003 pasted RED on main's code and GREEN after.
3. Mutation, in a scratch worktree: revert either site alone; its HC-RPO test goes RED. Pasted.
4. `git grep -n -E "\{(obs|latest)\.ref_(low|high)\}" -- api/assistant.py modules/rag.py` prints nothing.
5. `git diff --stat $(git merge-base origin/main HEAD)..HEAD` lists only the four files above.
6. The full backend suite: collected count and delta against the CLAUDE.md baseline, reported.

**What a green suite could miss.** A print site added after `c322b07e` (re-run the census grep at Task 0). A model that rewrites the order in its answer anyway: the context is now right, the answer is the model's. The doctor summary still prints the stored order (out of scope).

**Ask-first / human verification.** None. No ask-first file is edited; api/assistant.py imports modules/faithfulness.py and that import is not touched. Patient-facing text on a medical path, so the merge gate is the Opus safety review and CI green.

**Parallel.** Beside everything except an open PR that edits the same lines. Draft #264 edits both files, at other hunks (Measurements); re-check its files list at Task 0.

---

## RANGE-STALE-FLAG-REPAIR

**Goal.** Rows that the old raw recalculation flagged L or H for a value inside an upside-down stored range read as within range again, with an audit row for each change. A flag the snapshot shows the lab printed is never touched; a row with no record of the printed flag is repaired only when its flag is exactly the old formula's (RSF-UNPROVEN-Q).

**The problem, as stored.** Before #804, a Verify recalculated a row with no flag or a normal word by comparing the value with the stored bounds raw. For 85 against a pair stored as 99/70, 85 < 99 gave "L" and is_abnormal true; a value equal to the stored low (99) gave "H". Since #804 the pair is read as 70/99 and 85 is inside, but recalc_verified_flag keeps a non-normal flag on every later plain Verify (keeps_flag, modules/reference_range.py:99), and the readers say "disagrees". So the row shows SENTENCE_FLAG_RANGE_DISAGREE ("The flag printed on your report and the printed range disagree...") although nothing was printed, and it counts as abnormal wherever is_abnormal is read, the doctor summary's "Values Outside Reference Range" list included.

**What the row stores that proves where its flag came from.** original_value_json is written once, at the first Verify or Verify all, before the recalculation (api/observations.py:487-499, api/documents.py:1375-1383), and nothing else writes it. Import stores only the printed flag. So:
- A snapshot with a "flag" key (first Verify on code from 2026-11-11 on) records the flag as it stood before any recalculation: the printed one.
- A snapshot without that key (first Verify on older code) does not say what was printed. On code before 2026-11-03 every Verify overwrote the flag, so the lab's flag was already lost; on code between 2026-11-03 and 2026-11-11 a printed L or H was kept. A patient's install date is unknown, so those rows cannot be told apart.

**The check (one pure function in modules/reference_range.py, beside recalc_verified_flag).** It takes the snapshot text, flag, is_abnormal, value, ref_low and ref_high and answers "proven", "formula_match" or nothing. All must hold for "proven":
1. value is not None; ref_low and ref_high are both set and ref_low > ref_high (stored upside down).
2. flag is exactly "L" or "H" (the only strings the old recalculation wrote) and is_abnormal is true.
3. flag equals what the old raw recalculation gives from the stored row: "L" when value < ref_low, else "H" when value > ref_high. This pins the bug's own signature and is what makes a rollback exact.
4. value_side(value, ref_low, ref_high) is "inside".
5. the snapshot parses as a JSON object with a "flag" key whose value is null or a NORMAL_FLAGS word (after strip and upper).

When 1-4 hold and the snapshot parses as a JSON object without a "flag" key, the answer is "formula_match" (RSF-UNPROVEN-Q, "Repair if formula matches"): it is repaired too, with that basis recorded. Check 3 is the formula match and is never skipped. Any other snapshot (a printed L, H, LOW, A..., missing, unparseable) gives nothing. So the answers are "proven" (check 5 holds), "formula_match" or nothing. The new values are recalc_verified_flag(snapshot flag, value, ref_low, ref_high), which is (None, False) for an inside value: what a Verify of that row writes today.

**Options for how the repair runs.**

| Option | How | For | Against |
|---|---|---|---|
| A. Explicit repair route (**recommended; chosen**: RSF-PLAN-Q, RSF-TRIGGER-Q) | POST /observations/repair-range-flags on the existing observations router; dry run unless the body says otherwise | nothing changes without a request; a dry run shows the count first; per-row master audit; ProfileDbSession scoping and auth come from the router's dependencies; testable over HTTP; no migration, no ask-first file | something has to call it: RANGE-STALE-FLAG-CONFIRM-UI (RSF-TRIGGER-Q, "Patient confirms in app (Recommended)") |
| B. One-shot profile migration | a data-only revision in migrations/profile (dual-Alembic rule: a new profile revision with a linear down_revision after 020_wearables) | runs once per vault with no UI | **a migration: human verification**; it runs at the login gate, where a fault can refuse the vault; the master audit DB is not reachable from a profile migration, so no per-row audit row; a downgrade has to rebuild the old flags |
| C. Correct on read | each reader treats a matching row as unflagged | no write | every reader of flag and is_abnormal has to carry it (recurring-failures mode 9); the CSV and FHIR exports and a later Verify still see L |
| D. Re-verify path | let a plain Verify recalculate a flag the snapshot proves was not printed | uses the Verify path | changes the owner-ruled Verify rule; an already-verified row with no edit never reaches the recalculation (VERIFY-SINGLE-NOOP), so the patient would have to undo and verify each row |

Option A is the most conservative: it writes only on an explicit request, after a dry run, with an audit row per change and no change to any existing rule.

**Design (option A).**
- Request body: dry_run, default true. A body of {} changes nothing.
- Read: the current profile's observations through ProfileDbSession only, prefiltered in SQL with positive conditions only (flag in ("L", "H"), is_abnormal is true, value, ref_low, ref_high and original_value_json not null, ref_low > ref_high), then the pure check on each row. The master get_db session is used for audit rows only.
- Dry run: the response gives the proven and formula-match counts separately (proven_count, formula_match_count) and the ids of each; one audit row through audit_and_commit and log_profile_event with details reason "RANGE-STALE-FLAG-REPAIR", trigger "dry_run", observation_count (proven) and match_count (formula match). No profile write.
- Repair: (1) audit_intent status "started" with reason, observation_ids, observation_count and match_count, committed before any write, so a failed audit write stops the repair (AUDIT-ORDER D); (2) set flag None and is_abnormal False on each "proven" and "formula_match" row; value, the bounds, original_value_json, user_verified, verified_at and version stay as they are (version counts patient edits; updated_at moves by its onupdate); (3) RSF-CARDS-Q "Delete; rebuild on view (Recommended)": in the same profile transaction, through ProfileDbSession only, delete the saved lab_interpretations row of each repaired observation and each saved panel_interpretations row whose observation_ids_json (parsed as JSON, never matched as text) lists one; (4) commit the profile database; (5) one log_observation_event per repaired row, event "range_flag_repair", details changed_fields ["flag", "is_abnormal"], reason "RANGE-STALE-FLAG-REPAIR" and decision "proven" or "formula_match" (the basis); then audit_intent "completed" with observation_count, match_count and item_count (the saved cards and panels deleted). Only allowlisted keys (core/audit.py:72-115) and no values (AUDIT-PHI-001).
- The card deletion is done in api/observations.py with the two model classes (models/interpretation.py, read, not edited). It needs no change to modules/interpret.py: the next card or panel read finds no saved row and builds one through the existing path. No ask-first file is involved.
- Idempotent by construction: a repaired row has no flag, so check 2 fails on a second run.
- Rollback: a code revert removes the route; repaired rows stay repaired. To restore the old state of a row, its id is in the audit, and check 3 means its old values are the raw formula on the stored value and pair (unchanged by the repair) with is_abnormal true. HC-RSF-013 proves that for the grid. Deleted cards are derived and rebuild on the next view. No restore code is shipped.
- Who calls the route: RSF-TRIGGER-Q "Patient confirms in app (Recommended)". The frontend row RANGE-STALE-FLAG-CONFIRM-UI (section below) shows the dry-run counts and a button. This row licenses no frontend file.

**Saved explanation cards (RSF-CARDS-Q: delete; rebuild on view).** After the repair the row reads "within". A template card built after #804 for this row holds only the disagree sentence (modules/interpret.py:1040-1041), and the stale check does not look for that sentence once the status is "within" (:741, :777-782). So the card would keep saying the printed flag and range disagree. A saved panel skips a member with no saved card (:845-846), so deleting only the card can leave the panel's attention line. The owner chose to delete both in the repair; the next view rebuilds them (for a card, the path at :295-315 finds no saved row). Model-written cards are deleted on the same rule: they were written from the false flag.

**Files.**

| Path | new/edit | Scope |
|---|---|---|
| `src/backend/modules/reference_range.py` | edit | one new pure check beside recalc_verified_flag; nothing existing changes |
| `src/backend/api/observations.py` | edit | one new route function, its request and response models, and one import line for the two interpretation model classes; the verify, unverify, list and trend routes are not touched |
| `src/backend/tests/test_reference_range.py` | edit | one new READERS entry for the new route (kind "delegate") |
| `src/backend/tests/test_range_stale_flag_repair.py` | new | HC-RSF-001..018 |

Read, not edited: core/audit.py (ask-first; called only), api/documents.py, modules/interpret.py, models/observation.py, models/interpretation.py, tests/support/routes.py. If the build finds the card deletion needs modules/interpret.py, a card table change or any ask-first file, it stops and reports; it is not licensed here. No file under src/backend/migrations under option A.

**Tests first (HC-RSF, in the new file).** Route tests go through HTTP with tests/support/routes.py::route_client and real per-profile databases (profile_db), as CLAUDE.md §4 requires.

| ID | Assertion | What it would catch |
|---|---|---|
| HC-RSF-001 | the pure check over a grid: snapshot (none, unparseable, a JSON list, no "flag" key, null, "N", "NORMAL", "L", "H", "LOW", "A"), flag (None, "L", "H", "LOW", "l"), is_abnormal (true, false, None), pair (inverted, ordered, one bound, none, 0.0 bound), value (below, at the true low, inside, at the stored low, above, None); "proven" and "formula_match" only in the documented cells | a check broader than the bug |
| HC-RSF-002 | over HTTP: rows whose snapshot flag is L, H, LOW, HH or A are unchanged in every column after a repair | touching a lab-printed flag |
| HC-RSF-003 | POST with {} is a dry run: 200, proven and formula-match counts and ids reported separately, the profile database unchanged column for column, one audit row with trigger "dry_run", observation_count and match_count | a default that writes; counts merged into one |
| HC-RSF-004 | repair of 85 against 99/70, snapshot flag null: flag None, is_abnormal false; value, bounds, original_value_json, user_verified, verified_at and version unchanged | a repair that rewrites more than it must |
| HC-RSF-005 | audit: started before the write, completed after (with item_count of deleted cards and panels), one observation event per repaired row with changed_fields ["flag", "is_abnormal"] and decision "proven" or "formula_match" matching the row; no "_scrubbed" key, no value or analyte in any detail | missing or leaking audit; the wrong basis recorded |
| HC-RSF-006 | the started audit write fails: 500 and no profile row changed | an unaudited repair |
| HC-RSF-007 | a second POST repairs nothing and writes no observation event | not idempotent |
| HC-RSF-008 | two profiles, each with an affected row: a session for A changes only A's row | broken per-profile scoping |
| HC-RSF-009 | real_auth: no session gives 401; a session for another profile cannot reach A's rows | a broken dependency (recurring-failures mode 1) |
| HC-RSF-010 | formula match over HTTP: 85 against 99/70, flag "L", snapshot without a "flag" key: repaired to flag None and is_abnormal false, audited with decision "formula_match", counted in formula_match_count and not in proven_count | the RSF-UNPROVEN-Q path missing |
| HC-RSF-011 | after a repair, GET /observations/{id} shows flag null and is_abnormal false, observation_range_status is "within", and the trend point's flag_range_disagree is false | readers still disagreeing |
| HC-RSF-012 | a saved template card holding the disagree sentence and a saved panel listing the row: before the repair the card read returns the disagree sentence; after it, both saved rows are gone and the next card read over HTTP holds the within sentence; cards and panels of other rows are untouched, including a panel whose id list only contains the repaired id as a substring of another id | the stale card left behind; a text match deleting the wrong panel |
| HC-RSF-013 | for every grid row repaired, the raw formula on the stored row with is_abnormal true gives back the pre-repair flag and is_abnormal | a rollback that cannot be exact |
| HC-RSF-014 | undo then Verify on a repaired row keeps flag null and is_abnormal false | the bug coming back on the next Verify |
| HC-RSF-015 | rows with NULL flag, NULL is_abnormal, NULL value or NULL snapshot in the same profile are neither matched nor errors | SQL three-valued logic (recurring-failures mode 7) |
| HC-RSF-016 | formula match refused: a row with a snapshot without a "flag" key, inverted pair and inside value, whose flag is "H" where the old formula gives "L" (and the reverse, and "LOW", "HH", "A") is left unchanged and counted nowhere | a formula-match path that skips check 3 |
| HC-RSF-017 | formula match keeps every other guard: a snapshot without a "flag" key with an ordered pair, an outside value, is_abnormal false, or a missing value is left unchanged | a formula-match path that skips checks 1, 2 or 4 |
| HC-RSF-018 | the card deletion is scoped: a repair in profile A deletes no saved card or panel in profile B, and a dry run deletes none | card deletion outside the repair or the profile |

HC-RSF-012's "before" half is run on main's code first: it proves the stale card exists. If it does not, the builder reports it and still deletes the cards, as the owner chose (RSF-CARDS-Q); the report says the deletion guards against a case not reproduced.

**Acceptance (from src/backend).**
1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_range_stale_flag_repair.py tests/test_reference_range.py tests/test_verify_keeps_flag.py tests/test_verify_all_recalc.py tests/test_interpret_stale_cards.py tests/test_value_range_compare.py tests/test_function_size.py tests/test_layer_boundaries.py -q -p no:cacheprovider` passes, output pasted.
2. Mutations in a scratch worktree, each pasted RED: treat a printed L or H snapshot as formula-match (HC-RSF-002); drop the ref_low > ref_high check (HC-RSF-001, -017); drop check 3 (HC-RSF-016); make dry_run default false (HC-RSF-003); record "proven" for every row (HC-RSF-005); skip the started audit (HC-RSF-005, -006); skip the card deletion (HC-RSF-012).
3. `git diff --name-only $(git merge-base origin/main HEAD)..HEAD -- migrations core` prints nothing.
4. `git diff --stat $(git merge-base origin/main HEAD)..HEAD` lists only the four files above.
5. The full backend suite: collected count and delta against the CLAUDE.md baseline, reported.

**What a green suite could miss.** A writer of flag or original_value_json added after `c322b07e` (re-run both greps of Measurements at Task 0). Chat answers and exported files made before the repair still quote the old flag; they are not changed. A patient who has backups restores the old flag with the backup, and the repair would then find it again. The master audit commit follows the profile commit, as in the Verify route, so a crash between them leaves a started row without its completed row: that is the honest record, not a silent change.

**Ask-first / human verification.** No ask-first file under option A: core/audit.py is called, not edited; the card deletion uses the model classes in api/observations.py. A build that finds it needs an ask-first file, modules/interpret.py, or a migration, stops. Option B (a profile migration, human verification) was not chosen. The row writes stored patient data, so the merge is the owner's, always; the Opus safety review runs before it.

**Parallel.** Never beside another open PR that edits api/observations.py or modules/reference_range.py.

---

## RANGE-STALE-FLAG-CONFIRM-UI

**Goal.** RSF-TRIGGER-Q "Patient confirms in app (Recommended)": when the dry run finds rows to repair, the app says how many saved flags would change (proven and formula-match counts, in plain words) and offers one button that runs the repair. Nothing changes until the button is pressed. With nothing to repair, nothing is shown.

**Design.**
- Two calls in the observations service: the dry run (POST with {}) and the repair (POST with dry_run false), plus a react-query hook for each, beside the existing verify hooks.
- One small notice component, mounted once on the Results page. It reads the dry run on mount, shows the counts and the button when either count is above zero, and after a successful repair invalidates the observation and interpretation queries so the page re-reads.
- Wording says the app's own earlier calculation set these flags from an upside-down range; no medical claim, no advice.
- The exact mount point and hook names are confirmed by the builder at Task 0 against the Results page as it is then.

**Files.**

| Path | new/edit | Scope |
|---|---|---|
| `src/frontend/src/services/observations.ts` | edit | the two calls and their hooks |
| `src/frontend/src/services/index.ts` | edit | export the two hooks |
| `src/frontend/src/components/results/StaleFlagRepairNotice.tsx` | new | the notice |
| `src/frontend/src/pages/ResultsPage.tsx` | edit | one import and one mount line |
| `src/frontend/src/__tests__/StaleFlagRepairNotice.test.tsx` | new | HC-RSFU-001..004 |
| `src/frontend/e2e/stale-flag-repair.spec.ts` | new | HC-RSFU-005 |

**Tests first (HC-RSFU).**

| ID | Assertion | What it would catch |
|---|---|---|
| HC-RSFU-001 | counts 0 and 0: nothing renders | a notice with nothing to do |
| HC-RSFU-002 | counts 2 and 1: the notice shows both counts and one button; no repair call before the click | a repair without consent |
| HC-RSFU-003 | click: exactly one repair call with dry_run false; the observation and interpretation queries are invalidated; the notice goes | a double submit; a stale page |
| HC-RSFU-004 | the repair call fails: an error is shown and the button can be pressed again | a silent failure |
| HC-RSFU-005 | e2e on a seeded profile with one affected row: the notice appears, the button is pressed, the row's card no longer shows the disagree sentence after reload | the notice never mounted (recurring-failures mode 10) |

**Acceptance (from src/frontend).** The vitest file and the e2e spec pass, output pasted; the notice's vitest goes RED with the mount line removed and with the click handler calling the dry run; `git diff --stat` against the merge-base lists only the files above.

**What a green suite could miss.** Another page that should also show the notice; wording a patient misreads. reviewer-ui reads the wording.

**Ask-first / human verification.** None. Merge gate: Opus review, reviewer-ui, CI green.

**Parallel.** After RANGE-STALE-FLAG-REPAIR merges (it calls that route). Never beside another open PR that edits ResultsPage.tsx or services/observations.ts.

---

## Owner answers

All five questions were answered by the owner on 2026-12-20 through an L0 AskUserQuestion in the cloud session; recorded in owner-decisions (BATCH-1220A). Labels are verbatim. The questions as first drafted stay below.

| Question | Owner answer (verbatim) | Recommended? | Effect |
|---|---|---|---|
| RSF-PLAN-Q | "Approve the plan (Recommended)" | yes | the plan is approved; RANGE-STALE-FLAG-REPAIR is READY, owner merge |
| RSF-TRIGGER-Q | "Patient confirms in app (Recommended)" | yes | the backend route stays option A; new PLANNED row RANGE-STALE-FLAG-CONFIRM-UI |
| RSF-UNPROVEN-Q | "Repair if formula matches" | **no** | rows with no record of the printed flag are repaired when every other check holds and the flag equals the old formula's; the dry run counts them apart and the audit records the basis "formula_match"; HC-RSF-010, -016, -017 |
| RSF-CARDS-Q | "Delete; rebuild on view (Recommended)" | yes | the repair deletes the saved cards and panels of repaired rows in the same audited transaction, ProfileDbSession only; HC-RSF-012, -018 |
| RPO-EXPORT-Q | "Separate small row (Recommended)" | yes | new row RANGE-EXPORT-PRINT-ORDER (needs a plan) for the doctor summary and visit-prep text; its plan does not touch modules/redaction.py |

## Owner questions (as drafted, BATCH-1220A; all answered)

Four questions for RANGE-STALE-FLAG-REPAIR and one about a print site outside RANGE-PRINT-ORDER. The owner was asked with L0's wording, which is recorded verbatim in owner-decisions; the drafts below are kept for the options' descriptions.

**RSF-PLAN-Q (blocks RANGE-STALE-FLAG-REPAIR).** Header "Repair plan". "The repair plan clears a saved L or H flag only when all of these hold: the saved original shows the lab printed no L or H, the stored range is upside down, the value is inside it read low-to-high, and the flag is exactly what the old calculation gave. Each change gets an audit row, and nothing changes until something asks for it (a dry run comes first). Approve this design?"
- **"Approve the plan (Recommended)"**: the backend row is built as planned; you merge it.
- "Change it first": I revise the plan from your notes; nothing is built.
- "Drop the repair": the saved flags stay; those rows keep the "flag and range disagree" sentence.

**RSF-TRIGGER-Q (blocks RANGE-STALE-FLAG-REPAIR).** Header "Who starts". "How should the repair start on a patient's computer?"
- **"Patient confirms in app (Recommended)"**: the app shows how many saved flags would change and a button; nothing changes until it is pressed. Adds a small frontend row later (about 1.5 h).
- "App runs it once itself": after sign-in the app calls the repair once, without asking; every change is audited.
- "Profile migration at login": a database migration changes the rows when the profile opens. No per-row audit is possible there, it needs your verification as a migration, and a fault can stop the profile opening.

**RSF-UNPROVEN-Q (blocks RANGE-STALE-FLAG-REPAIR).** Header "Older rows". "Rows first confirmed before 2026-11-11 code saved no record of the printed flag, so the repair cannot prove the lab printed no L or H. What should happen to them?"
- **"Leave them, show count (Recommended)"**: they are not changed; the dry run says how many there are.
- "Repair if formula matches": also repair them when the flag equals what the old upside-down calculation gives. A lab-printed L or H kept by a Verify on 2026-11-03 to 2026-11-11 code could be cleared.

**RSF-CARDS-Q (blocks RANGE-STALE-FLAG-REPAIR).** Header "Saved cards". "After a repair, a saved explanation card for that result can still say 'The flag printed on your report and the printed range disagree', and the app's stale-card check will not rebuild it. Saved panel summaries can also still list the result as needing attention. What should the repair do with them?"
- **"Delete; rebuild on view (Recommended)"**: the repair deletes those saved cards and panel summaries in the same change; the next view rebuilds them from the corrected result.
- "Leave them": they keep the old wording until something else rebuilds them.

**RPO-EXPORT-Q (does not block either row).** Header "Doctor text". "Your RANGE-PRINT-ORDER-Q answer was to a question that also named the doctor summary. This plan keeps that text out of RANGE-PRINT-ORDER, as the brief said: the doctor summary and the visit-prep packet still print an upside-down stored range as stored (for example 99.0-70.0). Should they print low-to-high too?"
- **"Separate small row (Recommended)"**: a third print fix for the export text, planned and reviewed on its own.
- "Add to RANGE-PRINT-ORDER": widen the READY row to include it before it is built.
- "Leave as stored": the doctor-facing text keeps the stored order.

## Notes for L0 (not owner questions)

- The queue rows RANGE-DOMAIN-VERIFY (#815 `1a847a96`) and RANGE-DOMAIN-READERS (#818 `c322b07e`) said "waiting on depends_on" after their merges; marked done in this batch at L0's request, history kept.
- RANGE-STALE-FLAG-REPAIR's history cell names keeps_flag at api/observations.py:630-635. #815 moved it to modules/reference_range.py:99; the cell keeps its history and says so.
