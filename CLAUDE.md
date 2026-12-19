# CLAUDE.md — Asclexis

Behavioral rules for AI agents working in this repo. Repo facts, commands, and architecture live in [AGENT.md](AGENT.md) — read it first.

## 1. Surface assumptions — never guess silently

- If a request has multiple interpretations, state your assumption and ask before writing code.
- ALWAYS ask before touching: `modules/interpret_safety.py`, `modules/redaction.py`, `modules/faithfulness.py`, `modules/verifier_agent.py`, anything auth/encryption. These are medical-safety and privacy guarantees, not ordinary code.
- For read-only investigation across unfamiliar areas, prefer one broad
  exploration pass over many narrow sequential greps; dispatch independent
  searches in parallel when they share no state. Then verify what matters
  yourself — an agent's report is a lead, not a finding.
- This is a health app for real patients. When in doubt between a clever fix and a conservative one, pick conservative and say why.

## 2. Enforce simplicity

- If 200 lines could be 50, rewrite. No speculative flexibility, no abstractions for single-use code, no features nobody asked for.
- The provider abstraction already exists (`core/llm/`). Do not add new layers on top of it — add providers inside it.
- Prefer extending an existing module over creating a new one. The `modules/` directory is already large, and there is usually prior art.

## 3. Surgical edits only

- Modify only what the task requires. No drive-by reformatting, no touching adjacent comments, no surprise refactors.
- Never weaken a safety check, lower a test threshold, or relax a validation to make something pass. If a guard blocks you, the guard is probably right — stop and ask.
- All LLM calls go through the `ModelRunner` facade. Never import `llama_cpp` or call Ollama directly from feature code. The TID251 banned-api check in `python scripts/agent_lint.py` (CI Backend Lint) enforces the `llama_cpp` ban in the second sentence and catches direct Ollama calls only through `httpx`, `requests`, `aiohttp` and `urllib.request`, with the why and the fix in its message; it does not check that calls go through `ModelRunner`, so the first sentence is still on you. One named exception, owner decision D12 (2026-09-27): the opt-in cloud runner in `core/external_runner.py` does not go through `ModelRunner`. It is off by default, its redaction rule is under Hard invariants, and it licenses no other runner outside `ModelRunner`.

## 4. Loop toward verifiable success criteria

- Write or extend a test first, then make it pass. Tests live in `src/backend/tests/` (pytest, `HC-XXX-NNN` naming) and `src/frontend` (vitest + Playwright e2e).
- Baseline: **5114 backend tests collected.** Since W-8 the embedding model is
  a fetched, gitignored bundle. Without it, exactly 5 tests fail:
  `test_embedding_bundle.py::test_hc_emb_002_fetched_model_loads_offline`, and
  in `test_rag_pipeline.py` `test_api_rag_index_002`, `test_api_rag_index_002b`,
  `test_api_rag_index_002c` and `test_search_vectors_async_calculates_similarity`.
  Those failures are environmental — they are not yours; fix them by fetching
  the model (`cd src/backend && python scripts/download_models.py embedding`), and you must not
  "fix" them by lowering the 0.7 threshold. Judge yourself on the
  **collected** count, which can vary by installed optional deps (e.g. ±2 for
  `sentence-transformers`): judge on your own measured count + delta against
  the posted baseline; if it still differs from
  5114, the line may lag merges: PRs never edit it; the orchestrator updates
  it in a post-merge batch (SLOT-RULE-2). Report your measured count and delta.
- **Run verification; never assert it.** Report the command and its actual
  output. "Tests pass" without the output is not a result. If a check was
  skipped, say which and why.
- **A green suite is evidence, not proof.** On this branch a green backend suite
  coexisted with a restore endpoint that returned 400 for every request
  and a backup download that shipped every profile's password hash. The route
  tests called handlers as plain functions, so FastAPI's dependency graph never
  ran; the isolation test asserted on filenames, so it could not see data
  leaking inside a file. Ask what your test would fail to notice.
- **Route tests go through HTTP.** A test that calls a route function directly
  cannot see a broken `Depends(...)`. Use `tests/support/routes.py::route_client`
  for anything asserting auth, path scoping, or status codes. Guarded by
  `src/backend/tests/test_route_tests_use_http.py` (HC-RTH; baseline `scripts/baselines/route_direct_calls.json`).
- **Read [docs/agentic/recurring-failures.md](docs/agentic/recurring-failures.md)
  before claiming done.** Read the index table at the top first, then the modes
  your change touches. Twenty-five failure modes this repo has actually produced,
  each with the evidence that exposed it and a specific recheck. Catch a new
  instance of one — or a mode that is not listed — and add it, and its index row,
  in the same commit.
