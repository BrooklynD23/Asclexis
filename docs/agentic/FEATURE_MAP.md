# Feature Map

One block per flow: where it shows in the UI, the selectors the e2e specs already use, the backend entry points, the invariants that hold, and the tests that cover it. Use it to find the code and the specs before changing a flow. It is a map, not authority: [CLAUDE.md](../../CLAUDE.md) and [AGENT.md](../../AGENT.md) win on any conflict, and [feature_list.json](../../feature_list.json) holds task status.

Conventions:

- Routes are declared in `src/frontend/src/App.tsx`; page components are in `src/frontend/src/pages/`; sidebar labels are in `src/frontend/src/components/layout/navConfig.ts`. Every route below sits inside `ProtectedRoute` unless noted. Layout and route diagram: [frontend architecture](../architecture/frontend.md).
- Selectors are written as role plus accessible name, as the specs write them (`button "Send question"`). A name between slashes is a regex the spec matches. Specs live in `src/frontend/e2e/`; most mock the API through `src/frontend/e2e/support/mockApi.ts`, and the real-backend specs sign in through `src/frontend/e2e/support/auth.ts`.
- Routers are in `src/backend/api/`, mounted under `/api/v1` by `src/backend/api/__init__.py`. Modules are in `src/backend/modules/`, tests in `src/backend/tests/`.
- Files that carry a medical-safety or privacy guarantee are named only as where an invariant lives. Ask first before touching them (CLAUDE.md section 1).
- Invariants quoted here are the ones in CLAUDE.md and AGENT.md. Check the source docs for the full text.

## Cross-cutting invariants (every flow)

- Patient data lives in per-profile SQLCipher vaults through `ProfileDbSession`; never query it through the master `get_db()`. `ProfileDbSession` is defined in `src/backend/core/auth.py`, `get_db()` in `src/backend/core/database.py`, and the vault lifecycle is in `src/backend/core/profile_database.py`.
- Local-first: no network calls in product code paths. All LLM calls go through the `ModelRunner` facade. One named exception: the opt-in cloud runner in `src/backend/core/external_runner.py` (owner decision D12, see Settings), which licenses no other runner. `src/backend/modules/model_selector.py` still has a dormant `load_model` that imports `llama_cpp`; CLAUDE.md section 3 says B-5 removes it (D7) and that it licenses nothing.
- Audit logging on every route that touches documents, observations or profile data (`src/backend/core/audit.py`).
- Redaction before anything leaves (`src/backend/modules/redaction.py`). Owner decision D3 (CLAUDE.md, Hard invariants): only `GET /export/csv` and `GET /export/json` are exempt; no other export is exempt. The doctor summary goes to a third party and must be redacted at `strict`. The opt-in external runner applies `strict` on every call (D12); break-glass is the only bypass, and only with an audit record and a UI warning. Backups are a separate case: deliberately unredacted because a redacted backup cannot be restored (AGENT.md flow 4, see Backup to restore).
- No medical advice: educational, grounded, cited (`src/backend/modules/interpret_safety.py`, `src/backend/modules/faithfulness.py`).
- Test route behaviour through HTTP (`src/backend/tests/support/routes.py`), not by calling handlers as functions.

## 1. Document to graph

- Screens:
  - `/inbox`: `DocumentInbox` (`src/frontend/src/pages/DocumentInbox.tsx`), sidebar "Documents".
  - `/verify`: `VerificationWorkbench` (`src/frontend/src/pages/VerificationWorkbench.tsx`), sidebar "Review values".
  - `/results`: `ResultsPage` (`src/frontend/src/pages/ResultsPage.tsx`), sidebar "Results". `/trends` and `/interpret` redirect here.
  - `/timeline`: `TimelinePage` (`src/frontend/src/pages/TimelinePage.tsx`).
