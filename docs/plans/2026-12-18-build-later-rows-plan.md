# BATCH-1218E plan: the three "build later" rows

**Last Updated:** 2026-12-18
**Owner:** repository owner
**Status:** PROPOSED, not executed. Three rows planned: INTERPRET-PREV-EARLIER (§A, READY), INTERPRET-STALE-CARDS (§B, READY after §A merges), RANGE-ORDER-BACKEND (§C, READY after §B merges: the owner answered Q1 option 1 and Q2 yes on 2026-12-19). No code is changed by this batch.
**Base measured:** origin/main @ 3c7fc6f2 (2026-12-18). Every file:line below was read at this base.
**Refresh Trigger:** per row. A new commit on origin/main to a file in a row's Files table means re-reading that row's Evidence before it is built (each Task 0 runs the git log command).
**Authority:** owner-decisions row PLAN-1214A-FOLLOWUPS (docs/capstone-report/owner-decisions-2026-09-27.md:700). The owner's answer there, verbatim: **"A-Q2 backend inverted ranges", "B-Q2 rebuild stale cards", "B-Q3 previous = earlier only"**. The same row says "The owner says when to build; each needs its own plan first". L0 relayed on 2026-12-18 that the owner now asks for the three rows to be built. That instruction is not in owner-decisions yet (see Notes for L0, item 1), so this plan does not quote it.

> For agentic workers:
> - Opus orchestrates and reviews. Sonnet (effort high) implements test-first. Haiku (effort medium) runs tests only.
> - Python: the venv, as in `~/venvs/asclexis-311/bin/python -m pytest`, run from src/backend.
> - The CLAUDE.md and AGENT.md count lines are not edited (SLOT-RULE-2): report the measured count and the delta.
> - In a row section, only backticked paths are licensed. scripts/pr_licence_gate.py takes every backticked token without a space in the linked section as a licence token. So an excluded path is written in plain text, and a backtick goes only on a licensed path or on a command that contains a space. Keep it that way in any later edit to this file.
> - Mutations and probes are temporary: run them in a scratch worktree, in the foreground, and never commit them (recurring-failures modes 5 and 13).

## Summary

| Row | Section | Status | Product files | Est h | Owner question |
|---|---|---|---|---|---|
| INTERPRET-PREV-EARLIER | §A | READY | modules/interpret.py (the history query) | 1 | none |
| INTERPRET-STALE-CARDS | §B | READY, builds after §A merges | modules/interpret.py (the stale-card check) | 3 | none |
| RANGE-ORDER-BACKEND | §C | READY after §B merges (owner answered Q1, Q2 on 2026-12-19) | api/observations.py, api/documents.py, modules/interpret.py, modules/recommend.py, api/assistant.py (under the recommended option) | 4 | answered: Q1 option 1, Q2 yes |

## Parallelism and build order

- **All three rows edit modules/interpret.py.** RUNBOOK §4 check 5 (no shared file with an open non-draft PR) makes them sequential. None can build in parallel with another.
- **Order: §A, then §B, then §C.**
  - §A changes the history query. §B moves that query into a helper that the stale-card check also calls, so §B must start from a main that has §A.
  - §B's test HC-ISC-010 needs §A's rule (a card that calls a newer value "previous" is stale only once the query is earlier-only).
  - §C touches other hunks of modules/interpret.py (the range sentence, the severity check). It waits for the owner anyway. If it is answered early, it still builds after §B merges.
- **Shared docs file:** docs/agentic/recurring-failures.md (always licensed). §C adds one instance at the end of §9. Open PR #799 also edits that file and the queue.
- **Open PRs at 3c7fc6f2** (REST file scan, 2026-12-18): #799 (BATCH-1218D, docs) edits the queue and recurring-failures.md. Draft #264 edits api/interpretations.py and api/assistant.py; §C edits one hunk of api/assistant.py, so §C's Task 0 re-reads that draft's diff. No other open PR touches a file in these three rows.

## Licence check (used by every Task 0)

Run this from the repo root with the row id as the argument:

```
python3 -c "import sys,subprocess; sys.path.insert(0,'scripts'); import pr_licence_gate as g; q,qp,_=g.load_live('.','origin/main'); r={x['i']:x for x in g.parse(q)}[sys.argv[1]]; t={e for raw in g.licence_tokens(r,qp,lambda p: g._show('.','origin/main',p)) for e in g.expand(raw)}; fs=subprocess.run(['git','ls-files'],capture_output=True,text=True).stdout.split(); print(len(r['c']), sorted(f for f in fs if any(g.matches(f,x) for x in t)))" ROW-ID
```

- The count must be 10 (recurring-failures mode 24).
- The list must equal the row's Files table, minus any new file that is not tracked yet.

---

## A. INTERPRET-PREV-EARLIER

**Owner decision:** "B-Q3 previous = earlier only" (docs/capstone-report/owner-decisions-2026-09-27.md:700, row PLAN-1214A-FOLLOWUPS). The question it answers: "'previous result' can be a newer value" (same line).

### A1. Goal and scope

**Goal:** the interpretation card's "previous result" is the newest verified result collected before the card's own result, never a newer one.

**Does license**
- One change to the history query in _assemble_context: only rows whose collected_at is before the current row's collected_at.
- An undated current row has no earlier result, so it reads no history. This needs an explicit guard: a comparison against None raises in SQLAlchemy (planner probe, §A2).
- A new HTTP test file.

**Does NOT license**
- Any ask-first file. modules/interpret_safety.py is imported, not changed.
- api/interpretations.py, any route, any audit row, any frontend file.
- A Python filter after the fetch. It would run after LIMIT 5 and lose the earlier value (HC-IPE-004).
- Rebuilding cards already stored (that is §B).
- New wording. The three trend sentences stay as they are.
- The fakes in test_interpret_history_units.py. They ignore the WHERE clause, so they stay green and are not evidence.
- The panel-member read (interpret.py:1765-1772) and the verified-only condition from INTERPRET-PREV-VERIFIED, which stays.

### A2. Evidence (read at 3c7fc6f2)

| Fact | path:line |
|---|---|
| History query: same profile, same analyte, value not null, other id, verified, newest 5. No date condition | src/backend/modules/interpret.py:847-857 |
| The trend and the sentence use historical_values[0], the newest row the query returned | interpret.py:907-917, :1020-1036 |
| The stored context holds prev_value and prev_date | interpret.py:1184-1202 |
| collected_at is nullable | src/backend/models/observation.py:75 |
| A history row with no date is already dropped in Python | interpret.py:872-873, :895-898 |
| HC-INTERP-001..005 use a fake whose execute ignores the statement | src/backend/tests/test_interpret_history_units.py:42-47 |
| HTTP prior art for this query: real aiosqlite DBs, route_client | src/backend/tests/test_interpret_prev_verified.py:50-98 |
| Other "trend" readers take the latest reading as the current one, so they cannot call a newer value "previous": rag.py:452 onward (newest first from the latest), api/assistant.py:1886-1908 (one row, no history sentence) | read, not changed |

