# Agent prompt: measurements, demo recording and video edit on the RTX 3080 dev machine

How to use: on the GPU box, check out the branch `deliverables/senior-report-kit`, open Claude Code at the repo root, and paste everything below the line.

---

You are helping me finish the measurements and demo videos for my senior report on Asclexis. You are on my RTX 3080 dev machine (Windows with WSL2). Follow the repository's `CLAUDE.md`, including its model routing. Everything you need is in `senior-report/`:
- `demo/` holds the recording spec, its config and the demo scripts;
- `todo/` holds the benchmark and real-lab scripts and their notes;
- `outputs/` holds the current report and talk scripts.

Work through the stages in order. Each stage writes a results file to `senior-report/machine-results/`. Stop and ask me whenever a stage says so, or when something fails in a way these steps do not cover.

## Rules (they override anything below)

1. **Git.**
   - Commit only on the branch `deliverables/senior-report-kit`, and only files under `senior-report/machine-results/`. Never touch any other tracked file.
   - Never commit video, audio or recordings. Before Stage 4, add these lines to `.git/info/exclude`:
     - `senior-report/demo/recordings/`
     - `senior-report/demo/run-*/`
     - `senior-report/video/`
   - Ask me before you push.
2. **My real lab data never enters this conversation.** Everything you read is sent to the model provider. So:
   - Never open, print or grep anything under `src/backend/data/` (or `data.real`), any vault, any PDF or CSV of my labs, `truth.csv`, `labels.csv`, or any `--details` file.
   - In Stage 6 you prepare commands only. I run them in my own terminal and paste back aggregates only.
3. **Synthetic data only on camera.**
   - The recording runs with my real `data` folder moved aside.
   - Restore it afterwards and confirm the restore.
4. **Report what happened.** Give each command line, its exit code and the key output. Say when a step is skipped and why. Never estimate a number you did not measure.
5. **No medical advice** in anything you write, narrate or caption.
6. **Third-party skills.** Before installing any skill or plugin:
   - read its `SKILL.md`, its scripts and its licence;
   - pin it to a commit;
   - tell me what it will run.

   Prefer the official Remotion skills and plain `ffmpeg` plus a local Whisper. Never use a skill that uploads media or needs a cloud API key.

## Stage 0: machine facts → `00-machine.md`
- On Windows, run each of these:
  - `systeminfo | findstr /B /C:"OS Name" /C:"OS Version" /C:"Total Physical Memory"`
  - `Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors`
  - `nvidia-smi`
- In WSL: `nproc; free -g; uname -r; python3 --version; ollama --version`.
- Ask me whether this is the only Windows machine I use, and whether I have a Mac.

## Stage 1: model bundle and full backend suite → `01-suite.md`
In `src/backend`:
1. Run `python scripts/download_models.py embedding`.
2. Run the full suite with the repo's venv: `python -m pytest tests/ -p no:cacheprovider -q`.
3. Record the collected, passed, failed and skipped counts.

Confirm that the five embedding tests named in `CLAUDE.md` now pass, and explain any other failure.

## Stage 2: hardware benchmark → `02-hardware.md`
Follow `senior-report/todo/hardware.md` (benchmark plan). From `src/backend` in WSL:
- Run `PYTHONPATH=. python ../../senior-report/todo/hardware-bench/bench_extract.py`, then `bench_embed.py`, `bench_llama.py` and `bench_ollama.py`. Read each script's header and `--help` first.
- Run `llama-bench -m <gguf> -p 512 -n 128 -r 3` at `-t 12` and at `-t 24`, for Qwen3-4B and for Phi-4-mini.
- Measure llama-cpp-python generation speed at `n_threads=12`, and record `n_threads_batch`.
- Record peak RSS at `Llama(n_ctx=16384, n_gpu_layers=0)`.
- Report every repetition, not just the means, and the 1-minute load before each run. Run all of it inside the quiet wrapper (Stage 3).

