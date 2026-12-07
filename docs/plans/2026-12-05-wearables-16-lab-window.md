# WEAR-16 — Lab-date window (trend panel + packet section) — Implementation Plan

**Last Updated:** 2026-12-05
**Owner:** repository owner
**Status:** PROPOSED — not executed. Two PRs, one plan: **16a** (backend: centred window on the WEAR-08 route, packet section) and **16b** (frontend: entry link on the Results page, centred window on the Wearables page, ExportPage date picker). Code waits for program M0, WEAR-08a/08b and WEAR-09a-metrics/09b-metrics merged, the owner row **WEAR16-STAT** answering all three §10 questions (statistic, window minimum, entry points) and owner copy approval of §Copy (**OW-W8**, "Agent drafts, I approve per PR", owner row OW-W8, 2026-10-19).
**Base measured:** `origin/main` @ `d9c46952` (2026-12-05). Every `file:line` below was read at this base unless marked INFERRED. Files the WEAR packages create do not exist yet; their names come from the sibling plans.
**Refresh trigger:** WEAR-08 changes the `/wearables/metrics` contract or `select_current`; WEAR-09 changes the packet request, renderer or §Copy; any edit to `src/frontend/src/pages/ResultsPage.tsx`, `src/frontend/src/pages/ExportPage.tsx`, `src/backend/api/export.py` or `src/backend/modules/export.py`; the owner answers WEAR16-STAT.
**Program:** [`2026-10-13-wearables-00-program.md`](2026-10-13-wearables-00-program.md) (§2 non-goals, §4 A3, A4, A5, A5b, A6, A7; §5 M4; §6 row WEAR-16).
**Authority:** owner decision 2026-12-05, relayed by L0: wearables shows a **time-window view only**: watch metrics for the weeks around each lab date, descriptive values only, no computed correlations, no "linked to" or causal wording. (L0 records the owner row; this plan cites it once it is on `origin/main`.)
**Depends on:** WEAR-08 (route `GET /wearables/metrics`, `select_current`, panel `WearableTrendsPanel.tsx`, P-strings); WEAR-09a-metrics and 09b-metrics (`include_wearables`, `modules/wearables/packet_section.py`, ExportPage option); WEAR-10 (`useWearablesStatus`, C4 disclaimer, `wearablesCopy.ts`).
**Advice:** Fable (2026-12-05, medium effort, read-only) on where the entry point sits in the lab results view and on the route shape; its points are taken in §2 and §4, each re-read at `d9c46952` by the planner.
**Size target:** 16a ~180 lines of source plus ~300 of tests; 16b ~150 lines of source plus ~200 of tests.

> For agentic workers: domain skill `asclexis-backend` for 16a. Do not use any superpowers:* skill (owner, 2026-12-05). Backend tests run in WSL or Windows. **Frontend checks (tsc, vitest, Playwright) run on Windows only** (OW-W4). Nothing in this file has been run.

## 1. Scope

**Does license**
- 16a: two optional query parameters on the WEAR-08 route, `center_date` (ISO date) and `half_window_days` (one of 7, 14, 30; default 14). The server derives `from = center_date − half` and `to = center_date + half` (local dates, inclusive; M = 2·half + 1 days) and adds a `baseline` block: the same metric over the 90 local days ending the day before `from` (non-overlapping with the window).
- 16a: packet request fields `lab_window_dates: list[date]` (max 3, deduplicated) and `lab_window_half_days: Literal[7, 14, 30] = 14`, and one "Around your {date} results" sub-section per date inside the WEAR-09 wearable section, built by the same pure renderer module and inserted before the strict redaction loop.
- 16b: a plain link on the Results page from a dated lab result to `/wearables?center=YYYY-MM-DD&half=14`; the Wearables page reads those two query values into the WEAR-08 panel; a ±7/±14/±30 window select; an ExportPage checkbox list of lab dates under the wearable option.

