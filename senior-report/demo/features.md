# Passing features and their entry points (demo inventory)

Built 2026-11-24 from `feature_list.json` (27 rows: 19 `completed`, 1 `in_progress`, 7 `pending`) and `docs/capstone-report/specs-compliance-matrix.md` (rows whose Status begins `enforced` or `tested`; matrix snapshot dated 2026-10-09). "Passing" here means `status: completed` in `feature_list.json`. The file's own rule is that a row is marked completed only after its `verification_steps` ran. I did not re-run those steps for this inventory, so this file inventories what the ledger claims. It is not a fresh measurement.

Not passing, so not in the recording: HC-M02 (`in_progress`, the manual no-Python Windows check was never run), HC-M07, HC-M08a-d, HC-M09, HC-M11 (`pending`).

Counts (command: `python3 -c "import json,collections;d=json.load(open('feature_list.json'))['features'];print(len(d),collections.Counter(f['status'] for f in d))"`): 27 rows, completed 19, pending 7, in_progress 1.

Chapter numbers refer to `scripts.md` and `record-e2e.spec.ts` (C0-C13).

## 1. Completed rows with a UI or HTTP entry point (recorded in the browser)

| ID | Feature | UI entry point (route, control) | API entry point | Chapter | Needs real local model |
|---|---|---|---|---|---|
| HC-M12 | Source spans and per-entity verification (HC-SPAN): each extracted value shows the verbatim quote from the source | `/verify` (Verification Workbench: "Source Preview", "Verify observation", "Edit value") | `GET /observations/`, `POST /observations/{id}/verify` | C3 | No (rule-based extraction on a text PDF) |
| HC-M13 | After-visit / discharge extraction (HC-AVS): medication changes, tests ordered, referrals, follow-up instructions, warning signs | `/inbox` upload of a visit note, then `/verify`, `/care-tasks` | `POST /documents/import` | C6 | No (LLM-assist is optional and off by default) |
| HC-M14 | Health timeline (HC-TML), with the "needs a date" tray | `/timeline` (sidebar Records > Timeline; filter "Event type") | `GET /timeline/` | C7 | No |
| HC-M15 | Follow-up task extraction and tracker (HC-TASK); due dates never invented | `/care-tasks` (sidebar Care > Follow-ups; "Suggested from your documents", "Add to checklist", "Done", "Ignore", "Undo") | `GET /care-tasks/candidates`, `POST /care-tasks/accept`, `PATCH /care-tasks/{id}` | C6 | No |
| HC-M16 | Smart highlights (HC-HLT): chips on documents and timeline cards | `/inbox` recent-document rows (HighlightChips), `/timeline` cards | highlights summary read model | C2, C7 | No |
| HC-M17 | Doctor-question generator upgrade (HC-QGN): each question carries a citation | `/export` (checkbox "Questions for Clinician", preview) | `POST /export/questions` | C11 | Optional (template fallback is the default; LLM phrasing only with a model) |
| HC-M18 | Visit-prep packet (HC-PKT): confirm-gated, redacted Markdown/PDF | `/export` ("Reason for visit (optional)", "I understand this creates an exportable file", "Generate Packet", "Download Packet") | `POST /export/visit-prep`, `GET /export/visit-prep/{id}/download` | C11 | No |
| HC-M19 | Medication reconciliation from documents (HC-MREC): suggestions only, never auto-edits | `/medications` (reconciliation panel, `#med-reconcile-doc-select`) | `GET /med-reconciliation` | C9 | No |
| HC-M20 | Pinboards (HC-PIN) and focused packet export | `/pinboards` ("New pinboard name", "Focused packet", rename/delete); pin button on timeline cards ("Add ... to pinboard") | `POST/GET/PATCH/DELETE /pinboards/`, `POST /pinboards/{id}/items`, `POST /pinboards/{id}/export` | C10 | No |
| HC-M21 | Search and filtering (HC-SRCH), FTS5 inside the profile DB | `/search` (searchbox "Search health records"; filters Provider, Category, Highlight); command palette | `GET /search/` | C8 | No |
| HC-M22 | FHIR R4 export (HC-FHIR), verified-only, strict-redacted, confirm-gated | `/export` ("FHIR Export (R4)", "Generate Bundle") | `POST /export/fhir`, `GET /export/fhir/{id}/download` | C11 | No |
| HC-M23 | FHIR bundle and CSV lab import (HC-FIMP) | `/inbox` upload of `.csv` / `.json` (input accepts `.pdf,.png,.jpg,.jpeg,.csv,.json`) | `POST /documents/import` | C2 | No |
| HC-M24 | Bounded agentic queries (HC-AGQ): "which follow-ups are open?", "what changed since my last visit?" | `/explain` (Ask; placeholder "Ask about your results...", button "Send question") | `POST /assistant/chat` | C5 | Yes for a grounded, cited answer; without a model the page shows the abstain template, which the recording shows honestly |
| HC-M10 | Rename to Asclexis (user-visible strings) | `/about`, browser tab title, sidebar | none | C0 | No |

