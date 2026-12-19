# Rule Enforcers

One table that pairs each agent rule with the check that enforces it, the test that plants a violation and proves the check bites, and the level of that check. A rule nothing enforces is listed too, as prose only, with the reason. A repeat of a prose-only rule is the trigger to move it up a level.

The table only describes. It removes and shortens no rule: the rule text stays in `CLAUDE.md`, `AGENT.md` and `docs/agentic/harness.md`, and the "Rule" cell of each row repeats the wording of the file it names. The test `src/backend/tests/test_rule_enforcer_table.py` (HC-ENF-001 to HC-ENF-006) fails when a named enforcer or proof does not exist, is not tracked, or is not run by CI.

## Levels

| Level | Meaning |
|---|---|
| architecture | an AST test over the whole product tree (imports, size) with an only-shrinks baseline |
| lint | a script or linter that CI runs on every PR |
| test | a behaviour test that pins one rule |
| prose only | no check; the rule is held by the file that states it, review and the owner |

## How to read a cell

- **Where stated**: the file and a phrase or heading that is in it, as `` `path::phrase` ``.
- **Enforcer**: the check, as `` `path::test id, function or rule code` ``. A script must be named in `.github/workflows/ci.yml`. A test must sit under `src/backend/tests` (pytest, file named `test_*.py`) or `src/frontend/src` (vitest). A data file the check reads (a baseline) may be named after it. A prose-only row says `none (prose only): <reason>`.
- **Proof**: the test that plants a violation and fails. For a test-level row the enforcer may be its own proof when it plants the violation itself. `none` for a prose-only row. `none (<reason>)` for an enforced row that no test plants a violation for: the gap stays visible.
- **Exception**: `none`, or the id of a row of [owner-decisions](../capstone-report/owner-decisions-2026-09-27.md), comma separated. Exceptions are owner decisions, so they carry no expiry.

## The table