**Does NOT license**
- Any computed correlation, regression, delta, percent change, arrow, colour for "outside", or sentence comparing the window with the baseline or with any lab value (owner 2026-12-05).
- Showing a lab value, analyte name, flag or reference range anywhere in the wearable panel or the "Around your {date} results" section; drawing a lab marker or overlay on the wearable chart; placing wearable values in the Results page charts (A3; WEAR-08 scope).
- Any change to `api/observations.py`, `modules/rag.py`, `modules/timeline.py`, `api/export.py::_fetch_observations`, or reuse of `src/frontend/src/utils/correlation.ts` (in name or logic).
- Any edit to `core/audit.py`, `modules/redaction.py`, `modules/interpret_safety.py`, `modules/faithfulness.py`, `modules/verifier_agent.py`, auth or encryption. None is planned; a needed audit key → STOP and a new owner question.
- A document-date entry point. `Document.collection_date` is the minimum of every date found on the document (`src/backend/api/documents.py:726-730`), so it can name a day that no lab row carries. Only the observation date is used (Question 3).

## 2. Evidence

| Fact | path:line @d9c46952 |
|---|---|
| The lab trend page `TrendsDashboard.tsx` was removed; `/trends` redirects to Results | `src/frontend/src/App.tsx:251` (commit `5df876b4`) |
| Selected-analyte info card with "Latest value", then "Medications active at time of latest result" | `src/frontend/src/pages/ResultsPage.tsx:571-611` |
| Undated lab rows exist (`collected_at === null` branch) | `src/frontend/src/pages/ResultsPage.tsx:702` |
| The info card's latest value is the last trend point; `TrendPoint` carries `date` (from `obs.collected_at.isoformat()`) and optional `user_verified` (missing = unverified) | `src/frontend/src/pages/ResultsPage.tsx:295`; `src/frontend/src/services/types.ts:194-212`; `src/backend/api/observations.py:827` |
| Packet redaction runs over each section's `content`, not its `title` | `src/backend/modules/export.py:708-710` |
| Safe date formatting: regex on the first 10 characters, UTC, "the day never shifts" | `src/frontend/src/components/results/SourceTrace.tsx:117-121` |
| `Observation.collected_at` is a naive `DateTime`, nullable | `src/backend/models/observation.py:75-77` |
| `Document.collection_date` = minimum of all parsed dates on the document | `src/backend/api/documents.py:726-730` |
| `VisitPrepRequest` model | `src/backend/api/export.py:967` |
| ExportPage visit-prep state | `src/frontend/src/pages/ExportPage.tsx:185-189` |
| Interpretation safety prohibited patterns (read only) | `src/backend/modules/interpret_safety.py:49-68` (`InterpretationSafetyGuard.PROHIBITED_PATTERNS`) |
| WEAR-08 route params, default window, no `mean`/`average` keys (HC-WRB-811, 815) | [08 §Data contract](2026-10-13-wearables-08-trends.md#data-contract) |
| WEAR-09 window: request `from_date`/`to_date`, local-date default; statistics via `describe()`; suppression below `wearables_min_days` | [09 §5](2026-10-13-wearables-09-packet.md) |
| Banned words in WEAR-08/09/10 copy: caused, due to, indicates, diagnos*, normal, abnormal, average, mean, risk, should | 08 §Copy, 09 §6, 10 §Copy |
| Local-date rule: never the host timezone | program §4 A6; program §3 |

## 3. Files to touch

| Path | new/edit | PR | Why | ~Lines |
|---|---|---|---|---|
| `src/backend/api/wearables.py` | edit | 16a | `center_date`, `half_window_days`, `baseline` on `GET /metrics` | 45 |
| `src/backend/modules/wearables/packet_section.py` | edit | 16a | `render_lab_windows(...)` sub-sections | 60 |
| `src/backend/api/export.py` | edit | 16a | two request fields, date check, fetch, pass to compose | 45 |
| `src/backend/modules/export.py` | edit | 16a | pass the rendered sub-sections into the wearable section before strict redaction | 10 |
| `src/backend/modules/wearables/copy.py` (or the 09 `COPY` dict, whichever 09a ships) | edit | 16a | L-strings | 20 |
| `src/backend/tests/test_wearables_lab_window.py` | new | 16a | HC-WEAR-1601..1612 (HTTP) | 300 |
| `src/frontend/src/pages/ResultsPage.tsx` | edit | 16b | flag-gated link in the info card | 15 |
| `src/frontend/src/pages/WearablesPage.tsx`, `components/wearables/WearableTrendsPanel.tsx` | edit | 16b | read `center`/`half`, window select | 50 |
| `src/frontend/src/services/wearables.ts`, `services/export.ts` | edit | 16b | params and request fields | 20 |
| `src/frontend/src/pages/ExportPage.tsx` | edit | 16b | lab-date checkbox list | 45 |
| `src/frontend/src/components/wearables/wearablesCopy.ts` | edit | 16b | L-strings | 20 |
| `src/frontend/src/__tests__/WearableLabWindow.test.tsx` | new | 16b | HC-WEAR-16F01..16F07 | 200 |
| `src/frontend/e2e/wearables-lab-window.spec.ts` | new | 16b | HC-WEAR-16F08 | 30 |
| `CLAUDE.md`, `AGENT.md` | — | — | collected-count slots: PRs never edit them; the orchestrator updates them post-merge (SLOT-RULE-2) | 0 |

## 4. Data contract

**Which date.** The lab date is the first 10 characters of the observation's `collected_at` string (the trend point's `date`, `api/observations.py:827`) (the printed report date; it is stored naive and is a calendar date, not an instant). The client never builds a `Date` object from it; the server compares `collected_at.date()`. No host clock and no timezone conversion is used anywhere in this package (A6). Honest limit: wearable `local_date` comes from the device's own offset, so a traveller's lab date and watch date can be a day apart; footnote L9 says so, no logic tries to fix it.