## 2. Completed rows that are documentation, CI or harness work (not driven in the browser)

These pass by file existence and gate exit codes. The recording shows them as a terminal segment (commands in `scripts.md`, chapter C13b), not through Playwright.

| ID | Feature | Evidence step in `feature_list.json` | Terminal command to show |
|---|---|---|---|
| HC-M01 | Runtime policy: Python 3.11+, Node 22+ | `python3 scripts/docs_lint.py` passes | `python3 scripts/docs_lint.py` |
| HC-M03 | Documented agent loop (`docs/agentic/*`, this inventory) | `python3 scripts/generate_docs_index.py --check` | same, from the repo root |
| HC-M04 | AI-safety policy doc (`docs/compliance/ai-safety.md`) | `python3 scripts/agent_eval_gate.py` exits 0 | `python3 scripts/agent_eval_gate.py` |
| HC-M05 | Adversarial eval set: injection corpus and PHI-leakage probes | gate axes `injection_resistance == 1.000`, `phi_leakage == 0` | `python3 scripts/agent_eval_gate.py` (read the axes in its output) |
| HC-M06 | Extraction eval card (synthetic golden set) | golden-set pytest in CI; `docs/agentic/eval-cards/extraction.md` | `cd src/backend && python -m pytest -k golden -q -p no:cacheprovider` (confirm the selector on the machine before recording) |

## 3. Matrix rows with status `tested` or `enforced` that have a visible behaviour

By my parse, 32 matrix rows have a Status cell beginning `tested` (31) or `enforced` (1, SAFE-03); counted with a short script that splits table cells on unescaped pipes. The GATE-* rows use a different column layout and were not parsed, so this is not the matrix's own scorecard, which stays the authority. `partial` rows such as SAFE-05, PRIV-09 and LLM-02 are excluded because the matrix says part of their scope is open. SAFE-04 (legacy RAG path validated and gated) also matched and is not shown below because the legacy path is not the demo path. The ones a viewer can see:

| Row | Behaviour (matrix wording) | Where it shows on screen | Chapter |
|---|---|---|---|
| PROD-01 | Import, extract, verify, trends | `/inbox` -> `/verify` -> `/results` | C2-C4 |
| SAFE-01 | Extracted and imported data lands unverified | "Not yet checked" badge on `/verify` | C3 |
| SAFE-03 | Every answer sentence is grounded and cited (agent path); status `enforced` | "Sources:" block and `[N] Source:` lines under an answer on `/explain` | C5 |
| SAFE-06 | Patient-facing trust scores are computed, not constant | trust/verification summary on an answer | C5 |
| SAFE-08 | One citation-marker vocabulary | `[N]` markers in the answer | C5 |
| SAFE-09 | The no-LLM fallback stays functional | abstain text on `/explain` with no model | C5 (shown first, without the model) |
| PRIV-01 | Reinforcement-learning feedback export is strict-redacted and confirm-gated | not user-visible in the recording; show the test name in the terminal segment | C13b |
| PRIV-02 | FHIR export is redacted | "Redaction level: strict" on `/export` | C11 |
| PRIV-03 | Visit-prep and pinboard exports are redacted | same note, on `/export` and `/pinboards` | C10, C11 |
| PRIV-05 | Backups are deliberately unredacted (documented exception) | "CSV and JSON downloads are your own unredacted copy of your lab results." on `/export` | C11 |
| PRIV-07 | Derived verbatim text cleared when its source document is deleted | delete a document in `/inbox`, then search for its text | C12 |
| KEY-02, KEY-03, KEY-04, KEY-07 | Ciphertext proven on disk; DEK sealed with a recovery copy; delete is an ordered crypto-erase; documents encrypted at rest | profile creation with one-time recovery code; `/settings` > "Profile & security" | C1, C12 |
| ISO-01, ISO-04, ISO-05 | Per-profile data only through `ProfileDbSession`; profile-scoped backups; answer cache never crosses profiles | two profiles on the unlock screen, second one sees none of the first's data | C12 |
| PROD-02 | Medication reminders fire | `/medications?tab=reminders` | C9 |
| PROD-04 | Recovery-code issuance UI for existing profiles | `/settings` > "Profile & security" ("Create recovery code", "Replace recovery code") | C12 |
| PROD-05 | Medication correlations served by the endpoint | `/medications/:id` detail page | C9 |
| LOCAL-02, LOCAL-03 | Ollama localhost-only; model fetches only through user-triggered downloads | `/settings` > "Advanced" (model status) and "Assistant & privacy" (external runner off by default) | C12 |
| AUD-01, AUD-06, AUD-07, AUD-08 | Audit rows on document, observation, interpretation and memory routes; correlation ID in logs | not on screen; terminal segment can grep the audit table | C13b |
| LLM-01 | All live inference goes through `ModelRunner`; the opt-in external runner is the one named exception | "Assistant & privacy" settings | C12 |
| TIME-02, MIG-02 | Python 3.11 target; one Alembic head per chain | CI only | C13b |

