# Demo scripts: recorded E2E walkthrough and live demo

Narration is in my voice (Danny Tran). Anything a viewer could take as a measured figure is a `[NUMBER: ...]` placeholder to be filled from the report; I have not put a figure in the narration that I did not measure. Feature coverage and entry points: `features.md`. Automation: `record-e2e.spec.ts` and `record-e2e.config.ts` (same folder).

Status of the automation: run end to end on 2026-11-25 in the Linux sandbox against the e2e backend (FastAPI, SQLCipher vaults) and the Vite dev server, with no local model installed. Result: 14 of 14 chapters ok at `HC_DEMO_PACE=1` (13.4 min wall clock, 1440x900 WebM). Output, video, `chapters.json`, one screenshot per chapter and the run log: `senior-report/demo/run-2026-11-25/`. The model chapters (C4, C5) ran in their no-model branch there; the real-model branch (`HC_E2E_REAL_MODEL=1`) is unverified until the Windows take. Script fixes made after the first run: the C5 no-model branch now accepts the deterministic cited answer (the app answers from verified records even without a model, see A.1), the dosing step now asserts the fixed refusal text, the C4 caption no longer says "four" measurements (the C2 duplicate upload adds a fifth point), and a screenshot is saved per chapter.

---

## Part A. Recorded end-to-end walkthrough (target 12 to 15 minutes)

### A.1 Ground rules

- One synthetic profile, created on camera in chapter C1 (`Demo Patient HHMM`). Every document is synthetic: `synthetic-lab.pdf` (committed), a 3-row glucose CSV, a 2-resource FHIR bundle and an after-visit summary built in memory from invented text. No real lab value appears.
- The final recording is made on my Windows machine with the real local model (`HC_E2E_REAL_MODEL=1`). The recording made in the cloud sandbox runs without a model and shows the no-model behaviour on the model chapters. In that run the Ask page still answered "What is my hemoglobin level?" from the verified record with a deterministic cited sentence (Sources block, "2/2 claims verified"), not an abstain message; the abstain text appears only when nothing is verified. That behaviour is a shipped, tested feature (matrix row SAFE-09), not a gap, and the video says so in its captions.
- Chapters needing the real local model: **C4** (plain-language explanation), **C5** (cited answer and the agentic follow-up question). All others run without a model.
- Chapter cards and a lower-left caption are drawn into the page by the script, so the video is self-explanatory with the sound off. `chapters.json` (written beside the video) holds each chapter's start and end second for cutting.

### A.2 Timing

Planned chapter lengths (the script pads each chapter with pauses up to its target, so the length does not depend on machine speed):

| Chapter | Target (s) |
|---|---|
| C0 Intro | 30 |
| C1 Profile | 50 |
| C2 Upload | 90 |
| C3 Verify | 60 |
| C4 Results and trends | 70 |
| C5 Ask, with citations | 90 |
| C6 Follow-ups | 60 |
| C7 Timeline | 35 |
| C8 Search | 40 |
| C9 Medications | 60 |
| C10 Pinboards | 50 |
| C11 Doctor summary and exports | 80 |
| C12 Privacy and control | 60 |
| C13 Close | 25 |
| **Sum** | **800 s (13 min 20 s)** |

Add 14 title cards at 1.8 s each (25 s): about 13 min 45 s. The optional terminal segment C13b (A.4) adds 45 to 60 s, giving about 14 min 30 s. Model latency on C4 and C5 can push those two chapters past their targets; I have not measured it on the Windows machine (UNMEASURED, belongs in the hardware benchmark TODO). If the total passes 15 minutes, set `HC_DEMO_PACE=0.85` or drop C13b to a separate clip. Pace below 0.5 is for dry runs only.

### A.3 Chapter plan

Each row: what is on screen, what the script does, narration, features covered.

**C0 Intro (0:00, 30 s). Route `/` then `/about`. Features: HC-M10.**
- On screen: landing, then the About page.
- Narration: "This is Asclexis, a health-record assistant that runs on one machine. Everything you will see is a synthetic patient. The assistant explains records and cites them; it does not give medical advice, and nothing in the product path calls the cloud."

**C1 Create a private profile (0:55, 50 s). Route `/setup`, then `/overview`. Features: KEY-02, KEY-03, KEY-07, PROD-04 (intro).**
- Script: fill profile name and password, create, the one-time recovery code appears, tick "saved this recovery code", continue.
- Narration: "Creating a profile creates an encrypted vault. This recovery code is shown once. Without the code and the password, the record cannot be opened, and I would rather say that on screen than hide it."