- Selectors:
  - Inbox: file input `input[type="file"]`; `button /import document/i`; `button "View document"`; `button "More options"`; `menuitem /delete/i` then an `alertdialog`; `alert` for a rejected file.
  - Verify: `heading "Verification Workbench"`; `button "Verify observation"`; `button "Mark All Verified"`; `button "Edit value"`; `button "Undo"` in the toast.
  - Results: `region /lab results/i` with its `button` rows; a panel tab whose name starts with CBC, and `tab "All"`; `button "Interpret CMP Panel"` only with a panel tab selected.
- Backend:
  - `src/backend/api/documents.py` (upload, verify-all, `POST /{id}/reprocess`), `src/backend/api/observations.py` (observations, trends, verify and unverify).
  - Modules: `src/backend/modules/ingest.py`, `src/backend/modules/extract.py`, `src/backend/modules/extract_spans.py`, `src/backend/modules/chunking.py`, `src/backend/modules/embeddings.py`, `src/backend/modules/normalize.py`.
- Invariants:
  - Extracted dates are canonical ISO-8601; date extraction is format-sensitive and collection-label priority applies (AGENT.md Key flows).
  - Undated observations are listed but excluded from time-series.
  - Document files are encrypted at rest (`src/backend/core/document_crypto.py`).
  - Audit rows on document and observation routes.
- Tests:
  - e2e: `src/frontend/e2e/document-import.spec.ts`, `src/frontend/e2e/ui-documents.spec.ts`, `src/frontend/e2e/ui-review.spec.ts`, `src/frontend/e2e/ui-results.spec.ts`, `src/frontend/e2e/ui-full-verification.spec.ts`, `src/frontend/e2e/demo-path-real.spec.ts`.
  - Backend: `src/backend/tests/test_documents_api.py`, `src/backend/tests/test_date_extraction.py`, `src/backend/tests/test_document_verify_all.py`, `src/backend/tests/test_observations_audit.py`, `src/backend/tests/test_observation_unverify.py`, `src/backend/tests/test_document_extraction_failure.py`.

## 2. Assistant chat

- Screens: `/explain`: `ExplainAssistant` (`src/frontend/src/pages/ExplainAssistant.tsx`), sidebar "Ask". Panel interpretation opens it from `/results`.
- Selectors:
  - Composer: `textbox "Your question"`, placeholder "Ask about your results...", `button "Send question"`.
  - Thread: `log "Conversation"`; citation chip (a `button` whose name starts with "Citation 1:"), then `dialog "Citation 1"` with `button "Open source"`, then `dialog "Source for LDL Cholesterol"`.
  - States: text "No AI model configured"; text matching /does not provide medical advice/i; `alert` containing "Privacy protection override is on".
- Backend:
  - `src/backend/api/assistant.py` (chat, ChatSession and ChatTurn persistence); `src/backend/api/memory.py` (memory items).
  - Modules: `src/backend/modules/rag.py` (retrieval, `validate_response`), `src/backend/modules/agent/graph.py` and the rest of `src/backend/modules/agent/`.
  - Reference knowledge is seeded at startup by `src/backend/scripts/seed_knowledge_base.py`.
- Invariants:
  - Retrieval labels `[YOUR_RESULTS:N]` and `[REFERENCE:N]` are context only; `[cite:N]` is the validated citation marker on the legacy RAG path (D11).
  - Memory items and session history are labelled non-citable.
  - The no-LLM fallback must stay functional.
  - Prohibited patterns (diagnosis, dosing) must keep passing; guarantees live in `src/backend/modules/interpret_safety.py`, `src/backend/modules/faithfulness.py`, `src/backend/modules/verifier_agent.py`.
- Tests:
  - e2e: `src/frontend/e2e/ui-ask.spec.ts` (mocked chat), `src/frontend/e2e/assistant.spec.ts`, `src/frontend/e2e/safety-mode.spec.ts`.
  - Backend: `src/backend/tests/test_chat_sessions.py`, `src/backend/tests/test_rag_pipeline.py`, `src/backend/tests/test_rag_citation_prompt.py`, `src/backend/tests/test_safe_chat_prohibited.py`, `src/backend/tests/test_phase4_ai_safety.py`, `src/backend/tests/test_assist_agent_dates_http.py`. `test_rag_pipeline.py` has 4 tests that fail without the fetched embedding bundle (CLAUDE.md section 4); that is environmental.

