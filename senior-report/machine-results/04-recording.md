# Stage 4: recorded end-to-end demo (2026-12-04)

Machine: the owner's Windows 11 + WSL2 box (RTX 3080). The app and Playwright ran on **Windows** (driven from WSL through `powershell.exe`); Ollama ran in WSL and was reached from Windows on `127.0.0.1:11434`.

## Result
Final take: **14 of 14 chapters `ok`**, real model on, pace 1, **800.1 s** (13 min 20 s) of video, no `REAL MODEL step skipped` note, no failed soft step. Synthetic profile `Demo Patient 2114`.

## Setup, as run

| Step | Command (PowerShell unless noted) | Exit | Key output |
|---|---|---|---|
| Branch | `git checkout deliverables/senior-report-kit` (Windows git 2.54) | 0 | at `25b4ce78`; no `src/` difference from the previous checkout `1e7fdef7` |
| Excludes | appended `senior-report/demo/recordings/`, `senior-report/demo/run-*/`, `senior-report/video/` to `.git/info/exclude` | 0 | |
| Model tier | `src\backend\venv\Scripts\python.exe scripts\download_models.py list` | 0 | every llama.cpp tier `[not downloaded]`; `.env` has `LLM_PROVIDER=llama_cpp` |
| Model choice (owner) | env for the run only: `LLM_PROVIDER=ollama`, `LLM_MODEL=gemma4:e4b` (no file edited) | | Ollama 0.40.5 in WSL; warm-up `/api/generate` cold load 60.3 s, later warm reload 11.2 s; `keep_alive` 60m before the take |
| Real data aside | `Rename-Item src\backend\data data.real` | 0 (`$?` True) | before: `data=True data.real=False`; after: `data=False data.real=True` (existence checks only; contents never listed) |
| Dependencies | `npm.cmd ci` in `src\frontend` (`npm.ps1` is blocked by execution policy) | 0 | Playwright 1.58.1 |
| Link | `New-Item -ItemType Junction -Path ..\..\senior-report\demo\node_modules -Target (Resolve-Path node_modules)` | 0 | Junction |
| Browser | `npx.cmd playwright install chromium` | 0 | needed: first dry run failed with `chromium_headless_shell-1208 ... doesn't exist` |

## Runs

| Run | Env | Command | Exit | Result |
|---|---|---|---|---|
| Dry 1 | `HC_E2E_REAL_MODEL=''`, `HC_DEMO_PACE=0.2` | `npx.cmd playwright test --config ../../senior-report/demo/record-e2e.config.ts --trace off --output ../../senior-report/demo/run-dry` | 1 | browser missing (above); no chapter ran |
| Dry 2 | same | same | 0 | 14/14 ok, 183.6 s; soft notes = the 3 expected `REAL MODEL step skipped` lines |
| Model check (added) | `HC_E2E_REAL_MODEL=1`, pace 0.2, Ollama env | `... --output ../../senior-report/demo/run-modelcheck` | 0 | 14/14 ok, 182.9 s, no skipped notes; Ollama log: one `POST /api/chat` 31.8 s during C4 |
| **Final** | `HC_E2E_REAL_MODEL=1`, `HC_DEMO_PACE=1`, Ollama env | `... --output ../../senior-report/demo/run-final` | 0 | `1 passed (13.5m)`; 14/14 ok |

Video: `senior-report/demo/run-final/record-e2e-Asclexis-end-to-ee14d-ecording-synthetic-profile--record/video.webm` (`ffprobe`: VP8, 1440x900, 25 fps, 800.000 s). Not in git.

## Chapters (final take)

| Ch | Start (s) | End (s) | Length (s) | Real-model steps run |
|---|---|---|---|---|
| C0 | 0 | 30 | 30 | no |
| C1 | 30 | 80 | 50 | no |
| C2 | 80 | 170 | 90 | no |
| C3 | 170 | 230 | 60 | no |
| C4 | 230 | 300 | 70 | **yes** |
| C5 | 300 | 390.1 | 90.1 | **yes** |
| C6 | 390.1 | 450.1 | 60.0 | no |
| C7 | 450.1 | 485.1 | 35.0 | no |
| C8 | 485.1 | 525.1 | 40.0 | no |
| C9 | 525.1 | 585.1 | 60.0 | no |
| C10 | 585.1 | 635.1 | 50.0 | no |
| C11 | 635.1 | 715.1 | 80.0 | no |
| C12 | 715.1 | 775.1 | 60.0 | no |
| C13 | 775.1 | 800.1 | 25.0 | no |

Soft notes: `C3: checked 7 more values through the API so later chapters have verified data`; `C13: safety rail found=true inViewport=true opacity=1`.

