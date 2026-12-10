# BATCH-1208C — agentic-engineering upgrade, Phases 2 and 3

**Date:** 2026-12-08. **Source:** the Phase 1 audit of `origin/main` `530b458f` (cleanup plan, test audit and summary, kept outside the repository in the owner's quiet-box log folder `agentic-upgrade-2026-12-08`), and owner answers AGENTIC-UP-Q1 to AGENTIC-UP-Q8 (owner-decisions, 2026-12-08). Phase 4 (the autonomy loop) is PM-HARNESS's merge queue (row ORCH-MERGE-QUEUE, BATCH-1208B); nothing here builds it.

**Rules for every row.**

- Test-first. Every new lint or check ships with a test that shows it FAILS on a planted violation and PASSES on the current tree with its baseline. The PR body pastes both outputs.
- A baseline holds today's violations so no PR turns red on day one. A baseline may only shrink: no row adds an entry, and AGU-BASELINE-RATCHET makes CI enforce that.
- Every message a new check prints is agent-actionable: what is banned, why, the fix, and what not to do (no new suppression, no allowlist entry). The texts below are the starting point; a row may sharpen a text, never drop its "why" or "fix".
- Every change goes in the direction of more strictness. No row lowers a threshold, loosens a bound, adds a skip, adds a retry or relaxes an assertion. If a migrated test fails against the product, the row stops and reports it: the failure is a finding, not something to assert around.
- No row edits an ask-first file (CLAUDE.md §1 and the licence gate's list). Owner answer AGENTIC-UP-Q6: ask-first sites stay in the baselines until the owner approves a per-file row.
- PR titles name the row id. Bodies carry the real pytest/vitest/eslint summary lines and the measured collected-count delta. Playwright runs one lane at a time with TMPDIR set to /dev/shm.
- A later row that commits an evidence bundle names its own evidence folder (docs/evidence/ plus its row id) in its files cell; the licence gate is not changed.
- Baseline files live in one folder, `scripts/baselines/` (Python checks), plus ESLint's own bulk-suppressions file for the frontend, so AGU-BASELINE-RATCHET has one place to look.
- Open PRs that land after a guardrail must pass it. A guardrail PR regenerates its baseline on the `origin/main` it merges into; L0 merges guardrails before code rows that add new sites, or the code row fixes its own new sites.

**Order.** Cheap, high-value guardrails first: AGU-LINT-PY, AGU-LAYERS, AGU-E2E-WAIT-BAN (three file-disjoint teams), then AGU-ROUTE-HTTP, the E712 and TID251 rules and the frontend rules; then AGU-FMAP, the verify CLIs and the PR template; then the test-hardening rows W1 to W5 and the state-machine and property tests.

## A. AGU-LINT-PY

Owner AGENTIC-UP-Q1 "BLE001+S110, E712, TID251 (Recommended)", baseline existing violations.

Files: `scripts/agent_lint.py` (new), `scripts/baselines/ruff.json` (new), `src/backend/tests/test_agent_lint.py` (new), `.github/workflows/ci.yml` (the Backend Lint job's ruff step only).

- The wrapper runs ruff 0.17.1 once over backend product code (api, core, models, modules, monitoring, security, main.py) with the project config plus the agent rule codes this row adds: BLE001 and S110. Ruff's own selection in the project config stays F/I/W (owner Q-RUFF-SET), so a bare ruff run is unchanged.
- It reads ruff's JSON output, drops findings matched by the baseline, and prints every remaining finding as `path:line:col CODE message` followed by the agent text for that code. Exit 1 on any non-baselined finding.
- Baseline key: path, code and the stripped source line, with a count. Line numbers are not part of the key, so an unrelated edit above a site does not break it. `--write-baseline` exists for the row itself only; the ratchet (row L) refuses growth.
- CI: the Backend Lint job runs the wrapper in place of the bare ruff step; the F/I/W findings still fail as before.
- Test: a planted BLE001 and a planted S110 in a temp file fail with the agent text; the tree on main with the baseline passes; a baselined site moved down three lines still passes; a second copy of a baselined line fails (count).

Agent text (BLE001; S110 has the same why and fix):

> BLE001 broad except in product code. Why banned: a swallowed exception hides real failures, and in audit or redaction paths it silently breaks a CLAUDE.md invariant. Fix: catch the specific exception you expect, or let it propagate. For audit writes use core.audit.audit_and_commit (fails closed). If degrading really is the product decision, write "# noqa: BLE001 - <reason degrading is safe>"; reviewers check the reason. Do not add the file to per-file-ignores and do not add a baseline entry.

## B. AGU-LINT-E712

Owner AGENTIC-UP-Q1. Depends on AGU-LINT-PY (same wrapper and baseline).

Files: `src/backend/pyproject.toml` (the E712 entries in the global ignore and the per-file ignores only), `scripts/agent_lint.py`, `scripts/baselines/ruff.json`, `src/backend/tests/test_agent_lint.py`.

- Adds E712 to the wrapper's codes. A "# noqa: E712" comment does not hide a site from the wrapper (it reruns E712 with noqa ignored), so the 8 commented sites and the 21 sites hidden by per-file ignores all go into the baseline.
- Removes the pyproject comment that says SQLAlchemy needs `== True`; it is wrong.
- Test: a planted `Model.flag == True` fails with the text below; a planted `# noqa: E712` copy still fails; main with the baseline passes.

> E712 in a SQLAlchemy filter. Fix: write column.is_(True) or column.is_(False). Do not add "# noqa: E712"; the old pyproject comment saying SQLAlchemy needs == True was wrong. Check the column is NOT NULL: is_(True) emits IS 1, which differs from = 1 for NULL.

## C. AGU-LINT-TID251

Owner AGENTIC-UP-Q1. Depends on AGU-LINT-E712 (same files).

Files: `src/backend/pyproject.toml` (a new banned-api table and the per-file ignores that allow it in the provider layer), `scripts/agent_lint.py`, `scripts/baselines/ruff.json`, `src/backend/tests/test_agent_lint.py`.

- Ruff TID251 banned-api with ruff's own per-module message: llama_cpp is allowed only under core/llm; httpx, requests, aiohttp and urllib.request only in core/llm/ollama_provider.py and core/external_runner.py (owner D12). The one known exception, the dormant llama_cpp import in modules/model_selector.py (D7, removed by B-5), goes into the baseline, not into a per-file ignore.
- Test: a planted llama_cpp import and a planted httpx import in a module outside the allowed places fail with the texts below; main with the baseline passes.

> llama_cpp is banned outside core/llm. Why: CLAUDE.md requires every LLM call to go through the ModelRunner facade (tier routing, timing, safety). Fix: call core.model_runner.get_model_runner(). Adding a provider? Put it in core/llm/ and register it in core/llm/factory.py.

> httpx, requests, aiohttp and urllib.request are banned in product code. Why: Asclexis is local-first; no network calls in product paths. Fix: for the local Ollama server use core.llm.ollama_provider; the opt-in cloud runner is core.external_runner (owner decision D12, strict redaction). Anything else needs an owner decision.

## D. AGU-LAYERS

Owner AGENTIC-UP-Q2 "AST pytest + allowlist (Recommended)". No new dependency.

Files: `src/backend/tests/test_layer_boundaries.py` (new), `scripts/baselines/layers.json` (new).

- Layers, top to bottom: api, modules, core, models. The test parses every backend product module with the standard library ast module (module-level and in-function imports both count) and fails on: an import from a higher layer (modules or core importing api, core importing modules, models importing anything above it); an import between two api routers; an import of a leading-underscore name from another module. Today's edges (Phase 1 counted 9 modules to api, 8 core to modules, 11 api to api, 12 private-name imports) go into the allowlist as importer, imported, name.
- A stale allowlist entry (the edge no longer exists) also fails, with "delete this entry": the allowlist only shrinks.
- Test of the test: a planted modules-to-api import and a planted private-name import in a temp tree fail with the text below; main passes.

> Layer violation: <importer> imports <imported>. Why banned: modules/ and core/ must not depend on routers; it creates the import cycles that the "# lazy:" imports work around, and couples safety logic to HTTP code. Fix: move <name> into modules/ (or core/ if it has no feature logic), import it from there in both places, and delete the allowlist entry for this edge. Do not add an allowlist entry.

## E. AGU-ROUTE-HTTP

Queue row only (Phase 1 W1). Files: `src/backend/tests/test_route_tests_use_http.py` (new), `scripts/baselines/route_direct_calls.json` (new).

- AST over every test module: a call to a function decorated with an api router verb (name or module-attribute call), or a `pytest.raises(HTTPException)`, counts as a direct handler call. The baseline is a count per test file (Phase 1: 154 call sites in 25 files; 60 raises sites in 17 files). More than the baseline count fails; fewer passes and prints "lower the baseline to N".
- Test of the test: a planted direct call in a temp test module fails; main passes.

> HC-RTH: <file>:<line> calls route handler <name>() directly. Why banned: a direct call skips FastAPI's dependency graph, so a broken Depends(...) or auth check is invisible (a restore endpoint that returned 400 on every request passed its tests this way). Fix: use tests.support.routes.route_client(router, prefix, ...) and assert response.status_code. Do not raise the baseline count.

## F. AGU-E2E-WAIT-BAN

Owner AGENTIC-UP-Q5 "Ban waits, keep retries (Recommended)".

Files: `src/frontend/eslint.config.js`, `src/frontend/eslint-suppressions.json` (new), `src/frontend/src/__tests__/eslint-guardrails.test.ts` (new).

- An ESLint override for the e2e spec files bans `page.waitForTimeout` (and any `.waitForTimeout` member call) with the text below; the support gates file is exempt (timing-gate settle windows live there). Today's 29 spec sites go into ESLint's bulk-suppressions file (ESLint 9.24 or later reads it by default; an unused suppression fails the run, so the file only shrinks). Retries stay at 2 (owner Q5).
- Test: the ESLint Node API lints a planted spec snippet and finds the rule id and the text; it lints the real tree and finds no unsuppressed hit.

> page.waitForTimeout in a spec. Why banned: a fixed sleep is either too short (flaky) or too long (slow), and CI retries hide the flake. Fix: wait on the thing you need: await expect(locator).toBeVisible(), page.waitForResponse(url) or expect.poll(fn). Timing-gate settle windows belong in e2e/support/gates.ts. Do not add an eslint-disable or a suppression.

## G. AGU-E2E-FLAKY-NOTE

Owner AGENTIC-UP-Q5: keep retries 2, annotate tests that only passed on retry.

Files: `src/frontend/playwright.config.ts` (the reporter list only; retries unchanged), `src/frontend/e2e/support/flaky-annotate.ts` (new), `src/frontend/src/__tests__/flaky-annotate.test.ts` (new).

- A small Playwright reporter: for every test whose final status is passed with a retry count above zero, print one GitHub annotation line (warning level, file and line, "passed only on retry N: <title>") when CI is set, and a plain line otherwise. The html reporter stays.
- Test: feed the reporter a fake passed-on-retry result and a fake first-try pass; only the first prints.

## H. AGU-FE-ANY-DEPS

Owner AGENTIC-UP-Q4 "any + deps errors, no raw timers (Recommended)". Depends on AGU-E2E-WAIT-BAN (same config and test file).

Files: `src/frontend/eslint.config.js`, `src/frontend/src/__tests__/eslint-guardrails.test.ts`.

- `@typescript-eslint/no-explicit-any` and `react-hooks/exhaustive-deps` become errors (0 any hits today; 1 existing exhaustive-deps disable comment stays, counted as a suppression for Phase 4). useEffect is not banned.
- Test: planted snippets fail on both rules; the real tree passes.

## I. AGU-FE-TIMER-HOOKS

Owner AGENTIC-UP-Q4. Files: `src/frontend/src/hooks/useTimeout.ts` (new), `src/frontend/src/hooks/useIdlePrewarm.ts` (new), `src/frontend/src/hooks/useFlag.ts` (new), `src/frontend/src/__tests__/timer-hooks.test.tsx` (new).

- useTimeout(callback, ms): returns a stable schedule and cancel pair; the timer is cleared on unmount and on reschedule. useIdlePrewarm(fn): runs fn once when the browser is idle (requestIdleCallback with a timeout fallback), cancelled on unmount. useFlag(ms): a boolean that is set by a call and resets after ms (the "copied" state), cleared on unmount.
- Test with fake timers: each fires once, none fires after unmount.

## J. AGU-FE-TIMER-BAN

Owner AGENTIC-UP-Q4. Depends on AGU-FE-ANY-DEPS and AGU-FE-TIMER-HOOKS.

Files: `src/frontend/eslint.config.js`, `src/frontend/eslint-suppressions.json`, `src/frontend/src/__tests__/eslint-guardrails.test.ts`.

- A no-restricted-syntax rule bans setTimeout and setInterval calls (bare and as a member) in src files outside the hooks folder and outside tests. Today's 13 product sites go into the bulk-suppressions file.
- Test: a planted component with setTimeout fails with the text below; the real tree passes.

> Raw setTimeout/setInterval in a component. Why banned: unmanaged timers leak after unmount, race React state and make tests wall-clock dependent. Fix: use useTimeout, useIdlePrewarm or useFlag from src/hooks (import from '@/hooks/useTimeout' and so on). Moving focus after a dialog closes? Use the dialog's onCloseAutoFocus. Do not add an eslint-disable or a suppression.

## K. AGU-FE-TIMER-MIGRATE

Owner AGENTIC-UP-Q4. Depends on AGU-FE-TIMER-BAN. A UI row: Fable advises and reviews (owner 11-11), Playwright quiet run on the pages touched.

Files: `src/frontend/src/pages/DocumentInbox.tsx`, `src/frontend/src/pages/ExportPage.tsx`, `src/frontend/src/pages/ResultsPage.tsx`, `src/frontend/src/pages/VerificationWorkbench.tsx`, `src/frontend/src/pages/ProfileSetup.tsx`, `src/frontend/src/pages/ExplainAssistant.tsx`, `src/frontend/src/pages/AboutPage.tsx`, `src/frontend/src/components/medication-coach/DoseLoggingModal.tsx`, `src/frontend/src/components/medication-coach/BadgeToast.tsx`, `src/frontend/src/components/layout/CommandPalette.tsx`, `src/frontend/src/components/profile/RecoveryCodeCard.tsx`, `src/frontend/eslint-suppressions.json`.

- Each of the 13 sites moves to one of the three hooks (or to onCloseAutoFocus for the zero-delay focus moves) with the same delay and the same visible behaviour; its suppression entry goes. Existing vitest and e2e tests for those pages must pass unchanged.

## L. AGU-BASELINE-RATCHET

Owner AGENTIC-UP-Q1 and Q5 (baselines that only shrink); feeds the Phase 4 auto-merge gate (zero new baseline entries). Depends on AGU-LINT-PY (same CI file).

Files: `scripts/baseline_ratchet.py` (new), `src/backend/tests/test_baseline_ratchet.py` (new), `.github/workflows/ci.yml` (one step in the job that already fetches `origin/main` for the licence gate).

- Compares every JSON file in the baselines folder and the frontend bulk-suppressions file at the PR head with the same file at the merge base. Any new key, or any count that rose, fails with the key and the text below. A file that is new in the PR passes only when no tracked check reads it yet (the row that adds it shows its planted-violation test instead).
- Test: fixture pairs for a removed entry (pass), a lowered count (pass), a new entry (fail), a raised count (fail).

> Baseline grew: <file> <key> (<old> to <new>). Why banned: baselines hold old violations so they can be paid down; a new entry hides a new violation. Fix: fix the new site instead. The baseline may only shrink.

## M. AGU-PROSE-BARREL

Owner AGENTIC-UP-Q3 "Submodules fine (Recommended)". Files: `AGENT.md` (the services barrel sentence in "Stack and layout" only).

- Delete the instruction to export everything through the services barrel and its "not re-exported today" aside; submodule imports and barrel imports are both fine. No ESLint rule.

## N. AGU-PROSE-PRUNE

Phase 2.4. Depends on AGU-LINT-TID251, AGU-LAYERS, AGU-ROUTE-HTTP and AGU-PROSE-BARREL. Merge gate: the owner reads the `CLAUDE.md` diff (human verification).

Files: `CLAUDE.md`, `AGENT.md`.

- Where a rule is now enforced by a check whose message carries the why and the fix, the prose keeps the rule in one sentence and points to the check (ModelRunner-only and local-first to the TID251 rule; route tests through HTTP to the route-test guard; layering to the layer test). No rule is deleted, no hard invariant is weakened, the count slots are not touched (SLOT-RULE-2), and safety rationale stays.

## O. AGU-FMAP

Phase 3.1. Files: `docs/agentic/FEATURE_MAP.md` (new).

- One compact table per key flow (the five AGENT.md flows plus settings, medications and search): screens (route path and page component), the selectors the e2e specs use (role and accessible name), backend entry points (router and module), the invariants that hold, and the e2e specs and backend tests that cover it. Built from the AGENT.md key flows, feature_list.json, the frontend route table and the specs. Every path in it is checked by the harness drift check, which is the test.

## P. AGU-VERIFY-BUNDLE

Owner AGENTIC-UP-Q8 "Also commit them": CI artifacts linked from the PR template and committed under the evidence folder, from synthetic profiles only, guarded by a test, small.

Files: `src/frontend/scripts/verify/bundle.mjs` (new), `src/frontend/scripts/verify/phi-gate.mjs` (new), `src/backend/tests/test_evidence_bundles.py` (new), `src/backend/tests/fixtures/evidence/` (new), `docs/evidence/README.md` (new).

How synthetic-only is guaranteed (by construction, then checked):

1. The verify CLI refuses to run (exit 2, with the reason) unless the worktree passes the same patient-data gate as the harness subagent rule: no backend data folder, no database, WAL or SHM file and no .env anywhere outside the synthetic SQLCipher fixtures. The backend under test therefore starts on an empty data folder and holds only the profiles the run creates from the synthetic fixtures (the synthetic lab PDF and the e2e seed values).
2. Every bundle has a manifest: row id, git SHA, CLI mode, the gate result, the synthetic profile names the run created, and each file's size and SHA-256.
3. Committed bundles hold only the manifest, a JSON summary, a trimmed backend log and screenshots. HAR files and traces stay CI artifacts only (they carry full response bodies).
4. Screenshots are PNG, downscaled and palette-compressed by the writer; caps: 300 KB a file, 2 MB a bundle.

The guard test scans every bundle under the evidence folder and fails when: a manifest is missing or its gate result is not a pass; a file is not listed in the manifest or its hash differs; a size cap is exceeded; a file type is outside the allowed list; or any text file (manifest, summary, log) contains a person-shaped value (strict redaction's detectors, used read-only through the module's public API) that is not in the synthetic allowlist built from the fixtures. Fixtures: one good bundle (passes) and planted bad bundles (a non-synthetic name, an oversize PNG, a hash mismatch, a missing gate result), each of which must fail. Screenshots cannot be content-scanned; for them the guarantee is step 1 plus the manifest check.

## Q. AGU-VERIFY-FLOW

Phase 3.2. Depends on AGU-VERIFY-BUNDLE. Files: `src/frontend/scripts/verify/cli.mjs` (new), `src/frontend/scripts/verify/flow.mjs` (new), `src/frontend/package.json` (a `verify:flow` script only), `src/frontend/src/__tests__/verify-cli.test.ts` (new).

- `npm run verify:flow -- --row <ID> [--out <dir>]` runs the real-backend flow specs (demo path, full verification, security, session lock, recovery code) with trace and screenshots on, and writes one bundle through the bundle writer. Exit code is the specs' exit code. Default output is a temp folder; `--commit` writes under the evidence folder for the row.
- Test: the CLI's argument parsing, the refusal when the patient-data gate fails, and the bundle layout, with the Playwright run replaced by a stub.

## R. AGU-VERIFY-UI

Depends on AGU-VERIFY-FLOW. Files: `src/frontend/scripts/verify/ui.mjs` (new), `src/frontend/scripts/verify/cli.mjs`, `src/frontend/package.json` (a `verify:ui` script only), `src/frontend/src/__tests__/verify-cli.test.ts`.

- Runs the G1-G10 gate self-tests, the axe accessibility spec and the styles screenshot spec; the summary lists each gate and axe result.

## S. AGU-VERIFY-PERF

Depends on AGU-VERIFY-UI. Files: `src/frontend/scripts/verify/perf.mjs` (new), `src/frontend/scripts/verify/cli.mjs`, `src/frontend/package.json` (a `verify:perf` script only), `src/frontend/src/__tests__/verify-cli.test.ts`.

- Runs the G3 timing specs N times (default 5) and summarises the miss rate with the existing nightly miss-rate script; no bound changes.

## T. AGU-VERIFY-CI

Owner AGENTIC-UP-Q8 (CI artifacts). Depends on AGU-VERIFY-FLOW and AGU-BASELINE-RATCHET (same CI file). A CI change: human verification by the auto-merge policy.

Files: `.github/workflows/ci.yml` (one job: run verify:flow when the frontend changed, upload the bundle with a 14-day retention, fail when no bundle was written).

## U. AGU-PR-TPL

Phase 3.4. Depends on AGU-VERIFY-BUNDLE. Files: `.github/pull_request_template.md` (new), `scripts/evidence_check.py`, `src/backend/tests/test_evidence_check.py`.

- Template sections: row id; what changed; test-first evidence (the failing run, then the passing run); real summary lines and the collected-count delta; new checks shown failing on a planted violation and passing on the baseline; baseline delta (must be zero or negative); the evidence bundle (CI artifact link and the committed evidence path); ask-first files touched (must be none without an owner row); checks skipped and why.
- The evidence checker reads the bundle section and reports a PR whose body claims a bundle that the CI run did not upload.

## V. AGU-SM-PROFILE

Phase 3.3, top flow 1. Files: `src/backend/tests/test_sm_profile_lifecycle.py` (new).

- A Hypothesis rule-based state machine over route_client with two real vaults: create, login, lock, unlock, recovery-code reissue, backup, restore, delete. Invariants: a locked or logged-out token is refused on every route it calls; the other profile's vault, key and backup bytes are unchanged (SHA-256, not existence); every transition writes exactly one audit row; delete leaves only the tombstone. Derandomized, bounded steps and examples so CI time stays under one minute.

## W. AGU-SM-VERIFY

Top flow 2. Files: `src/backend/tests/test_sm_observation_verify.py` (new).

- State machine over parsed, edited, verified, unverified and reprocessed observations. Invariants: the version bumps once per real change and never on a no-op undo; a verified parent document drops to parsed when a child is unverified; unverified values never reach an interpretation or a cited answer; edits survive unverify.

## X. AGU-PROP-REDACT

Top flow 3. Files: `src/backend/tests/test_redaction_properties.py` (new). Tests only; the redaction module is ask-first and is not edited.

- Property tests through the public API: no seeded identifier (name, date of birth, MRN, SSN, email, address) survives strict; redacting twice equals redacting once; lab values and units survive; adversarial input finishes within a step or size bound. If a property finds a real leak, the row stops and escalates: the fix needs an owner-approved row for the module. No property is weakened or marked expected-to-fail.

## Y. Test hardening, W1 to W5

Every W row keeps or strengthens every assertion it touches: a `pytest.raises(HTTPException)` becomes a status-code assertion with the same code and the same detail check; an existence check becomes a content check (bytes hash) or gains one. The licence gate's weaken pass runs on each PR.

### Y1. W1 route tests over HTTP

Depend on AGU-ROUTE-HTTP. Run one at a time: each also lowers its own files' counts in the route-call baseline (a shared file). If a test fails over HTTP where it passed by direct call, the row stops: that is a product bug like the restore 400.

- AGU-W1-SAFETY: `src/backend/tests/test_backup_api.py`, `src/backend/tests/test_rl_feedback.py` (also the W3 tautology in the cross-profile export check, which must assert B's export holds no A identifier), `src/backend/tests/test_model_settings_api.py`, `src/backend/tests/test_memory_crud.py`, `scripts/baselines/route_direct_calls.json`.
- AGU-W1-CARE-PINS: `src/backend/tests/test_care_tasks.py`, `src/backend/tests/test_pinboards.py`, `scripts/baselines/route_direct_calls.json`.
- AGU-W1-VISIT-DOCS: `src/backend/tests/test_visit_prep_packet.py`, `src/backend/tests/test_documents_api.py`, `scripts/baselines/route_direct_calls.json`.
- AGU-W1-IMPORT: `src/backend/tests/test_structured_import.py`, `src/backend/tests/test_document_category_api.py`, `src/backend/tests/test_unit_conversion.py`, `scripts/baselines/route_direct_calls.json`.
- AGU-W1-MEDS: `src/backend/tests/test_highlights.py`, `src/backend/tests/test_med_reconcile.py`, `src/backend/tests/test_fhir_export.py`, `src/backend/tests/test_medications_dose_logging.py`, `src/backend/tests/test_medication_correlations.py`, `scripts/baselines/route_direct_calls.json`.
- AGU-W1-REST: `src/backend/tests/test_source_spans.py`, `src/backend/tests/test_ocr_bbox.py`, `src/backend/tests/test_search.py`, `src/backend/tests/test_observation_panel_snapshots.py`, `src/backend/tests/test_export_questions.py`, `src/backend/tests/test_chat_sessions.py`, `src/backend/tests/test_observations_audit.py`, `src/backend/tests/agent/test_s5_cutover_cache.py`, `scripts/baselines/route_direct_calls.json`.

### Y2. W2 real-verification safety tests

- AGU-W2-SAFETY-REAL: `src/backend/tests/test_safe_chat_prohibited.py`, `src/backend/tests/test_safety_mode_verified.py`, `src/backend/tests/test_safe_interp_grounded.py`, `src/backend/tests/test_safe_real_verification.py` (new). The three files' docstrings say real verification runs while their helpers replace the verification pipeline. Run the real pipeline with only retrieval and generation stubbed (a deterministic fake model runner). If the real pipeline cannot run in a unit test without editing a safety module, keep the stubbed helpers, make each docstring say exactly what is stubbed, and put real-pipeline cases in the new file. The strict-safety gate is not patched off in the new file.

### Y3. W3 tests that cannot fail

- AGU-W3-CANT-FAIL: `src/backend/tests/test_database_startup_cipher.py` (the "real sqlcipher" test asserts on a real open, or is renamed to say what it mocks and gains an assert), `src/backend/tests/test_time_source.py` (the bare comparison becomes an assertion), `src/frontend/src/__tests__/ChartExport.test.tsx` (the "does not throw" case asserts its result), `src/frontend/src/__tests__/PageImageOverlay.test.tsx` (assert an attribute, not toBeDefined), `src/frontend/e2e/assistant.spec.ts` (the two unconditionally skipped tests become real authenticated tests through the e2e auth helper; deleting them is not allowed, it trips the weaken pass). Playwright lane.

### Y4. W4 isolation tests that check content

- AGU-W4-PROFILE-DELETE: `src/backend/tests/test_profile_deletion.py`, `scripts/baselines/route_direct_calls.json`. The other-profile-untouched tests hash the survivor's vault, sealed keys and backups before and after the delete and assert equality; its two direct route calls go over HTTP. Runs in the W1 sequence (shared baseline).
- AGU-W4-VAULT-CONV: `src/backend/tests/test_vault_conversion.py`. The isolation assert opens the converted vault and checks its rows, not only the file. Depends on WEAR-02 merged (its PR edits this file).

### Y5. W5 waits replaced

Depend on AGU-E2E-WAIT-BAN. Playwright rows run one at a time (one lane, shared suppressions file). A wait that is a deliberate settle window for a timing gate moves into the gates support file unchanged in length; every other wait becomes a web-first assertion, a response wait or a poll. No timeout is raised to compensate.

- AGU-W5-E2E-A: `src/frontend/e2e/ui-security.spec.ts`, `src/frontend/e2e/ui-shell.spec.ts`, `src/frontend/e2e/ui-documents.spec.ts`, `src/frontend/eslint-suppressions.json`.
- AGU-W5-E2E-B: `src/frontend/e2e/ui-ask.spec.ts`, `src/frontend/e2e/ui-results.spec.ts`, `src/frontend/e2e/ui-records.spec.ts`, `src/frontend/e2e/ui-gates.spec.ts`, `src/frontend/e2e/ui-settings.spec.ts`, `src/frontend/e2e/support/gates.ts`, `src/frontend/eslint-suppressions.json`.
- AGU-W5-E2E-C: `src/frontend/e2e/settings-smoke.spec.ts`, `src/frontend/e2e/medication-detail.spec.ts`, `src/frontend/e2e/document-import.spec.ts`, `src/frontend/e2e/ui-toast.spec.ts`, `src/frontend/e2e/recovery-code.spec.ts`, `src/frontend/e2e/ui-review.spec.ts`, `src/frontend/eslint-suppressions.json`.
- AGU-W5-UNIT-SLEEPS: `src/backend/tests/test_llm_provider_layer.py` (the 5 s sleep becomes an event or a fake clock), `src/frontend/src/__tests__/ui-overlays.test.tsx` (the 300 ms sleep becomes fake timers).

Not in any row: the 26 wall-clock bounds in backend tests (ReDoS guards and similar). Replacing a time bound is a threshold change; a step or size bound may later be added beside one, never in place of it.

## Z. Phase 4 alignment

PM-HARNESS's merge queue (ORCH-MERGE-QUEUE) auto-merges only when every check is green. Once AGU-BASELINE-RATCHET is on main, its CI step is one of those checks, so "zero new baseline entries" is part of the gate. The merge queue should also refuse, with its own reason code, any PR whose diff adds a line to a baselines-folder file or to the frontend bulk-suppressions file, so the rule holds even before the ratchet lands. Backend types are "not applicable" to the gate (owner AGENTIC-UP-Q7 "Not now (Recommended)").
