# BATCH-1219B plan: modularity and alignment checks

**Last Updated:** 2026-12-19
**Owner:** repository owner
**Status:** APPROVED by the owner on 2026-12-19 (owner-decisions MODULARITY-PLAN-APPROVE, "Approve + merge, build waves (Recommended)"); rows build in the waves of "Recommended build order". The four owner questions are answered (see "Owner questions"). Row statuses are in the table there and in the queue (BATCH-1219C). Earlier status: PROPOSED (BATCH-1219B).
**Base measured:** origin/main @ `4dc34804`. Every path, symbol and number below was read or measured there, with the command named, or is marked unverified.
**Refresh Trigger:** the merge of RANGE-ORDER-BACKEND (draft #804); any commit to `src/backend/tests/test_layer_boundaries.py`, `scripts/baseline_ratchet.py`, `scripts/agent_lint.py` or `.claude/workflows/build-item.js`; an owner answer to any question in "Owner questions".
**Authority:** owner request of 2026-12-19 and the owner's row selection, both verbatim in owner-decisions row MODULARITY-PLAN-Q. That row licenses planned rows only.

## Owner request (verbatim)

> "Repo is growing to be a very large repo with spaghetti codes. Look up Lauren Tan spaceX ai and Matt Pocock to find a way to retain alignment checks with model agnostic generative codes to ensure efficient quality to our standards. We should be looking at long-term architectures and modularity"

Rows selected by the owner for planning (verbatim): "1-3 guardrails (Recommended),4 Range domain module,5-6 Assessment + glossary,8 Frontend + cross-model".

## Summary

The idea in one paragraph: a rule that lives only in prose is skipped by an agent that never opened the file. So each rule gets a check that fails, with an error that names the fix, and existing violations go in a baseline that can only shrink. Then one scattered piece of medical logic (reference ranges) is pulled into one module as the worked example, and the three busiest files are assessed on paper before anyone refactors them.

| # | Row | What it adds | est h | Depends on | Flags | Group |
|---|---|---|---|---|---|---|
| 1 | BACKEND-PACKAGE-BOUNDARIES | outside code imports a package root only (three packages); only-shrinks baseline | 3 | none | none | A |
| 2 | BACKEND-IMPORT-CYCLES | no import cycles at module level; lazy cycles baselined | 2.5 | row 1 merged (same test file) | none | after 1 |
| 3 | FUNCTION-SIZE-RATCHET | no new function over 100 lines; the 58 existing ones baselined | 2.5 | none | none | A |
| 4 | RULE-ENFORCER-TABLE | a rule-to-enforcer table and a test that every named enforcer exists | 2.5 | rows 1-3 merged (it lists them) | owner merge (CLAUDE.md line) | after 1-3 |
| 5 | GLOSSARY-ADR | the glossary file and three ADRs for decisions already recorded | 2.5 | owner question GLOSSARY-NAME-Q (answered: CONTEXT.md at root) | owner reads (restates owner decisions) | A |
| 6 | HOTSPOT-ASSESSMENT | docs only: candidate refactors of three hot files, judged by the deletion test | 3.5 | row 5 merged | none (no code) | B |
| 7 | RANGE-DOMAIN-MOVE | one module owns the range helpers; callers migrated, old copies deleted | 3 | RANGE-ORDER-BACKEND merged | medical-safety path, "+ Codex" review | C1 |
| 8 | RANGE-DOMAIN-VERIFY | the two Verify recalculations share one function | 2 | row 7 merged | medical-safety path, "+ Codex" review | C2 |
| 9 | RANGE-DOMAIN-READERS | the remaining inline side checks read through the module | 2.5 | row 8 merged | medical-safety path, "+ Codex" review | C3 |
| 10 | FRONTEND-DEP-CRUISER | frontend import rules (no cycles, layer direction) | 3 | owner question FRONTEND-DEP-Q (answered: TypeScript compiler test) | none (no new dependency) | D |
| 11 | CROSS-MODEL-REVIEW | adversarial findings carry a run that proves them; a second model as breaker | 3 | owner questions XMR-Q1, XMR-Q2 (answered) | changes `.claude/`: always human merge | D |

Total 30 h (sum of the est h column). No row is over 4 h.

**What I am not sure of (read this before approving):**
- The frontend numbers come from a regex scan I wrote, not from dependency-cruiser. They are marked approximate.
- RANGE-DOMAIN rows are planned against main before RANGE-ORDER-BACKEND (#804) lands. #804 has only its claim commit today (`git log origin/main..origin/fix/range-order-backend-read-ordered` prints one line). Every site in those rows must be re-read after it merges (RUNBOOK §10.1 planner checklist item 5).
- The rule table's seed mapping (which check enforces which rule) is a candidate list. The builder proves each mapping by planting a violation.
- Row 11 changes how a review gate reads findings. Whether an unproven finding still blocks is an owner question, not something this plan decides.

## Source principles

Read from the public clones `cursor/plugins` (pstack, Lauren Tan) and `mattpocock/skills` on 2026-12-19. The clone paths are relative to those repositories. The four Pocock skills marked "vendored" are also in this repo under `.claude/skills/`.

| Principle | Source file | Used by rows |
|---|---|---|
| Fix a repeated mistake at the highest level that works: architecture, types, a lint whose error names the fix, a test, docs last. Prove each check fails on a real past mistake. | pstack `skills/correct/SKILL.md` | 1, 2, 3, 4, 10 |
| Keep a table that pairs each rule with what enforces it. A rule that was already there with no enforcer and was broken again is fixed at a higher level. Exceptions carry a reason, an expiry and a human's approval. | pstack `skills/correct/SKILL.md` | 4 |
| A lesson repeated twice becomes a lint, a flag or a script. | pstack `skills/principle-encode-lessons-in-structure/SKILL.md` | 1, 2, 3 |
| Turn enforceable prose into checks; never drop a safety rule until the enforcement exists. | pstack `skills/no-prose/SKILL.md` | 4 |
| Migrate callers, then delete the old way in the same wave, so agents do not copy the legacy pattern. | pstack `skills/principle-migrate-callers-then-delete-legacy-apis/SKILL.md` | 7, 8, 9 |
| Adversaries try to break a change; a finding survives only when a run proves it. | pstack `skills/interrogate/SKILL.md` | 11 |
| Deep modules, the deletion test, "the interface is the test surface", one adapter is a hypothetical seam and two is a real one. | mattpocock `skills/engineering/codebase-design/SKILL.md` (vendored) | 1, 6, 7 |
| Four import rules: outside code imports a package's entry points only; files inside a package import each other freely; tests go through entry points; no cycles. Then prove the rules bite. | mattpocock `skills/in-progress/setup-ts-deep-modules/SKILL.md` | 1, 2, 10 |
| Scope architecture work by the files that keep changing (git log hot spots). Present candidates; do not propose interfaces yet. | mattpocock `skills/engineering/improve-codebase-architecture/SKILL.md` (vendored) | 6 |
| A glossary file (`CONTEXT.md`) and `docs/adr/` with sequential numbering. | mattpocock `skills/engineering/domain-modeling/SKILL.md` (vendored) | 5 |

## Measurements

All at origin/main `4dc34804`, on 2026-12-19. "Product modules" means every `.py` under `src/backend/{api,modules,core,models,monitoring,security}` plus `main.py`, the same scope `test_layer_boundaries.py` scans.

The backend figures marked (M) come from one stdlib `ast` script run in this planning session and not committed. It resolves imports the way `test_layer_boundaries.py` does, builds a module graph, finds strongly connected components, and reads each function's span as `end_lineno - lineno + 1`. The builder's own checker is the authority: where its count differs from a figure here, the PR reports both and does not force a match.

| Fact | Figure | Command or method |
|---|---|---|
| Tracked lines, whole repo | 462,889 | `git ls-files \| xargs cat \| wc -l` |
| Backend Python lines | 154,362, of which tests 97,980 | `git ls-files src/backend \| grep '\.py$' \| xargs cat \| wc -l`; same with `src/backend/tests` |
| Product modules | 161 | (M) |
| Product functions | 1,184; median 17 lines, 95th percentile 99 lines | (M) |
| Functions over 50, 80, 100, 150 lines | 204, 90, 58, 22 | (M) |
| Longest five | `build_environment_diagnostics` 305, `chat` 288, `get_analyte_trend` 237, `interpret_panel` 227, `verify_observation` 211 | (M) |
| Functions over 100 lines inside ask-first files | 3 (`open_profile_database` 159, `recover_profile` 126, `delete_profile` 201) | (M), over the ask-first list in harness.md "Auto-merge policy" |
| ruff PLR0915 (statements, not lines) at max 50, 60, 80, 100 | 24, 15, 5, 1 findings | `ruff check . --isolated --select PLR0915 --config "lint.pylint.max-statements=N" --extend-exclude tests --extend-exclude migrations --extend-exclude data` in `src/backend`, ruff 0.17.1 |
| Layer allowlist | 57 entries: 21 api, 19 private, 15 layer, 2 tests | `python3 -c` over `scripts/baselines/layers.json` |
| Import cycles, module-level imports only | 0 | (M), in-function and `TYPE_CHECKING` imports left out |
| Import cycles, every import statement | 4 groups, of 26, 4, 2 and 2 modules (34 modules) | (M), `TYPE_CHECKING` imports included |
| Outside product modules that import an internal module of `modules.agent` | 5 importers, 13 module-level edges (`api.assistant` 9; `api.export`, `api.interpretations`, `api.model_settings`, `modules.interpret` 1 each) | (M) |
| The same for `core.llm` | 2 importers, 4 edges (`api.model_settings` 2, `core.model_runner` 2) | (M) |
| The same for `modules.wearables` | 0 | (M) |
| Test files that import a `modules.agent` submodule | 39 | `git grep -l -E "from modules\.agent\.[a-z_.]+ import\|import modules\.agent\.[a-z_]+\|from modules\.agent import" -- tests \| wc -l` in `src/backend` |
| `ref_low` in backend product code | 130 lines in 18 files | `git grep -n -E "ref_low" -- . ':!tests' ':!migrations' \| wc -l` in `src/backend` (L0's scan said 131 in 19; not reconciled) |
| `ref_low`, `ref_high` or `observation_range_status` in the ask-first files | 0 files | `git grep -l -E "ref_low\|ref_high\|observation_range_status" -- modules/interpret_safety.py modules/redaction.py modules/faithfulness.py modules/verifier_agent.py core/auth.py core/security.py core/audit.py \| wc -l` |
| Layer-allowlist entries that exist only because the range helpers live in `api/observations.py` | 8 (3 api, 4 layer, 1 private) | read from `layers.json`: every entry importing `observation_range_status`, `status_is_abnormal` or `_NORMAL_FLAGS` |
| Hot code files, 60 days | `VerificationWorkbench.tsx` 15 commits, `api/documents.py` 14, `ExportPage.tsx` 14, `RangeRibbon.tsx` 13, `modules/interpret.py` 11 | `git log origin/main --since=2026-10-20 --name-only --pretty=format: -- src`, tests filtered out |
| The three files of row 6 | `api/assistant.py` 1,993 lines, 35 functions, 3 over 100 lines, 30 repo modules imported; `api/documents.py` 2,062, 34, 7, 21; `modules/interpret.py` 1,888, 32, 5 | `wc -l`; `ast` count of absolute first-party imports (relative imports not counted) |
| Frontend product files, value-import edges, cycles | 142 files, 465 edges, 0 cycles (**approximate**) | a regex import scan, not dependency-cruiser |
| Frontend layer direction | 0 imports of `pages` from `components`, `hooks`, `services`, `stores` or `utils`; 0 imports of `components` from `services`, `stores` or `utils`; 1 from `hooks` (`useSafetyMode.ts` imports `components/ui/toast`) (**approximate**) | the same scan |
| Free test-id prefixes | HC-ENF, HC-PKG, HC-CYC, HC-FSZ, HC-RDM, HC-FDC, HC-XMR | `git grep -l -E "HC-(ENF\|PKG\|CYC\|FSZ\|RDM\|FDC\|XMR)-" origin/main` prints nothing |

Three facts about the existing gates shape several rows:

1. **A new baseline must be a new file.** `scripts/baseline_ratchet.py` fails any PR that adds an entry to an existing baseline, with no exemption (owner answer TID251-PREREQ-Q met the same wall). Its docstring allows a file that is new at head only when no tracked check reads it at the merge base. So rows 1, 2 and 3 each add a new file under `scripts/baselines/` and never add to `layers.json` or `ruff.json`.
2. **The licence gate reads backticks.** `scripts/pr_licence_gate.py` licenses every backtick token without a space in a row's files cell, its ask-first cell and the plan section the row links. So in the row sections below, a path is in backticks only when the row may edit it. Files a row reads but must not edit are written without backticks.
3. **A docs file named by a test is not skippable.** `scripts/change_scope.py` runs Backend Tests for a docs change when a tracked file under `src/`, `scripts/` or `.github/` holds that path. Row 4 relies on this so an edit to the table runs its test.

## Recommended build order

1. **Wave 1, in parallel (new files, disjoint):** BACKEND-PACKAGE-BOUNDARIES, FUNCTION-SIZE-RATCHET, GLOSSARY-ADR (once GLOSSARY-NAME-Q is answered).
2. **Wave 2:** BACKEND-IMPORT-CYCLES (after row 1, same test file); HOTSPOT-ASSESSMENT (after GLOSSARY-ADR; docs only, runs beside anything).
3. **Wave 3:** RULE-ENFORCER-TABLE (after rows 1-3, so the table lists them and nobody else has to edit the table file in parallel).
4. **Range lane, one after the other, whenever RANGE-ORDER-BACKEND has merged:** RANGE-DOMAIN-MOVE, RANGE-DOMAIN-VERIFY, RANGE-DOMAIN-READERS. This lane shares no file with waves 1-3 except that RANGE-DOMAIN-MOVE deletes entries from `layers.json` (a shrink), so it runs beside them.
5. **Owner-gated, any time after their answers:** FRONTEND-DEP-CRUISER, CROSS-MODEL-REVIEW. CROSS-MODEL-REVIEW never runs beside another open PR that edits `.claude/workflows/build-item.js`.

After any guardrail merges, run it on origin/main before merging the next row of its group (recurring-failures mode 12).

**Why guardrails before the range refactor:** the range lane is the first real refactor on a medical path. The package, cycle and size checks are cheap and make that refactor's review mechanical: the moved code may not add an import cycle or a function over the limit.

## Not planned here (candidates only, no row)

- Migrating the 17 baselined package-internal imports to package roots. Exporting names from `modules/agent/__init__.py` makes every importer load the whole agent package, which has an import-cost and a lazy-cycle risk that needs its own measurement. Row 1 only stops the count from growing.
- Enforcing "tests go through entry points" on the backend (39 test files import agent internals today).
- A function-size limit for the frontend or for `scripts/`.
- Any refactor of `chat`, `get_analyte_trend`, `interpret_panel` or the other long functions. Row 6 assesses them; a later owner decision picks.
- A frontend range module. Rows 7-9 are backend only.

---

## BACKEND-PACKAGE-BOUNDARIES

**Goal.** A product module outside a deep package may import that package's root only, never a module inside it. Files inside the package import each other freely. Existing edges are baselined and the baseline only shrinks.

**Principle.** setup-ts-deep-modules rules 1 and 2; codebase-design (a package's interface is its root).

**Design.**
- Deep packages, a tuple in the test: modules.agent, core.llm, modules.wearables. The owner named modules/agent; core.llm already exports its surface from its root, so its 4 edges show the fix is real; modules.wearables has 0 edges and is locked in clean. One level only: a subpackage of modules.agent is internal to modules.agent, not a deep package of its own.
- A new edge kind in the existing scanner, keyed by importer and imported module (no name): a second import of the same internal module by the same importer is the same edge.
- "from modules.agent import graph" where graph is a submodule counts as an internal import. "from modules.agent import some_name" and "import modules.agent" do not.
- In-function, relative and TYPE_CHECKING imports all count, as for the layer rule.
- Baseline in a new file (Measurements, gate fact 1). Expected 17 entries: 13 for modules.agent, 4 for core.llm.
- Error text names the fix: export the name from the package root, keep that export list small, import it from the root, do not add a baseline entry.
- Tests are not checked in this row (see "Not planned here").

**Files.**

| Path | new/edit | What |
|---|---|---|
| `src/backend/tests/test_layer_boundaries.py` | edit | the new kind, its scanner branch, its messages, HC-PKG-001..007. HC-LAY-001..013 and their helpers keep their behaviour |
| `scripts/baselines/packages.json` | new | the baseline, canonical form like layers.json |

scripts/baselines/layers.json is not edited.

**Tests first (HC-PKG, all in the file above).**

| ID | Assertion |
|---|---|
| HC-PKG-001 | the real tree matches the baseline: no new edge, no stale entry |
| HC-PKG-002 | the baseline is sorted, distinct and in canonical form |
| HC-PKG-003 | planted tree: an outside module importing an internal module is reported, and the message names the package root as the fix and says not to add a baseline entry |
| HC-PKG-004 | inside the package, and inside its subpackages, imports are free |
| HC-PKG-005 | importing the root or a name from the root passes; "from pkg import submodule" is reported |
| HC-PKG-006 | a relative import from outside, an in-function import and a TYPE_CHECKING import are each reported |
| HC-PKG-007 | a baselined edge passes; the same internal module imported by a new importer fails; an entry whose edge is gone fails as stale |

**Acceptance (from src/backend).**
1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_layer_boundaries.py -q -p no:cacheprovider` passes, with 13 + 7 tests.
2. Prove it bites on the real tree, in a scratch worktree: add "from modules.agent.graph import run_agent" style import to a module that has none (the builder picks a real name), run command 1, paste the RED message, discard the worktree.
3. `python3 scripts/baseline_ratchet.py --repo-root . --base-ref origin/main --head HEAD` exits 0 (the new file is accepted because nothing read it at the merge base).
4. `python scripts/agent_lint.py` exits 0.

**What a green suite could miss.** A dynamic import (importlib, a string passed to a loader) is invisible to an AST scan. Attribute access through an allowed root import is not checked. The rule says nothing about whether a package's root is a good interface. And tests may still reach internals.

**Ask-first / human verification.** None: no ask-first file, no CI file, no dependency. Agent-mergeable under the auto-merge policy once READY.

**Parallel.** Group A. Shares its test file with BACKEND-IMPORT-CYCLES only.

## BACKEND-IMPORT-CYCLES

**Goal.** No import cycle between product modules at module level (0 today, so a hard rule with no baseline). Cycles that exist only through in-function imports are baselined by member module and may only shrink.

**Principle.** setup-ts-deep-modules rule 4; the layer test's own message already says a lazy import is not a fix.

**Design.**
- Two graphs from the existing scanner's import resolution. Module-level: imports that run when the module is imported (not inside a function, not under TYPE_CHECKING). Lazy: every import statement except TYPE_CHECKING ones, which never run.
- Module-level cycle: fail, listing the modules of the cycle and the fix (move the shared name down a layer, or pass it in).
- Lazy graph: the set of modules that sit in any cycle must be a subset of the baseline. A module that joins a cycle fails. A baselined module no longer in any cycle fails as stale.
- Known limit, stated in the test docstring: a new lazy edge between two modules already in the same baselined cycle is not caught.
- Measured today with TYPE_CHECKING imports included: 34 modules in 4 groups. The builder's count without them may be lower; the PR reports both.

**Files.**

| Path | new/edit | What |
|---|---|---|
| `src/backend/tests/test_layer_boundaries.py` | edit | the two graphs, the cycle finder, HC-CYC-001..005 |
| `scripts/baselines/import_cycles.json` | new | the modules that sit in a lazy cycle |

**Tests first (HC-CYC).**

| ID | Assertion |
|---|---|
| HC-CYC-001 | the real tree has no module-level cycle |
| HC-CYC-002 | planted tree: two modules importing each other at module level are reported, both named, with the fix |
| HC-CYC-003 | the real tree's lazy-cycle members equal the baseline; a planted new member fails; a stale entry fails |
| HC-CYC-004 | a TYPE_CHECKING import closes no cycle in either graph; an in-function import closes one only in the lazy graph |
| HC-CYC-005 | the baseline is sorted, distinct and in canonical form |

**Acceptance (from src/backend).**
1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_layer_boundaries.py -q -p no:cacheprovider` passes.
2. Scratch worktree: move one in-function import that closes a baselined cycle to module level, run command 1, paste the RED message, discard.
3. `python3 scripts/baseline_ratchet.py --repo-root . --base-ref origin/main --head HEAD` exits 0.

**What a green suite could miss.** Cycles through importlib or through scripts and migrations (unlayered, not scanned). A cycle that only fails at runtime in one import order is exactly what the module-level rule prevents, but only for the modules the scan covers.

**Ask-first / human verification.** None.

**Parallel.** After BACKEND-PACKAGE-BOUNDARIES merges (same test file). Beside everything else.

## FUNCTION-SIZE-RATCHET

**Goal.** A new product function over 100 lines fails. The existing ones over the limit are baselined at their current size and may not grow.

**Principle.** correct (a lint whose error names the fix; where the pattern is already common, fail only when a change adds more); CLAUDE.md §2 "If 200 lines could be 50, rewrite".

**The number.** 100 lines, measured as end line minus def line plus one, docstring and comments included. The 95th percentile of the 1,184 product functions is 99 lines, so the limit flags the top 5 percent: 58 functions baselined. At 80 lines the baseline would be 90 entries and at 50 it would be 204 (17 percent), a baseline so large that the limit reads as normal. Lines, not statements, because every figure the owner has seen is in lines and an agent can check it by eye.

**Where it lives: a pytest, not agent_lint.py.** Three reasons, each measured or read:
- ruff's nearest rule (PLR0915) counts statements, and its findings would be new entries in ruff.json, which the ratchet refuses (gate fact 1).
- A ruff.json entry is keyed by path, code and source line with a count of sites. It holds no size, so a baselined function could grow without limit.
- A pytest with its own baseline file is the pattern the layer check already uses (owner AGENTIC-UP-Q2 "AST pytest + allowlist").

**Design.**
- Scope: the product modules of the layer scan. Tests, migrations and scripts are out.
- Baseline entry: path, qualified name (Class.method, outer.inner) and "count", the line count. The ratchet reads "count" as the entry's count, so raising a number in the file fails the ratchet as well as the test.
- Fail when: a function over 100 lines has no entry; an entry's function is longer than its count; an entry's function is gone or is now 100 lines or fewer (stale: delete the entry).
- A function that shrank but is still over 100 does not fail. The builder may lower its count; nothing forces it. This is deliberate: forcing an edit to the baseline on every shortened line would make parallel PRs conflict in one file.
- A nested function's lines count toward its parent too, so moving lines into a nested def does not pass.
- Error text: the function, its size, the limit, and the fix: extract a helper named for what it does, in the same module, and call it; do not add or raise a baseline entry.
- The 3 long functions in ask-first files are baselined like the rest and stay untouched (owner AGENTIC-UP-Q6 "No, stay baselined").

**Files.**

| Path | new/edit | What |
|---|---|---|
| `src/backend/tests/test_function_size.py` | new | the scanner, the checks, HC-FSZ-001..007 |
| `scripts/baselines/function_size.json` | new | 58 entries expected |

**Tests first (HC-FSZ).**

| ID | Assertion |
|---|---|
| HC-FSZ-001 | the real tree matches the baseline |
| HC-FSZ-002 | planted tree: a 101-line function with no entry fails and the message names the function, 101, 100 and the fix; a 100-line function passes |
| HC-FSZ-003 | a baselined function one line over its count fails |
| HC-FSZ-004 | an entry for a function that is gone, or is now 100 lines or fewer, fails as stale |
| HC-FSZ-005 | a method and a function of the same name in one file are separate entries; an async def is measured |
| HC-FSZ-006 | lines moved into a nested function still count toward the parent |
| HC-FSZ-007 | the baseline is sorted, distinct and in canonical form, and every count is over 100 |

**Acceptance (from src/backend).**
1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_function_size.py -q -p no:cacheprovider` passes.
2. Scratch worktree: add one line to the body of the longest baselined function, run command 1, paste the RED message, discard.
3. `python3 scripts/baseline_ratchet.py --repo-root . --base-ref origin/main --head HEAD` exits 0; then, in the scratch worktree, raise one count by hand and paste the ratchet's exit 1.

**What a green suite could miss.** Length is a proxy. A 99-line function with six branches of nesting passes, and splitting a long function into five helpers that each take eight arguments passes too. The Opus review still judges the shape; row 6 looks at the real offenders.

**Ask-first / human verification.** None.

**Parallel.** Group A. New files only.

## RULE-ENFORCER-TABLE

**Goal.** One table that pairs each agent rule with the check that enforces it, the test that proves the check bites, and its level. A test fails when a named enforcer does not exist or does not run.

**Principle.** correct ("Keep the rule table"); no-prose (never drop a safety rule until enforcement exists). AGU-PROSE-PRUNE (#800) already made three CLAUDE.md rules name their checks; this row gives every rule a row.

**Design.**
- The table lives in a new file under docs/agentic/, not in CLAUDE.md: CLAUDE.md is loaded into every agent's context, and a table there costs every session. CLAUDE.md §4 gets one sentence that points at it. No rule text in CLAUDE.md or AGENT.md is removed or shortened.
- Columns: rule (short), where it is stated, level (architecture, lint, test, prose only), enforcer (a path, with a test id or rule code), proof (the planted-violation test), exception (owner-decision id, or none).
- A rule nothing enforces is listed with enforcer "none (prose only)" and a reason. That is the honest state for several rules (routing through ModelRunner, redaction before export, no medical advice beyond the pattern tests). Listing them is the point: a repeat of a prose-only rule is the trigger to move it up a level.
- Exceptions (D3, D12) name their owner-decisions row. They have no expiry because they are owner decisions; the column says so.
- Seed rows, each to be proven by the builder before it is written (candidate mapping, unverified): the llama_cpp and HTTP-client bans (agent_lint TID251); broad and bare excepts (BLE001, S110, E722); column == True (E712); the import layers (HC-LAY); package roots (HC-PKG); import cycles (HC-CYC); function size (HC-FSZ); route tests through HTTP (HC-RTH); the time source (time_source_lint); baselines only shrink (baseline_ratchet); licensed files only (pr_licence_gate); docs paths exist (harness_drift_check); agent tool lists (test_claude_agent_definitions); audit before commit (test_audit_order_guard).

**Files.**

| Path | new/edit | What |
|---|---|---|
| `docs/agentic/rule-enforcers.md` | new | the table and how to add a row |
| `src/backend/tests/test_rule_enforcer_table.py` | new | HC-ENF-001..006 |
| `CLAUDE.md` | edit | one sentence in §4 pointing at the table. No count slot, no other line |

**Tests first (HC-ENF).**

| ID | Assertion |
|---|---|
| HC-ENF-001 | the table parses and every row has all six cells non-empty |
| HC-ENF-002 | every enforcer and proof path is a tracked file; a planted missing path fails and the message names the row |
| HC-ENF-003 | a named test id or function is present in the file it is said to be in |
| HC-ENF-004 | an enforcer that is a script is named in the CI workflow file; an enforcer that is a test sits under a directory CI runs |
| HC-ENF-005 | every file under scripts/baselines and the eslint suppressions file is named by some row (a baseline with no rule is an orphan) |
| HC-ENF-006 | a prose-only row has a reason; an exception names an id that is a row of the owner-decisions file |

The test file holds the table's path as a literal string, so a later docs-only edit of the table still runs Backend Tests (gate fact 3). HC-ENF-001 fails if the file is missing.

**Acceptance.**
1. From src/backend: `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_rule_enforcer_table.py -q -p no:cacheprovider` passes.
2. Scratch worktree: rename one enforcer path in the table, run command 1, paste the RED message, discard.
3. `printf 'docs/agentic/rule-enforcers.md\n' | python3 scripts/change_scope.py` prints docs_only=false.
4. `python3 scripts/harness_drift_check.py --repo-root .` and `python3 scripts/docs_lint.py` pass.
5. `git diff origin/main...HEAD -- CLAUDE.md` shows one added sentence and no removed line.

**What a green suite could miss.** The test proves an enforcer exists and runs, not that it enforces the rule it sits beside. A row can pair a rule with the wrong test and stay green. The proof column and the Opus review are the only guard on that. A rule that is in CLAUDE.md but was never added to the table is invisible to the test.

**Ask-first / human verification.** Owner merge: the owner reads the CLAUDE.md diff, as for AGU-PROSE-PRUNE.

**Parallel.** After rows 1-3 merge. It then lists them, so no guardrail row has to edit the table file.

## GLOSSARY-ADR

**Goal.** One glossary of the project's own terms, and three short ADRs for decisions that are already recorded, so an agent names things the way the owner does and does not re-argue settled decisions.

**Principle.** domain-modeling (vendored): a glossary that holds terms and nothing else; ADRs only for decisions that are hard to reverse, surprising without context and a real trade-off.

**Where they live.** The vendored skills read a root file named CONTEXT.md and the folder docs/adr/ (domain-modeling SKILL.md, ADR-FORMAT.md; improve-codebase-architecture reads both). The owner's row selection calls it a glossary; the file name was owner question GLOSSARY-NAME-Q, answered 2026-12-19: CONTEXT.md at the repo root. The workflow kit's LOCAL.md keeps the owner-decisions file as the ledger; that does not change.

**Rules for the content.**
- The glossary defines what a term is, in one or two sentences, with the words to avoid. No implementation detail, no file paths, no status.
- The ADRs do not restate or shorten an owner decision. Each quotes the owner-decisions row id and the owner's choice verbatim, says in one to three sentences what was decided and why, and says the owner-decisions file wins on any difference. Status accepted.
- Seed terms (the builder checks each against the code and the PRD, and drops any it cannot source): profile, vault, document, extraction, observation, analyte, reference range, printed range text, flag, Verify, interpretation card, redaction and its strict level, break-glass, citation marker, context label, ModelRunner, provider, the agent (read-only), abstention, owner decision, queue row, licence, baseline, ask-first file.
- "Glossary" already names something else in the code (the analyte-synonym module). The glossary says so under that term.
- Seed ADRs: 0001 every LLM call goes through ModelRunner, with the one cloud-runner exception (D7, D12); 0002 only the patient's own CSV and JSON exports are unredacted, the doctor summary is redacted at strict (D3); 0003 backend import layers are enforced by an AST test with a shrinking allowlist and no new dependency (AGENTIC-UP-Q2).

**Files.**

| Path | new/edit | What |
|---|---|---|
| `CONTEXT.md` | new | the glossary (name per GLOSSARY-NAME-Q) |
| `docs/adr/README.md` | new | what an ADR is here, the numbering, "owner-decisions wins" |
| `docs/adr/0001-llm-calls-go-through-modelrunner.md` | new | D7, D12 |
| `docs/adr/0002-export-redaction-scope.md` | new | D3 |
| `docs/adr/0003-import-layers-by-ast-test.md` | new | AGENTIC-UP-Q2 |
| `AGENT.md` | edit | one line under "Stack & layout", Docs bullet: where the glossary and ADRs are |

**Tests first.** None (docs only). The checks are the docs gates.

**Acceptance.**
1. `python3 scripts/generate_docs_index.py && python3 scripts/docs_lint.py --link-graph`, then `python3 scripts/generate_docs_index.py --check` and `python3 scripts/docs_lint.py` pass.
2. `python3 scripts/repo_hygiene_check.py` passes with the new root file.
3. For each ADR: the quoted owner choice is found verbatim by `grep -n -F "<quote>" docs/capstone-report/owner-decisions-2026-09-27.md`, output pasted.
4. Every glossary term has a source line in the PR body (a file and line, or an owner-decisions row).

**What a green suite could miss.** Everything about meaning: the docs gates check links and headers, not whether a definition is right. A wrong definition will be copied by every later agent. So the merge gate is the owner reading it.

**Ask-first / human verification.** No ask-first file. Owner reads before merge: the ADRs restate owner decisions and the glossary fixes the owner's vocabulary (workflow kit red line 2).

**Parallel.** Group A. Shares AGENT.md with no other row here.

## HOTSPOT-ASSESSMENT

**Goal.** A written assessment of the three files the owner's scan singled out, with candidate refactors judged by the deletion test. No code, no interface designs, no queue rows: the owner picks afterwards.

**Principle.** improve-codebase-architecture (vendored), steps 1 and 2 only: explore, then present candidates. The skill's HTML report and its interview loop are replaced by a docs file, because this runs without the owner present.

**Scope.** src/backend/api/assistant.py, src/backend/api/documents.py and src/backend/modules/interpret.py (figures in Measurements). The scope is the owner's, so the skill's hot-spot inference is skipped; the 60-day churn list is quoted as context.

**Method.**
1. Read the glossary and ADRs (row 5) first, and use their terms.
2. One Haiku (xhigh) explorer per file walks it and its callers and tests, and reports friction: where one concept needs many hops, where a function mixes HTTP, policy and persistence, where the same rule is written twice, what is hard to test through the current interface.
3. Opus verifies every claim it keeps against the code (file and line at a stated commit) and applies the deletion test: would deleting this module or function concentrate complexity, or only move it?
4. Each candidate is written up: files, the problem, the change in plain words, the gain (locality, leverage, what tests would get simpler), the deletion-test answer, the safety surface it touches (ask-first files, audit, redaction), a strength (strong, worth exploring, speculative), and a rough size.
5. At most five candidates, one top recommendation. A candidate that would touch an ask-first file says so in its first line.
6. Up to three of them are also written as ADR drafts with status proposed, each marked "the owner has not decided this".

**Files.**

| Path | new/edit | What |
|---|---|---|
| `docs/architecture/hotspot-assessment-2026-12.md` | new | the assessment |
| `docs/adr/0004-proposed-*.md`, `docs/adr/0005-proposed-*.md`, `docs/adr/0006-proposed-*.md` | new | up to three drafts, status proposed |

**Tests first.** None (docs only).

**Acceptance.**
1. The docs gates of GLOSSARY-ADR acceptance 1.
2. `git diff --stat origin/main...HEAD -- src scripts .github .claude` prints nothing.
3. Every file:line in the assessment is checked by the reviewer at the commit the document names; every figure has its command.

**What a green suite could miss.** All of it: CI skips the code jobs for a docs-only change. A candidate can rest on a misread of the code. Recurring-failures modes 3, 6 and 8 apply. The guard is the Opus review reading each cited line, and the fact that nothing here is built without a later owner decision.

**Ask-first / human verification.** None for the docs. The assessment reads ask-first files and proposes nothing in them without flagging it.

**Parallel.** After GLOSSARY-ADR merges (it needs the folder, the format and the terms). Beside every code row.

## RANGE-DOMAIN-MOVE

**Goal.** One module in modules/ owns the reference-range helpers. Callers import from it; the copies in the api layer are deleted in the same PR. No behaviour changes.

**Principle.** codebase-design (a deep module: a lot of behaviour behind a small interface; the interface is the test surface); migrate callers then delete; the layer test's own fix message ("move it into modules/").

**Why this is the worked example.** The helper that decides above, below or within lives in an api router (api/observations.py:87 on main) and is imported from modules/interpret.py, modules/rag.py and the agent's draft node through in-function imports marked "lazy: api imports modules". Eight allowlist entries exist only for that. The same low-to-high swap is written twice (modules/extract.py:55-68 and modules/import_structured.py:74-85).

**Seed, and a risk for RANGE-ORDER-BACKEND itself.** RANGE-ORDER-BACKEND's plan puts its new order helper "next to observation_range_status", in api/observations.py, and has modules/recommend.py and others read through it. The layer test keys an edge by importer and name, so a module importing a new name from an api router is a new edge and fails HC-LAY-001. That row may therefore land its helper in modules/ already. Whichever file it lands in is this row's seed: if RANGE-ORDER-BACKEND creates a module under modules/ for the helper, this row extends that file and the path below changes to it.

**What moves (re-read every site after RANGE-ORDER-BACKEND merges).**
- The range-status helper, its abnormal mapping and the three flag-word sets, from api/observations.py. The normal-word set becomes a public name (a private name may not be imported across modules).
- RANGE-ORDER-BACKEND's order helper, from wherever it landed.
- The store-time swap: modules/import_structured.py calls the module's helper and its own copy is deleted; the dataclass hook in modules/extract.py calls it.
- Importers updated: api/observations.py, api/documents.py, modules/interpret.py, modules/rag.py, the agent draft node. Each "lazy: api imports modules" import of these names becomes a normal module-level import.
- The eight allowlist entries are deleted (a shrink).
- No re-export shim is left behind. api/observations.py still imports the names it uses, so tests that read them as attributes of that router keep working unedited.

**Files.**

| Path | new/edit | What |
|---|---|---|
| `src/backend/modules/reference_range.py` | new | the helpers, moved verbatim (or the file RANGE-ORDER-BACKEND created) |
| `src/backend/api/observations.py` | edit | definitions removed, import added |
| `src/backend/api/documents.py` | edit | the import line only |
| `src/backend/modules/interpret.py` | edit | the import sites only |
| `src/backend/modules/rag.py` | edit | the import site only |
| `src/backend/modules/agent/nodes/draft.py` | edit | the import site and the docstring's module name |
| `src/backend/modules/agent/tools/query_observations.py` | edit | one comment that names the old location |
| `src/backend/modules/import_structured.py` | edit | its copy of the swap deleted, the call sites import the module's |
| `src/backend/modules/extract.py` | edit | the dataclass hook calls the module's helper |
| `scripts/baselines/layers.json` | edit | eight entries deleted, none added |
| `src/backend/tests/test_reference_range.py` | new | HC-RDM-001..004 |
| `src/backend/tests/test_value_range_compare.py` | edit | only the three references to the private normal-word set (lines 209, 277, 278 on main), to the public name. No assertion value changes |

**2026-12-19 L0 licence extension (BATCH-1219D), after the Task 0 stop on #812** ([comment](https://github.com/BrooklynD23/Asclexis/pull/812#issuecomment-7866265746), L0 ruling: option A). The row seeds the range module from RANGE-ORDER-BACKEND's order helper, and #804 put that helper in modules/recommend.py, so the move must reach it. The Files table above is widened by these entries, and nothing else in this section changes (no test ID, no acceptance step):
- `src/backend/modules/recommend.py`: the `ordered_range` definition removed and imported from the range module; no other change.
- `src/backend/api/assistant.py`: the lazy `ordered_range` import at :1906 only.
- `src/backend/api/documents.py`: widened from "the import line" to the import lines and the normal-word-set uses at :1343/:1347 only.
- Comment-only pointer fixes that name the old location: `src/frontend/src/pages/OverviewPage.tsx` (comments at :56/:60 only), `src/frontend/src/__tests__/ui-landing.test.tsx` (:370 comment only), `src/frontend/src/__tests__/ui-review.test.tsx` (:178 comment only), `src/frontend/e2e/ui-review.spec.ts` (:205 comment only). No code or assertion change in any frontend file.

Must stay unedited: tests/test_kept_flag_disagrees.py, tests/test_verify_keeps_flag.py, tests/test_advice_classifier_fix.py, tests/test_verify_all_recalc.py, tests/test_range_order_backend.py. They are the characterization evidence: they pass before and after with no edit.

**Tests first (HC-RDM-001..004).**

| ID | Assertion |
|---|---|
| HC-RDM-001 | the module's public names are exactly the listed ones, and it imports nothing from api |
| HC-RDM-002 | no product module outside it defines a function with any of the moved names (AST over the product tree), and "lazy: api imports modules" no longer appears beside a range import |
| HC-RDM-003 | the swap helper: ordered, inverted, one-sided, equal and both-missing pairs; and an extraction row and a structured-import row built with an inverted pair both store it ordered (the two former copies agree) |
| HC-RDM-004 | the router attribute and the module function are the same object, so the unedited tests exercise the moved code |

**Acceptance (from src/backend).**
1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_reference_range.py tests/test_value_range_compare.py tests/test_kept_flag_disagrees.py tests/test_verify_keeps_flag.py tests/test_advice_classifier_fix.py tests/test_verify_all_recalc.py tests/test_range_order_backend.py tests/test_layer_boundaries.py -q -p no:cacheprovider` passes.
2. `git diff origin/main...HEAD -- src/backend/tests` shows only the new file and the three renamed references.
3. `git diff origin/main...HEAD -- scripts/baselines/layers.json` shows deletions only.
4. A moved-verbatim check: the body of each moved function is byte-identical before and after (the builder pastes the diff of the two bodies, empty).
5. `python -c "from main import app"` boots; `python scripts/agent_lint.py` exits 0.
6. Task 0 symbol grep (planner checklist item 6): `git grep -n -E "observation_range_status|status_is_abnormal|_NORMAL_FLAGS|_HIGH_FLAGS|_LOW_FLAGS|_ordered_bounds" -- src scripts docs/architecture` before and after, every hit accounted for.

**What a green suite could miss.** A test that patches a name on the old module would now patch a name nobody reads (none found today: `git grep -n -E "observation_range_status|_NORMAL_FLAGS|status_is_abnormal|_ordered_bounds" -- tests | grep -E "import|patch"` prints nothing, but re-run it). An import cycle that only shows at app start, which is why acceptance 5 boots the app. Docs that still name the old location (acceptance 6).

**Ask-first / human verification.** No ask-first file is edited or needs to be (0 hits, Measurements). modules/verifier_agent.py has a text helper about range clauses; it is not touched. This is a medical-safety path, so the kind cell says "+ Codex": the build-item workflow then runs its adversarial review. A build that finds it needs an ask-first file stops.

**Parallel.** Range lane step 1. Never beside another open PR that edits api/observations.py, api/documents.py or modules/interpret.py (check draft #264 before claiming).

## RANGE-DOMAIN-VERIFY

**Goal.** The flag recalculation a Verify does is written once. Today the single Verify (api/observations.py, the block ending at :631 on main) and Verify all (the helper at api/documents.py:1336-1357) each hold a copy, with a comment that says "Keep the two in step" and a parity test.

**Principle.** Replace a hand-synced pair with one source of truth (correct, level 1); migrate then delete.

**Design.** One function in the range module takes the stored flag, value and bounds and returns the new flag and is_abnormal, or says "keep". Both routes call it. The audit bookkeeping, the "numbers changed" rule and the 400 checks stay in the routes, unchanged. The inline comparisons and the "keep in step" comment are deleted.

**Files.**

| Path | new/edit | What |
|---|---|---|
| `src/backend/modules/reference_range.py` | edit | the one recalculation function |
| `src/backend/api/observations.py` | edit | the recalculation block calls it |
| `src/backend/api/documents.py` | edit | the Verify-all helper calls it; its body and the comment go |
| `src/backend/tests/test_reference_range.py` | edit | HC-RDM-010..013 |

Must stay unedited: tests/test_verify_all_recalc.py, tests/test_verify_keeps_flag.py, tests/test_range_order_backend.py, tests/test_value_range_compare.py.

**Tests first (HC-RDM-010..013).**

| ID | Assertion |
|---|---|
| HC-RDM-010 | characterization, written and run GREEN on main's code before the refactor: a grid of flag (none, each normal word, H, L, another word), value (below, at low, inside, at high, above, missing) and bounds (both, low only, high only, none, inverted) gives the same stored flag and is_abnormal through the single-Verify route as on main. The expected table is generated once from main and committed |
| HC-RDM-011 | the same grid through Verify all gives the same result as HC-RDM-010, row for row |
| HC-RDM-012 | AST guard: neither router compares a value against a bound itself any more |
| HC-RDM-013 | the audit row of a plain Verify names the same changed fields as on main for three grid rows |

**Acceptance (from src/backend).**
1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_reference_range.py tests/test_verify_all_recalc.py tests/test_verify_keeps_flag.py tests/test_range_order_backend.py tests/test_value_range_compare.py -q -p no:cacheprovider` passes.
2. HC-RDM-010 pasted GREEN at the commit before the refactor and GREEN after.
3. Mutations in a scratch worktree, each pasted RED: swap the two comparisons in the new function; make it ignore a kept flag; make one route skip it.
4. `git diff origin/main...HEAD -- src/backend/tests` shows the one edited test file only.

**What a green suite could miss.** A grid cell nobody thought of (a value_text-only edit, a flag with odd spacing). The routes are reached over HTTP with real databases (route_client), so a broken dependency would show; a mistake in the audit's changed-field list is covered only for the three rows of HC-RDM-013.

**Ask-first / human verification.** No ask-first file. Writes stored flags on patient rows, so "+ Codex" and an Opus safety review.

**Parallel.** Range lane step 2, after RANGE-DOMAIN-MOVE.

## RANGE-DOMAIN-READERS

**Goal.** The remaining places that compare a value against a bound themselves read the side from the range module: the severity check in modules/interpret.py (the method at :1176 on main), the condition class in modules/recommend.py (:236), and the HIGH or LOW label in the assistant's own-result block (api/assistant.py:1904-1908).

**Principle.** The same as RANGE-DOMAIN-VERIFY; recurring-failures mode 9 (an invariant enforced at one site, not across its class), which is the mode RANGE-ORDER-BACKEND hit twice.

**Design.**
- One small function gives the side of a value against a pair: below, above, inside, or nothing to compare. The range-status helper already computes exactly this as its first step; that step becomes the function and the helper calls it.
- Each of the three sites keeps its own policy (the 20 percent and 10 percent bands in recommend, the severity names, the label text) and asks the module only for the side.
- The assistant block checks high before low today and the others check low first. Once a pair is ordered a value cannot be both below low and above high, so the order of the two checks cannot change a result. HC-RDM-021 pins that on the grid instead of trusting the argument.
- Print-only lines that state no side, and the pass-through API payloads, are out of scope, as in RANGE-ORDER-BACKEND.

**Files.**

| Path | new/edit | What |
|---|---|---|
| `src/backend/modules/reference_range.py` | edit | the side function, used by the status helper |
| `src/backend/modules/interpret.py` | edit | the severity method only |
| `src/backend/modules/recommend.py` | edit | the condition-class method only |
| `src/backend/api/assistant.py` | edit | the label lines only |
| `src/backend/tests/test_reference_range.py` | edit | HC-RDM-020..024 |

**Tests first (HC-RDM-020..024).**

| ID | Assertion |
|---|---|
| HC-RDM-020 | the side function's truth table, including a bound of 0.0, a value equal to a bound, one-sided pairs and no pair |
| HC-RDM-021 | characterization, GREEN on main's code first: severity, condition class and assistant label over the grid of HC-RDM-010's values and bounds equal a table generated once from main |
| HC-RDM-022 | AST guard: outside the range module, no product function compares a value against a ref bound with less-than or greater-than, except the listed band arithmetic in recommend |
| HC-RDM-023 | the status helper's own truth table (HC-VRC-001 in the unedited file) still passes; pinned here by running it |
| HC-RDM-024 | the reader list of RANGE-ORDER-BACKEND Task 0 re-run on the final head: every hit of the ref bounds in api and modules is the module, a listed pass-through, or a listed print-only line |

**Acceptance (from src/backend).**
1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_reference_range.py tests/test_value_range_compare.py tests/test_range_order_backend.py tests/test_kept_flag_disagrees.py -q -p no:cacheprovider` passes, plus the test files that cover recommend and the assistant block (the builder names them in Task 0 with a grep for each edited method).
2. HC-RDM-021 pasted GREEN before and after.
3. Mutations in a scratch worktree, each pasted RED: flip the side function's two comparisons; bypass it at each of the three sites in turn.
4. `git grep -n -E "(<|>) *(obs\.|observation\.|self\.)?ref_(low|high)" -- src/backend/api src/backend/modules` on the final head, every hit explained.

**What a green suite could miss.** The model prompt's bounds and any f-string that prints a pair are not side checks and are not guarded. HC-RDM-022 is an AST pattern; a comparison written through a local variable with another name slips past it, which is why acceptance 4 is a grep a person reads.

**Ask-first / human verification.** No ask-first file: modules/interpret_safety.py is called by modules/interpret.py and is not edited. "+ Codex" and an Opus safety review. Never beside an open PR that edits api/assistant.py (draft #264 edits it; check before claiming).

**Parallel.** Range lane step 3, after RANGE-DOMAIN-VERIFY.

## FRONTEND-DEP-CRUISER

**Goal.** The frontend's import rules are checked: no cycles, layers point one way, product code never imports tests.

**Principle.** setup-ts-deep-modules (four rules, then prove they bite).

**What fits this frontend and what does not.**
- Rule 4, no cycles: fits. 0 today (approximate).
- Layer direction: not one of Pocock's four (his config leaves it as a stub) but it is the rule this tree already follows: services, stores, utils, theme and motion never import components, pages or hooks; components and hooks never import pages. 0 violations today (approximate). hooks may import components/ui (one real case).
- Product code never imports __tests__ or e2e: fits.
- Rule 1, entry points only: does **not** fit services. The owner already decided that importing a service module by path is fine (AGENTIC-UP-Q3 "Submodules fine (Recommended)"). It is applied only to component folders that already have an index file and no outside deep import today (auth, layout, medication-coach; approximate), so it starts at zero with no baseline.
- Rule 3, tests through entry points: not applied (110 test files; out of scope).

Because every rule starts at zero violations, no baseline file is needed. If the real tool finds violations the regex scan missed, the builder stops and reports instead of adding a baseline.

**Tool: a test on the TypeScript compiler, no new dependency (owner FRONTEND-DEP-Q, 2026-12-19, "TS compiler test, no new dep (Recommended)").** Re-planned in BATCH-1219C; the row id keeps the old name. typescript is already a devDependency of src/frontend (package.json "^5.3.3", locked at 5.9.3 in package-lock.json, read 2026-12-19), and two vitest files already import it as prior art (src/frontend/src/__tests__/ui-tokens.test.ts and ui-micro.test.ts; read, not edited). No dependency-cruiser, no config file, no package.json or lockfile change.

**How the checker works (about 100 lines inside the test file).**
- Walk every .ts and .tsx file under src/frontend/src, leaving out the __tests__ folders and *.test.* and *.spec.* files as importers.
- Parse each file with ts.createSourceFile (parse only, no type check, so it is fast) and read its import, export-from and side-effect import declarations, noting which are type-only (import type, or every named import marked type). Resolve each with ts.resolveModuleName using the compiler options of src/frontend/tsconfig.json, read with ts.readConfigFile and ts.parseJsonConfigFileContent, so the @/, @components/, @pages/, @hooks/, @utils/, @stores/ and @services/ aliases resolve the same way tsc resolves them. Keep only targets inside src.
- Type-only imports are left out of the cycle rule (they vanish at build time, and the plan's 0-cycle figure counted value imports only) and kept for the layer, tests and entry-point rules. The builder states this in the PR.
- From that graph: cycles (Tarjan's strongly connected components), the layer-direction table above, product files importing __tests__, and deep imports into the listed component folders.
- Each failure message names the rule, the importing file, the imported file and the fix (import the folder's index; move shared code down a layer).
- Fixtures are in-memory: the checker takes a map of path to source text, so the planted cases need no fixture files on disk and nothing extra in the vitest include list.

**Files.**

| Path | new/edit | What |
|---|---|---|
| `src/frontend/src/__tests__/dep-boundaries.test.ts` | new | the checker and HC-FDC-001..006 |
| `docs/agentic/rule-enforcers.md` | edit | one added row (if RULE-ENFORCER-TABLE has merged) |

Running it inside the existing vitest run means no CI workflow file changes. src/frontend/package.json, package-lock.json and the tsconfig files are read, not edited.

**Tests first (HC-FDC).**

| ID | Assertion |
|---|---|
| HC-FDC-001 | the real src tree has no violation |
| HC-FDC-002 | planted fixture: two files importing each other are reported as a cycle |
| HC-FDC-003 | planted fixture: a service importing a component, and a component importing a page, are each reported |
| HC-FDC-004 | planted fixture: a product file importing from __tests__ is reported |
| HC-FDC-005 | planted fixture: a deep import into a listed component folder is reported; an import of a service module by path is not |
| HC-FDC-006 | the resolver works: on the real tree the graph has more than 400 edges (the scan counted 465, approximate), and one @/ alias import and one relative import in fixtures resolve to the same file. A checker that resolves nothing would pass HC-FDC-001 trivially; this test fails it. |

**Acceptance (from src/frontend, on a machine whose node_modules works).**
1. `npx vitest run src/__tests__/dep-boundaries.test.ts` passes.
2. `npx tsc --noEmit`, `npm run lint` and `npx vitest run` pass.
3. `git diff --stat origin/main -- package.json package-lock.json` prints nothing (no dependency added).
4. Each rule is proven to bite on the real tree: the builder plants one real violation per rule in a scratch copy (not committed), pastes the failing output, and reverts it.
5. The PR body states the real tree's file and edge counts the checker found, beside the plan's approximate 142 files and 465 edges.

**What a green suite could miss.** A dynamic import with a computed path is invisible. A type-only cycle is not reported (by design, above). The e2e folder is not under src and is not scanned. Our own resolver code can be wrong in ways the fixtures do not cover, which is why acceptance 4 plants violations in the real tree.

**Ask-first / human verification.** No ask-first file, no dependency, no CI file. Agent-mergeable under the auto-merge policy: Opus review, CI green.

**Parallel.** Group D. No file shared with the backend rows except the one table row.

## CROSS-MODEL-REVIEW

**Goal.** On architectural rows, the adversarial review's findings each carry a run that proves them, and a model other than the reviewing one takes a turn at breaking the diff.

**Principle.** interrogate: adversaries try to break a change; a finding survives only when a run proves it.

**What exists today (read on main).**
- The Verify step of .claude/workflows/build-item.js (line 632) already runs a second, adversarial review for a row marked architectural: Codex, or, where Codex is unavailable, "a separate Opus adversarial reviewer" under owner row CODEX-UNAVAIL. A BLOCKER keeps the PR in draft.
- A row is architectural when orchestration.md §5 lists its phase or the row says "+ Codex" (the Explore prompt, line 275).
- The cloud machine has no Codex (CODEX-UNAVAIL), so in practice the second reviewer is the same model as the first.
- Findings are text: nothing requires a command that shows the failure.

**What this row changes (XMR-Q1 and XMR-Q2 answered 2026-12-19, "Sonnet breaker + keep UNPROVEN (Recommended)").**
1. The adversarial prompt (RUNBOOK §10.4 gains an adversarial variant) asks for each finding's exact command, the output it printed and the output the spec requires. The Verify agent re-runs each command and marks the finding PROVEN or UNPROVEN in the PR comment.
2. XMR-Q2 (answered: keep UNPROVEN): nothing is dropped, an unproven BLOCKER still blocks, and the label only helps L0 rule faster.
3. XMR-Q1 (answered: Sonnet breaker): when Codex is unavailable, keep the Opus adversarial reviewer and add one Sonnet (high) breaker that writes repro tests or scripts in a scratch worktree and gives no verdict. Opus still judges. That adds a different model without moving the review off Opus (model routing invariant).

**Hunks (planner checklist item 2; the builder lists every one in Task 0).** In build-item.js: the Verify step's item 3 sentence; the breaker agent call and its model and effort constants (XMR-Q1 adds it); the return text if it reports proven and unproven counts. Isolation grep: `git grep -n -i "adversarial" -- .claude/workflows` shows only the Verify step and the new call.

**Files.**

| Path | new/edit | What |
|---|---|---|
| `.claude/workflows/build-item.js` | edit | the hunks above |
| `docs/plans/2026-10-15-build-program/RUNBOOK.md` | edit | §10.2 and §10.4: the adversarial prompt with the proof fields |
| `docs/agentic/orchestration.md` | edit | §5: what "architectural" triggers now |
| `src/backend/tests/test_build_item_cross_model.py` | new | HC-XMR-001..005 |

**Tests first (HC-XMR), pinning the workflow text the way test_build_item_v2.py does.**

| ID | Assertion |
|---|---|
| HC-XMR-001 | the Verify step still runs an adversarial review for an architectural row and none for others |
| HC-XMR-002 | the prompt requires a command, the observed output and the required output for each finding |
| HC-XMR-003 | a BLOCKER, proven or not, still keeps the PR in draft (XMR-Q2: an unproven BLOCKER still blocks) |
| HC-XMR-004 | the breaker runs on Sonnet at effort high (XMR-Q1), in a scratch worktree, and its brief forbids a verdict and any push |
| HC-XMR-005 | the RUNBOOK prompt and the workflow text name the same fields |

**Acceptance.**
1. From src/backend: `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_build_item_cross_model.py tests/test_build_item_v2.py tests/test_build_item_focused_local.py -q -p no:cacheprovider` passes.
2. `node --check .claude/workflows/build-item.js` exits 0.
3. One dry run on a merged architectural PR's diff, off the build path: the adversarial prompt is given the diff, and the PR body quotes one finding with its command re-run.

**What a green suite could miss.** The tests pin sentences in a prompt; they cannot show that a model follows them (mode 1). Acceptance 3 is the only behavioural evidence, and it is one run. A proof requirement can also hide real design problems that no command shows, which is why the default keeps unproven findings.

**Ask-first / human verification.** Always a human merge: it changes a file under .claude/ and the review gate. XMR-Q1 and XMR-Q2 answered 2026-12-19.

**Parallel.** Group D. Never beside another open PR that edits build-item.js or the RUNBOOK.

---

## Owner questions

All four answered by the owner on 2026-12-19 through an L0 AskUserQuestion in the cloud session, and the plan approved; recorded in owner-decisions (BATCH-1219C). Answer labels are verbatim. The questions as first drafted stay below the table.

| Question | Owner answer (verbatim) | Owner-decisions row | Effect |
|---|---|---|---|
| Plan approval | "Approve + merge, build waves (Recommended)" | MODULARITY-PLAN-APPROVE | the plan is approved; rows build in the waves of "Recommended build order" |
| GLOSSARY-NAME-Q | "CONTEXT.md at root (Recommended)" | GLOSSARY-NAME-Q | GLOSSARY-ADR writes CONTEXT.md at the repo root |
| FRONTEND-DEP-Q | "TS compiler test, no new dep (Recommended)" | FRONTEND-DEP-Q | FRONTEND-DEP-CRUISER re-planned as a vitest test on the TypeScript compiler API already installed; no new dependency |
| XMR-Q1 and XMR-Q2 (asked as one question) | "Sonnet breaker + keep UNPROVEN (Recommended)" | XMR-Q | a Sonnet breaker that only writes failing repros, Opus gives every verdict; unproven findings are kept and labelled UNPROVEN, an unproven BLOCKER still blocks |

**Row statuses after the answers (BATCH-1219C).**

| # | Row | Status | Why |
|---|---|---|---|
| 1 | BACKEND-PACKAGE-BOUNDARIES | READY | wave 1, no dependency |
| 2 | BACKEND-IMPORT-CYCLES | waiting on depends_on | BACKEND-PACKAGE-BOUNDARIES (same test file); wave 2 |
| 3 | FUNCTION-SIZE-RATCHET | READY | wave 1, no dependency |
| 4 | RULE-ENFORCER-TABLE | waiting on depends_on | rows 1-3; wave 3 |
| 5 | GLOSSARY-ADR | READY | wave 1; GLOSSARY-NAME-Q answered; owner merge as planned (the owner reads the glossary and ADRs) |
| 6 | HOTSPOT-ASSESSMENT | waiting on depends_on | GLOSSARY-ADR; wave 2 |
| 7 | RANGE-DOMAIN-MOVE | waiting on depends_on | RANGE-ORDER-BACKEND, draft #804, not merged |
| 8 | RANGE-DOMAIN-VERIFY | waiting on depends_on | RANGE-DOMAIN-MOVE |
| 9 | RANGE-DOMAIN-READERS | waiting on depends_on | RANGE-DOMAIN-VERIFY |
| 10 | FRONTEND-DEP-CRUISER | READY | FRONTEND-DEP-Q answered; no new dependency, so agent-mergeable |
| 11 | CROSS-MODEL-REVIEW | READY | XMR-Q1 and XMR-Q2 answered; still owner merge (it edits a file under .claude) |

**The questions as drafted (BATCH-1219B).** One at a time, each with a recommendation and what each choice costs.

**GLOSSARY-NAME-Q (answered; blocked GLOSSARY-ADR).** "The vendored Pocock skills look for the glossary in a root file named CONTEXT.md and for decisions in docs/adr/. What should the glossary file be called?"
- **CONTEXT.md at the repo root (Recommended).** The skills find it with no change. Cost: the name says "context", not "glossary".
- GLOSSARY.md at the repo root. Clearer name. Cost: the vendored skills do not read it unless a later row edits them (they are under .claude/, a human merge), and "glossary" already names the analyte-synonym module in the code.
- docs/GLOSSARY.md. Keeps the root clean. Cost: the same as the second option.

**FRONTEND-DEP-Q (answered; blocked FRONTEND-DEP-CRUISER).** "The frontend import rules need a tool. dependency-cruiser is a new dev dependency; the same rules can be written as a test with the TypeScript compiler that is already installed. Which?"
- **A test on the TypeScript compiler, no new dependency (Recommended).** It matches your backend answer (AGENTIC-UP-Q2, "AST pytest + allowlist"), the scan shows nothing to fix today, and an agent can merge it. Cost: about 100 lines of our own import-graph code to maintain.
- dependency-cruiser. The tool the Pocock skill names, with better reports. Cost: a new package and its transitive packages in the lockfile, and you merge it by hand.
- Neither for now. Cost: the frontend keeps no import check; it is clean today by habit only.

**XMR-Q1 (answered; blocked CROSS-MODEL-REVIEW).** "For architectural rows, the second 'adversarial' reviewer should be Codex, but this machine has none, so it is Opus again (your CODEX-UNAVAIL answer). Should a different model take a turn at breaking the diff?"
- **Keep the Opus adversarial reviewer and add a Sonnet breaker that only writes failing repro tests (Recommended).** A second model, and Opus still gives every verdict. Cost: one more Sonnet run per architectural row.
- Keep things as they are. Cost: the same model reviews twice.
- Require real Codex; architectural rows wait where it is missing. Cost: those rows cannot finish on this machine.

**XMR-Q2 (answered; blocked CROSS-MODEL-REVIEW).** "When an adversarial finding comes with no run that proves it, what should happen?"
- **Label it UNPROVEN and keep it; an unproven BLOCKER still blocks (Recommended).** Nothing is weakened. Cost: noise stays in the review.
- Drop unproven findings on rows that are not safety-sensitive. Less noise. Cost: this relaxes today's gate for those rows.
- Drop every unproven finding (Lauren Tan's rule as written). Cost: a real design problem that no command shows is lost, on safety rows too.

## Notes for L0 (not owner questions)

- **RANGE-ORDER-BACKEND (#804) may fail HC-LAY-001 as planned.** Its plan puts the new order helper in api/observations.py and has modules/recommend.py, modules/interpret.py and the agent draft node read through it. A module importing a new name from an api router is a new layer edge, and the allowlist cannot grow. Read from the test's edge key (importer, imported, name, kind); not run. The fix that needs no new decision is to put the helper under modules/, which is also this plan's seed.
- **BATCH-1219A is open** (branch origin/docs/batch-1219a, not on main). It prepends to the same two Last Updated lines and appends an owner-decisions row after the same last row. Whichever batch merges second has a small conflict in those lines.
- **CLAUDE.md §3 still says** the dormant loader imports llama_cpp at line 456; #794 deleted it. That is the post-merge batch's edit, not this plan's.
- The layer test and the three baselines it will have (layers, packages, import_cycles) share one scanner. If that file passes about 800 lines after rows 1 and 2, splitting it is a candidate for row 6's method, not for this plan.