**Route (16a), `GET /api/v1/wearables/metrics` (gated):**

| Param | Rule |
|---|---|
| `center_date` | optional ISO date. With `from` or `to` also present → 422. |
| `half_window_days` | 7, 14 or 30; default 14; any other value → 422; given without `center_date` → 422. |

With `center_date`, the response is WEAR-08's response for `from..to` plus `center_date`, `half_window_days` and `baseline: {from, to, window_days: 90, days_with_data, summary, suppression}`. `baseline.summary` is WEAR-05 `describe()` (median, p25, p75, min, max); the panel and packet show only its p25-p75 ("middle half"). Baseline suppression: below `settings.wearables_min_days` (WEAR-D3 = 14) days → `below_minimum_days`, no numbers. **Window suppression (Question 2):** the same all-or-nothing rule as WEAR-08 (research F2): below the window minimum, the window shows **neither daily values nor summary** (`suppression: below_minimum_days`, `points == []`, `summary` null), only L7. The recommended minimum is `ceil(M / 2)` days with data (8 of 15, 15 of 29, 31 of 61), because D3's 14 days would need 14 of 15 days for a ±7 window; the owner's WEAR16-STAT answer sets it, and until then Task 0 STOPs. Both window and baseline go through the same `select_current` call and the same reviewed-only filter (A4, A5b). Audit: WEAR-08's one row per call, details `{metric, days_covered}` only; the centre date is **not** logged (no new audit key).

**Statistic (Question 1, owner row WEAR16-STAT).** The owner's 2026-12-05 wording says "average"; the signed copy rules ban "average" and "mean" (08 §Copy, 09 §6, 10 §Copy; research F1 chose median + IQR). This plan is written for the **median** ("middle value"), the recommended answer, which the owner chose on 2026-12-05 (WEAR16-STAT Q1). If the owner picks the arithmetic mean, the WEAR16-STAT row must also amend the banned-word list for the L-strings only; then 1603 and 1608 change from "no mean key" to "mean equals the hand-computed value", and HC-WRB-811's no-mean assertion is scoped to non-centred calls. Task 0 STOPs until the row exists.