**Planner probe on main** (real aiosqlite DBs, route_client, POST /interpretations/observations/{id}/interpret; not committed):
- January 100 mg/dL and March 120 mg/dL, both verified. The January card says "This has decreased from your previous result of 120 mg/dL." Its context has prev_date 2026-03-01T09:00:00.
- A current row with no date and a dated March row: the context has prev_value 120.0.
- Two rows with the same timestamp: each calls the other "previous" (prev_value 130.0 on the 120 card).

**RED on main** for the seven tests of §A4, written as a scratch file: `6 failed, 1 passed in 1.78s` (HC-IPE-002, the control, passes).

**The change tried in a scratch worktree** (never committed):
- With only the SQL condition added: HC-IPE-005 fails with sqlalchemy.exc.ArgumentError. So the None guard is required.
- With the condition and the guard: `7 passed in 1.52s`.
- The 14-file focused set of §A6 command 2: `1452 passed` on main and `1452 passed` with the change.

### A3. Files licence

| Path | new/edit | Why | ~Lines |
|---|---|---|---|
| `src/backend/modules/interpret.py` | edit | the history query in _assemble_context: one date condition and the None guard | +15 / -11 (the query moves under the guard) |
| `src/backend/tests/test_interpret_prev_earlier.py` | new | HC-IPE-001..007 over HTTP | 170 |
| `docs/agentic/recurring-failures.md` | edit (always licensed) | only if the build finds a new instance | 0-3 |

**Ask-first files:** none. No migration. No audit change.

### A4. Tests to write first (`src/backend/tests/test_interpret_prev_earlier.py`, all over HTTP)

Prefix HC-IPE is free (`git grep -l -E "HC-IPE-" origin/main` prints nothing). Setup is copied, not imported, from test_interpret_prev_verified.py:50-98: in-memory aiosqlite engines for ProfileDatabaseBase and Base, the knowledge-loader cache cleared, get_profile_db_session overridden, route_client from tests/support/routes.py, analyte ldl_cholesterol, mg/dL, no range, no KB row, profile-a. Every row is verified unless the test says otherwise.

| ID | Assertion | On main |
|---|---|---|
| HC-IPE-001 | January 100, March 120, and one undated 777. POST interpret on January returns 201. No "previous result", no "120" and no "777" in the text. Context equals the no-history shape | RED: quotes 120 |
| HC-IPE-002 | Control. POST interpret on March: the text has "This has increased from your previous result of 100 mg/dL." and prev_date is 2026-01-01T09:00:00 | GREEN pin |
| HC-IPE-003 | January 100, February 110, March 120. The February card quotes 100, historical_count is 1 | RED: quotes 120, count 2 |
| HC-IPE-004 | One older row (100, 2025-01-01), current (110, 2025-02-01), five newer rows 901 to 905. The card quotes 100. None of 901 to 905 is in the text or in json.dumps(context). historical_count is 1 | RED: quotes 905. Also RED with a Python filter after LIMIT 5 |
| HC-IPE-005 | Current row with collected_at None, one dated row. 201, no "previous result", no-history context | RED: quotes 120 |
| HC-IPE-006 | Two rows with the same timestamp. Neither card has "previous result" | RED: quotes 130 |
| HC-IPE-007 | POST /interpretations/batch with the January id returns 200 and lists it as successful. GET the stored card: no "previous result", no-history context | RED |

What these tests cannot see: a card stored before the fix (§B), and the frontend's cached copy.

### A5. Tasks

- [ ] **Task 0, gates.**
  - The row is READY with the §A9 cells. The licence check prints 10 and exactly docs/agentic/recurring-failures.md and src/backend/modules/interpret.py.
  - `git log --since=2026-12-18 --oneline origin/main -- src/backend/modules/interpret.py src/backend/tests/test_interpret_prev_verified.py` prints nothing. If it prints a commit, re-read §A2.
  - Baseline: `cd src/backend && HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest --collect-only -q -p no:cacheprovider | tail -1`, and §A6 command 2 without the new file (1452 passed at 3c7fc6f2).
- [ ] **Task 1, RED.** Write HC-IPE-001..007. Run §A6 command 1 and paste the output: six fail, HC-IPE-002 passes.
- [ ] **Task 2, GREEN.** Add the condition and the guard. Run §A6 commands 1 and 2 and paste the summary lines.
- [ ] **Task 3, guards.** Mutations in a scratch worktree, each pasted RED:
  - (a) remove the date condition: 001, 003, 004, 006, 007 fail;
  - (b) move the date filter into Python after the fetch: 004 fails;
  - (c) remove the None guard: 005 errors;
  - (d) change the comparison to "at or before": 006 fails;
  - (e) remove the verified condition: HC-IPV-001, 003 and 004 fail (INTERPRET-PREV-VERIFIED still holds).
  - Statement list (mode 9): list every select(Observation ...) in modules/interpret.py on the final head and say which carry the date condition. Expected: only the history query.
- [ ] **Task 4, PR.** Title names INTERPRET-PREV-EARLIER. Body: each command with its real summary line, the collected count and delta, and the intended changes of §A7 items 1 and 2.

### A6. Acceptance commands (from src/backend)

1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_interpret_prev_earlier.py -q -p no:cacheprovider` → 7 passed.
2. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_interpret_prev_earlier.py tests/test_interpret_prev_verified.py tests/test_interpret_history_units.py tests/test_no_range_wording.py tests/test_interpret_regenerate.py tests/test_interpret_safety_enforce.py tests/test_interpret_withhold_msg.py tests/test_value_range_compare.py tests/test_safety_mode_verified.py tests/test_safe_interp_grounded.py tests/test_verified_only_consumers.py tests/test_panel_canonical_names.py tests/test_crit_default_kb_limits.py tests/test_kb_canonical_names.py tests/test_denial_interpretations.py -q -p no:cacheprovider` → the Task 0 base (1452 at 3c7fc6f2) plus 7.
3. The collected count equals the base plus 7.
4. `~/venvs/asclexis-311/bin/python -c "from main import app"` succeeds.
5. `~/venvs/asclexis-311/bin/ruff check modules/interpret.py tests/test_interpret_prev_earlier.py` is clean.
6. `git diff --stat origin/main...HEAD -- src/backend/modules/interpret_safety.py src/backend/modules/faithfulness.py src/backend/modules/verifier_agent.py src/backend/modules/redaction.py src/backend/api src/backend/migrations src/frontend` prints nothing.
7. `python3 scripts/pr_licence_gate.py --title "<PR title>" --base origin/main --head HEAD --ref origin/main` reports no FAIL.
8. CI on the final head: Backend Tests SUCCESS, zero failing checks.