## Stage 3: quiet-box runs → `03-quietbox.md`
- **Quiet means:** `scripts/quiet_run.sh` passes (1-minute load below 1.5, no test or server process, ports 3000/4173/5173/8000 free).
- **UI timing gates:** in `src/frontend`, run `npx playwright install chromium`, then `bash scripts/quiet_run.sh npx playwright test e2e/ui-gates.spec.ts e2e/ui-shell.spec.ts --project=chromium`. Record each test's result and the load.
- **Generation speed:** run the Qwen3-4B and Phi-4-mini tg128 and pp512 comparison quietly, 3 repetitions each.
- **After each batch:** check that nothing still listens on those ports.

## Stage 4: recorded end-to-end demo → `04-recording.md`
Follow `senior-report/demo/scripts.md`, Part A, section A.7. The config is `senior-report/demo/record-e2e.config.ts`, and the paths in that file are already updated for this layout.
1. Confirm the real model answers on `/explain`, then stop `dev.ps1`.
2. `Rename-Item src\backend\data data.real`.
3. In `src/frontend`, run `npm ci`, then link the frontend modules into `senior-report/demo` as A.7 step 4 describes:
   - `New-Item -ItemType Junction -Path ..\..\senior-report\demo\node_modules -Target (Resolve-Path node_modules)`
   - `package.json` is already there.
4. Do a dry run at pace 0.2 with no model:
   `$env:HC_E2E_REAL_MODEL=''; $env:HC_DEMO_PACE='0.2'; npx playwright test --config ../../senior-report/demo/record-e2e.config.ts --trace off --output ../../senior-report/demo/run-dry`
5. Do the final take:
   `$env:HC_E2E_REAL_MODEL='1'; $env:HC_DEMO_PACE='1'; npx playwright test --config ../../senior-report/demo/record-e2e.config.ts --trace off --output ../../senior-report/demo/run-final`
6. Check `chapters.json`: every chapter `ok`, and no "REAL MODEL step skipped".
7. Keep the "Questions for Clinician" step. Its caption must say that the question lines are not redacted, which is a known defect that is not fixed.
8. Restore my data and confirm it.
9. Record the total length, each chapter's length, whether C4 and C5 used the real model, and the time from question to first token on C5.

## Stage 5: live-demo timing → `05-live-demo.md`
On a synthetic profile only, ask "What is my hemoglobin level?" three times. Record the time to first token and the total time each time. These numbers replace the planned 20 s and 40 s fallback cues in the live-demo notes (`outputs/script-40min.md`, demo slide).

## Stage 6: real-lab accuracy (I run it; you prepare it) → `06-real-lab.md`
1. Read `senior-report/todo/real_lab_eval.md`. Tell me what to prepare:
   - `truth.csv`, labelled by hand from whole reports before I look at the app's output;
   - optionally `questions.csv`;
   - a copy of my data folder;
   - the PDFs.

   Ask me how many reports I will label.
2. Run `python senior-report/todo/real_lab_eval.py --selftest` and `--dry-run` yourself; they use synthetic fixtures only. Then give me the exact real-data command, adding `--reparse` if I have corrected values in the app.
3. Wait. I will paste back the aggregate summary. Write only that, with the counts of reports and rows.

## Stage 7: edit the videos with my own narration → `07-video.md`

The goal is two finished videos built from the Stage 4 recording:
- **A:** the full walkthrough, about 13 to 15 minutes, chapters C0 to C13.
- **B:** a 4 to 5 minute cut that follows the live-demo flow (upload, verify, trends, cited answer, doctor summary), plus the separate C5 and C11 clips I keep as live-demo fallbacks.

### 7.1 Tools
Install these locally, and record each version in `07-video.md`:
- `ffmpeg`;
- a local Whisper: `faster-whisper` (pip) or `whisper.cpp`. Use model `large-v3` or `medium.en` on the GPU;
- Node 20+ for Remotion.