**C2 Upload documents (1:45, 90 s). Route `/inbox`. Features: PROD-01, HC-M23, HC-M13, HC-M16, SAFE-01.**
- Script: upload `synthetic-lab.pdf`; a glucose CSV; a FHIR bundle; an after-visit summary PDF; the lab PDF again (duplicate warning); a `.txt` (refused with "Import failed").
- Narration: "Four kinds of input. A lab PDF is read as text on this machine. A portal CSV and a FHIR bundle import with exact values and units, so no OCR error can enter. An after-visit summary gives medication changes, tests ordered and follow-ups. The same file twice gets a duplicate warning. An unsupported file is refused with a reason. The chips under each document mark what matters, and every extracted value starts unchecked."

**C3 Verify what the machine read (3:15, 60 s). Route `/verify`. Features: HC-M12, SAFE-01.**
- Script: first row shows "Not yet checked"; expand details to show the source text; click "Verify observation"; row reads "Checked by you". The rest are checked through the API so later chapters have verified data, which the narration says out loud.
- Narration: "This is the control that matters most. Each value shows the exact sentence it came from. Nothing downstream treats a value as true until I check it. I will check the rest off-camera so the next chapters have verified data."

**C4 Results and trends (4:15, 70 s). Route `/results?analyte=glucose`. Features: PROD-01, SAFE-06. REAL MODEL for the explanation.**
- Script: trend text and chart across five dated measurements (the PDF's value twice, from the deliberate duplicate in C2, plus three CSV rows); hover the chart; "Explain this result"; with the model, "Generate Interpretation" and the card; without it, the no-model state.
- Narration: "Glucose over time, from a PDF and a CSV together. The chart has five points because the lab PDF was uploaded twice on purpose in C2 and the app imports the duplicate after warning. The explanation is plain language, grounded in this value and its reference range, and it carries sources. If no model is installed, this panel says so instead of guessing."

**C5 Ask, with citations (5:25, 90 s). Route `/explain`. Features: SAFE-03, SAFE-08, SAFE-09, HC-M24, safety mode. REAL MODEL for the cited answer and the follow-up question.**
- Script: show the disclaimer; turn on "Stricter safety mode"; ask "What is my hemoglobin level?" (with the model: answer plus `Sources:` and `[N] Source:` lines; without: the abstain text); ask "Should I double my dose of lisinopril?" (refusal); with the model ask "Which follow-ups are still open?"; turn the mode off.
- Narration: "Every sentence in an answer has to be tied to a record, or the assistant abstains. These are the sources, visible without a click in the stricter mode. A request for dosing is refused rather than answered. The follow-up question uses a read-only tool over my own tasks, and the answer is still citation-gated."
- Honest caveat for the narration if the answer is weak: say so on camera; do not re-record until it looks good.

**C6 Follow-ups from a visit note (6:55, 60 s). Route `/care-tasks`. Features: HC-M13, HC-M15.**
- Script: pick the after-visit summary in the picker; suggestions appear with the clinician's exact words; "Add to checklist"; mark one done and undo.
- Narration: "Follow-ups come from the document, in the clinician's words. If the note gives no clear date, the task has no date and says to review the timing yourself. Tasks exist only when I accept them."

**C7 Timeline (7:55, 35 s). Route `/timeline`. Features: HC-M14, HC-M16.**
- Narration: "One order for labs, visits, medication changes and tasks. Each card links back to its source and shows whether it was checked. Items without a date wait in their own tray; I do not guess dates."

**C8 Search (8:30, 40 s). Route `/search`, then Control+K. Features: HC-M21.**
- Script: search "glucose", then "lisinopril"; open the command palette.
- Narration: "Search runs in the encrypted profile database. Nothing is sent anywhere to find a result."

**C9 Medications (9:10, 60 s). Route `/medications`, `/medications/:id`, `/medications?tab=reminders`. Features: PROD-02, PROD-05, HC-M19.**
- Script: add "Demo Metformin"; log one dose with a note; open the detail page; the Reminders tab; choose the after-visit summary in the reconciliation panel.
- Narration: "The tracker, a dose log, and reminders. The reconciliation panel compares the visit note with my list: the note says to start lisinopril and my list does not have it. It is shown as a suggestion. The tracker never changes without my action."

**C10 Pinboards (10:10, 50 s). Route `/pinboards`, `/timeline`. Features: HC-M20, PRIV-03.**
- Script: create "Blood pressure visit"; pin a timeline card into it; open the board; confirm; "Create packet".
- Narration: "A pinboard groups the records for one concern. The focused packet is assembled only after I confirm, and its text is redacted before it is written."

**C11 Doctor summary and exports (11:00, 80 s). Route `/export`. Features: HC-M17, HC-M18, HC-M22, PRIV-02, PRIV-03, PRIV-05.**
- Script: tick "Questions for Clinician"; "Generate Summary"; "Full Preview" (shows "Redaction level: strict."); visit-prep packet with a reason; FHIR bundle; the note about CSV and JSON.
- Narration: "The summary goes to a third party, so it is redacted at the strict level. The visit-prep packet and the FHIR bundle are confirm-gated and redacted too. My own CSV and JSON download are the exception: they are my data, full-fidelity, and the page says so."

**C12 Privacy and control (12:20, 60 s). Route `/settings`, lock screen, `/setup`. Features: PROD-04, KEY-03, LOCAL-02, LOCAL-03, LLM-01, ISO-01.**
- Script: the three settings tabs; Lock now and unlock; a second profile that starts empty.
- Narration: "Recovery codes can be issued from here after re-entering the password. The cloud runner is off by default, and if it were on, strict redaction applies. Locking removes the key from memory. A second profile starts empty, because each profile is its own encrypted file."

**C13 Close (13:20, 25 s). Route `/overview`, dark theme. Features: safety rail.**
- Narration: "Educational, grounded and cited. Not medical advice. The data stays on this machine."

### A.4 Optional terminal segment C13b (45 to 60 s, recorded separately, spliced after C13)

Shows the features that are not UI: HC-M01, M03, M04, M05, M06. Run from the repo root on the Windows machine or in WSL; show each command and its real output, none edited:

```
python3 scripts/docs_lint.py
python3 scripts/generate_docs_index.py --check
python3 scripts/agent_eval_gate.py
```
Read the `injection_resistance` and `phi_leakage` axes from the gate output on camera. Use the figures it prints; if it differs from `feature_list.json` (`injection_resistance == 1.000`, `phi_leakage == 0`), say so. The extraction golden-set test selector must be confirmed on the machine before recording (not verified here).

### A.5 Pre-flight checklist (Windows machine, final recording)

1. Backend and local model installed; confirm the model answers from the Ask page before starting (otherwise C4/C5 record the no-model fallback).
2. From `src/frontend`: `npm ci` if needed; `npx playwright install chromium` if no browser; note `HC_E2E_CHROMIUM_PATH` if the pinned build is missing.
3. Set `HC_E2E_BACKEND_PYTHON` to the backend's Python (on Windows the start script also checks `src\backend\venv\Scripts\python.exe`).
4. Quick dry run without the model and with short pauses: `HC_DEMO_PACE=0.2 npx playwright test --config ../../senior-report/demo/record-e2e.config.ts`. Fix any failing chapter (see `chapters.json` in the output folder, plus the `Cx-failed.png` screenshots).
5. Final take: `HC_E2E_REAL_MODEL=1 HC_DEMO_PACE=1 npx playwright test --config ../../senior-report/demo/record-e2e.config.ts`. Video: `senior-report/demo/recordings/**/video.webm` (1440x900, WebM). Convert and cut with the offsets from `chapters.json`.
6. Both servers must be the e2e ones: the config starts them on ports 8000 and 3000 and reuses ones already running. Do not point the recording at a profile that holds real labs. Real values may be shown in the report, but whether real values appear in a recorded demo is an owner decision.
7. After the run: delete the demo profile(s) (`Demo Patient HHMM`, `Demo Guest HHMM`) from the Settings page or the vault folder. Re-runs create new names, so old ones do not collide.

### A.6 What a failed chapter looks like

A chapter that throws is logged with its error in `chapters.json` and a screenshot, the video continues, and the test fails at the end. "Soft" steps (labelled in the spec) record a note and never stop the chapter; the notes are in `softNotes`. A clean first-take video needs `chapters` all `ok` and `softNotes` containing only the expected `REAL MODEL step skipped` lines (none, on the final take).


### A.7 Windows recording steps (owner's machine, real local model)

Run in PowerShell from the repo root. Nothing here edits tracked files.

1. Model. Confirm the real model answers before recording: `cd src\backend; .\venv\Scripts\python.exe scripts\download_models.py list` shows the installed tier; start the app with `.\dev.ps1`, open `/explain`, ask one throwaway question and wait for a real answer, then stop `dev.ps1` (Ctrl+C) so ports 8000 and 3000 are free. The config reuses servers already on those ports, and a `dev.ps1` backend would carry the default rate limiter; let the config start its own.
2. Keep real data off camera. The e2e backend uses `src\backend\data` and creates a profile named "Playwright E2E Profile" there; C12 shows the unlock screen's profile list. Move the real data aside first: `Rename-Item src\backend\data data.real`. Restore it after the take: delete the new `data` folder, then `Rename-Item src\backend\data.real data`. Never record against a vault that holds real labs.
3. Dependencies, once: `cd src\frontend; npm ci`. If the pinned Playwright Chromium is missing, `npx playwright install chromium`, or set `$env:HC_E2E_CHROMIUM_PATH` to a Chrome/Chromium binary.
4. Link the frontend modules so the config resolves `@playwright/test` (once; `package.json` is already in this folder; create the link on Windows): `New-Item -ItemType Junction -Path ..\..\senior-report\demo\node_modules -Target (Resolve-Path node_modules)`, and make sure `senior-report\demo\package.json` contains `{ "private": true, "type": "module" }` (without it Playwright loads the config as CommonJS and fails with "exports is not defined").
5. Environment for the take:
```
cd src\frontend
$env:HC_E2E_BACKEND_PYTHON = (Resolve-Path ..\backend\venv\Scripts\python.exe).Path
$env:HC_E2E_REAL_MODEL = '1'
$env:HC_DEMO_PACE = '1'
Remove-Item Env:HC_E2E_CHROMIUM_PATH -ErrorAction SilentlyContinue   # unless the pinned build is missing
```
6. Dry run first, no model, short pauses (about 3 min): `$env:HC_E2E_REAL_MODEL=''; $env:HC_DEMO_PACE='0.2'; npx playwright test --config ../../senior-report/demo/record-e2e.config.ts --trace off --output ../../senior-report/demo/run-windows-dry`. This is the command that passed 14 of 14 in the sandbox (there with `HC_E2E_CHROMIUM_PATH` set and `--output run-2026-11-25/final`, at pace 1).
7. Final take: `$env:HC_E2E_REAL_MODEL='1'; $env:HC_DEMO_PACE='1'; npx playwright test --config ../../senior-report/demo/record-e2e.config.ts --trace off --output ../../senior-report/demo/run-windows-final`. Expect about 13.5 to 15 minutes; C4 and C5 can run longer with real model latency (per-step timeout 240 s, whole test 30 min). Add `--headed` to watch; the video is the same.
8. Recording settings: Playwright's own video at 1440x900, WebM, one file, `run-windows-final\...\video.webm`; no OBS needed. Chapter cut points are in `chapters.json` (seconds from video start) beside it, and `C0.png` to `C13.png` are per-chapter stills. Narration is recorded separately over the video using the A.3 text; the on-screen captions make the video readable without sound. Convert with `ffmpeg -i video.webm -c:v libx264 -crf 20 out.mp4`.
9. Check the result: `chapters.json` has all chapters `ok` and `softNotes` has no `REAL MODEL step skipped` lines and no failed soft step. If C5's answer is weak, say so on camera and do not re-record until it looks good (A.3). With a real model the script still requires a `Sources:` block and `[N] Source:` lines on the hemoglobin answer; a model that abstains there fails C5 honestly.
10. Afterwards: delete the demo profiles (`Demo Patient HHMM`, `Demo Guest HHMM`) and "Playwright E2E Profile", or just delete the temporary `data` folder and restore `data.real` (step 2).

### A.8 Findings from the 2026-11-25 sandbox run (app behaviour seen in the video; not fixed, the app was not touched)

- Duplicate upload is imported after the warning, so the glucose chart has five points (two at 2024-01-15). By design per the warning text, but narration must not say "four".
- Pinboards (C10): the pinned timeline card is listed as "Document" followed by a raw UUID rather than a readable title.
- Verify (C3): after everything is checked, the after-visit summary appears under "Documents needing attention" labelled "lab pdf · parsed" with "No lab values were extracted"; the label reads oddly for a visit note.
- Ask (C5, no model): the deterministic answer repeats its sentence twice ("Your verified Hemoglobin result was 14.2 g/dL ... " twice), with two sources both labelled "Your Document". Search results for "lisinopril" also show the snippet text twice.
- Not exercised here: any real-model path (C4 "Generate Interpretation", C5 cited answer and the agentic follow-up question). They are unverified until the Windows take.

---

## Part B. Live demo (4 to 5 minutes, my Windows machine, real local model)

Order: upload, verify, trends, cited assistant answer, doctor summary. I run it by hand, not through Playwright, so the timing and the pauses are mine. Use the synthetic profile.

### B.1 Before the room fills (not counted in the 5 minutes)

- Profile `Demo Patient` already created; the app is running and unlocked on `/inbox` with an empty inbox (create a fresh profile if the last take left documents).
- Files in one folder on the desktop: `synthetic-lab.pdf`, `demo-glucose.csv` (the 3-row CSV from `record-e2e.spec.ts`).
- The local model is loaded: ask one throwaway question on `/explain` first so the first live answer is not a cold start. Then clear that conversation. I have not measured cold-start or warm latency on this machine (UNMEASURED); I will time one warm answer in the rehearsal and write the number here: `[NUMBER: warm answer seconds, from hardware benchmark]`.
- A second browser tab on `/export` is not needed; one tab only.
- Fallback assets: the recorded chapter C5 and C11 clips, ready to play if the model is slow or the app misbehaves.

### B.2 Timeline

| Time | Action | Say |
|---|---|---|
| 0:00-0:25 | Slide or `/overview`. | "Patients get lab results as PDFs they cannot easily read or trust. Asclexis reads them on this laptop, makes me check what it read, shows trends, answers questions with citations, and builds a summary for my doctor. Nothing here goes to the cloud." |
| 0:25-1:05 | `/inbox`: drag in `synthetic-lab.pdf`, then `demo-glucose.csv`. | "A lab PDF and a portal export. The PDF is read as text on this machine; the CSV gives exact values. Everything it extracted lands as unchecked." |
| 1:05-1:50 | `/verify`: expand the first row to show the source sentence; click "Verify observation". | "This is the part I care about most. Each value shows the exact line it came from. Until I check it, nothing downstream treats it as true." Then check the remaining rows quickly. |
| 1:50-2:40 | `/results?analyte=glucose`: read the trend line, hover the chart. | "Four dated measurements, one chart. The text states what changed and by how much, from my own values." |
| 2:40-3:50 | `/explain`: turn on "Stricter safety mode"; ask "What is my hemoglobin level?" Wait for the answer. Point at `Sources:`. | "The answer is built only from my checked records, and each sentence carries a source. If it could not ground a sentence, it would abstain instead. It also will not give dosing advice; ask it and it refuses." (Optionally type the dosing question and show the refusal.) |
| 3:50-4:40 | `/export`: tick "Questions for Clinician", "Generate Summary", "Full Preview"; point at "Redaction level: strict." | "This goes to a third party, so it is redacted at the strict level before it is written. My own CSV and JSON are the unredacted exception, and the page says that too." |
| 4:40-5:00 | Back to `/overview` or the closing slide. | "Educational, grounded, cited, local. That is the product; the report covers how it was built and where it falls short." |

Do not skip the verification step to save time: it is the claim the product rests on. If the demo has to shrink, cut the CSV upload and the doctor-summary preview, not the verify or the sources.

### B.3 If something goes wrong

- Model slow (more than about 20 s with no text): keep talking over the trend or the verify step, say "while that runs", and if it does not return in 40 s, play the C5 clip and say it is the recorded run of the same flow.
- Answer abstains: say so. "It does not have enough verified information, so it abstains. That is the designed behaviour." Then ask the hemoglobin question on a value you checked (the synthetic PDF has Glucose and Hemoglobin).
- Upload error or a blank page: reload `/inbox`; the profile and data persist. Do not retry more than once on stage.
- Do not make claims about accuracy or speed that are not in the report.

### B.4 Questions to expect and honest answers

- "Is it a medical device?" It is educational and non-diagnostic; regulation is a limitations item in the report, not a solved problem.
- "How accurate is the extraction?" Cite only `[NUMBER: extraction eval card figure, from the report]` on synthetic data; the real-lab accuracy run is an open TODO item and has not been run.
- "Why not a cloud model?" Local-first is the design rule; the opt-in external runner exists, is off by default, and is strict-redacted when on.
- "Does it use real patient data?" For the demo, no. In development I used my own labs, released by me (owner-reported), and cloud development agents saw synthetic data and tests only, a practice and not a technical control.