## 3. Feedback to RL datasets

- Screens: thumbs and correction controls inside the `/explain` thread (`src/frontend/src/pages/ExplainAssistant.tsx`). There is no separate export screen.
- Selectors: `button "Not helpful"` opens the tag picker and the correction box. `src/frontend/e2e/ui-ask.spec.ts` answers the feedback calls with `page.route`, so it never reaches the real endpoint.
- Backend:
  - `src/backend/api/feedback.py`: `POST /feedback/turns/{turn_id}` (upsert per turn), `GET /feedback/stats`, `POST /feedback/export`.
  - Module: `src/backend/modules/rl_dataset.py` (DPO pairs, SFT, GRPO reward JSONL). Tag set: `src/backend/core/feedback_constants.py`.
- Invariants:
  - Export needs `confirmed=true` in the body; without it the route refuses.
  - Redaction at `strict` is applied to prompt, response and correction text before any file is written (RL-REDACT-001; engine in `src/backend/modules/redaction.py`).
  - Feedback is upserted per turn, never duplicated.
- Tests: `src/backend/tests/test_rl_feedback.py`, `src/backend/tests/test_feedback_upsert_keep.py`, `src/backend/tests/test_rl_export_prompt_snapshot.py`, `src/backend/tests/test_redaction.py`. e2e covers only the mocked thumbs-down box in `src/frontend/e2e/ui-ask.spec.ts`; there is no real-backend e2e for the export.

## 4. Backup to restore

- Screens: `/settings`, tab "Profile & security": `SecuritySection` (`src/frontend/src/pages/settings/SecuritySection.tsx`) inside `SettingsPage`.
- Selectors (all in `src/frontend/e2e/ui-security.spec.ts`): `button /^(back up now|backing up)/i`; `button "Back up now"` then `status` text "Backed up N file(s)."; `button /restore…/i`; `alertdialog` filtered by its restore phrase; `button "Restore this backup"`; `button "Back up and download"`; checkbox label /i confirm i have a copy/i.
- Backend:
  - `src/backend/api/backup.py`: create, list, verify, download, restore, prune, and `GET`/`PUT` `/backup/schedule`.
  - Engine `src/backend/scripts/backup.py`; scheduler `src/backend/modules/backup_scheduler.py`, started from the lifespan in `src/backend/main.py`.
- Invariants:
  - Backups are deliberately unredacted: a redacted backup cannot be restored. Per AGENT.md flow 4, together with `GET /export/csv` and `GET /export/json` (D3) they are the only unredacted export-shaped paths.
  - Files live under `backups/{profile_id}/`; restore is profile-scoped: the vault and sealed keys come back verbatim and only this profile's master row is re-applied.
  - A closed vault is recorded as `skipped_locked`, not as success.
  - Backup routes write audit rows.
- Tests:
  - e2e: `src/frontend/e2e/ui-security.spec.ts`.
  - Backend: `src/backend/tests/test_backup.py`, `src/backend/tests/test_backup_api.py`, `src/backend/tests/test_backup_routes_http.py`, `src/backend/tests/test_backup_completeness.py`, `src/backend/tests/test_backup_snapshot.py`.

## 5. Profile lifecycle

- Screens:
  - `/setup`: `ProfileSetup` (`src/frontend/src/pages/ProfileSetup.tsx`), no shell. First run, create, and unlock.
  - `/recover`: `RecoverProfile` (`src/frontend/src/pages/RecoverProfile.tsx`), no shell.
  - `/settings`, tab "Profile & security": recovery code and delete profile (`src/frontend/src/pages/settings/SecuritySection.tsx`).