Optional skills, following Rule 6:
- Remotion's official agent skills, `npx skills add remotion-dev/skills` (docs: https://www.remotion.dev/docs/ai/skills). Use them for the title card, chapter cards, lower thirds and the end card, at 1920×1080 and 30 fps.
- A community FFmpeg/Whisper editing skill, only if its licence and scripts check out. Otherwise write the ffmpeg commands yourself.

### 7.2 Narration: I record it, you prepare it
1. From `senior-report/demo/scripts.md` A.3 (the narration text per chapter) and `run-final/**/chapters.json` (each chapter's length), write `senior-report/video/teleprompter.md`. Give each chapter its text, its target length in seconds and a words-per-minute check. Flag any chapter whose text will not fit at about 150 wpm, and propose a trim. Never add claims or numbers that are not in the text.
2. I record one WAV per chapter (`C0.wav` … `C13.wav`, 48 kHz mono) into `senior-report/video/narration/`. Wait for me.
3. Clean the audio:
   - high-pass at 80 Hz;
   - gentle denoise (`afftdn`);
   - two-pass `loudnorm` to −16 LUFS integrated, true peak −1.5 dB;
   - trim leading and trailing silence to 0.3 s.
   Keep the raw files untouched.

### 7.3 Picture edit
1. Cut `video.webm` into chapters at the `chapters.json` offsets. Convert to constant 30 fps (`fps=30`) and scale or pad 1440×900 to 1920×1080 with a neutral background. Do not use frame interpolation (`minterpolate`); it smears UI text.
2. Fit each chapter to its narration:
   - If the narration runs longer, extend the last frame with `tpad=stop_mode=clone`.
   - If it runs shorter, trim the dead time where the script paused. Never cut a verify or answer step.
   - Never speed up more than 1.25×.
3. Transitions:
   - 0.4 to 0.6 s cross-dissolves between chapters (`xfade=transition=fade`);
   - a short fade from black at the start and to black at the end;
   - no flashy wipes.
4. Insert the Remotion chapter cards: about 1.8 s each, the chapter title and one line, and the same style throughout.
5. Mix the narration over the picture. The recording has no app audio. Optional quiet background music must be royalty-free, credited in `07-video.md`, and sit at least 20 dB under the voice.

### 7.4 Transcript and captions
1. Transcribe the final mixed narration with local Whisper into `.srt` and `.vtt`, with word timestamps where available.
2. Compare the transcript with the A.3 text, and fix misheard terms: Asclexis, SQLCipher, FHIR, OCR, ModelRunner, Ollama, Qwen, gemma, MRN, PBKDF2. Never change the meaning.
3. Produce a soft-subtitle MP4 (`mov_text`) for each video. Also burn in captions for video B, since it may play muted in a room.
4. Keep the on-screen captions that the recording script already drew. Where a burned caption and a recorded caption would overlap, move the burned one to the top.

### 7.5 Export and check
1. Export MP4: H.264, CRF 18, `-preset slow`, `yuv420p`, AAC 160 kbps, `+faststart`. Name the files:
   - `asclexis-walkthrough.mp4`;
   - `asclexis-demo-5min.mp4`;
   - `clip-C5-cited-answer.mp4`;
   - `clip-C11-doctor-summary.mp4`.
2. Watch-through checklist, written into `07-video.md` with timestamps:
   - Only the synthetic profile appears, with no real lab value or real profile name.
   - The "Questions for Clinician" caption states the known defect.
   - Narration and captions match.
   - Loudness is about −16 LUFS (measure with `ebur128`).
   - Lengths are on target.
   - No medical advice is spoken or shown.
3. Ask me to watch both videos before anything is called final.

## Finish
1. Write `senior-report/machine-results/SUMMARY.md`: one line per stage giving done, skipped or failed, with the headline number.
2. Commit only `senior-report/machine-results/` on this branch, with a message such as `docs(senior-report): machine results <date>`.
3. Ask me before pushing.
4. Tell me where the four MP4 files and the subtitle files are, so I can upload them myself. Video files never go into git.
