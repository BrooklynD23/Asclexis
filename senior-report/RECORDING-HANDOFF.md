# Handoff: record and edit the Asclexis demo videos

How to use:
1. On the RTX 3080 dev machine, run `git fetch origin && git checkout deliverables/senior-report-kit`.
2. Open Claude Code at the repo root.
3. Paste everything below the line.

The full measurement run (test suite, benchmarks, real-lab evaluation) is a separate prompt in `AGENT-PROMPT.md`.

---

You are recording and editing the demo videos for my senior project, Asclexis, on this machine: Windows with WSL2 and an RTX 3080. Follow the repository's `CLAUDE.md`, including its model routing. Your full instructions are in `senior-report/AGENT-PROMPT.md`. Do these stages from it, in order:

1. **Stage 4.** Record the end-to-end demo with the real local model, using `senior-report/demo/record-e2e.config.ts` and `senior-report/demo/scripts.md` Part A.7.
2. **Stage 5.** Time the live-demo answer: "What is my hemoglobin level?", three times, on a synthetic profile.
3. **Stage 7.** Edit the videos with my narration. I have read `senior-report/demo/narration-script.md` and recorded one WAV per chapter into `senior-report/video/narration/` (`C0.wav` to `C13.wav`). Skip writing a teleprompter (7.2 step 1): that script is the narration, and you never change my words. Clean the audio, cut and fit each chapter to my recording, add transitions and Remotion chapter cards, caption with local Whisper (corrected against the script) and export.

Skip Stages 0 to 3 and 6. Read the Rules section of `AGENT-PROMPT.md` first; it overrides everything else. In short:
- **Real data.** My real lab data must never enter this conversation. Before recording, run `Rename-Item src\backend\data data.real`. Afterwards, restore it and confirm the restore. Never open, print or grep `data`, `data.real`, any vault or any lab file.
- **On camera.** Show synthetic data only. Keep the "Questions for Clinician" step, with a caption saying its question lines are not redacted, which is a known defect that is not fixed.
- **Third-party skills.** Read each skill's `SKILL.md`, scripts and licence, and pin it to a commit, before installing. Prefer Remotion's official skills (`npx skills add remotion-dev/skills`), and use plain ffmpeg plus a local Whisper (faster-whisper or whisper.cpp) for the rest. Never use anything that uploads media or needs a cloud API key.
- **Git.** Never commit video, audio or recordings. Those paths are git-ignored in `senior-report/.gitignore`. Commit only `senior-report/machine-results/04-recording.md`, `05-live-demo.md` and `07-video.md` on this branch, and ask me before pushing.
- **Evidence.** Record each command, its exit code and its key output. Never estimate a number you did not measure.
- **Content.** No medical advice anywhere in narration or captions.

Deliverables:
- `asclexis-walkthrough.mp4`, about 13 to 15 minutes;
- `asclexis-demo-5min.mp4`, following the live-demo flow, with burned-in captions. Build it from chapters C2, C3, C4, C5 and C11 with their own narration files, trimmed of waiting time; it is the fallback for the 5-minute demo slot in the 40-minute talk;
- `clip-C5-cited-answer.mp4`;
- `clip-C11-doctor-summary.mp4`;
- `.srt` and `.vtt` caption files for each.

Export as H.264 at CRF 18, `yuv420p`, AAC 160 kbps, `+faststart`, 1920×1080 at 30 fps.

Stop and wait for me at two points:
1. Before Stage 7, if any of `C0.wav` to `C13.wav` is missing from `senior-report/video/narration/`, so I can record it.
2. Before anything is called final, so I can watch both videos.

When done, tell me where the MP4 and caption files are, so I can upload them myself. Also give me the measured C5 time to first token and the Stage 5 timings, which replace the planned 20 s and 40 s fallback cues in the live-demo notes.