### A7. What could go wrong

1. **Intended change: an undated result gets no comparison.** Today it is compared with the newest dated result (probe). Nothing says an undated result came later, so the card says nothing. The PR body states this.
2. **Intended change: a same-timestamp result is not "previous".** Two reports of one day that store the same time no longer quote each other. "Earlier only" is read strictly.
3. **Mode 1 (a green suite that could not have failed).** HC-INTERP-001..005 pass with or without the condition. The HTTP tests and mutations (a) to (d) are the guard.
4. **Mode 7 (SQL three-valued logic).** The current row's date can be NULL, and a history row's date can be NULL. HC-IPE-005 covers the first and the undated 777 row in HC-IPE-001 covers the second.
5. **LIMIT interplay.** The condition must run in SQL before LIMIT 5 (HC-IPE-004, mutation b).
6. **Stored cards keep the old sentence** until §B merges or the card is regenerated. This row covers new and regenerated cards only.
7. **Mode 19 (the plan is older than the code).** Task 0's git log check.

### A8. Owner gates and merge gate

- **Owner gate:** the answer quoted above. Not ask-first, no migration, no dependency, no frontend change, no Windows check.
- **Merge gate:** Opus safety review (lens: no reader calls a newer or an unverified value "previous", and no test passes without the condition), VERDICT: APPROVE at the pinned head, CI green with zero failing checks. The merge follows the auto-merge policy; in cloud sessions it follows MERGE-PATH-CLOUD-Q.

### A9. Queue-row cells

- **depends_on:** PR #762 merged (INTERPRET-PREV-VERIFIED, done; same query)
- **ask-first:** none
- **files:** the three paths of §A3, with a link to this section (anchor a-interpret-prev-earlier)
- **est h:** 1
- **status:** READY

---

## B. INTERPRET-STALE-CARDS

**Owner decision:** "B-Q2 rebuild stale cards" (docs/capstone-report/owner-decisions-2026-09-27.md:700, row PLAN-1214A-FOLLOWUPS). The question it answers: "saved cards still quote unverified earlier values until regenerated" (same line). The plan question behind it (docs/plans/2026-12-14-batch-1214a-plan.md:1030-1036) told the owner what the answer means: "the stale-card check would change, and a GET could then delete and rebuild a card."

### B1. Goal and scope

**Goal:** a saved template card that quotes an earlier result is rebuilt on read when that earlier result is no longer what the history query gives today (it was un-verified with Undo, edited, or the card was made before INTERPRET-PREV-VERIFIED or §A).

**Does license**
- **One read for the card and its check.** The history block of _assemble_context (the query, the unit handling and the trend, interpret.py:847-917 at this base, as §A leaves it) moves unchanged into one helper method. _assemble_context calls it. This is the pattern _panel_members already uses (interpret.py:1752-1773: "the route's check cannot drift from the read it guards").
- **One new check**, called from _saved_card_is_stale right after its template-only guard (interpret.py:676-677):
  - read the card's stored context (context_json);
  - if it holds no prev_value, the card quotes nothing: not stale by this check;
  - otherwise run the helper for the observation and compare (prev_value, prev_date) with the stored pair. Different, or no history today, means stale.
- **_saved_card_is_stale gains a profile_db parameter.** Its two callers pass it: interpret_observation (interpret.py:300) and saved_card_needs_rebuild (interpret.py:1749). Both already hold profile_db. No test calls _saved_card_is_stale directly (grep of src/backend/tests at this base: no hit).
- A new HTTP test file.

**Why the stored context and not the sentence:** the card and its context are written together from one context object (interpret.py:366-367 builds the context JSON from the same context object the text came from; :1184-1202). After a rebuild the stored pair equals the helper's answer by construction, so a rebuilt card is never stale again. Reading the sentence instead could loop if a knowledge-base text ever held the same words.

**Does NOT license**
- Any ask-first file. modules/interpret_safety.py is imported, not changed.
- **api/interpretations.py.** Every route already asks saved_card_needs_rebuild before the read and writes the started and completed audit rows around a rebuild (:501, :573, :814, :1092). They pick up the new check with no edit. The GET docstring (:765-768) still names only VALUE-RANGE-COMPARE; that sentence is fixed in a later docs pass, not here (Notes for L0, item 3).
- Any change to which audit rows are written, their order or their fields. A rebuilding read writes the same pair it writes today.
- Rebuilding a card that quotes nothing because a comparison is now possible (the earlier result was verified after the card was made). The owner's words cover cards that quote. HC-ISC-007 pins this.
- Model-written cards. The existing guard leaves them alone, and the model prompt has no history fields (interpret.py:63-80).
- GET /interpretations/recent (api/interpretations.py:969-1003). It serves stored rows with no stale check today, for the range check too. No page calls it (grep of src/frontend/src outside tests: only its own definition in services/interpretations.ts:163).
- Any frontend change (see §B7 item 6).
- A migration. Nothing is added to the schema.

### B2. Evidence (read at 3c7fc6f2)

| Fact | path:line |
|---|---|
| The stale check today: template cards only; the unit check; then the range-sentence check. It reads no history and takes no profile_db | src/backend/modules/interpret.py:657-771 |
| The cached return asks the stale check, then takes the force path | interpret.py:291-306 |
| saved_card_needs_rebuild: "Same check the module makes at its cached return" | interpret.py:1733-1749 |
| A rebuild deletes the saved card and adds the new one in one commit | interpret.py:405-415 |
| A withheld rebuild saves and deletes nothing | interpret.py:351-364 |
| GET: strict-mode refusal first (:791-793), then the stale check and the audited rebuild (:814-837), then the view row (:843-846) | src/backend/api/interpretations.py |
| The API returns the stored context to the client, so a stored prev_value is also exposed there | api/interpretations.py:218-223 |
| Undo clears user_verified and verified_at and bumps version; nothing else | src/backend/api/observations.py:676-734 |
| Audit-pair prior art for a rebuilding read | src/backend/tests/test_value_range_compare.py:1869-1900 (HC-VRC-026) |
| No-rewrite-loop prior art | test_value_range_compare.py:1941-1960 onward (HC-VRC-027) |
| The frontend holds a fetched card for five minutes, and Undo does not invalidate the card query | src/frontend/src/App.tsx:94; src/frontend/src/services/observations.ts:107-123; services/interpretations.ts:93-100 |