- Selectors:
  - Setup and unlock (`src/frontend/e2e/ui-auth.spec.ts`): `button "Create a new profile"`; label "Profile Name"; placeholder "Create a secure password"; `button /create your profile/i`; label "Profile" (a select); label "Unlock password"; `button "Unlock"`; `alert` text "Incorrect password".
  - Recovery: label "Profile", label "New password", `button /unlock my records/i`; in Settings, label /confirm your password/i, `button /(create|replace) recovery code/i`, test ids `recovery-code-value`, `recovery-code-once-warning`, `recovery-code-replace-warning` (`src/frontend/e2e/recovery-code.spec.ts`).
  - Delete (`src/frontend/e2e/ui-security.spec.ts`): `button /delete profile/i`, `alertdialog` filtered by its delete phrase, `button /permanently delete this profile/i`.
- Backend:
  - `src/backend/api/profiles.py` (create, unlock, recovery, delete, session); session and key handling in `src/backend/core/auth.py` and `src/backend/core/security.py`.
  - Per-profile database lifecycle: `src/backend/core/profile_database.py`.
- Invariants (where they live: `src/backend/api/profiles.py`, `src/backend/core/security.py`):
  - Create issues a one-time recovery code that seals a second copy of the same DEK (`SEC-RECOV-001`); the code is shown once.
  - `DELETE /profiles/{id}` (PROF-DEL-001) is an ordered crypto-erase. It re-authenticates with the password first (a session token alone is not enough; rate limited, wrong password gives 401 "Incorrect password"), then deletes the sealed key files (the commit point), sweeps the vault directory, sweeps `backups/{profile_id}/` and the profile's RL dataset exports (`rl_exports/profile_{id}/`), then purges the profile's audit rows, deletes the master row and writes one anonymized tombstone. Read the handler docstring in `src/backend/api/profiles.py` for the full order.
  - Deleting one profile must leave every other profile's vault, keys and backups untouched.
  - Auth endpoints are rate limited.
- Tests:
  - e2e: `src/frontend/e2e/ui-auth.spec.ts`, `src/frontend/e2e/auth.spec.ts`, `src/frontend/e2e/recovery-code.spec.ts`, `src/frontend/e2e/ui-security.spec.ts`, `src/frontend/e2e/session-reentry.spec.ts`, `src/frontend/e2e/session-lock-now.spec.ts`.
  - Backend: `src/backend/tests/test_profile_deletion.py`, `src/backend/tests/test_profile_recovery.py`, `src/backend/tests/test_profile_route_guards.py`, `src/backend/tests/test_profile_route_audit.py`, `src/backend/tests/test_profile_name_unique.py`, `src/backend/tests/test_profile_connection_401.py`.

## 6. Settings

- Screens: `/settings`: `SettingsPage` (`src/frontend/src/pages/SettingsPage.tsx`), four sections in `src/frontend/src/pages/settings/`: `SecuritySection.tsx`, `PreferencesSection.tsx`, `AssistantPrivacySection.tsx`, `AdvancedSection.tsx`.
- Selectors:
  - `heading "Settings"` (level 1); tabs `tab "Profile & security"`, `tab "Preferences"`, `tab "Assistant & privacy"`, `tab "Advanced"`. On a phone the tabs become a `button` named "Settings sections" (matched as a regex) opening `dialog "Settings sections"`.
  - Advanced: `button "Show advanced settings"`; test id `tier-row-mid` with its `button "Download"`; `button "Fix Tesseract OCR"`.
  - External API: `switch /external api|cloud api/i` opens `alertdialog "Privacy Notice"` with `button "I Understand, Enable"` and `button "Cancel"`.
- Backend:
  - `src/backend/api/model_settings.py` (`/settings/model`: tiers, hardware detection, provider switch, safety mode, OCR, diagnostics), `src/backend/api/memory.py`, `src/backend/api/gamification.py`.
  - Modules: `src/backend/modules/model_selector.py`, `src/backend/modules/hardware_detection.py`, `src/backend/modules/environment_diagnostics.py`. Cloud runner: `src/backend/core/external_runner.py`.
- Invariants:
  - Ollama is localhost-only; `OLLAMA_BASE_URL` must stay local.
  - The external cloud runner is opt-in and off by default; every call applies `strict` redaction. Break-glass is the only bypass, with an audit record and a UI warning (D12).
  - Feature code must not import `llama_cpp` or call Ollama directly; use `ModelRunner` (the `model_selector.py` dormant import is a known leftover, see the cross-cutting section).
  - Provider switch and hardware detection must not block the event loop.
