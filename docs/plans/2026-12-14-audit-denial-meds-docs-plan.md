# AUDIT-DENIAL-MEDS-DOCS plan: audit the cross-profile 403s of documents, medications and observations

**Last Updated:** 2026-12-15 (BATCH-1214D: section AUDIT-DENIAL-INTERP added, owner AUDIT-DENIAL-INTERP-Q); 2026-12-14
**Owner:** repository owner
**Status:** PROPOSED, not executed. One row, one PR. The row is READY in the queue. Both open questions are answered (AD-Q1 Build, AD-Q2 after #758, #767 and #773 merge); the build waits for those three merges. Extended to observations by owner AUDIT-DENIAL-OBS-Q (AD-Q3), same row. A second row, DENIAL-LOG-IDS, is planned in the last section (owner DENIAL-LOG-IDS-Q; widened to the observation helper by owner DENIAL-LOG-OBS-Q). A third row, AUDIT-DENIAL-INTERP, is planned in the section after it (owner AUDIT-DENIAL-INTERP-Q, 2026-12-15).
**Base measured:** origin/docs/batch-1214b @ 9dc13720 (PR #774). Its src/backend tree is identical to origin/main @ f5b894b5 (`git diff --stat origin/main HEAD -- src/backend` printed nothing), so every file:line below holds on main.
**Refresh Trigger:** any commit to the three verify helpers in api/documents.py, api/medications.py or api/observations.py, to core/denial_audit.py, or to any test file in the Files licence; the merge of #758, #767 or #773 (shared test files, see Risks R5).
**Authority:** owner answer of 2026-12-14 to L0's question AUDIT-DENIAL-Q, label verbatim: "Plan + build a row (Recommended)". The scope is bound by AD-DENIALS "Cross-profile 403s only" (owner-decisions-2026-09-27.md:97), with AO-ASKFIRST (:102, :103) and AO-DENIAL-PLACEMENT (:144). Owner answers of 2026-12-14 to AUDIT-DENIAL-BUILD-Q, label verbatim: "Build it (Recommended)"; and to AUDIT-DENIAL-TIMING-Q, label verbatim: "After those merge (Recommended)". DENIAL-LOG-IDS-Q, label verbatim: "Yes, add a row (Recommended)" (last section). AUDIT-DENIAL-OBS-Q, label verbatim: "Extend the row (Recommended)" (AD-Q3 below). All of them are recorded in owner-decisions-2026-09-27.md.

> For agentic workers:
> - Do not use any superpowers:* skill (owner, 2026-12-05).
> - Sonnet (effort high) implements test-first. Haiku (effort medium) runs tests only. Opus reviews.
> - Every pytest goes through scripts/pyslot.sh.
> - The CLAUDE.md and AGENT.md count lines are not edited (SLOT-RULE-2): report the measured count and the delta.
> - In this file only licensed paths, and commands that contain a space, are in backticks. scripts/pr_licence_gate.py reads every backticked token without a space in the linked section as a licence token and matches it by basename, stem or directory prefix. An excluded path is written in plain text. Keep it that way in any later edit.

## 1. Goal and scope

**Goal.** A request that the profile check in verify_document_access, verify_medication_access or verify_observation_access refuses with 403 writes exactly one denial.cross_profile audit row through the existing helper, the same way the export downloads and the profile routes already do. The response stays 403 with the same detail text.

**Source.** The AGU-W1-MEDS build (#773) found that the document and medication 403 paths do not call audit_denial; the observation helper has the same gap (owner AUDIT-DENIAL-OBS-Q). CLAUDE.md requires "Audit logging on every route that touches documents, observations, or profile data".

**In scope (cross-profile 403s only, AD-DENIALS):**
- verify_document_access, api/documents.py:246-266 (the 403 with detail "Access denied to this document", :262-265).
- verify_medication_access, api/medications.py:59-65 (the 403 with detail "Access denied to this medication", :62-65).
- verify_observation_access, api/observations.py:54-73 (the 403 with detail "Access denied to this observation", :70-73). Added by AUDIT-DENIAL-OBS-Q "Extend the row (Recommended)".
- Every route that calls them inherits the row, because the call goes inside the helper. That is 12 medication routes, 10 document routes, 3 observation routes (GET /observations/{id} at api/observations.py:449, POST /observations/{id}/verify at :494, POST /observations/{id}/unverify at :701), and 4 routes in three other files that call verify_document_access: GET /care-tasks/candidates and POST /care-tasks/accept (through _load_document_or_404, api/care_tasks.py:116-122), POST /pinboards/{id}/items (through _validate_item_target, api/pinboards.py:104-113), and GET /med-reconciliation/ (api/med_reconcile.py:78).

**Out of scope (say so in the PR body):**
- The vault-unavailable 403 in the document import, api/documents.py:484-488 ("Profile vault not available - please log in again"). It refuses the caller's own vault, not another profile's data.
- The PermissionError 403 in the page image route, api/documents.py:1801-1806 ("Cannot access document - session may have expired"). It is a file-system error on the caller's own file.
- 404 probing (an unknown id). AD-DENIALS chose 403s only; its option text says "Downside: 404 probing stays unaudited".
- core/auth.py, core/audit.py and core/denial_audit.py are **called, never edited**. If the change cannot be made without editing them, the build stops and reports to L0.
- The cap (20 per caller per 10 minutes), the suppression row and the no-target-id rule are the helper's and stay as they are.
- The logger.warning in verify_document_access (api/documents.py:258-261) and in verify_observation_access (api/observations.py:66-69), which write the target id and its owner's profile id to the app log. They are not audit rows and hold ids, not PHI. Unchanged here; the owner answered DENIAL-LOG-IDS-Q "Yes, add a row (Recommended)" and DENIAL-LOG-OBS-Q "Fold into DENIAL-LOG-IDS (Recommended)", and the change is the separate row DENIAL-LOG-IDS (last section), which follows this row.
- The inline cross-profile 403s in api/interpretations.py (:487, :559 and :781, detail "Access denied to this observation"; :1139 puts "Access denied" in a batch failure list, not a 403). They do not go through verify_observation_access, they write no denial row, and the owner's AUDIT-DENIAL-OBS-Q named verify_observation_access only. Named for L0 as a possible follow-up, not licensed here (a different route family and file; it would need its own owner question). The owner answered that question on 2026-12-15 (AUDIT-DENIAL-INTERP-Q "Yes, add a queue row (Recommended)"): the separate row AUDIT-DENIAL-INTERP, last section, covers them; this row still does not touch api/interpretations.py. HC-VRC-028 in test_value_range_compare.py hits these, so that file is untouched by this row.
- Any frontend change.

## 2. Reachability (the key question)

**Finding: neither 403 branch is reachable over HTTP in the shipped product.** They are defence in depth. A request only ever reads the caller's own vault, and every row written to that vault carries the caller's profile id.

| Fact | Evidence (base 9dc13720 = main f5b894b5) |
|---|---|
| ProfileDbSession opens the vault of the session's own profile, and no other | core/auth.py:315-341 (get_profile_db_session calls _get_required_profile_connection(session.profile_id) at :334; :300-312) |
| Document and Medication rows live in the per-profile vault; profile_id is a plain column, not a foreign key ("profiles are in master DB") | models/document.py:38-43, models/medication.py:39-42 |
| Every route loads the row by id from that vault only, then calls the check | e.g. api/documents.py:1202-1212 (get_document), api/medications.py:413-426 (get_medication) |
| The only Document constructor in product code sets profile_id from the session | api/documents.py:477 (profile_id = session.profile_id) and :512-514. A grep for Document( and Medication( under api, modules, core and scripts finds no other writer, and none for a raw INSERT into either table |
| The only Medication constructor sets profile_id from the session | api/medications.py:326-328 |
| Observation rows live in the per-profile vault; profile_id is a plain column, not a foreign key ("profiles are in master DB") | models/observation.py:39-44 |
| The only Observation constructors in product code are the two in the import pipelines, and both take profile_id from the import (api/documents.py:696-698 and :813-815; the import route sets it from session.profile_id at :477, reprocess from document.profile_id at :1998 after verify_document_access). A grep for Observation( under api, modules, core, scripts and services finds no other writer | api/documents.py:477, :696, :813, :1998 |
| Every observation route loads the row by id from that vault only, then calls the check | api/observations.py:440-449 (get_observation), :480-494 (verify_observation), :690-701 (unverify_observation) |
| A backup restore is scoped to one profile and copies that profile's own encrypted vault | scripts/backup.py:677-690; AGENT.md "Backup → restore" |

**So the branch fires only if a vault holds a row whose profile_id is not its owner's**: a corrupted or hand-edited vault, a future writer bug, or a legacy row. The audit row is then the signal that such a row exists and that someone tried to read it.

**How the tests trigger it.** A test-only fixture plants a Document, Medication or Observation with profile_id "profile-b" in a real aiosqlite vault, and the request goes over HTTP as "profile-a" through src/backend/tests/support/routes.py route_client. This is prior art, not new behaviour:
- test_document_verify_all.py:45-51 (_seed_doc with owner=) and :125-126 (POST /documents/{other}/verify answers 403);
- test_audit_read_routes.py:68 and :326-338 (MED_OTHER in a real vault: three medication routes answer 403);
- test_verify_single_noop.py HC-VSN-004 (`_seed(db, verified=True, owner=OTHER)`, then POST /observations/{id}/verify answers 403) and test_observation_unverify.py HC-UNV-004 (`_seed(db, owner=OTHER)`, POST /observations/{id}/unverify answers 403). Both build an in-memory aiosqlite vault from ProfileDatabaseBase, plant a Document and an Observation owned by profile-b, and request over route_client(obs_api.router, "/observations", profile_id=...) with get_profile_db_session overridden. The observation tests below use that approach.

**Decision (answered 2026-12-14).** Because the branch is unreachable in the product, the question AD-Q1 asked the owner to build or close. The owner answered AUDIT-DENIAL-BUILD-Q "Build it (Recommended)". This plan is written for the build, the conservative choice: a 403 that can fire is audited like every other cross-profile 403, at the cost of about 30 product lines. The owner's later answer AUDIT-DENIAL-OBS-Q "Extend the row (Recommended)" applies the same decision to verify_observation_access, whose branch is unreachable for the same reason (the owner's question said so).

## 3. Design

**Pattern: core/auth.py's, not api/export.py's.**
- core/auth.py:282-284 calls `await audit_denial(session.profile_id, "profile")` with no db, so the helper opens its own master session (core/denial_audit.py:68-77).
- api/export.py:812, :1195 and :1661 pass the route's master_db instead.
- This row takes the core/auth.py form, for three reasons:
  1. The three helpers get no master_db parameter. The care-tasks and pinboards callers (api/care_tasks.py:116, api/pinboards.py:104) are inner helpers that have no master session to pass.
  2. The helper commits its session. A separate session never commits the route's own master transaction. (At every one of the 28 call sites the check runs before the route's first master write, so this is belt and braces, not a fix. For the three observation sites, :449, :494 and :701, the check is the statement right after the vault lookup and its 404; the build re-reads that on main.)
  3. In tests, a route master that is an AsyncMock would swallow the row silently. With no db, a test that reaches the branch without a test master trips GATE-12 (tests/conftest.py:59-103) and fails loudly.

**The change, per helper:**
- def becomes `async def`; the signature is otherwise unchanged.
- Inside the existing if, before the raise: `await audit_denial(session.profile_id, "document")` (or "medication", or "observation"). Module-level import `from core.denial_audit import audit_denial`, as api/export.py:27 does.
- Every call site gains await: 10 in api/documents.py (:1212, :1248, :1378, :1496, :1540, :1589, :1727, :1778, :1887, :1996), 12 in api/medications.py (:426, :509, :626, :696, :768, :827, :875, :949, :1020, :1171, :1230, :1426), one each in api/care_tasks.py:121, api/pinboards.py:113 and api/med_reconcile.py:78, and 3 in api/observations.py (:449, :494, :701). That is 28 call sites (recount: 25 before AUDIT-DENIAL-OBS-Q, plus 3; a grep of src/backend for verify_observation_access finds the def at :54, these 3 calls and no test or other caller). All 28 are already inside async functions.
- entity_type is "document", "medication" or "observation". No id is passed: the helper's signature has no id parameter, and it stores entity_id=None (core/denial_audit.py:35-39, AUDIT-PHI-001).

**The one new hazard: a missed await.** A call to an async helper without await creates a coroutine and never runs it. The check would then never raise, and the route would serve the other profile's row (Python only prints "coroutine ... was never awaited"). Three guards close this: HC-DENY-MD-003, -004 and -009 hit every route over HTTP, HC-DENY-MD-007 is a static check, and mutation M3 proves they see it.

**Planner probe** (scratch edit in this worktree, reverted, never committed): the design above applied to all five api files. `python -c "from main import app"` booted. The 15 test files that touch these routes then gave 14 errors and 2 failures (list in §4.2; the probe covered documents and medications only); every error is GATE-12 ("a test opened the real master DB"), which is the expected loud failure of rule 3 above. The full suite under the probe (venv Python 3.11, HF_HUB_OFFLINE=1, no xdist, 10m45s) gave 10 failed, 6237 passed, 3 skipped, 14 errors. The 14 errors and test_hc_ocr_016 are exactly the §4.2 list. The other 9 failures also fail on the unchanged base in the planner's sandbox: the five embedding-bundle tests CLAUDE.md names, test_hc_ocr_002 (OCR model host blocked), two in test_dev_sh_prereqs.py and one in test_sqlc_devsh_loud.py. With the probe reverted, test_hc_ocr_016 passes.

**Observation half: no probe was run.** AUDIT-DENIAL-OBS-Q came after the planner's probe, and the session that wrote the observation additions had no Python environment (fastapi is not installed there), so the observation test impact in §4.2 is by reading, not by running: grep of src/backend/tests for verify_observation_access (no hit), for the detail text "Access denied to this observation" (4 files; two hit the helper, two hit api/interpretations.py) and for 403 in every test file that uses the observation router. The build's Task 0 re-runs a probe over the observation routes' tests; any further test it breaks is fixed the same way and listed in the PR body.

## 4. Files licence

### 4.1 Product and new files

| Path | new/edit | Why | ~Lines |
|---|---|---|---|
| `src/backend/api/documents.py` | edit | verify_document_access async + one audit_denial call + import; await at 10 call sites | 13 |
| `src/backend/api/medications.py` | edit | verify_medication_access async + one audit_denial call + import; await at 12 call sites | 15 |
| `src/backend/api/care_tasks.py` | edit | await at :121 only | 1 |
| `src/backend/api/pinboards.py` | edit | await at :113 only | 1 |
| `src/backend/api/med_reconcile.py` | edit | await at :78 only | 1 |
| `src/backend/api/observations.py` | edit | verify_observation_access async + one audit_denial call + import; await at 3 call sites (:449, :494, :701) | 6 |
| `src/backend/tests/test_denial_meds_docs.py` | new | HC-DENY-MD-001..009 | 320 |
| `src/backend/tests/support/master_db.py` | edit | one additive helper, route_denials_to(monkeypatch, db): points core.database.async_session_maker at db.maker and clears the in-process denial counter (the two lines test_profile_route_guards.py:82-84 has inline) | 10 |
| `docs/agentic/recurring-failures.md` | edit (always licensed) | one dated instance at the end of §9 | 4 |

### 4.2 Existing tests that reach the branch

These tests plant or mock a row of another profile and assert the 403. After the change each one reaches audit_denial with no db, so each must point the master maker at a test master DB (route_denials_to). Where a test already asserts on audit rows, its assertion becomes "exactly one denial.cross_profile row and no other row", never looser.

| Path | Test(s) the probe broke | Shared with open PR |
|---|---|---|
| `src/backend/tests/test_audit_read_routes.py` | test_hc_arr_008c_a_404_or_403_writes_no_view_row (the three MED_OTHER cases; the :68 comment "403, never audited" becomes "403, one denial row, no view row") | none |
| `src/backend/tests/test_care_tasks.py` | TestCandidatesEndpoint::test_hc_task_014, TestAcceptEndpoint::test_hc_task_020 | none |
| `src/backend/tests/test_document_category_api.py` | TestGetDocumentCategory::test_403_when_wrong_profile, TestGetDocumentEntities::test_403_when_wrong_profile | #767 |
| `src/backend/tests/test_document_verify_all.py` | test_hc_dva_003 (its last line, the 403) | none |
| `src/backend/tests/test_documents_api.py` | test_hc_documents_106 (3 cases: GET, reprocess, DELETE) | none |
| `src/backend/tests/test_highlights.py` | TestDocumentHighlightsEndpoint::test_hc_hlt_018 | #773 |
| `src/backend/tests/test_med_reconcile.py` | TestReconciliationEndpoint::test_hc_mrec_024 (on #773's version it asserts `audit_rows(master) == []` over HTTP; that becomes exactly one denial row) | #773 |
| `src/backend/tests/test_medication_correlations.py` | test_hc_mcorr_008_other_profile_is_rejected | #773 |
| `src/backend/tests/test_pinboards.py` | test_hc_pin_002b | none |
| `src/backend/tests/test_source_spans.py` | TestEntityVerificationEndpoint::test_hc_span_008 | #758 |
| `src/backend/tests/test_ocr_rapid.py` | test_hc_ocr_016 (the subprocess body at :1304 stubs verify_document_access with a sync lambda; an awaited None raises TypeError, so the stub becomes an `async def` that returns None) | none |
| `src/backend/tests/test_observation_unverify.py` | test_hc_unv_004_bad_id_missing_and_foreign_rows_refused_without_audit (:168 asserts the foreign unverify answers 403, and its last line `audit_rows(master) == []` becomes "exactly one denial.cross_profile row, entity_type observation, and no observation.unverify row"; the test's own master fixture is not the master the helper's own session opens, so it also needs route_denials_to) | none (checked 2026-12-14) |
| `src/backend/tests/test_verify_single_noop.py` | test_hc_vsn_004_plain_verify_on_another_profiles_verified_row_is_refused (the foreign verify answers 403; its last line `audit_rows(master) == []` becomes exactly one denial row; same route_denials_to need) | none (checked 2026-12-14) |
| `src/backend/tests/test_medications_dose_logging.py` | test_log_dose_for_another_profiles_medication_is_refused_with_no_write (converted to HTTP by #773 on 2026-12-14, after the planner's probe; the foreign dose log answers 403 and its last line `audit_rows(master) == []` at :141 becomes exactly one denial.cross_profile row, entity_type medication, and no other row; it needs route_denials_to(monkeypatch, master); added by L0 ruling 2026-12-17, BATCH-1217A, from the #777 Task 0 stop) | none (#773 merged 2026-12-17) |

The planner's full-suite probe found no other for documents and medications. For observations the list above is by reading (§3, "Observation half"): tests that hit the observation helper's 403 are exactly these two; test_value_range_compare.py HC-VRC-028 and the three other "Access denied to this observation" hits are in api/interpretations.py, which this row does not touch. Any further test the CI full suite reports as a GATE-12 hit or a 403 failure caused by this change is in the same class: fix it the same way and list it in the PR body. A file not in this table needs L0's ruling first (licence). test_hc_ocr_002 also failed in the probe; it fails the same way without the change (network to the OCR model host is blocked in the planner's sandbox), so it is environmental, not this row's.

### 4.3 Called, never edited

core/denial_audit.py, core/auth.py, core/audit.py, tests/conftest.py (GATE-12), test_denial_audit.py, test_profile_route_guards.py, test_gate12_master_db_guard.py, test_value_range_compare.py, api/interpretations.py, tests/test_audit_order_guard.py (its registry lists get_observation, verify_observation and unverify_observation as routes, not the helper; open PRs #239 and #264 edit it; the build checks it still passes).

## 5. TDD test list (`src/backend/tests/test_denial_meds_docs.py`, all over HTTP)

**Setup** (copy the shapes of test_document_verify_all.py:26-51 and test_profile_route_guards.py:72-87, do not import from them):
- a real in-memory aiosqlite vault with ProfileDatabaseBase tables (the same vault holds the observation rows: HC-VSN-004's approach, see §2); get_profile_db_session overridden to yield it;
- a real file master DB from make_master_db(tmp_path), seeded with CALLER = "profile-a"; use_master(client, master) for the route's own master session;
- route_denials_to(monkeypatch, master) so the denial row lands in that same master, and the counter is cleared before and after each case (the cap is 20 per caller, and the parametrised cases share one caller);
- planted rows: a Medication, a Document and an Observation (with its parent Document, as test_verify_single_noop.py `_seed` does) with profile_id OTHER = "profile-b", plus a Medication, a Document and an Observation owned by CALLER (controls), plus whatever a route needs to get as far as the check (a pinboard owned by CALLER for the pin route, a schedule for the schedule routes). Bodies are built from each route's request model; a 422 is a broken test, not a pass.
- One assertion helper, used by every case: audit_rows(master) has exactly one row; event_type and action are denial.cross_profile; profile_id == CALLER; entity_type is "medication", "document" or "observation"; entity_id is None; details_json is None; and neither the planted id nor OTHER appears in json.dumps of the row's columns.

| ID | Assertion | RED before the change because |
|---|---|---|
| HC-DENY-MD-001 | GET /medications/{OTHER med} answers 403, body exactly `{"detail": "Access denied to this medication"}`, one denial row with entity_type "medication" | no row is written |
| HC-DENY-MD-002 | GET /documents/{OTHER doc} answers 403, body exactly `{"detail": "Access denied to this document"}`, one denial row with entity_type "document"; the document's source filename is in neither the body nor the row | no row is written |
| HC-DENY-MD-003 | Parametrised over all 12 medication routes that call verify_medication_access (GET, PATCH, DELETE /{id}; GET /{id}/correlations; POST and GET /{id}/schedules; PATCH and DELETE /{id}/schedules/{sid}; POST and GET /{id}/doses; GET /{id}/stats; POST /{id}/learn-patterns): 403 with the same detail, the one-row helper passes, and the vault is unchanged (the OTHER medication, its schedules and doses are still there, and no row was added) | no row is written |
| HC-DENY-MD-004 | Parametrised over all 14 document routes: the 10 in api/documents.py (GET, DELETE /{id}; POST /{id}/reprocess; POST /{id}/verify; GET /{id}/category; GET /{id}/entities; PATCH the entity verification route; GET /{id}/highlights; GET /{id}/pages; GET /{id}/pages/{n}/image), GET /care-tasks/candidates, POST /care-tasks/accept, POST /pinboards/{id}/items and GET /med-reconciliation/: same assertions with "document"; no care task, pin or verify state is written | no row is written |
| HC-DENY-MD-005 | Positive control: GET of CALLER's own medication, own document and own observation answer 200, and no denial.cross_profile row exists afterwards | GREEN pin: proves 001-004's 403 comes from the profile check, and that the success path writes no denial |
| HC-DENY-MD-006 | Best effort: route_denials_to points at a maker whose engine has no audit_logs table. GET /medications/{OTHER med}, GET /documents/{OTHER doc} and GET /observations/{OTHER obs} still answer 403 with the same detail (raise_server_exceptions=True, so a leaked exception fails the test) | GREEN pin before the change; RED if the build ever lets an audit failure replace the 403 |
| HC-DENY-MD-007 | Static guard over src/backend/api (ast): the three helpers are `async def`; every Call whose function name is verify_document_access, verify_medication_access or verify_observation_access is the direct value of an Await node; there are exactly 28 such calls (pinned: 10 in api/documents.py, 12 in api/medications.py, 3 in api/observations.py and 3 in the three other files; a new call site must be counted in deliberately); and no other reference to any of the three names exists (no bare reference passed as a callback) | the helpers are sync |
| HC-DENY-MD-008 | GET /observations/{OTHER obs} answers 403, body exactly `{"detail": "Access denied to this observation"}`, one denial row with entity_type "observation"; the observation's analyte and value are in neither the body nor the row | no row is written |
| HC-DENY-MD-009 | Parametrised over the 3 observation routes that call verify_observation_access (GET /observations/{id}, POST /observations/{id}/verify with body `{}`, POST /observations/{id}/unverify): 403 with the same detail, the one-row helper passes with "observation", and the vault is unchanged (the OTHER observation's version, user_verified, verified_at and original_value_json, and its parent document's status and verified_at, as HC-VSN-004 and HC-UNV-004 assert) | no row is written |

## 6. Tasks

- [ ] **Task 0, gates.**
  - The queue row is READY and the owner answer is in owner-decisions on origin/main (row AUDIT-DENIAL-Q).
  - AD-Q1 is answered: AUDIT-DENIAL-BUILD-Q "Build it (Recommended)" (nothing to ask).
  - depends_on, owner AUDIT-DENIAL-TIMING-Q "After those merge (Recommended)": build only after #758, #767 and #773 are merged to main. Stop if any of the three is still open. Then re-run the §4.2 overlap check against main (R5): `gh api "repos/BrooklynD23/Asclexis/pulls?state=open&per_page=100" --jq ".[].number"`, then each PR's files.
  - The licence check of the 2026-12-14 BATCH-1214A plan (its "Licence check" section) for AUDIT-DENIAL-MEDS-DOCS prints 10 cells (mode 24) and the tracked files of §4.1 and §4.2.
  - `git log --since=2026-12-14 --oneline origin/main -- src/backend/core/denial_audit.py src/backend/core/auth.py` prints nothing. If it prints a commit, re-read §3.
  - Re-read every §2 and §3 line number on origin/main.
  - Baseline: `cd src/backend && HF_HUB_OFFLINE=1 python -m pytest --collect-only -q -p no:cacheprovider | tail -1`.
- [ ] **Task 1, helper.** Add route_denials_to to tests/support/master_db.py. No behaviour change; acceptance command 2 without the new file stays green.
- [ ] **Task 2, RED.** Write HC-DENY-MD-001..009. Run them and paste the output: 001, 002, 003 (every case), 004 (every case), 007, 008 and 009 (every case) fail; 005 and 006 pass.
- [ ] **Task 3, GREEN.** Make the §3 change in the six api files. Run acceptance command 1, then fix each §4.2 test as that section says, then run command 2. Paste both summary lines.
- [ ] **Task 4, mutations.** Each one temporary, never committed; paste each RED, then restore and re-run command 1 green.
  - M1: delete the audit_denial line in verify_medication_access. 001 and every 003 case fail.
  - M2: delete the audit_denial line in verify_document_access. 002 and every 004 case fail.
  - M2b: delete the audit_denial line in verify_observation_access. 008 and every 009 case fail.
  - M3: remove await at one call site, api/medications.py get_medication (:426 at base). 003[GET /{id}] fails (the route now answers 200 and serves the other profile's medication) and 007 fails.
  - M3b: remove await at api/observations.py get_observation (:449 at base). 009[GET /{id}] fails (the route answers 200 and serves the other profile's observation) and 007 fails.
  - M4: change "medication" to "profile" in the audit_denial call. 001 and 003 fail. M4b: the same for "observation" in verify_observation_access; 008 and 009 fail.
  - M5: move the audit_denial call above the if (it then runs on every access), in each of the three helpers in turn. 005 fails each time (it now covers the own observation too).
  - M6: in test_med_reconcile.py's HC-MREC-024, drop the route_denials_to line. The test errors with GATE-12 (proves the §4.2 fixes are load-bearing, recurring-failures mode 16). M6b: the same in test_verify_single_noop.py's HC-VSN-004.
- [ ] **Task 5, recurring-failures.** Add a dated instance at the end of §9 (an invariant enforced at one site, not across its class): AD-DENIALS audited the export downloads and the profile routes in October; the same cross-profile 403 shape in the document, medication and observation helpers had no audit row until #773's review saw the first two and the owner's AUDIT-DENIAL-OBS-Q extended the row to the third. Recheck: grep api/ for HTTP_403_FORBIDDEN and classify each hit as cross-profile (audited) or not (named reason). Record the classification of the 403s in the three files from §1 (api/documents.py, api/medications.py, api/observations.py), and of the inline ones in api/interpretations.py named there as out of scope.
- [ ] **Task 6, PR.** Title names AUDIT-DENIAL-MEDS-DOCS. The body has each acceptance command with its real summary line, the collected count and its delta, the §1 out-of-scope list, the §2 reachability finding, and the §4.2 table as built.

## 7. Acceptance commands (from the repo root unless noted)

1. `cd src/backend && ../../scripts/pyslot.sh env HF_HUB_OFFLINE=1 python -m pytest tests/test_denial_meds_docs.py -q -p no:cacheprovider` → every case passed (9 test functions; 001, 002, 005, 006, 007, 008 one case each, 003 twelve cases, 004 fourteen cases, 009 three cases: 35 passed. The first version of this plan said 33 for the seven-function file; 5 + 12 + 14 is 31, corrected here).
2. `cd src/backend && ../../scripts/pyslot.sh env HF_HUB_OFFLINE=1 python -m pytest tests/test_denial_meds_docs.py tests/test_audit_read_routes.py tests/test_care_tasks.py tests/test_document_category_api.py tests/test_document_verify_all.py tests/test_documents_api.py tests/test_highlights.py tests/test_med_reconcile.py tests/test_medication_correlations.py tests/test_pinboards.py tests/test_source_spans.py tests/test_ocr_rapid.py tests/test_denial_audit.py tests/test_profile_route_guards.py tests/test_gate12_master_db_guard.py tests/test_export_redaction.py tests/test_medications_routes_http.py tests/test_medications_dose_logging.py tests/test_observation_unverify.py tests/test_observation_unverify_noop.py tests/test_verify_single_noop.py tests/test_observations_audit.py tests/test_audit_order_guard.py -q -p no:cacheprovider` → all passed, apart from environmental failures that also fail on the base (name each, with the base run that shows it).
3. The collected count equals the base plus the new test cases (35).
4. `cd src/backend && python -c "from main import app"` succeeds.
5. `cd src/backend && ruff check api/documents.py api/medications.py api/care_tasks.py api/pinboards.py api/med_reconcile.py api/observations.py tests/test_denial_meds_docs.py tests/support/master_db.py` is clean.
6. `git diff --stat origin/main -- src/backend/core src/backend/modules src/frontend src/backend/tests/conftest.py` prints nothing (no edit to core/auth.py, core/audit.py, core/denial_audit.py or any ask-first module).
7. `grep -rnE "verify_(document|medication|observation)_access\(" src/backend/api | grep -vE "await verify_|def verify_"` prints nothing.
8. `python3 scripts/pr_licence_gate.py --title "<PR title>" --base origin/main --head HEAD --ref origin/main` reports no FAIL.
9. CI on the final head: Backend Tests SUCCESS (the full suite; it is the evidence that no GATE-12 hit is left), zero failing checks.

## 8. Risks and known limits

- **R1. Unreachable in the product (§2).** The tests reach the branch through a planted row. The row is defence in depth. The owner knew this and answered AUDIT-DENIAL-BUILD-Q "Build it (Recommended)".
- **R2. A missed await disables the access check.** Not a lost audit row: a cross-profile read. Guards: 003, 004, 009 (every route over HTTP), 007 (static, pinned count), mutation M3. The reviewer re-runs acceptance command 7.
- **R3. GATE-12 hits.** Any test that reaches the branch without a test master now errors. The probe found 14 in the 15 likely files (§4.2), and the two observation tests are added by reading; the CI full suite is the complete check. A fix is always "point the maker at a test master", never a change to tests/conftest.py and never a removed assertion.
- **R4. The cap is in-process state.** Parametrised cases share one caller; without clearing the counter, case 21 onwards would write a suppression instead of a row. The fixture clears it before and after each case.
- **R5. Shared test files with open PRs (checked 2026-12-14 with the pulls files API on all 33 open PRs).** #773 (AGU-W1-MEDS, draft, stacked on #767) edits test_med_reconcile.py, test_highlights.py and test_medication_correlations.py; #767 (AGU-W1-IMPORT, draft, stacked on #758) edits test_document_category_api.py; #758 (AGU-W1-REST, open, not draft) edits test_source_spans.py. These PRs convert the same tests to HTTP, and #773's HC-MREC-024 newly pins `audit_rows(master) == []` for the 403, which this row must turn into one denial row. No open PR edits any of the six api files or the new test file; none edits test_observation_unverify.py or test_verify_single_noop.py (checked 2026-12-14 on all 34 open PRs, #775 included). #760, #762, #764 and #748 edit other sections of recurring-failures.md (this row appends at the end of §9).
- **R6. A second master connection during the request.** The helper opens its own master session, as core/auth.py already does in production on every profile-route 403. At all 28 call sites the check runs before the route's first master write, so no write lock is held.
- **R7. Behaviour change.** A refused request now costs one extra master write (capped). The response body and status are unchanged; 001-004, 008 and 009 pin the detail text exactly.

## 9. Owner gates and merge gate

- **Owner gate:** the owner answers AUDIT-DENIAL-Q "Plan + build a row (Recommended)", AUDIT-DENIAL-BUILD-Q "Build it (Recommended)", AUDIT-DENIAL-TIMING-Q "After those merge (Recommended)" and AUDIT-DENIAL-OBS-Q "Extend the row (Recommended)" (all 2026-12-14), recorded verbatim in owner-decisions by the docs PRs that add this plan; scope bound by AD-DENIALS. No ask-first file is edited: core/auth.py, core/audit.py and core/denial_audit.py are called only. No migration, no dependency, no frontend change, no Windows check.
- **Merge gate:** an Opus review (audit and access-check lens: no unawaited call across the 28 sites, no target id in the row, the 403 unchanged, no test loosened) with VERDICT: APPROVE at the pinned head, plus CI green with zero failing checks.
- **Human list.** AUTO-MERGE-1208's human list (docs/agentic/harness.md "Auto-merge policy") names core/auth.py and core/audit.py on this base, and open PR #730 (MERGEQ-HUMAN-FILES) adds core/denial_audit.py. This row edits none of them, so it does not land on the human list by file. It is still a PRODUCT row on the access-check path; L0 decides whether it merges through the merge queue or goes to the owner.

## 10. Queue-row cells

The queue row AUDIT-DENIAL-MEDS-DOCS (queue.md, section "Planned 2026-12-14, owner answer AUDIT-DENIAL-Q") carries these cells. A later edit replaces cells and never adds one (mode 24).
- **lane** E; **kind** PRODUCT + TESTS.
- **depends_on** PRs #758, #767, #773 merged (AUDIT-DENIAL-TIMING-Q); never beside another open PR editing `src/backend/api/observations.py`.
- **owner gates** the owner answers AUDIT-DENIAL-Q, AUDIT-DENIAL-BUILD-Q and AUDIT-DENIAL-OBS-Q verbatim, AD-DENIALS as the scope bound, and the §9 merge gate.
- **ask-first** none (core/auth.py, core/audit.py and core/denial_audit.py are called only).
- **files** the backticked paths of §4.1 and §4.2 (including api/observations.py, test_observation_unverify.py and test_verify_single_noop.py), and a link to this plan.
- **status** READY.

## Answered questions (formerly open for L0)

- **AD-Q1, build or close: answered 2026-12-14, Build.** Both 403 branches are unreachable over HTTP in the shipped product (§2). The owner was told so and answered AUDIT-DENIAL-BUILD-Q, label verbatim: "Build it (Recommended)". Recommended: yes. The row is built; it is not closed.
- **AD-Q2, shared test files (R5): answered 2026-12-14, after the three merge.** The owner answered AUDIT-DENIAL-TIMING-Q, label verbatim: "After those merge (Recommended)". Recommended: yes. The row is built only after #758, #767 and #773 are merged to main, so the §4.2 edits land on their HTTP versions. It is not stacked on #773's branch.
- **AD-Q3, observations: answered 2026-12-14, extend the row.** The owner was told verify_observation_access has the same gap and the same defence-in-depth-only reachability, and answered AUDIT-DENIAL-OBS-Q, label verbatim: "Extend the row (Recommended)". Recommended: yes. The question, verbatim: "verify_observation_access (api/observations.py) also returns a cross-profile 403 without calling audit_denial, the same gap AUDIT-DENIAL-MEDS-DOCS fixes for documents and medications (and, like them, it's defence-in-depth only, unreachable in the shipped app). Your 'Build it' answer named documents and medications. Extend that row to observations?" The row id stays AUDIT-DENIAL-MEDS-DOCS.

## Notes for L0 (not owner questions)

- verify_document_access's logger.warning (api/documents.py:258-261) writes the target document id and its owner's profile id to the app log on every refusal. It is not an audit row, and the ids are not PHI, but it is the kind of target id AUDIT-PHI-001 keeps out of the audit table. Unchanged by this row. The owner answered DENIAL-LOG-IDS-Q "Yes, add a row (Recommended)"; the change is the row DENIAL-LOG-IDS (last section). The same line in verify_observation_access (api/observations.py:66-69) is folded into that row by the owner's answer to DENIAL-LOG-OBS-Q, "Fold into DENIAL-LOG-IDS (Recommended)". Both halves of DENIAL-LOG-IDS follow this row, because this row rewrites verify_observation_access too (AUDIT-DENIAL-OBS-Q).
- The inline 403s in api/interpretations.py (:487, :559, :781) are the same cross-profile shape without the helper and without a denial row. Not in this row or in DENIAL-LOG-IDS; a follow-up for L0 to ask the owner about if wanted. Asked and answered 2026-12-15 (AUDIT-DENIAL-INTERP-Q "Yes, add a queue row (Recommended)"): row AUDIT-DENIAL-INTERP, last section.
- The question to the owner said documents.py "around line 258" and medications.py "around line 61"; at the base the helpers start at :246 and :59.

## DENIAL-LOG-IDS: drop the target ids from the document and observation access-denied log lines

**Authority:** owner answer of 2026-12-14 to DENIAL-LOG-IDS-Q, label verbatim: "Yes, add a row (Recommended)". The rule it follows is AUDIT-PHI-001's no-target-id rule, which core/denial_audit.py already applies to the audit row (no artifact id, no target profile id). Widened the same day by the owner's answer to DENIAL-LOG-OBS-Q, label verbatim: "Fold into DENIAL-LOG-IDS (Recommended)". Recommended: yes. The question, verbatim: "While planning DENIAL-LOG-IDS, the agent found verify_observation_access (api/observations.py:66-69) has the same log line: on a denied access it logs the target observation id and its owner's profile id. Your answer covered verify_document_access only. Include observations too?" Both answers are recorded in owner-decisions-2026-09-27.md.

**Goal.** On a cross-profile refusal, verify_document_access (api/documents.py:246-266 at base 9dc13720; the logger.warning is at :258-261) logs a fixed message and, at most, the caller's own session profile id. It no longer writes the target document id or the profile id of the document's owner. The 403 and its detail text "Access denied to this document" are unchanged, and so is the denial audit row AUDIT-DENIAL-MEDS-DOCS adds.

The same holds for verify_observation_access (api/observations.py:54-73; the logger.warning is at :66-69): a fixed message and, at most, the caller's own session profile id; no target observation id and no profile id of the observation's owner. The 403 and its detail "Access denied to this observation" are unchanged. The denial audit row for the observation routes comes from AUDIT-DENIAL-MEDS-DOCS (owner AUDIT-DENIAL-OBS-Q) and this row keeps it: after that row merges, a denied observation request writes exactly one denial.cross_profile row (entity_type "observation", entity_id None), and the tests below assert it stays exactly one.

**Depends on.** AUDIT-DENIAL-MEDS-DOCS merged. It rewrites the same functions (async def plus the audit_denial call) in api/documents.py and, by AUDIT-DENIAL-OBS-Q, in api/observations.py, so both halves of this row wait for it. Line numbers move when it merges; re-read them. Do not build beside another open PR that edits `src/backend/api/observations.py`: checked 2026-12-14 against the 34 open PRs (`gh api "repos/BrooklynD23/Asclexis/pulls?state=open&per_page=100"`, then `/pulls/N/files` for each): none edits it. Re-run that check at Task 0; if a PR now does, wait for its merge or ask L0.

**Other log lines checked (2026-12-14, base 9dc13720):**
- verify_medication_access (api/medications.py:59-65): no log line. Nothing to change.
- verify_observation_access (api/observations.py:54-73; warning at :66-69): the same pattern, "Observation access denied: session profile ... attempted to access observation <id> belonging to <profile id>". **In this row** (owner DENIAL-LOG-OBS-Q "Fold into DENIAL-LOG-IDS (Recommended)"); it is called by three routes (GET /observations/{id} at :449, POST /{id}/verify at :494, POST /{id}/unverify at :701).
- core/auth.py:279-281 (profile access denied): logs the caller's own session profile id only. No change.
- api/documents.py:1802 (logger.error in the page image route, PermissionError on the caller's own file; out of scope in §1): writes the caller's own document id and the OS error. Not a cross-profile line. No change.
- A grep of api/ and core/ for warning and error lines with "belonging", "attempted to access" or "denied" finds only the two helper lines (the document and the observation one, both in this row), the core/auth.py line and the :1802 line.

**Files licence.**

| Path | new/edit | Why | ~Lines |
|---|---|---|---|
| `src/backend/api/documents.py` | edit | the logger.warning in verify_document_access: fixed message, no target document id, no owner profile id | 4 |
| `src/backend/api/observations.py` | edit | the logger.warning in verify_observation_access (:66-69): fixed message, no target observation id, no owner profile id | 4 |
| `src/backend/tests/test_denial_meds_docs.py` | edit (created by AUDIT-DENIAL-MEDS-DOCS) | HC-DENY-MD-101..108, appended; the existing cases stay as they are | 120 |

Called, never edited: core/denial_audit.py, core/auth.py, core/audit.py, tests/conftest.py. test_verify_single_noop.py's seed helper is the model for the observation fixture; the observation rows in this file's vault are planted by the helper AUDIT-DENIAL-MEDS-DOCS already added for HC-DENY-MD-008 and 009, so nothing new is copied.

**Tests (test first, all over HTTP, in the same file and with the same setup as HC-DENY-MD-001..009, including route_denials_to and the one-row assertion helper; caplog is the only new fixture).**

| ID | Assertion | RED before the change because |
|---|---|---|
| HC-DENY-MD-101 | GET /documents/{OTHER doc} as CALLER with caplog at WARNING on the api.documents logger: 403, the same body, and for every captured record neither the planted document id nor OTHER (profile-b) appears in the message, the args, the exc text or the extra fields | the warning writes both ids |
| HC-DENY-MD-102 | Same request: exactly one WARNING record from api.documents is captured (the fixed message), so 101 cannot pass because the logger was not captured or the line was deleted | GREEN pin before and after; RED if the build deletes the line or a propagate setting hides it |
| HC-DENY-MD-103 | Parametrised over three document routes (GET /documents/{id}, DELETE /documents/{id}, POST /documents/{id}/reprocess): 403 with the same detail, one denial.cross_profile row (reusing the one-row assertion helper), and no captured record carries the planted id or OTHER | the warning writes both ids |
| HC-DENY-MD-104 | Positive control: GET of CALLER's own document answers 200 and logs no access-denied warning | GREEN pin |
| HC-DENY-MD-105 | GET /observations/{OTHER obs} as CALLER with caplog at WARNING on the api.observations logger: 403, body exactly `{"detail": "Access denied to this observation"}`, exactly one denial.cross_profile row with entity_type "observation" (the one-row helper, so the row AUDIT-DENIAL-MEDS-DOCS added survives this change and still carries no id), and for every captured record neither the planted observation id nor OTHER (profile-b) appears in the message, the args, the exc text or the extra fields | the warning writes both ids |
| HC-DENY-MD-106 | Same request: exactly one WARNING record from api.observations is captured (the fixed message), so 105 cannot pass because the logger was not captured or the line was deleted | GREEN pin before and after; RED if the build deletes the line or a propagate setting hides it |
| HC-DENY-MD-107 | Parametrised over the three observation routes that call verify_observation_access (GET /observations/{id}, POST /observations/{id}/verify with body `{}`, POST /observations/{id}/unverify): 403 with the same detail, exactly one denial row per request (the one-row helper, counter cleared per case; no observation.verify or observation.unverify row), the stored row unchanged (version, user_verified, verified_at, as HC-VSN-004 asserts), and no captured record carries the planted id or OTHER | the warning writes both ids |
| HC-DENY-MD-108 | Positive control: GET of CALLER's own observation answers 200, logs no access-denied warning, and writes no denial row | GREEN pin |

**How 105..108 plant the row.** The same way HC-DENY-MD-008 and 009 do (§5), which follows the prior art in §2: `test_verify_single_noop.py` HC-VSN-004 (`_seed(db, verified=True, owner=OTHER)`) and `test_observation_unverify.py` HC-UNV-004 (`_seed(db, owner=OTHER)`) plant a Document and an Observation with `profile_id="profile-b"` in an in-memory aiosqlite vault built from `ProfileDatabaseBase.metadata.create_all`, and request over `route_client(obs_api.router, "/observations", profile_id=...)` with `get_profile_db_session` overridden to that session. 108 plants CALLER's own row with the same helper (`owner=CALLER`). The 105 and 107 assertions on the denial row hold only after AUDIT-DENIAL-MEDS-DOCS has merged (a denied observation request writes no row before it), which is why this row depends on it.

Collected delta: 12 test cases (101, 102, 103 x3, 104, 105, 106, 107 x3, 108) on top of AUDIT-DENIAL-MEDS-DOCS's 35 (31 for documents and medications, plus 008 and 009's 4 for observations), so 47 in the file. An earlier version of this section said 33 and 45; 5 + 12 + 14 is 31, so the earlier figures were two too high.

**Tasks.**
- [ ] **Task 0, gates.** AUDIT-DENIAL-MEDS-DOCS is merged to main (depends_on). The owner answer DENIAL-LOG-IDS-Q is in owner-decisions on main. Re-read both functions and both log lines on main (they now include AUDIT-DENIAL-MEDS-DOCS's await audit_denial), and re-run the open-PR check for `src/backend/api/observations.py` (depends_on). Baseline collected count from `cd src/backend && HF_HUB_OFFLINE=1 python -m pytest --collect-only -q -p no:cacheprovider | tail -1`.
- [ ] **Task 1, RED.** Append HC-DENY-MD-101..108. Run them and paste the output: 101, 105 and the six 103 and 107 cases fail; 102, 104, 106 and 108 pass.
- [ ] **Task 2, GREEN.** Change the logger.warning in verify_document_access to a fixed message ("Document access denied for session profile %s" with session.profile_id, or no argument), and the one in verify_observation_access likewise ("Observation access denied for session profile %s"). Run acceptance command 1.
- [ ] **Task 3, mutation.** Temporary, never committed; paste each RED, then restore and re-run command 1 green. M1: restore the original f-string with both ids in both helpers; 101, 105 and every 103 and 107 case fail. M2: log only the document id and only the observation id; 101, 103, 105 and 107 fail. M2b: log only the owner's profile id (documents and observations); the same cases fail. M3: delete the logger.warning line; 102 fails for documents, 106 for observations. M4: restore the ids in verify_observation_access only; 105 and 107 fail and 101 and 103 stay green (proves the document and observation halves are tested independently); then the same the other way round (ids restored in verify_document_access only: 101 and 103 fail, 105 and 107 stay green).
- [ ] **Task 4, PR.** Title names DENIAL-LOG-IDS. The body has each acceptance command with its real summary line, the collected count and its delta, the "other log lines checked" list above as it stands on main, and the result of the open-PR check on `src/backend/api/observations.py`.

**Acceptance commands (from the repo root unless noted).**
1. `cd src/backend && ../../scripts/pyslot.sh env HF_HUB_OFFLINE=1 python -m pytest tests/test_denial_meds_docs.py -q -p no:cacheprovider` → 47 passed (35 + 12).
2. `grep -n "belonging to\|attempted to access document\|attempted to access observation" src/backend/api/documents.py src/backend/api/observations.py` prints nothing.
3. `cd src/backend && ruff check api/documents.py api/observations.py tests/test_denial_meds_docs.py` is clean.
4. `git diff --stat origin/main -- src/backend/core src/backend/modules src/frontend src/backend/tests/conftest.py` prints nothing, and `git diff --stat origin/main -- src/backend` lists only the three files of the licence.
5. `python3 scripts/pr_licence_gate.py --title "<PR title>" --base origin/main --head HEAD --ref origin/main` reports no FAIL.
6. CI on the final head: Backend Tests SUCCESS, zero failing checks.

**Merge gate.** An Opus review (neither log line carries a target id; both 403s, their details and the denial audit row of the document routes are unchanged; no test loosened) with VERDICT: APPROVE at the pinned head, plus CI green. No ask-first file (api/observations.py is not one), no migration, no dependency, no frontend change.

## AUDIT-DENIAL-INTERP: audit the three inline cross-profile 403s in interpretations

**Authority:** owner answer of 2026-12-15 to AUDIT-DENIAL-INTERP-Q, label verbatim: "Yes, add a queue row (Recommended)". Recommended: yes. The question, verbatim: "api/interpretations.py has three cross-profile 403 checks (lines 487, 559, 781). None of them writes a denial audit record. Should they?" Recorded in owner-decisions-2026-09-27.md. The scope is bound by AD-DENIALS "Cross-profile 403s only" (owner-decisions-2026-09-27.md:97) and AO-DENIAL-PLACEMENT (:144). This answer supersedes the clause "(the inline cross-profile 403s in api/interpretations.py are not covered)" of AUDIT-DENIAL-OBS-Q only in that this new row now covers them; the row AUDIT-DENIAL-MEDS-DOCS is unchanged.

**Base measured:** origin/docs/plan-audit-denial @ 0009e0e7; every file:line below was read on origin/main @ f5b894b5 (the docs branch does not touch src/backend).

**Goal.** A request that one of the three inline profile checks in api/interpretations.py refuses with 403 writes exactly one denial.cross_profile audit row through the existing helper, the same way core/auth.py's profile routes and (after AUDIT-DENIAL-MEDS-DOCS) verify_observation_access do. The response stays 403 with the same detail, "Access denied to this observation".

**In scope (cross-profile 403s only, AD-DENIALS), at main f5b894b5:**
- generate_interpretation, POST /interpretations/observations/{observation_id}/interpret: the check at :487-491.
- generate_grounded_interpretation, POST /interpretations/observations/{observation_id}/interpret-grounded: the check at :559-563.
- get_interpretation, GET /interpretations/observations/{observation_id}/interpretation: the check at :781-785.
(The router is mounted at /interpretations, api/__init__.py:54.)

**Out of scope (say so in the PR body):**
- batch_generate_interpretations, :1139-1141: a foreign row is put in the response's failed list as "Access denied" and the route answers 200. Not a 403, so not AD-DENIALS's class. Named for L0 (see Notes below), not licensed here.
- generate_panel_interpretation (:884) and get_recent_interpretations (:982) filter by session.profile_id in the query, so a foreign row looks absent: that is 404-style probing, which AD-DENIALS leaves unaudited.
- modules/interpret_safety.py (ask-first) and everything in modules/: not touched. core/denial_audit.py, core/auth.py and core/audit.py are **called, never edited**. If the change cannot be made without editing them, the build stops and reports to L0.
- The cap, the suppression row and the no-target-id rule are the helper's and stay as they are.
- Any frontend change, any change to the 403 status or detail.

**Reachability (the key question). Finding: none of the three branches is reachable over HTTP in the shipped product.** They are defence in depth, for the same reason as verify_observation_access (§2 above).

| Fact | Evidence (main f5b894b5) |
|---|---|
| Each route takes profile_db as ProfileDbSession, the vault of the session's own profile and no other | api/interpretations.py:460, :544, :756; core/auth.py:315-341 (get_profile_db_session opens _get_required_profile_connection(session.profile_id), :334) |
| Each route loads the Observation by id from that vault only, 404s if absent, then compares observation.profile_id with session.profile_id | :475-491 (generate_interpretation), :550-563 (generate_grounded_interpretation), :770-785 (get_interpretation) |
| Observation.profile_id is a plain column, not a foreign key ("profiles are in master DB") | models/observation.py:39-44 |
| The only Observation writers in product code take profile_id from the session (import) or from an already verified document (reprocess) | §2 above: api/documents.py:477, :696, :813, :1998 |
| A backup restore copies one profile's own vault | §2 above: scripts/backup.py:677-690 |

So, as for verify_observation_access, a branch fires only if a vault holds an Observation whose profile_id is not its owner's (a corrupted or hand-edited vault, a future writer bug, a legacy row). Nothing before the check writes to the master DB: each route runs only validate_uuid and the vault lookup before it (:473-491, :548-563, :767-785), so no master transaction is open when the helper runs.

**How the tests reach it.** Prior art on main, not new behaviour: test_value_range_compare.py HC-VRC-028 plants an Observation with profile_id "another-profile" in an in-memory vault and requests the three routes over route_client as "profile-a" (test_hc_vrc_028_a_stale_card_on_another_profiles_row_is_403_and_untouched, parametrised GET and POST, :2117-2132; test_hc_vrc_028_grounded_on_another_profiles_row_is_403_and_untouched, :2655-2668). Both answer 403 with the detail above. The new file plants its rows the way test_verify_single_noop.py HC-VSN-004 does (`_seed(db, verified=True, owner=OTHER)`: a Document and an Observation with profile_id "profile-b" in an in-memory aiosqlite vault built from ProfileDatabaseBase, get_profile_db_session overridden to it).

**Design. The core/auth.py call form, exactly as AUDIT-DENIAL-MEDS-DOCS uses it.**
- Inside each of the three existing if blocks, before the raise: `await audit_denial(session.profile_id, "observation")`. Module-level import `from core.denial_audit import audit_denial`, as api/export.py:27 does (and as AUDIT-DENIAL-MEDS-DOCS adds to api/observations.py). Three call lines plus one import: about 4 product lines.
- entity_type "observation": the refused artifact is the observation (the detail says so), and AUDIT-DENIAL-MEDS-DOCS writes the same entity_type for the same refusal in verify_observation_access, so a reader sees one kind for one refusal.
- No db argument, although these routes have a master_db. Two of the three reasons in §3 still hold: the helper commits its own session, so it never commits the route's master transaction; and route_client's default master_db is an AsyncMock, which would swallow a row passed to it silently, while the no-db form trips GATE-12 (tests/conftest.py:59-103) loudly in any test that reaches the branch without a test master. The call is the same one-liner at every denial site in the codebase except api/export.py.
- The checks stay inline. No shared helper is extracted (three call sites, CLAUDE.md §2), and no function changes from def to async def, so the missed-await hazard of AUDIT-DENIAL-MEDS-DOCS does not arise here.

**Files licence.**

| Path | new/edit | Why | ~Lines |
|---|---|---|---|
| `src/backend/api/interpretations.py` | edit | one import; one await audit_denial line in each of the three if blocks (:487, :559, :781) | 4 |
| `src/backend/tests/test_denial_interpretations.py` | new | HC-DENY-IN-001..005 | 200 |
| `src/backend/tests/test_value_range_compare.py` | edit | HC-VRC-028's two 403 tests only (below) | 10 |
| docs/agentic/recurring-failures.md | edit (always licensed) | only if the build finds a new instance; the class is recorded by AUDIT-DENIAL-MEDS-DOCS Task 5 | 0-4 |

**Existing tests that reach the branch.** Found by grep of src/backend/tests on main f5b894b5 for the detail text (3 hits: two in test_value_range_compare.py, one in test_verify_single_noop.py, which is verify_observation_access's and belongs to AUDIT-DENIAL-MEDS-DOCS), for "another-profile", "other-profile", "profile-b" and 403 in every test file that imports the interpretations router or names its routes (25 files; only test_value_range_compare.py and test_audit_read_routes.py have a 403, and test_audit_read_routes.py's are the medication routes of §4.2). No planner probe was run (no Python environment in this session); the build's Task 0 runs one.

| Test | Today | After the change | Edit |
|---|---|---|---|
| test_hc_vrc_028_a_stale_card_on_another_profiles_row_is_403_and_untouched [GET], [POST] (:2117-2132) | 403; asserts `_audit_events(master_db) == []` on the rdbs in-memory master | reaches audit_denial with no db, which opens the real master maker: GATE-12 error | add the monkeypatch and tmp_path fixtures; route the denial row to a fresh make_master_db(tmp_path) seeded with "profile-a" through route_denials_to (added by AUDIT-DENIAL-MEDS-DOCS); keep `_audit_events(master_db) == []` exactly as it is (the route itself still writes nothing to its own master); add one assertion that the denial master holds exactly one row, denial.cross_profile, entity_type "observation", entity_id None |
| test_hc_vrc_028_grounded_on_another_profiles_row_is_403_and_untouched (:2655-2668) | same | same | same |

Every existing assertion stays. The rdbs fixture is not edited (other tests share it). The two HC-VRC-029 batch tests that assert "Access denied" in the failed list (:2671-2703) answer 200 and are untouched. Why a separate master and not the rdbs one: rdbs's master is an in-memory StaticPool engine shared with the route's master session, and a second session committing on that one connection is a hazard this row does not need to take; it also keeps the existing `== []` line unchanged. If L0 prefers the rdbs master and `== ["denial.cross_profile"]`, that is a stricter alternative, not a looser one.

**Called, never edited.** core/denial_audit.py, core/auth.py, core/audit.py, modules/interpret_safety.py, tests/conftest.py (GATE-12), tests/support/master_db.py (route_denials_to is AUDIT-DENIAL-MEDS-DOCS's), test_denial_meds_docs.py, test_audit_order_guard.py (its registry classifies the three routes as A2 at :66-68; open PRs #239 and #264 edit it; the build checks it still passes), test_audit_read_routes.py.

**Tests (test first, all over HTTP, in `src/backend/tests/test_denial_interpretations.py`).**

Setup, copied from test_denial_meds_docs.py's shapes (do not import from it): an in-memory aiosqlite vault from ProfileDatabaseBase with get_profile_db_session overridden; a real file master from make_master_db(tmp_path) seeded with CALLER = "profile-a"; use_master(client, master); route_denials_to(monkeypatch, master), the in-process denial counter cleared before and after each case; requests through route_client(interp_api.router, "/interpretations", profile_id=CALLER). Planted rows: a Document and an Observation with profile_id OTHER = "profile-b", a saved LabInterpretation card for that observation (viewed_at None), and the same three rows owned by CALLER. The interpret module, ModelSelector.run_inference, ModelSelector.get_model_for_inference and the RAG module getters are patched to raise if called (rdbs's approach). One assertion helper, used by every denial case: audit_rows(master) has exactly one row; event_type and action are denial.cross_profile; profile_id == CALLER; entity_type == "observation"; entity_id is None; details_json is None; and neither the planted observation id, OTHER, nor the analyte appears in json.dumps of the row's columns.

| ID | Assertion | RED before the change because |
|---|---|---|
| HC-DENY-IN-001 | Parametrised over the three routes (POST .../interpret, POST .../interpret-grounded, GET .../interpretation) on OTHER's observation: 403, body exactly `{"detail": "Access denied to this observation"}`, the one-row helper passes, no model or module was called, and OTHER's card is unchanged (id, text, regeneration_count, viewed_at still None) | no row is written |
| HC-DENY-IN-002 | Parametrised over POST .../interpret?force_regenerate=true and POST .../interpret-grounded?force_regenerate=true on OTHER's observation: 403, the one-row helper passes (so no generate or grounded "started" row is written ahead of the check), the card unchanged | no row is written |
| HC-DENY-IN-003 | Positive control: GET .../interpretation of CALLER's own observation with no card answers 404 with detail "No interpretation found for this observation" (the route passed the profile check), and audit_rows(master) is empty | GREEN pin: proves 001's 403 comes from the profile check and the success path writes no denial row |
| HC-DENY-IN-004 | Best effort: route_denials_to points at a maker whose engine has no audit_logs table. The three routes of 001 still answer 403 with the same detail (raise_server_exceptions=True, so a leaked exception fails the test) | GREEN pin before the change; RED if the build lets an audit failure replace the 403 |
| HC-DENY-IN-005 | Static guard over src/backend/api/interpretations.py (ast): every `raise HTTPException` whose detail is "Access denied to this observation" is the last statement of an if block whose test compares observation.profile_id with session.profile_id, and the statement right before it is `await audit_denial(session.profile_id, "observation")` (an Await of a Call with exactly those two positional arguments and no db); there are exactly three such raises (one each in generate_interpretation, generate_grounded_interpretation, get_interpretation), exactly three audit_denial calls in the file, and none in batch_generate_interpretations | the call is absent |

Collected delta: 10 test cases (001 x3, 002 x2, 003, 004 x3, 005). The two HC-VRC-028 tests are edited, not added.

**Tasks.**
- [ ] **Task 0, gates.** AUDIT-DENIAL-MEDS-DOCS is merged to main (depends_on); route_denials_to exists in tests/support/master_db.py and its signature is as that row's §4.1 says (else stop and ask L0). The owner answer AUDIT-DENIAL-INTERP-Q is in owner-decisions on main. Re-run the open-PR check for `src/backend/api/interpretations.py`: `gh api "repos/BrooklynD23/Asclexis/pulls?state=open&per_page=100" --jq ".[].number"`, then each PR's files (pulls/N/files); if #264 or any other open PR still edits it, wait or ask L0. `git log --since=2026-12-15 --oneline origin/main -- src/backend/core/denial_audit.py src/backend/core/auth.py src/backend/api/interpretations.py` and re-read every line number above. Probe: apply the change in a scratch tree, run every test file that imports the interpretations router, and list any further GATE-12 hit or 403 failure; a test file not in this licence needs L0's ruling. Baseline: `cd src/backend && HF_HUB_OFFLINE=1 python -m pytest --collect-only -q -p no:cacheprovider | tail -1`.
- [ ] **Task 1, RED.** Write HC-DENY-IN-001..005 and paste the run: every 001 and 002 case and 005 fail; 003 and every 004 case pass.
- [ ] **Task 2, GREEN.** Make the design change. Fix the two HC-VRC-028 tests as the table says. Run acceptance commands 1 and 2 and paste both summary lines.
- [ ] **Task 3, mutations.** Each temporary, never committed; paste each RED, then restore and re-run command 1 green.
  - M1: delete the audit_denial line in generate_interpretation. 001[interpret], 002[interpret] and 005 fail.
  - M2: the same in generate_grounded_interpretation. 001[interpret-grounded], 002[interpret-grounded] and 005 fail.
  - M3: the same in get_interpretation. 001[GET] and 005 fail.
  - M4: change "observation" to "interpretation" in one call. That 001 case and 005 fail.
  - M5: move get_interpretation's call above its if (it then runs on every request). 003 and 005 fail.
  - M6: pass master_db as the third argument in one call. 005 fails.
  - M7: in HC-VRC-028 [GET], drop the route_denials_to line. The test errors with GATE-12 (the fixture edit is load-bearing).
- [ ] **Task 4, PR.** Title names AUDIT-DENIAL-INTERP. The body has each acceptance command with its real summary line, the collected count and its delta, the out-of-scope list above, the reachability finding, the Task 0 probe result and the open-PR check result.

**Acceptance commands (from the repo root unless noted).**
1. `cd src/backend && ../../scripts/pyslot.sh env HF_HUB_OFFLINE=1 python -m pytest tests/test_denial_interpretations.py -q -p no:cacheprovider` → 10 passed.
2. `cd src/backend && ../../scripts/pyslot.sh env HF_HUB_OFFLINE=1 python -m pytest tests/test_denial_interpretations.py tests/test_value_range_compare.py tests/test_denial_meds_docs.py tests/test_denial_audit.py tests/test_gate12_master_db_guard.py tests/test_audit_order_guard.py tests/test_audit_order.py tests/test_audit_read_routes.py tests/test_interpret_regenerate.py tests/test_safe_interp_grounded.py tests/test_safety_mode_verified.py tests/test_interpret_withhold_msg.py -q -p no:cacheprovider` → all passed, apart from environmental failures that also fail on the base (name each, with the base run that shows it).
3. The collected count equals the base plus 10.
4. `cd src/backend && python -c "from main import app"` succeeds.
5. `cd src/backend && ruff check api/interpretations.py tests/test_denial_interpretations.py tests/test_value_range_compare.py` is clean.
6. `git diff --stat origin/main -- src/backend/core src/backend/modules src/frontend src/backend/tests/conftest.py src/backend/tests/support` prints nothing, and `git diff --stat origin/main -- src/backend` lists only the three files of the licence.
7. `grep -c 'await audit_denial(session.profile_id, "observation")' src/backend/api/interpretations.py` prints 3.
8. `python3 scripts/pr_licence_gate.py --title "<PR title>" --base origin/main --head HEAD --ref origin/main` reports no FAIL.
9. CI on the final head: Backend Tests SUCCESS (the full suite is the evidence that no GATE-12 hit is left), zero failing checks.

**Risks and known limits.**
- **R1. Unreachable in the product.** The tests reach the branches through a planted row. The owner's question said the checks exist; the plan's finding that they cannot fire today is reported to L0 with this row (Notes for L0 below), the same finding the owner accepted for AUDIT-DENIAL-MEDS-DOCS (AUDIT-DENIAL-BUILD-Q).
- **R2. GATE-12 hits outside HC-VRC-028.** Found by reading only. Any further test the Task 0 probe or CI reports is fixed the same way (route the denial row to a test master), never by editing tests/conftest.py or removing an assertion; a file outside the licence needs L0's ruling first.
- **R3. #264 edits the same file** (one hunk in generate_grounded_interpretation, :716, away from :559). Text-disjoint today, but the depends_on rule is "never beside another open PR editing api/interpretations.py"; #264 is a draft last updated 2026-12-07.
- **R4. The cap is in-process state.** The fixture clears the counter before and after each case, as in AUDIT-DENIAL-MEDS-DOCS R4.
- **R5. A second master connection during the request.** The helper opens its own master session, as core/auth.py does in production. The check runs before each route's first master read or write, so no write lock is held.
- **R6. Behaviour change.** A refused request now costs one extra master write (capped). The body and status are unchanged; 001, 002 and 004 pin the detail text exactly.

**Merge gate.** An Opus review (audit and access-check lens: the three calls sit inside the profile-check if blocks, no target id in the row, the 403 and detail unchanged, the HC-VRC-028 assertions all kept, no test loosened) with VERDICT: APPROVE at the pinned head, plus CI green with zero failing checks. No ask-first file (api/interpretations.py is not one; modules/interpret_safety.py is not touched), no migration, no dependency, no frontend change, no Windows check. AUTO-MERGE-1208's human list (docs/agentic/harness.md "Auto-merge policy") does not name api/interpretations.py; it is still a PRODUCT row on an access-check path, so L0 decides whether it merges through the merge queue or goes to the owner.

**Queue-row cells.** The queue row AUDIT-DENIAL-INTERP (queue.md, section "Planned 2026-12-15, owner answer AUDIT-DENIAL-INTERP-Q (BATCH-1214D)") carries ten cells. A later edit replaces cells and never adds one (mode 24). lane E; kind PRODUCT + TESTS; depends_on AUDIT-DENIAL-MEDS-DOCS merged and the open-PR check on `src/backend/api/interpretations.py` (#264); owner gates AUDIT-DENIAL-INTERP-Q verbatim, AD-DENIALS as the scope bound, and the merge gate above; ask-first none; files the three backticked paths of the Files licence and a link to this section; status READY.

**Notes for L0 (not owner questions).**
- batch_generate_interpretations (:1139-1141) refuses a foreign row inside a 200 response, with no denial row. Not a 403, so outside AD-DENIALS and outside this row. If L0 wants it audited, that is a new owner question (it widens AD-DENIALS's class).
- The owner's question cited :487, :559 and :781 (the if lines); the raises are at :488-491, :560-563 and :782-785 on main f5b894b5.
- The owner's question did not say the three branches are unreachable over HTTP in the shipped app (this section, Reachability). AUDIT-DENIAL-BUILD-Q settled the same trade-off for the sibling helpers as "Build it (Recommended)", so the row is READY; if L0 judges the owner should hear it for these three too, ask before the build claims the row.