**Packet (16a).** `VisitPrepRequest` gains `lab_window_dates: list[date] = Field(default=[], max_length=3)` and `lab_window_half_days: Literal[7, 14, 30] = 14`. Check order, appended after WEAR-09's: (1) pydantic: more than 3 dates or a bad half → 422; (2) non-empty dates while `include_wearables` is false → 400 (L10); (3) each date must equal `collected_at.date()` of at least one **user-verified** observation of this profile, else 422 with no echo of the date (stops date probing; keeps the heading true). Duplicates collapse; dates render in ascending order. Each date renders one sub-section **inside the wearable section's `content`** (L1 is a markdown `###` line in that content, never a section `title`, because strict redaction runs over `content` only, `modules/export.py:708-710`): heading L1, then per metric a daily-values table (date, value, device class from A7's closed map) and lines L4-L6; the WEAR-09 `include_in_packet` rule applies (09 §5 step 3). The sub-sections sit inside the WEAR-09 wearable section, before `compose_visit_prep_packet`'s strict redaction loop, so they are redacted with everything else, and C17's footer variant still applies.

**Entry point (16b).** In `ResultsPage.tsx`'s info card, under "Latest value" (`:571-596`), only when `useWearablesStatus().enabled` is true, the latest point has `user_verified === true` (the packet accepts only verified lab dates, so an unverified one gets no link), and its `date` is non-empty: a `<Link>` (not a button) with text L2 to `/wearables?center={YYYY-MM-DD}&half=14`, where the date is the first 10 characters of the point's `date` string. It imports nothing from Recharts and nothing from the wearables panel, so the Results bundle does not grow by a chart. The Wearables page validates `center` (`/^\d{4}-\d{2}-\d{2}$/`) and `half` (7/14/30), else falls back to WEAR-08's default view.

## 5. Copy (OW-W8: the owner approves at merge)

None uses: caused, due to, indicates, diagnos*, normal, abnormal, average, mean, risk, should, linked, related, correlat*, associated, because, after your, compare. All pass `InterpretationSafetyGuard.PROHIBITED_PATTERNS` (read only). The WEAR-10 disclaimer C4 is shown unchanged above the panel and repeated once at the top of the packet's lab-window sub-sections.

| ID | Where | String (verbatim) |
|---|---|---|
| L1 | Packet sub-section heading | `Around your {date} results` |
| L2 | Results page link | `View wearable data from the days around {date}` |
| L3 | Panel window select | `7 days either side`, `14 days either side`, `30 days either side`, each followed by `of {date}` |
| L4 | Window line | `{from} to {to}: data on {n} of {m} days.` |
| L5 | Window summary | `Middle value in this window: {median} {unit}. Lowest to highest: {min} to {max} {unit}.` |
| L6 | Baseline line | `Your typical range, the middle half of your days from {bfrom} to {bto}: {p25} to {p75} {unit}.` |
| L7 | Window suppressed (no values, no summary) | `Not shown: only {n} of {m} days in this window have data.` |
| L8 | Baseline suppressed | `No typical range: only {n} days have data in the 90 days before this window. At least {min} are needed.` |
| L9 | Date footnote | `Lab dates are the date printed on the report. Watch dates use the watch's own time zone, so they can differ by a day.` |
| L10 | 400 when lab dates are sent without the wearable option | `Lab-date windows need the wearable summary.` |
| L11 | ExportPage picker label | `Wearable data around these lab dates (optional, up to 3)` |
| L12 | ExportPage picker empty | `No dated lab results yet.` |

## 6. TDD test list

Backend, `src/backend/tests/test_wearables_lab_window.py`; route tests through `route_client` or `TestClient(main.app)` (recurring-failures #1, #10); isolation asserts on returned values.

| ID | assertion | RED reason |
|---|---|---|
| HC-WEAR-1601 | `center_date=2026-04-10&half_window_days=14`: `from` 2026-03-27, `to` 2026-04-24, `window_days` 29; rows on both boundary days in, one day outside each side out | params unknown |
| HC-WEAR-1602 | 422: `half_window_days=10`; `half_window_days` without `center_date`; `center_date` with `from` | missing |
| HC-WEAR-1603 | baseline covers 2025-12-27..2026-03-26 (90 days, ends the day before `from`); window rows are not in it; response JSON has no `mean`/`average`/`avg` key at any depth (median design) | missing |
| HC-WEAR-1604 | boundaries: baseline 13 vs 14 days; window 14 vs 15 days of 29 (Question 2): at 14, `points == []` and `summary` null; at 15 both present | missing |
| HC-WEAR-1605 | unreviewed rows and a newer unreviewed import never enter window or baseline; newer reviewed import wins (A4, A5b) | missing |
| HC-WEAR-1606 | profile B sees none of profile A's sentinel values on the centred path | missing |
| HC-WEAR-1607 | audit row details keys ⊆ {`metric`, `days_covered`}; the centre date string is absent from the audit row | missing |
| HC-WEAR-1608 | packet via HTTP, two lab dates: two L1 headings in ascending order, daily rows, L5 and L6 with hand-computed values; no lab value, analyte name or flag text in the section (sentinel analyte "SENTINEL-HBA1C" seeded) | fields missing |
| HC-WEAR-1609 | packet 422: 4 dates; a date with no verified observation of this profile (and one that exists only in profile B); 400 L10 without `include_wearables` | missing |
| HC-WEAR-1610 | every L-string and every rendered sub-section match no `InterpretationSafetyGuard.PROHIBITED_PATTERNS` pattern and none of the §5 banned words | missing |
| HC-WEAR-1611 | strict redaction keeps the dates and numbers: a date-heavy fixture (29 daily rows) renders every row's date and value after redaction; a seeded "Jane's Apple Watch" source name never appears; a spy on `compose_visit_prep_packet` shows every L1 heading is inside a section `content` and no section `title` contains a date | missing |
| HC-WEAR-1612 | `TestClient(main.app)`, flag off: centred call → 404; flag on → 200 | missing |

Frontend (Windows only), `src/frontend/src/__tests__/WearableLabWindow.test.tsx`:

| ID | assertion | RED reason |
|---|---|---|
| HC-WEAR-16F01 | Results info card: link L2 present with `href` `/wearables?center=2026-04-10&half=14` when status enabled and the latest point is `{date: '2026-04-10T00:00:00', user_verified: true}`; absent when disabled, when `user_verified` is false or missing, or when `date` is empty | link missing |
| HC-WEAR-16F02 | the link's `center` is `2026-04-10` under `TZ=America/Los_Angeles` and `TZ=Pacific/Kiritimati` (no `Date` parsing) | missing |
| HC-WEAR-16F03 | Wearables page with `?center=2026-04-10&half=7` calls the hook with `{metric, center_date, half_window_days: 7}`; a bad `center` or `half` falls back to WEAR-08's default call | missing |
| HC-WEAR-16F04 | panel shows L4-L6 and the C4 disclaimer; L7/L8 on suppression; no `ReferenceLine`, no `text-status-*`/`bg-status-*` class, no lab value text | missing |
| HC-WEAR-16F05 | rendered text matches none of the §5 banned words | missing |
| HC-WEAR-16F06 | ExportPage: picker hidden until the wearable option is ticked; at most 3 checkable; request carries `lab_window_dates` sorted | missing |
| HC-WEAR-16F07 | ExportPage: L12 when no dated verified results | missing |
| HC-WEAR-16F08 | `e2e/wearables-lab-window.spec.ts` (Windows, `timezoneId` set): from Results, follow L2, panel shows the centred window | missing |

## 7. Tasks

- [ ] **Task 0 — gates.** `git merge-base --is-ancestor` for WEAR-08a, 08b, 09a-metrics, 09b-metrics, 10. The owner row WEAR16-STAT answers all three §10 questions, and the 2026-12-05 time-window decision is on `origin/main` (else STOP). Apply the answers: the statistic (Question 1), the window minimum (Question 2), the entry points (Question 3); if any answer differs from the recommendation, amend §4-§6 and the affected tests before RED. Re-read the merged `/wearables/metrics` contract, `packet_section.py`, the 09 `COPY` dict and `ResultsPage.tsx`; fix this plan where they differ and note each change. Baseline: `cd src/backend && HF_HUB_OFFLINE=1 python -m pytest --collect-only -q -p no:cacheprovider | tail -1`.
- [ ] **Task 1 — RED (16a route).** 1601-1607, 1612. Paste the failures.
- [ ] **Task 2 — GREEN (16a route).** Re-run; paste.
- [ ] **Task 3 — RED (16a packet).** 1608-1611. Paste.
- [ ] **Task 4 — GREEN (16a packet).** Full suite under `flock`; paste the summary, collected count and delta against the CLAUDE.md baseline; only the 5 known environmental failures allowed.
- [ ] **Task 5 — 16b RED/GREEN (Windows).** 16F01-16F07, then tsc, lint, full vitest; 16F08 Playwright (one Playwright lane at a time).
- [ ] **Task 6 — guards.** `git diff --stat origin/main -- src/backend/api/observations.py src/backend/modules/rag.py src/backend/modules/timeline.py src/backend/core/audit.py src/backend/modules/redaction.py src/backend/modules/interpret_safety.py src/frontend/src/utils/correlation.ts` prints nothing. Read `docs/agentic/recurring-failures.md` and record the recheck.
- [ ] **Task 7 — review.** Opus review plus security-reviewer on 16a (date check, no date in audit, isolation); owner copy approval of §5 at merge (OW-W8).

## 8. Mutation / break checks (temporary, never committed)

1. Make the window end exclusive. Expect 1601 red.
2. Let the baseline end on `to` instead of the day before `from`. Expect 1603 red.
3. Drop the verified-observation date check. Expect 1609 red.
4. Put `center_date` into the audit details. Expect 1607 red.
5. Build the link date with `new Date(collected_at).toISOString()`. Expect 16F02 red under Kiritimati.
6. Render window points when below the window minimum. Expect 1604 red.
7. Show the link for an unverified latest point. Expect 16F01 red.

## 9. What these tests cannot see

- Recurring-failures #3: window and baseline numbers are checked against hand-computed fixtures only; real exports arrive with OW-W1.
- Whether a patient reads "typical range" as a clinical normal range. L6 says whose days and which dates; only dogfood (OW-W1) shows whether that is understood.
- A one-day offset between a printed lab date and a watch date for travellers (L9 states it; no test can decide which is "right").
- Frontend results depend on Windows and a real browser (OW-W4); Recharts is mocked in jsdom.

## 10. Questions for the owner (L0 relays)

**All three are asked together as owner row WEAR16-STAT; Task 0 STOPs until it exists.** **Answered 2026-12-05** (owner-decisions rows WEAR16-STAT Q1-Q3): Q1 median, Q2 half the window, Q3 lab result only. All three match this plan as written.

1. **Statistic** — window summary statistic. (a) Median, "middle value" (recommended: matches research F1, WEAR-08 and WEAR-09, and the signed banned-word list). (b) Arithmetic mean, "average", as worded on 2026-12-05; amends the banned list for L-strings only.
2. **Window minimum** (below it the window shows nothing but L7, as WEAR-08 does) — (a) at least half the window's days (recommended; D3's 14-day minimum cannot be met by a ±7 window of 15 days without near-complete wear). (b) D3's 14 days for every window size (±7 then needs 14 of 15).
3. **Entry points** — (a) observation date only (recommended; `collection_date` is the earliest date on the document). (b) also from the document view using `collection_date`.
4. **§5 copy** (OW-W8, at merge).