- Tests:
  - e2e: `src/frontend/e2e/ui-settings.spec.ts`, `src/frontend/e2e/settings-smoke.spec.ts`.
  - Backend: `src/backend/tests/test_model_settings_api.py`, `src/backend/tests/test_safety_mode_setting.py`, `src/backend/tests/test_settings_detect_nonblocking.py`, `src/backend/tests/test_provider_switch_nonblocking.py`, `src/backend/tests/test_audit_read_settings.py`.

## 7. Medications

- Screens:
  - `/medications`: `MedicationCoach` (`src/frontend/src/pages/MedicationCoach.tsx`), sidebar "Medications".
  - `/medications/:medicationId`: `MedicationDetail` (`src/frontend/src/pages/MedicationDetail.tsx`).
  - `/notifications`: `NotificationSettings` (`src/frontend/src/pages/NotificationSettings.tsx`), sidebar "Reminders".
- Selectors:
  - List: `heading "Medication Coach"`; `button "Add Medication"`; `button "Log"` (exact) opens `dialog "Log Dose"`.
  - Dose dialog: label "Notes (optional)"; `button "Log as Taken"`.
  - Detail: `heading` with the medication name (level 1); text "Dose History"; `button "Log Dose"`; `button "Refresh History"`; `tab "Reminders"`; empty state "No doses logged yet".
- Backend:
  - `src/backend/api/medications.py` (CRUD, dose logging, streaks, correlations), `src/backend/api/med_reconcile.py`, `src/backend/api/notifications.py`.
  - Modules: `src/backend/modules/streak_engine.py`, `src/backend/modules/badge_evaluator.py`, `src/backend/modules/med_reconcile.py`, `src/backend/modules/notification_scheduler.py`.
- Invariants:
  - Medication and dose rows are patient data: per-profile vault only, audit-logged.
  - Dose timestamps use the profile timezone for day boundaries and `core.time.utcnow` for stored naive UTC.
  - Output stays educational; no dosing advice (see Assistant chat).
- Tests:
  - e2e: `src/frontend/e2e/ui-meds.spec.ts`, `src/frontend/e2e/medication-detail.spec.ts`, `src/frontend/e2e/demo-path-real.spec.ts`.
  - Backend: `src/backend/tests/test_medications_dose_logging.py`, `src/backend/tests/test_medications_routes_http.py`, `src/backend/tests/test_med_reconcile.py`, `src/backend/tests/test_medication_correlations.py`, `src/backend/tests/test_notification_scheduler_wiring.py`.

## 8. Search

- Screens: `/search`: `SearchPage` (`src/frontend/src/pages/SearchPage.tsx`). Reached from the header search button, not the sidebar.
- Selectors (`src/frontend/e2e/ui-records.spec.ts`): `heading "Search records"` (level 1); `searchbox "Search health records"`; a `button` in the `banner` whose name matches search (case-insensitive); `button "Start a search"`; `button "Clear search and filters"`; result `heading` such as "Glucose 118 mg/dL".
- Backend: `src/backend/api/search.py` (`GET /search`), `src/backend/modules/search.py` (`search_records`), `src/backend/modules/highlights.py` (highlight types).
- Invariants:
  - Searches only the open profile's vault, behind `RequireAuth`.
  - Search terms are scrubbed from logs (`src/backend/tests/test_search_log_scrub.py` pins it).
  - Search writes an audit row without the query text.
- Tests:
  - e2e: `src/frontend/e2e/ui-records.spec.ts` (also covers timeline and pinboards).
  - Backend: `src/backend/tests/test_search.py`, `src/backend/tests/test_search_log_scrub.py`.

## Keeping it true

Run `python3 scripts/harness_drift_check.py` after editing: it fails on any path-shaped backtick token here that does not exist. It does not check selectors. After a UI rename, re-grep the quoted names in `src/frontend/e2e/` before trusting a line above.