| Rule | Where stated | Level | Enforcer | Proof | Exception |
|---|---|---|---|---|---|
| Layers, top to bottom: api, modules, core (with monitoring, security), models. An import from a higher tier, one api router importing another, a private-name import, and product code importing tests fail. | `AGENT.md::Layers, top to bottom` | architecture | `src/backend/tests/test_layer_boundaries.py::test_hc_lay_001_real_tree_matches_allowlist`, baseline `scripts/baselines/layers.json` | `src/backend/tests/test_layer_boundaries.py::test_hc_lay_005_planted_core_to_modules_import_is_reported` | none |
| A product module outside a deep package (modules.agent, core.llm, modules.wearables) imports the package root only. | `docs/plans/2026-12-19-modularity-plan.md::BACKEND-PACKAGE-BOUNDARIES` | architecture | `src/backend/tests/test_layer_boundaries.py::test_hc_pkg_001_real_tree_matches_package_baseline`, baseline `scripts/baselines/packages.json` | `src/backend/tests/test_layer_boundaries.py::test_hc_pkg_003_planted_internal_import_is_reported_with_the_fix` | none |
| No import cycle between product modules at module level; modules in a cycle only through in-function imports are baselined. | `docs/plans/2026-12-19-modularity-plan.md::BACKEND-IMPORT-CYCLES` | architecture | `src/backend/tests/test_layer_boundaries.py::test_hc_cyc_001_real_tree_has_no_module_level_cycle`, baseline `scripts/baselines/import_cycles.json` | `src/backend/tests/test_layer_boundaries.py::test_hc_cyc_002_planted_module_level_cycle_is_reported_with_the_fix` | none |
| A new product function over 100 lines fails; the ones already over are baselined at their size and may not grow. | `docs/plans/2026-12-19-modularity-plan.md::FUNCTION-SIZE-RATCHET` | architecture | `src/backend/tests/test_function_size.py::test_hc_fsz_001_real_tree_matches_baseline`, baseline `scripts/baselines/function_size.json` | `src/backend/tests/test_function_size.py::test_hc_fsz_002_new_function_over_limit_fails_and_names_the_fix` | none |
| Frontend imports: no cycle among static value imports, services and stores never import components, pages or hooks, components never import pages, product code never imports tests, three component folders are imported through their index. | `docs/plans/2026-12-19-modularity-plan.md::FRONTEND-DEP-CRUISER` | architecture | `src/frontend/src/__tests__/dep-boundaries.test.ts::HC-FDC-001` | `src/frontend/src/__tests__/dep-boundaries.test.ts::HC-FDC-003` | none |
| Route tests go through HTTP. | `CLAUDE.md::Route tests go through HTTP` | test | `src/backend/tests/test_route_tests_use_http.py::test_hc_rth_007_real_tree_matches_committed_baseline`, baseline `scripts/baselines/route_direct_calls.json` | `src/backend/tests/test_route_tests_use_http.py::test_hc_rth_001_planted_direct_call_fails` | none |
| Never import `llama_cpp` outside `core/llm/`. | `CLAUDE.md::or call Ollama directly from feature code` | lint | `scripts/agent_lint.py::TID251` | `src/backend/tests/test_agent_lint.py::test_hc_agl_034_planted_llama_cpp_outside_core_llm_fails_with_agent_text` | none |
| Local-first: no network calls in product code paths. HTTP clients (httpx, requests, aiohttp, urllib.request) are banned outside `core/llm/ollama_provider.py` and `core/external_runner.py`. | `CLAUDE.md::Local-first` | lint | `scripts/agent_lint.py::TID251` | `src/backend/tests/test_agent_lint.py::test_hc_agl_035_planted_network_import_outside_the_two_files_fails_in_every_form` | D12 |
| Ollama provider is localhost-only by design. | `CLAUDE.md::Ollama provider is localhost-only` | test | `src/backend/tests/test_llm_provider_layer.py::test_refuses_non_local_url` | `src/backend/tests/test_llm_provider_layer.py::test_refuses_public_ip` | none |
| No broad or bare except in product code (BLE001, S110, E722) unless the line carries a reasoned noqa; existing sites are baselined and only shrink. | `scripts/agent_lint.py::AGU-LINT-PY` | lint | `scripts/agent_lint.py::BLE001`, baseline `scripts/baselines/ruff.json` | `src/backend/tests/test_agent_lint.py::test_hc_agl_001_planted_ble001_fails_with_agent_text`, `src/backend/tests/test_agent_lint.py::test_hc_agl_002_planted_s110_fails_with_agent_text`, `src/backend/tests/test_agent_lint.py::test_hc_agl_027_planted_bare_except_fails_with_agent_text` | none |
| No `column == True` or `== False` in SQLAlchemy filters (E712); no noqa hides it. | `scripts/agent_lint.py::AGU-LINT-E712` | lint | `scripts/agent_lint.py::E712` | `src/backend/tests/test_agent_lint.py::test_hc_agl_029_planted_e712_fails_with_agent_text` | none |
| Use `core.time.utcnow` for stored naive-UTC timestamps; `datetime.utcnow()` and `datetime.utcfromtimestamp()` are banned in product code. | `CLAUDE.md::core.time.utcnow` | lint | `scripts/time_source_lint.py` | none (no test plants a violation; the script was run by hand against a planted file on 2026-12-19 and exited 1) | none |
| Never weaken a safety check, lower a test threshold, or relax a validation: a baseline never gains an entry or a higher count in a PR. | `CLAUDE.md::Never weaken a safety check` | lint | `scripts/baseline_ratchet.py` | `src/backend/tests/test_baseline_ratchet.py::test_hc_ratchet_003_new_entry_fails_with_the_exact_text` | none |
| Frontend lint: a new ESLint violation fails; the existing ones are in the suppressions file and only shrink. | `src/frontend/eslint.config.js::Do not add an eslint-disable or a suppression` | lint | `src/frontend/eslint.config.js`, `scripts/baseline_ratchet.py`, baseline `src/frontend/eslint-suppressions.json` | `src/backend/tests/test_baseline_ratchet.py::test_hc_ratchet_005_growth_fails_for_every_real_shape` | none |
| ALWAYS ask before touching the ask-first files (interpret_safety, redaction, faithfulness, verifier_agent, auth and encryption). | `CLAUDE.md::ALWAYS ask before touching` | lint | `scripts/pr_licence_gate.py` | `src/backend/tests/test_pr_licence_gate.py::test_hc_slg_001_ask_first_without_owner_row_fails` | none |
| A PR touches only the files its queue row licenses. | `docs/agentic/harness.md::The licence gate passed` | lint | `scripts/pr_licence_gate.py` | `src/backend/tests/test_pr_licence_gate.py::test_hc_slg_004_non_test_source_outside_licence_fails` | none |
| Every path named in docs/agentic exists. | `docs/agentic/harness.md::Subagent rules` | lint | `scripts/harness_drift_check.py::find_drift` | `src/backend/tests/test_harness_drift_check.py::test_fails_and_reports_missing_path_with_file_and_line` | none |
| Model routing: every workflow agent() call names its model. Which model does which job is prose only. | `CLAUDE.md::Model routing` | lint | `scripts/harness_drift_check.py::find_unrouted_agents` | `src/backend/tests/test_harness_drift_check.py::test_flags_workflow_agent_call_without_model` | none |
| Agent definitions declare the tools, model and effort the harness promises; scanners are read-only. | `docs/agentic/harness.md::What is and is not enforced` | test | `src/backend/tests/test_claude_agent_definitions.py::test_hc_agents_005_scanners_are_read_only` | none (the test reads the real agent files; no test plants a bad definition) | none |
| Dual migrations: each Alembic chain (master, profile) keeps one head and a linear down_revision. | `CLAUDE.md::Dual migrations` | test | `src/backend/tests/test_migration_heads.py::test_hc_mighead_001_each_chain_has_exactly_one_head` | `src/backend/tests/test_migration_heads.py::test_hc_mighead_002_a_forked_chain_is_detected` | none |
| Audit logging on every route that touches documents, observations, or profile data: every handler from which a session commit is reachable is classified and reaches an audit call. | `CLAUDE.md::Audit logging` | test | `src/backend/tests/test_audit_order_guard.py::test_hc_aud_ord_030_every_committing_handler_is_classified` | `src/backend/tests/test_audit_order_guard.py::test_hc_aud_ord_030_break_it_c_handler_without_audit` | none |
| Audit logging on a route that only reads documents, observations, or profile data. | `CLAUDE.md::Audit logging` | prose only | none (prose only): the audit guard follows commits, so a handler that reads and never commits is outside it | none | none |
| Redaction before anything leaves: any path that writes user text to exportable files or external runners must pass through modules/redaction.py first. | `CLAUDE.md::Redaction before anything leaves` | prose only | none (prose only): no check walks the paths that write user text out; the doctor summary and external runner rows below pin two of them | none | D3, D12 |
| The doctor summary goes to a third party and must be redacted at `strict`. Only GET /export/csv and GET /export/json are exempt. | `CLAUDE.md::The doctor summary goes to a third party` | test | `src/backend/tests/test_export_redaction.py::test_hc_expr_001_doctor_summary_has_no_phi` | `src/backend/tests/test_export_redaction.py::test_hc_expr_001_doctor_summary_has_no_phi` | D3 |
| The opt-in external runner must apply `strict` redaction on every call. | `CLAUDE.md::The opt-in external runner must apply` | test | `src/backend/tests/test_external_runner_hardening.py::test_hc_ext_001_dev_without_break_glass_always_redacts_strictly` | `src/backend/tests/test_external_runner_hardening.py::test_hc_ext_001_dev_without_break_glass_always_redacts_strictly` | D12 |
| Break-glass is the only bypass, and only with an audit record and a UI warning. | `CLAUDE.md::break-glass is the only bypass` | test | `src/backend/tests/test_external_runner_hardening.py::test_hc_ext_002_break_glass_writes_phi_free_audit_row_before_dispatch`, `src/frontend/src/__tests__/ExternalApiBreakGlassWarning.test.tsx::HC-EXT-003` | `src/backend/tests/test_external_runner_hardening.py::test_hc_ext_002_break_glass_writes_phi_free_audit_row_before_dispatch` | D12 |
| All LLM calls go through the ModelRunner facade. | `CLAUDE.md::All LLM calls go through the` | prose only | none (prose only): the llama_cpp and HTTP-client bans stop two ways around it; nothing checks that feature code calls model_runner | none | D12 |
| Per-profile data isolation: never query profile data through the master get_db(). | `CLAUDE.md::Per-profile data isolation` | prose only | none (prose only): isolation tests exist per feature, but no check scans for profile data read through get_db() | none | none |
| No medical advice: the interpret_safety prohibited patterns (diagnosis, dosing) must keep passing. | `CLAUDE.md::No medical advice` | test | `src/backend/tests/test_prohibited_patterns_regression.py::test_hc_para_001_current_patterns_catch_must_not_regress_set` | `src/backend/tests/test_prohibited_patterns_regression.py::test_hc_para_001_current_patterns_catch_must_not_regress_set` | none |
| No medical advice: outputs are educational, grounded, and cited. | `CLAUDE.md::No medical advice` | prose only | none (prose only): the pattern tests pin known phrasings only; the owner row PROHIBITED-PARAPHRASE records advice the patterns miss | none | none |
| Target Python 3.11+: no 3.12-only syntax or APIs. | `CLAUDE.md::Target Python 3.11+` | prose only | none (prose only): CI runs Python 3.11, so 3.12-only syntax fails at import, but no check names or plants the rule | none | none |