**Planner probe on main** (real DBs, route_client, the real Undo route):
- Current 120 (March, verified), earlier 250 (January, verified). POST interpret: the card says "This has decreased from your previous result of 250 mg/dL."
- POST /observations/{earlier}/unverify returns 200.
- GET the card: 200, the same text with 250, and context prev_value 250.0. A POST interpret without force also returns the card with 250.

**RED on main** for six of the §B4 tests, written as a scratch file: `4 failed, 2 passed in 1.87s` (the two pins pass).

**The change tried in a scratch worktree** on top of §A's change (never committed): the same six tests `6 passed`; with §A's seven, `13 passed in 2.41s`; the 14-file focused set `1452 passed` (same as main); ruff clean. The diff of modules/interpret.py for §A and §B together was 60 insertions and 24 deletions.

### B3. Files licence

| Path | new/edit | Why | ~Lines |
|---|---|---|---|
| `src/backend/modules/interpret.py` | edit | the history block becomes one helper; one new check; one parameter and its two call sites | +45 / -13 |
| `src/backend/tests/test_interpret_stale_cards.py` | new | HC-ISC-001..012 over HTTP | 330 |
| `docs/agentic/recurring-failures.md` | edit (always licensed) | only if the build finds a new instance | 0-3 |

**Ask-first files:** none. No migration. Audit semantics unchanged (see §B8).

### B4. Tests to write first (`src/backend/tests/test_interpret_stale_cards.py`, all over HTTP)

Prefix HC-ISC is free (`git grep -l -E "HC-ISC-" origin/main` prints nothing). Setup as §A4, plus a real master DB so the audit rows can be read (as test_value_range_compare.py:1869-1875 does), and a Document row for the earlier observation so the Undo route can run. A model that raises if called guards every read (the rdbs fixture pattern, test_value_range_compare.py:1284-1292).

| ID | Assertion | On main |
|---|---|---|
| HC-ISC-001 | Build a card that quotes 250. Undo the earlier result through POST /observations/{id}/unverify. GET the card: 200, no "250", no "previous result", no-history context, a new card id, and the stored row holds no "250" | RED: still quotes 250 |
| HC-ISC-002 | Same start. Edit the earlier value to 200 through POST /observations/{id}/verify. GET: the card quotes 200, and "250" is in neither the text nor the context | RED |
| HC-ISC-003 | Legacy card: seed a template card (model_id and model_tier as the module writes them) whose text and context quote an unverified 250. GET: rebuilt, no "250" anywhere | RED |
| HC-ISC-004 | Two verified earlier results (250 in January, 180 in 2025). Undo the January one. GET: the card quotes 180 | RED |
| HC-ISC-005 | Audit rows of the rebuilding GET, in order: interpretation.generate started, interpretation.generate completed, interpretation.view. The started row names the observation. No value, analyte or sentence in any row | RED: only the view row |
| HC-ISC-006 | No rewrite loop. After the rebuild of 001, a second GET returns the same card id and writes only a view row. Run it for the three trend directions and for a card with no history | RED for the rebuild; pins the second read |
| HC-ISC-007 | Pin. A card built with no comparison stays as stored after the earlier result is verified: same id, only a view row | GREEN pin |
| HC-ISC-008 | Pin. A card in agreement (earlier result still verified, unchanged) is served as stored: same id, only a view row, no write | GREEN pin |
| HC-ISC-009 | Pin. A model-written card (another model_id) with a stale stored context is served as stored, and the model is never called | GREEN pin |
| HC-ISC-010 | Needs §A. A legacy card for the January result whose text and context call the March value "previous" is rebuilt on GET with no comparison | RED |
| HC-ISC-011 | Every rebuilding route. After an Undo: POST interpret without force, POST interpret-grounded, POST batch and POST panel (a member card) each replace the card and write the started and completed pair, as HC-VRC-028 and HC-VRC-029 check for the range rebuild | RED |
| HC-ISC-012 | Pins. Strict safety mode with an unverified current row still refuses before any rebuild. A card whose stored context is not valid JSON, or is null, is served as stored. A rebuild the safety check withholds keeps the old row and serves none of its text (the HC-VRC-024 pattern) | GREEN pins; the withheld case is RED until the check exists |

What these tests cannot see: the frontend's cached copy of a card (§B7 item 6), and GET /recent.

### B5. Tasks

- [ ] **Task 0, gates.**
  - §A's PR is merged: `gh pr list --state merged --limit 200 --json number,title --jq '.[] | select(.title | endswith("(INTERPRET-PREV-EARLIER)")) | .number'` prints a number, and the date condition is in the history query on origin/main.
  - The row is READY with the §B9 cells. The licence check prints 10 and exactly docs/agentic/recurring-failures.md and src/backend/modules/interpret.py.
  - `git log --since=2026-12-18 --oneline origin/main -- src/backend/modules/interpret.py src/backend/api/interpretations.py` shows only §A's commits. Anything else: re-read §B2.
  - Symbol grep: `git grep -n "_saved_card_is_stale" origin/main -- src` shows the definition and the two call sites only.
  - Baseline: the collected count, and §B6 command 2 without the new file.
- [ ] **Task 1, RED.** Write HC-ISC-001..012. Run §B6 command 1 and paste the output. The pins pass; the rest fail for the reason in the table.
- [ ] **Task 2, the helper.** Move the history block into the helper with no other change. Run §B6 command 2: the count is unchanged and HC-INTERP-001..005, HC-IPV-001..005 and HC-IPE-001..007 pass. Commit.
- [ ] **Task 3, GREEN.** Add the check, the parameter and the two call sites. Run §B6 commands 1 and 2.
- [ ] **Task 4, guards.** Mutations in a scratch worktree, each pasted RED:
  - (a) remove the new check: 001 to 006, 010 and 011 fail;
  - (b) compare prev_value only: build a case where the date differs and the value is the same, and show it fails (add it to 004 if it is not there);
  - (c) treat a card with no prev_value as stale when history exists: 007 fails;
  - (d) drop the template-only guard above the check: 009 fails;
  - (e) pass no profile_db at one of the two call sites: a test of that route fails (POST for interpret_observation, GET for saved_card_needs_rebuild).
  - Class check (mode 9): list every route that serves a stored card and say whether it asks the stale check. Expected: the five routes of HC-ISC-011 and the GET do; GET /recent does not (§B1).