Rows with `gap` or `partial` status are deliberately not demonstrated as working. If a viewer asks, the answer is the matrix, not a claim.

## 4. Existing e2e specs the recording reuses (selectors proven in CI)

| Need | Spec and test id | Reused locator or helper |
|---|---|---|
| Profile creation with recovery code | `auth.spec.ts` E2E-AUTH-001 | `getByLabel('Profile Name')`, `getByPlaceholder('Create a secure password')`, `getByTestId('recovery-code')`, `getByLabel(/saved this recovery code/i)`, `button /continue to my records/i` |
| Upload and parse | `document-import.spec.ts` E2E-DOC-002/003 | `input[type="file"]`, `waitForResponse` on `/documents/import`, `getByRole('alert')` containing "Import failed" |
| Verify one value | `demo-path-real.spec.ts` DEMO-E2E-REAL-001 | `#observation-row-{id}`, `button "Verify observation"`, text "Not yet checked" / "Checked by you" |
| Medications and doses | `demo-path-real.spec.ts` DEMO-E2E-REAL-002 | `#med-name`, `#med-amount`, `#med-frequency`, `button "Log"`, `dialog "Log Dose"`, `button "Log as Taken"` |
| Doctor summary and packet | `ui-export.spec.ts`, `demo-path-real.spec.ts` DEMO-E2E-REAL-003 | `button "Generate Summary"`, `"Full Preview"`, `"Download Summary"`, `"Generate Packet"`, `"Packet ready"` |
| Trend | `demo-path-real.spec.ts` DEMO-E2E-REAL-004 | `/results?analyte=glucose`, text `GLUCOSE has increased by ...`, `svg[role="slider"]` |
| Assistant | `assistant.spec.ts`, `safety-mode.spec.ts` | `getByPlaceholder(/ask about your results/i)`, `button "Send question"`, `[data-testid="chat-message"][data-role="assistant"]`, `"Sources:"`, `switch "Stricter safety mode"` |
| Lock and unlock | `session-lock-now.spec.ts` | `button "Profile and settings"`, `button "Lock now"`, `getByLabel('Unlock password')`, `button "Unlock"` |
| Recovery code in settings | `recovery-code.spec.ts` | `getByLabel(/confirm your password/i)`, `button /(create|replace) recovery code/i`, `getByTestId('recovery-code-value')` |
| Follow-ups | `ui-care.spec.ts` | `button "Done"`, `button "Undo"`, status text "Marked as done." |
| Timeline, search, pinboards | `ui-records.spec.ts` | `searchbox "Search health records"`, `button "Rename"`, pin menu `menuitem` |
| Theme and safety rail | `support/gates.ts` | `setTheme`, `safetyVisible` |

## 5. Gaps found while building this inventory (report, do not fix)

1. No committed synthetic visit-note fixture exists in `src/frontend/e2e/fixtures/` (only `synthetic-lab.pdf`). The recording script builds a one-page text PDF in memory from `src/backend/tests/fixtures/visit_notes_golden/avs_01.txt` wording (fictional patient, changed names and dates). I checked the pieces offline on this machine: `pdftotext` reads the generated PDF back correctly; `classify_document` returns `visit_notes` at confidence 0.8; `extract_visit_note_entities` returns 10 entities (2 `medication_change`, 1 `test_ordered`, 1 `follow_up_instruction`, 1 `warning_sign`, plus visit type, complaint, provider, date, facility); `parse_lab_csv` returns 3 observations from the demo CSV and `parse_fhir_bundle` returns 1 observation and 1 medication entity from the demo bundle. I did not run the import route, the UI or the backend (no `node_modules`, no running server), so end-to-end behaviour is still unconfirmed until the first dry run.
2. The timeline, search, pinboards, med-reconciliation and care-task pages are covered in CI by mock-API specs (`ui-records.spec.ts`, `ui-care.spec.ts`), not real-backend specs. Only verify, medications, export (visit-prep) and trends have real-backend specs (`demo-path-real.spec.ts`). So the real-backend behaviour of those five pages has less CI evidence than the mocked behaviour. The recording will be the first end-to-end look at them together, and any chapter that fails on the first dry run is a finding.
3. `HC-M17` question generation is only demonstrably "cited" in the recording when the profile has verified abnormal values, a verified visit note and an open task. Chapter C6 and C3 set that up on purpose.