## Did C4 and C5 use the real model?
- **C4: yes.** Ollama journal (`journalctl -u ollama`): `13:19:01 | 200 | 12.519348285s | POST "/api/chat"`, the only model call in the take. The interpretation card rendered.
- **C5: the real-model branch ran, but no model call was made.** No `/api/chat` or `/api/generate` request in the Ollama journal during C5. This matches the report (Part I §5): the default agent path composes answers from templates and makes no model call. The page's model pill read `ollama · gemma4:e4b`.

## C5: question to first token
The Ask page does not stream tokens (no `EventSource`/`text/event-stream` in `src/frontend/src`, no `StreamingResponse` on the chat route), so the first visible text is the whole answer. Measured from the video, frame by frame at 25 fps (40 ms per frame) via ffmpeg scene detection and stills:
- Send registered (question bubble + "Reading your verified results…"): first seen at **309.08 s** (not at 309.04 s);
- cited answer with `Sources:` and `2/2 claims verified` visible: first seen at **309.20 s** (not at 309.12 s).

**Question to answer: 0.12 to 0.16 s.** No model token is involved.

## What the take shows (observed, not fixed)
- C5 follow-up "Which follow-ups are still open?" **abstained**: "There isn't enough verified information in your record to explain this yet…", `0/0 claims verified`. Follow-up tasks are accepted only later, in C6.
- C5 hemoglobin answer repeats its sentence twice, with two sources both "Your Document" (same as A.8).
- C4 interpretation card (app output) includes "Elevated fasting glucose may indicate prediabetes or diabetes. Consult your healthcare provider…". It is on screen; flagged for the owner's watch-through.
- C11 "Questions for Clinician" step kept. Its question lines are visible in the summary about 640 to 650 s. The recording script's caption does not mention the defect, and the spec is a tracked file I may not edit. So the caption "Known defect, not fixed: the question lines in this summary are not redacted." is added in the edit (Stage 7) wherever that step appears.

## Companion recording "Settings and more" (added at the owner's request, 2026-12-04)
The owner asked mid-session for every feature and setting to be covered end to end. The owner chose a separate companion video (to keep the walkthrough at 13 to 15 min) and "show, never enable" for the external runner.
- Spec and config: `senior-report/demo/run-extras/extras.{spec,config}.ts`. They are git-ignored, written by a Sonnet implementer agent, and use the same helpers and look as `record-e2e.spec.ts`. No tracked file was edited.
- Runs (PowerShell, `npx.cmd playwright test --config ../../senior-report/demo/run-extras/extras.config.ts --trace off --output ...`):
  - dry runs at pace 0.2: exit 0, 0 and 0. One more dry run hung on a bug in the script's path-mask regex and was killed.
  - **final at pace 1: exit 0, 10/10 chapters ok, 480.9 s.**
- Chapters:
  - X0 profile and sample records;
  - X1 Preferences (time zone, voice logging, streaks);
  - X2 Notifications (`/notifications` goes to Medications > Reminders; Send Test raises a local desktop toast);
  - X3 recovery code, backup (create, check, download) and a real restore;
  - X4 recovery-code password reset;
  - X5 external API consent dialog shown and cancelled, never enabled; step-by-step assistant; data donation opt in, then stop and delete;
  - X6 model tiers, hardware check, OCR on and off, training-data card;
  - X7 document delete, after which search finds nothing (PRIV-07);
  - X8 `/trends` and `/interpret` are redirects;
  - X9 profile delete.
- Never clicked: any model Download, any tier Select, "I Understand, Enable" on the external API, any API-key field.
- Recording-only DOM changes:
  - `C:\Users\<name>` is shown as `C:\Users\user` in the Environment card;
  - the native profile select on the unlock screen is expanded for the camera, and its caption says so.
- App findings (not fixed):
  - the break-glass banner renders nothing in a default install;
  - the "restored from a backup" notice did not show after restore. A guess, not verified: a StrictMode double call in dev;
  - `/notifications`, `/trends` and `/interpret` are redirects only;
  - the Environment card prints full local paths, including the Windows account name;
  - the `/settings` subtitle still says "Configure AI models, document import (OCR), and hardware";
  - the voice-logging copy contradicts itself: Settings says "processed locally by your browser", the first-use dialog says "may be processed by your browser's speech service". No speech-recognition call was found in `src/frontend/src`. The recorded caption "speech stays in the browser" is covered in the edit.

## Real data restore
After both recordings, with no app running (no listener on 3000/8000, no Python process):
```
Move-Item src\backend\data senior-report\demo\run-data-20261204   # the synthetic demo data, kept for re-takes; git-ignored by run-*/
Rename-Item src\backend\data.real data
```
Exit: both `$?` True. Check: before `data=True data.real=True`; after `data=True data.real=False demo-copy=True`. These are existence checks only; the folder contents were never opened, listed or searched.

Side note for the owner: `.gitignore` ignores `data/` by name but not `data.real/` (`git check-ignore` printed nothing for `data.real/`). `git status` never listed the folder, so its files are probably matched by other ignore patterns. That is not verified, because the contents were deliberately not listed. Nothing was staged or committed.