## How to add a row

1. Find the check before you write the row. Run it, then plant the violation it should catch and see it fail. A row you cannot prove is not added; the rule stays prose only.
2. Add one line to the table above, in the six columns. Use `` `path::symbol` `` for every file you name; the path must be a tracked file and the symbol must be in it.
3. A script enforcer must be named in `.github/workflows/ci.yml`. A test enforcer or proof must be under `src/backend/tests` or `src/frontend/src`.
4. A new file under `scripts/baselines/` needs a row whose enforcer cell names it (HC-ENF-005). Put the check that reads the baseline in the same cell.
5. A rule nothing enforces gets `none (prose only): <reason>` and the level `prose only`. Do not name a test to fill the cell.
6. An exception is the id of a row of the owner-decisions file. Do not write a free-form reason there.
7. Run `cd src/backend && python -m pytest tests/test_rule_enforcer_table.py -q`.

## What this table can miss

- A row can pair a rule with the wrong check and stay green. The test proves the enforcer exists and runs, not that it enforces the rule beside it. The proof column and review are the only guard.
- A rule that is in `CLAUDE.md` but was never given a row is invisible to the test.
- A named symbol is found by text, so it can survive in a comment after its code is gone.
- `none (<reason>)` in the proof column is the honest state of a row nobody has planted a violation for. It is not a pass.