- Done is defined once, in [AGENT.md](AGENT.md#definition-of-done). It requires seeing the output, not believing it.
- [docs/agentic/rule-enforcers.md](docs/agentic/rule-enforcers.md) pairs the rules in this file (and in AGENT.md and harness.md) with the check that enforces each and the test that proves it, and lists the rules nothing enforces.

## Hard invariants (violations = broken build or broken trust)

- **Target Python 3.11+.** Do not use Python 3.12+ only syntax or APIs unless the project explicitly raises the minimum version. Use `core.time.utcnow` for stored naive-UTC timestamps; aware `datetime.now(timezone.utc)` is allowed for token and session expiry and for file-name dates.
- **Per-profile data isolation.** Patient data lives in per-profile SQLCipher DBs via `ProfileDbSession`. Never query profile data through the master `get_db()`.
- **Local-first.** No network calls in product code paths. Ollama provider is localhost-only by design — keep it that way. The TID251 network ban in `scripts/agent_lint.py` partly enforces the first sentence: it catches four HTTP client libraries only and does not catch other network APIs (`socket`, `http.client`, `urllib3`), which the rule still forbids.
- **Redaction before anything leaves.** Any path that writes user text to exportable files or external runners must pass through `modules/redaction.py` first. Named exceptions, owner decision D3 (2026-09-27): only `GET /export/csv` and `GET /export/json` are exempt (the patient's own data export, full-fidelity, like backups (BKUP-UX-001)); no other export is exempt. The doctor summary goes to a third party and must be redacted at `strict`. The opt-in external runner must apply `strict` redaction on every call (owner decision D12); break-glass is the only bypass, and only with an audit record and a UI warning (D12: "keep break-glass only with audit + UI warning"). Record: `docs/capstone-report/owner-decisions-2026-09-27.md`. Code conformance is tracked in `docs/capstone-report/specs-compliance-matrix.md` rows PRIV-04 and LOCAL-04.
- **Audit logging** on every route that touches documents, observations, or profile data.
- **No medical advice.** Outputs are educational, grounded, and cited. On the legacy RAG path `[cite:N]` is the validated citation marker (`modules/rag.py`, `RAGModule.validate_response`); `[YOUR_RESULTS:N]` / `[REFERENCE:N]` are context labels, not citation markers (owner decision D11, 2026-09-27). `interpret_safety` prohibited patterns (diagnosis, dosing) must keep passing.
- **Dual migrations.** Master DB and per-profile DB have separate Alembic chains (`migrations/master/`, `migrations/profile/`). New profile tables = new profile migration, linear `down_revision`.
- **Model routing (owner, 2026-10-29): Sonnet 5.5 implements (`model: "sonnet"`); Haiku 5.5 at effort `medium` runs test scripts only (`model: "haiku"`, `effort: "medium"`) and never edits; Haiku 5.5 at effort `xhigh` does exploration, web search, finding files and symbols, scanning/triage, summarization and other tasks that do not implement or write code (`model: "haiku"`, `effort: "xhigh"`); Sonnet implementers run at effort `high`; Opus reviews and orchestrates.** It supersedes the 2026-10-24 "never use Sonnet 5.5" rule. Owner-decisions rows: MODEL-ROUTING-SONNET and MODEL-ROUTING-SONNET-IMPL (`docs/capstone-report/owner-decisions-2026-09-27.md`).
- **Agent auto-merge (owner AUTO-MERGE-1208, 2026-12-08).** Agents merge only through the merge queue script, and only under every condition in [docs/agentic/harness.md "Auto-merge policy"](docs/agentic/harness.md#auto-merge-policy) (L0's reading of the owner's instruction). Giant, out-of-the-blue, ask-first, migration, dependency, Windows-gated and gate/CI changes need human verification.

## OpenWiki usage

`openwiki/` is reserved for OpenWiki-generated repo-navigation docs, but generation has not run yet — see `openwiki/README.md` for status and regeneration commands. Until it has, use `docs/architecture/` for hand-maintained navigation instead. Once generated, use OpenWiki output to locate code, trace dependencies, and identify likely files for a task, but never as authority over safety, privacy, medical, compliance, architecture decisions, or backlog state. If OpenWiki ever conflicts with `CLAUDE.md`, `AGENT.md`, `docs/00_architecture_plans_index.md`, or `docs/roles/00_roles_index.md`, the hand-maintained docs win.

## Skills

This repo ships 36 skills — process skills in `.claude/skills/`, project-domain
skills in `skills/`. The routing table is in [AGENT.md](AGENT.md#skills).

- Check for a covering skill **before** improvising a workflow. A skill exists
  because someone already worked out the right approach and wrote it down.
- `test-driven-development` and `systematic-debugging` apply to essentially all
  feature and bug work in this repo. Reach for them by default, not as a
  ceremony when a task feels large.

## Commit style

`fix(scope):` / `feat(scope):` / `docs:` prefixes; small, single-purpose commits on a feature branch.

<!-- BEGIN:workflow-kit v0.1.0 (managed by workflow-kit; put local changes in .workflow/LOCAL.md) -->
## Working with the owner (workflow kit)

Read `.workflow/RULES.md` at the start of every session and follow `.workflow/SESSION.md`.
`.workflow/LOCAL.md` says where this repo keeps status, ideas and facts. The repo's own rules
above this section win wherever they disagree with the kit.

The short version:

1. **Start with a load check.** Ask "Load, 0 to 100?" before planning anything. Over 30: one line
   on where things stand and one next step, nothing more.
2. **Red lines.** Never delete, move, rename, summarize or shorten the owner's content without
   asking first. Log every move or delete you make in the moves log.
3. **Park side ideas.** A new idea mid-task goes to the parking lot with a one-line reason. Keep going.
4. **When stuck, shrink the step.** Energy before priority: one action, the lowest-effort version.
5. **Verify before stating.** Say plainly what you could not check. Critique your own work first.
6. **Close the loop.** End each work reply with a `Skipped:` line. End each session by updating
   status: what moved, the one next step, the date.
<!-- END:workflow-kit -->