- [ ] **Task 5, PR.** Title names INTERPRET-STALE-CARDS. Body: each command with its real summary line, the collected count and delta, and the known limits of §B7.

### B6. Acceptance commands (from src/backend)

1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_interpret_stale_cards.py -q -p no:cacheprovider` → all pass.
2. The §A6 command 2 file list plus tests/test_interpret_stale_cards.py → the Task 0 base plus the new tests.
3. The collected count equals the base plus the new tests.
4. `~/venvs/asclexis-311/bin/python -c "from main import app"` succeeds.
5. `~/venvs/asclexis-311/bin/ruff check modules/interpret.py tests/test_interpret_stale_cards.py` is clean.
6. `git diff --stat origin/main...HEAD -- src/backend/modules/interpret_safety.py src/backend/modules/faithfulness.py src/backend/modules/verifier_agent.py src/backend/modules/redaction.py src/backend/api src/backend/core src/backend/migrations src/frontend` prints nothing.
7. `python3 scripts/pr_licence_gate.py --title "<PR title>" --base origin/main --head HEAD --ref origin/main` reports no FAIL.
8. CI on the final head: Backend Tests SUCCESS, zero failing checks.

### B7. What could go wrong

1. **A read that now writes more often.** A GET deletes and rebuilds a card whenever the quoted earlier result changed. The owner chose this (the plan question said so). Each rebuild is bracketed by the existing started and completed audit rows and fails closed if the audit write fails.
2. **Rewrite loop (the VALUE-RANGE-COMPARE lesson, HC-VRC-027).** A check that stays true after its own rebuild rewrites the card on every read. The stored pair equals the helper's answer after a rebuild by construction; HC-ISC-006 proves it over HTTP with a second read (mode 17: a fixture that answers every call the same way hides the second event).
3. **A withheld rebuild.** If the safety check withholds the rebuilt card, the old row stays, its text is not served, and the GET fails as it does today for the range rebuild (api/interpretations.py:825-831). The rebuilt text is the same template minus one sentence, so this is not expected; HC-ISC-012 pins the behaviour.
4. **Mode 2 (the fix that creates the next bug one layer over).** The check and the card must use one history read. If they drift, a card is rebuilt forever or never. The helper is the single read; mutation (e) and HC-ISC-006 guard it.
5. **Mode 9 (one site, not the class).** GET /recent serves stored cards with no check. It has no page today. Listed as a known limit, not fixed here.
6. **The page can still show the old card for up to five minutes after an Undo.** The card query is cached (App.tsx:94) and Undo does not invalidate it (services/observations.ts:107-123). This row is backend-only: "rebuilt on read" is true as soon as the page reads again. A frontend follow-up is parked (Notes for L0, item 4).
7. **Cost of a read.** A GET of a card that quotes an earlier result runs one more query. A card that quotes nothing runs none.
8. **Mode 1.** A test that seeds a stale card by hand proves less than one that makes it stale through the real Undo and verify routes; 001, 002 and 004 use the real routes, and 003 and 010 cover cards the current code can no longer produce.

### B8. Ask-first check, owner gates and merge gate

- **Ask-first files:** none touched.
- **Migration:** none.
- **Audit logging semantics:** unchanged. No audit call is added, removed or reordered, and api/interpretations.py is not edited. What changes is how often an existing audited event (a rebuilding read) happens. The owner was told a GET could delete and rebuild a card when answering B-Q2, so no new owner question is raised. If the Opus reviewer reads this as a change in audit semantics, the row stops and L0 asks the owner.
- **Merge gate:** Opus safety review (lens: D4, no stored card keeps quoting a value the patient un-verified; no rewrite loop; audit pair on every rebuilding route), VERDICT: APPROVE at the pinned head, CI green with zero failing checks. The merge follows the auto-merge policy; in cloud sessions it follows MERGE-PATH-CLOUD-Q.

### B9. Queue-row cells

- **depends_on:** PR #762 merged (INTERPRET-PREV-VERIFIED, done); INTERPRET-PREV-EARLIER merged (same query, and HC-ISC-010 needs its rule)
- **ask-first:** none
- **files:** the three paths of §B3, with a link to this section (anchor b-interpret-stale-cards)
- **est h:** 3
- **status:** READY (builds after INTERPRET-PREV-EARLIER merges)

---

## C. RANGE-ORDER-BACKEND

**Owner decision:** "A-Q2 backend inverted ranges" (docs/capstone-report/owner-decisions-2026-09-27.md:700, row PLAN-1214A-FOLLOWUPS). The question it answers: "backend reads legacy inverted ranges raw" (same line). The same row says: "RANGE-ORDER-BACKEND reads stored lab data". The queue row adds that which fix "needs an Opus plan and the owner's call first because it touches stored lab data". **The owner chose option 1 on 2026-12-19 (RANGE-ORDER-BACKEND-Q1 "Order when read (Recommended)") and answered Q2 "Yes, in this row (Recommended)"; see owner-decisions.**

Earlier owner answers on inverted ranges, quoted from owner-decisions:
- RANGE-ORDER-STORE (:555), for new rows at extraction and import: "Swap the bounds; keep the printed text (Recommended)".
- RANGE-ORDER-STORE-VERIFY (:556), for a pair the patient types on /verify: "Reject 400 (Recommended)".
- INVERTED-RANGE (:657), for the chart, where two reports each gave one bound: "Follow-up row (Recommended)", with the option text "Treat an inverted range as no range (no band, no range words). Conservative; avoids a misleading mark."

### C1. Goal and scope

**Goal:** no backend reader states a side (above, below, within) or writes a flag from a stored reference pair whose low is above its high.

The three ways to get there are the owner question (§C7). The rest of this section plans **option 1, order the pair when it is read**, which the planner recommends on measured evidence (§C2). If the owner picks another option, §C3 to §C6 are re-planned before the row is READY.

**Does license (option 1)**
- One small pure helper next to observation_range_status that returns the pair in low-to-high order. Nothing is written to the stored row.
- The readers that state a side or write a flag read the pair through it (the Files table lists each site).
- One existing test parameter flips (HC-VRC-001, the inverted case).

**Does NOT license**
- Any write to stored ref_low or ref_high. Stored rows keep 99/70; ref_range_text keeps the printed text.
- A migration or a repair of legacy rows (option 2).
- Any ask-first file.
- The API responses that pass the stored pair through (ObservationResponse, TrendPoint, the medications and pinboards payloads). The frontend has its own guard (RANGE-ORDER-SINGLE, #761).
- The full-fidelity exports GET /export/csv and GET /export/json (owner decision D3), the FHIR export and the doctor summary's printed range text. They print what is stored.
- The chart's combined pair, where two rows each give one bound (api/observations.py:885-899). Those are two reports, not one misprinted range, and the frontend reads that pair as no range (INVERTED-RANGE).
- The print-only context lines in modules/rag.py (:428-430) and api/assistant.py (:1895-1896). They print the stored pair and state no side.

### C2. Evidence (read at 3c7fc6f2)

| Fact | path:line |
|---|---|
| New rows are stored ordered since #558: extraction and both import sites | src/backend/modules/extract.py:55-68; src/backend/modules/import_structured.py:74-85 |
| The shared range helper compares the raw pair, low first | src/backend/api/observations.py:87-122 (the comparison at :102-109) |
| /verify rejects an inverted pair only when both bounds are in the request | api/observations.py:510-518 |
| /verify writes each bound on its own | api/observations.py:577-583 |
| A plain Verify recalculates the flag from the raw pair | api/observations.py:612-637 |
| Verify all does the same | src/backend/api/documents.py:1336-1357 |
| The card prints the raw pair and words a side from the helper | src/backend/modules/interpret.py:964-968, :976-981 |
| The severity check compares the raw pair | interpret.py:1142-1154 |
| The recommendation class compares the raw pair, passed in at interpret.py:921-927 | src/backend/modules/recommend.py:247-252 |
| The assistant's own-result block derives HIGH or LOW from the raw pair, high first | src/backend/api/assistant.py:1904-1908 |
| A test pins the raw inverted read | src/backend/tests/test_value_range_compare.py:321 ("inverted range: low is checked first, as Verify does"); :1123 is the parity case |

**Planner probe on main** (real DBs, route_client; a legacy row is seeded as #558's predecessor stored it: ref_low 99, ref_high 70, ref_range_text "99-70", no flag, is_abnormal true, unverified):

| Value | Card on main | Plain Verify then stores |
|---|---|---|
| 50 | "The reference range is 99.0-70.0 mg/dL. This value is below the reference range." (abnormal_low) | flag L, is_abnormal true |
| 85 | "The reference range is 99.0-70.0 mg/dL. This value is below the reference range." (borderline_low) | flag L, is_abnormal true |
| 300 | "The reference range is 99.0-70.0 mg/dL. This value is above the reference range." (abnormal_high) | flag H, is_abnormal true |

So on main the in-range 85 is called low, and Verify writes that as a flag on a row the patient just confirmed.

**A second finding from the same probe: inverted pairs are not only legacy.** POST /observations/{id}/verify with only ref_low 120 on a row stored 70/99 returns 200 and stores ref_low 120, ref_high 99, flag L, is_abnormal true, user_verified true. The reject at :510-518 does not fire, because only one bound was sent. This is owner question Q2.

**The two read rules, tried in a scratch worktree** (never committed) at the helper, the Verify recalculation, the card's range sentence and the severity check:

| Value | Option 1, ordered at read | Option 3, read as no range |
|---|---|---|
| 50 before Verify | "The reference range is 70.0-99.0 mg/dL. This value is below the reference range." | "Reference range: 99-70. This value is outside the normal reference range." |
| 50 after Verify | the same; stored flag L | "Reference range: 99-70. This value is within the normal reference range."; stored flag none, is_abnormal false |
| 85 before Verify | "... 70.0-99.0 mg/dL. This value is within the normal reference range." | "... outside the normal reference range." |
| 85 after Verify | the same; stored flag none, is_abnormal false | "... within the normal reference range." |
| 300 before Verify | "... 70.0-99.0 mg/dL. This value is above the reference range." | "... outside the normal reference range." |
| 300 after Verify | the same; stored flag H | "... within the normal reference range."; stored flag none, is_abnormal false; no longer listed by abnormal_only |

- **Option 3 as prototyped turns a 300 against a printed 99-70 into "within the normal reference range" once the patient presses Verify**, and erases its abnormal mark. That is the unsafe direction. Fixing it inside option 3 would need new card wording and a rule for the stored is_abnormal, which nobody has specified.
- **Option 1 gives the right side for all three values**, and it is the rule the owner already chose for new rows (RANGE-ORDER-STORE).
- Existing tests under the option 1 prototype: the 56 backend test files that mention ref_low, the helper, the severity check or the Verify-all recalculation, plus test_interpret_prev_verified.py and test_interpret_regenerate.py, gave `1 failed, 2813 passed in 174.43s`. The one failure is the pinned parameter at test_value_range_compare.py:321.

### C3. Files licence (option 1)

| Path | new/edit | Site | ~Lines |
|---|---|---|---|
| `src/backend/api/observations.py` | edit | the new helper beside observation_range_status; the comparison at :102-109; the Verify recalculation at :620-631. If Q2 is answered yes: one check after :518 | 20 |
| `src/backend/api/documents.py` | edit | _plain_verify_recalc at :1349-1352 (kept in step with the single Verify; HC-VAR-001 pins the parity) | 4 |
| `src/backend/modules/interpret.py` | edit | the range sentence at :964-968; the severity check at :1142-1154; the model prompt's bounds at :1311-1312 | 10 |
| `src/backend/modules/recommend.py` | edit | _classify_condition at :247-252 | 3 |
| `src/backend/api/assistant.py` | edit | the HIGH or LOW label at :1904-1908 | 3 |
| `src/backend/modules/agent/nodes/draft.py` | edit | `_range_sentences` (:137-182 at 4dc34804): the printed-range line at :165 only, so the agent prints an inverted stored pair low-to-high, the same as the card. Owner RANGE-ORDER-BACKEND-Q3 (2026-12-19) | 3 |
| `src/backend/tests/test_range_order_backend.py` | new | HC-ROB-001..013 | 360 |
| `src/backend/tests/test_value_range_compare.py` | edit | line 321 only: the expected word for the inverted case and its comment. Line 1123's comment may be reworded; no assertion is removed | 2 |
| `docs/agentic/recurring-failures.md` | edit (always licensed) | one mode 9 instance at the end of §9 (ordered at the store, not at the readers or the one-bound edit) | 4 |

**Ask-first files:** none under option 1 or 3. Option 2 adds a migration (§C7).

### C4. Tests to write first (option 1; `src/backend/tests/test_range_order_backend.py`)

Prefix HC-ROB is free (`git grep -l -E "HC-ROB-" origin/main` prints nothing). Route tests use route_client with real aiosqlite DBs. The legacy row is seeded directly (99/70, text "99-70", no flag, is_abnormal true), because no route can store it with both bounds. The "On main" column is measured by the probe for 001 to 004 and 006; for 005, 007, 008, 009 and 011 it is from reading the code and Task 1 confirms it.

| ID | Assertion | On main |
|---|---|---|
| HC-ROB-001 | Helper truth table for the pair 99/70: 50 is below, 70 and 85 and 99 are within, 300 is above; a printed H at 85 disagrees; a printed N at 85 is within. One-sided and ordered pairs and equal bounds are unchanged (pins) | RED: 85 is below |
| HC-ROB-002 | POST interpret for 85: the text has "The reference range is 70.0-99.0 mg/dL." and the within sentence; no "99.0-70.0"; severity normal | RED (probe text above) |
| HC-ROB-003 | POST interpret for 50 and 300: below and above with the ordered range text, severities abnormal_low and abnormal_high | RED on the range text; the side is a pin |
| HC-ROB-004 | Plain Verify of the 85 row over HTTP: stored flag none, is_abnormal false, user_verified true; stored ref_low 99 and ref_high 70 unchanged; the audit row's changed fields name is_abnormal and no bound | RED: stores flag L |
| HC-ROB-005 | Verify all (POST /documents/{id}/verify) on the same row gives the same stored flag and is_abnormal as HC-ROB-004 | RED |
| HC-ROB-006 | GET /observations/?abnormal_only=true lists the 300 row and not the 85 row | RED: lists 85 |
| HC-ROB-007 | The recommendation class for 85 against 99/70 is normal, and for 50 is low | RED: borderline_low for 85 |
| HC-ROB-008 | A saved template card for the 85 row that says "below" is rebuilt on GET and says within, with the started and completed audit pair (the VALUE-RANGE-COMPARE rebuild, reached through the helper); a second GET does not rebuild | RED: the card is not stale on main |
| HC-ROB-009 | GET /observations/trends/{analyte} for a row with a printed N at 85 against 99/70: flag_range_disagree is false. The point's ref_low and ref_high are still the stored 99 and 70 (pass-through pin) | RED: true |
| HC-ROB-010 | After every read above, the stored row still holds 99/70 and "99-70" (no silent write) | pin |
| HC-ROB-011 | The assistant's own-result block labels 85 against 99/70 with no HIGH or LOW mark and 300 with HIGH (the test reaches the block the way an existing assistant route test does; the builder names that test in Task 0, and stops if none goes through HTTP) | RED: HIGH for 85 (high is checked first there) |
| HC-ROB-012 | Only if Q2 is yes. A verify request that sends one bound and would leave the stored pair inverted returns 400 with the approved text "ref_low must not exceed ref_high", stores nothing and writes no audit row. Pins: a plain Verify of a legacy inverted row still returns 200; sending one bound that makes the pair ordered returns 200 | RED: 200 and 120/99 stored |
| HC-ROB-013 | Owner RANGE-ORDER-BACKEND-Q3. The agent's range sentences (modules/agent/nodes/draft.py `_range_sentences`) for an 85 against a stored 99/70 print "70.0-99.0" and the within sentence, and never print "99.0-70.0". Pins: an ordered stored pair prints unchanged | RED: "The reference range is 99.0-70.0" |

The flip: test_value_range_compare.py:321 expects "below" for (85, 100, 70) today and "within" after.

### C5. Tasks (option 1)

- [ ] **Task 0, gates.**
  - Q1 is answered in owner-decisions and names this option; the row is READY with cells that match. Q2's answer is quoted, or HC-ROB-012 and its check are left out.
  - §B's PR is merged. The licence check prints 10 and the tracked files of §C3.
  - `git log --since=2026-12-18 --oneline origin/main -- src/backend/api/observations.py src/backend/api/documents.py src/backend/modules/recommend.py src/backend/api/assistant.py` prints nothing, and for modules/interpret.py only the commits of §A and §B. Otherwise re-read §C2.
  - Draft #264: read its current diff of api/assistant.py. If it touches :1886-1910, stop and tell L0.
  - Reader list (mode 9), statement by statement: `git grep -n -E "ref_low|ref_high" origin/main -- src/backend/api src/backend/modules`. Every hit is either in §C3, or in the §C1 exclusions with its reason. A hit in neither list means stop and report.
  - Baseline: the collected count and §C6 command 2 without the new file.
- [ ] **Task 1, RED.** Write HC-ROB-001..011 (and 012 if licensed). Paste the output.
- [ ] **Task 2, GREEN.** Add the helper; route each §C3 site through it; flip the one parameter. Run §C6 commands 1 and 2.
- [ ] **Task 3, guards.** Mutations in a scratch worktree, each pasted RED: bypass the helper at each §C3 site in turn (one mutation per site); make the helper return no range for an inverted pair (002, 003 and 006 fail: this is option 3's unsafe case). Then re-run the Task 0 reader list on the final head.
- [ ] **Task 4, recurring-failures.** Add the mode 9 instance with the probe table.
- [ ] **Task 5, PR.** Title names RANGE-ORDER-BACKEND. Body: commands with real summary lines, count and delta, the known limits of §C8.

### C6. Acceptance commands (option 1, from src/backend)

1. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest tests/test_range_order_backend.py -q -p no:cacheprovider` → all pass.
2. `HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest $(git grep -l -E "ref_low|observation_range_status|_classify_severity|_plain_verify_recalc" -- "tests/test_*.py") -q -p no:cacheprovider` → the Task 0 base plus the new tests, zero failed (the planner's run of those 56 files plus two interpret files held 2814 tests at 3c7fc6f2; Task 0 re-measures).
3. The collected count equals the base plus the new tests.
4. `~/venvs/asclexis-311/bin/python -c "from main import app"` succeeds.
5. `~/venvs/asclexis-311/bin/ruff check api/observations.py api/documents.py api/assistant.py modules/interpret.py modules/recommend.py tests/test_range_order_backend.py` is clean.
6. `git diff --stat origin/main...HEAD -- src/backend/modules/interpret_safety.py src/backend/modules/faithfulness.py src/backend/modules/verifier_agent.py src/backend/modules/redaction.py src/backend/core src/backend/migrations src/backend/models src/frontend` prints nothing.
7. `python3 scripts/pr_licence_gate.py --title "<PR title>" --base origin/main --head HEAD --ref origin/main` reports no FAIL.
8. CI on the final head: Backend Tests SUCCESS, zero failing checks.

### C7. Owner questions (the row is blocked on Q1)

**RANGE-ORDER-BACKEND-Q1.** Some lab results stored before November have their reference range upside down (for example 99-70 instead of 70-99). The backend reads that pair as it is, so a normal 85 is called "below the range", and pressing Verify saves that as a low flag. How should the backend treat such a pair?

| Option | What it does | Cost and risk |
|---|---|---|
| **1. Order the pair when it is read (Recommended)** | The backend reads 99-70 as 70-99, the rule already chosen for new rows. Nothing stored is changed | About 4 hours, five backend files, no migration. Measured: 50, 85 and 300 all read correctly. A pair that is upside down because of a typing mistake (Q2) would also be read in order |
| 2. Repair the stored rows once | A one-time data migration swaps the bounds in every vault when it is opened | A migration on patient data: it needs your sign-off and a human merge, it cannot be undone row by row, and it must decide what happens to rows already verified and to their stored flags. A restored old backup brings the rows back, so the readers would still need option 1 or 3 |
| 3. Read the pair as no range | The backend ignores an upside-down pair, as the frontend pages do | Measured in a prototype: after Verify, a 300 against a printed 99-70 reads "within the normal reference range" and loses its abnormal mark. Making this safe needs new card wording that is not written yet |

Recommendation: option 1. It never rewrites stored lab data, it matches the rule for new rows, and it is the only one of the three that was measured to read all three test values correctly.

**RANGE-ORDER-BACKEND-Q2.** Found while planning: on the review page, changing only one bound can still store an upside-down pair (measured: sending low 120 for a row stored 70-99 is accepted and stored as 120-99). Your earlier answer for a typed upside-down pair was "Reject 400 (Recommended)"; today that only applies when both bounds are sent together. Should this row also reject a one-bound edit that would leave the pair upside down, with the same approved message?

| Option | What it does |
|---|---|
| **Yes, in this row (Recommended)** | One check in the verify route and one test (HC-ROB-012). The row already edits that file. No new wording |
| A separate row | The same change, planned and merged on its own |
| No | Leave it; option 1 would then read such a pair in order |

### C8. What could go wrong (option 1)

1. **Mode 9 (one site, not the class).** This is the row's main risk: 17 files under src/backend/api and src/backend/modules name the pair (git grep at this base). §C3 names every site that states a side or writes a flag, and §C1 names every excluded reader with its reason. Task 0 and Task 3 re-run the list.
2. **Mode 2 (the next bug one layer over).** The two Verify recalculations and the helper must agree, or a Verify writes a flag the card then contradicts. HC-ROB-004, 005 and 008 walk the round trip; HC-VAR-001 pins the parity of the two recalculations.
3. **A typed pair read in order.** If Q2 is "no", a pair the patient mistyped (120 over 99) is read as 99-120. Option 1 cannot tell it from a misprint.
4. **The page and the card can differ.** The frontend reads an inverted pair as no range (no band, no chip), while the card text says "70.0-99.0" and a side. Both are true statements; the page shows less. The API still returns the stored 99/70.
5. **Saved cards.** A saved template card with the old "below" is rebuilt on the next read by the existing range rebuild (HC-ROB-008). A stored flag that an earlier Verify wrote from the raw pair (for example L on 85) stays: the helper then reports "disagrees" and the card says the flag and the range disagree. Repairing those stored flags is option 2 territory and is not done.
6. **Mode 1.** A helper-only unit test passes while a reader still compares the raw pair. Every reader in §C3 has its own HTTP or call-site test and its own mutation.
7. **Mode 8 (stale guidance).** The queue row's line numbers came from a review (88-123 and 964-978); the lines in §C2 were re-read at this base.

### C9. Queue-row cells

- **depends_on:** owner answer RANGE-ORDER-BACKEND-Q1; INTERPRET-STALE-CARDS merged (same file, modules/interpret.py)
- **owner gates:** the PLAN-1214A-FOLLOWUPS quote stays; the cell adds that Q1 blocks the row and Q2 is open
- **ask-first:** none under options 1 and 3; option 2 adds a profile migration (human verification)
- **files:** the paths of §C3 (option 1), with a link to this section (anchor c-range-order-backend)
- **est h:** 4 (option 1)
- **status:** READY after INTERPRET-STALE-CARDS merges (owner answered RANGE-ORDER-BACKEND-Q1 "Order when read (Recommended)" and Q2 "Yes, in this row (Recommended)" on 2026-12-19)

---

## Open questions for the owner

1. **RANGE-ORDER-BACKEND-Q1** (blocks §C): which fix. Options and recommendation in §C7.
2. **RANGE-ORDER-BACKEND-Q2** (does not block §A or §B): the one-bound edit. Options and recommendation in §C7.

§A and §B raise no owner question. Two readings in them are stated so they can be overruled:
- §A reads "earlier only" strictly: an undated result, and a result with the same timestamp, get no "previous result" (§A7 items 1 and 2).
- §B rebuilds only cards that quote an earlier result. A card that quotes nothing is not rebuilt when a comparison becomes possible (§B1).

## Notes for L0 (not owner questions)

1. **The build-now instruction is not in owner-decisions.** Row PLAN-1214A-FOLLOWUPS says the owner says when to build. Task 0 check 3 (RUNBOOK §4) wants the line. L0 records the owner's 2026-12-18 words verbatim in its next owner-decisions batch; this plan does not edit that file and does not quote words it has not seen recorded.
2. **#799 (BATCH-1218D) is open** and edits the queue's Last Updated line and recurring-failures.md. This batch edits the same Last Updated line, so whichever merges second needs a merge of main.
3. **A docstring lags after §B.** The GET docstring at api/interpretations.py:765-768 names only the range rebuild. §B keeps that file out of its licence; a later docs or code pass adds the second reason.
4. **Parked: the page keeps a cached card after Undo** (§B7 item 6). A frontend row could invalidate the card query when a result is verified or un-verified. Not planned here.
5. **Parked, not verified over HTTP on a real text-only row:** by code reading (interpret.py:1005-1018), a result with no flag, a stored is_abnormal of false and a range that exists only as printed text is worded "within the normal reference range" with no comparison. The option 3 prototype showed that sentence. Worth a look on its own; it is outside these three rows.
6. **Mode 6 (documented commands nobody ran).** The commands the planner ran are the probes, the RED and GREEN runs and the focused sets quoted in §A2, §B2 and §C2. The acceptance commands that name not-yet-written test files were not run as written.
