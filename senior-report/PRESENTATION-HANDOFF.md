# Handoff: assemble the narrated 40-minute presentation video

How to use:
1. On the RTX 3080 dev machine, run `git fetch origin && git checkout deliverables/senior-report-kit && git pull`.
2. Record your audio in one take. Read `senior-report/presentation/presentation-script.md` from top to bottom and save it as `senior-report/video/presentation-audio/presentation-take.wav`.
   - Stay silent for about 5 seconds between sections. Don't say "next slide" or anything else in the gap.
   - Slide 5 is two sections: read the lead-in, pause 5 seconds, then read the hand-off. The demo is not part of this take.
   - If you stumble, pause 5 seconds and re-read that whole section. The agent keeps the last reading.
   - (Separate per-slide WAVs, `slide-01.wav` and so on, still work instead.)
3. Open Claude Code at the repo root and paste everything below the line.

This builds on the demo work in `RECORDING-HANDOFF.md`. The demo recording and its narration already exist.

---

You are assembling the narrated recording of my 40-minute senior-project talk, Asclexis, on this machine: Windows with WSL2 and an RTX 3080. Follow the repository's `CLAUDE.md`, including its model routing. Read the Rules section of `senior-report/AGENT-PROMPT.md` first; it overrides everything here.

## Inputs
All paths below are under `senior-report/`.

- **Slides.** `presentation/stills/slide-01-cover.png` to `slide-36-thanks.png` are the 36 main slides, at 1920×1080, in talk order. Use them as they are.
  - Do not re-render or edit them.
  - Slide 5 is already the video version: it says "DEMO" and has no live-demo fallback cue.
- **Script.** `presentation/presentation-script.md` holds the exact words I read for each slide. It is the authority for captions. Never change my words.
- **My audio.** `video/presentation-audio/` holds either one take, `presentation-take.wav`, or the per-slide files already split. With one take, run **Split** below first. Either way, the timeline works from these 37 files:
  - `slide-01.wav` to `slide-36.wav`, except that slide 5 has no `slide-05.wav`;
  - `slide-05-lead.wav` and `slide-05-out.wav`.
- **The demo segment.** This is the 5-minute cut from `RECORDING-HANDOFF.md`: chapters C2, C3, C4, C5 and C11 of the recorded walkthrough, with my chapter narration WAVs (`video/narration/C2.wav` and the others).
  - If `asclexis-demo-5min.mp4` already exists, also render a version of it **without burned-in captions**. Captions are burned once, over the whole talk.
  - If it does not exist yet, build it first, as `RECORDING-HANDOFF.md` describes, and export a caption-free master.
  - Find the existing recordings and narration under `senior-report/video/` and `senior-report/demo/recordings/`. Report the paths you used.

## Split (only for a single take)
I recorded the whole script in one take, with about 5 seconds of silence between sections. There are 37 sections, in script order: slides 1–4, the slide-5 lead-in, the slide-5 hand-off, then slides 6–36.

1. **Find the gaps.** Run `ffmpeg -i presentation-take.wav -af silencedetect=noise=-35dB:d=3 -f null -` and cut at the middle of each silence. Natural pauses inside a slide are shorter than 3 s. If the count is wrong, adjust the noise floor by measuring the take's room tone, not by guessing.
2. **Match by words, not by count.** Transcribe each segment with the same local Whisper used for captions, and match it to a script section by its opening and closing sentences. This catches a missed gap, a split inside a slide and a re-read.
   - Two segments matching one section means I re-read it: keep the last, and list the discarded one.
   - A section with no matching segment means I skipped it: stop and tell me.
3. **Write the 37 files** to `video/presentation-audio/` with the names above, as cut from the take. Leave 0.5 s of the gap at each end. No processing yet; cleaning comes in Audio.
4. **Check durations.** Compare each clip with the "Est. at 145 wpm" column in `presentation-script.md` and flag any more than 30% off. That usually means a bad cut.
5. **Report** a table: section, start and end in the take, duration, estimate, and the match confidence. Keep `presentation-take.wav` untouched.

## Timeline
1. **Slides 1–4, 6–36.** Show each still for the length of its WAV.
   - Add 0.4 s of hold after the speech ends, before the transition.
   - Never cut or speed up my audio. Silence I left at the start or end of a WAV may be trimmed to 0.3 s.
2. **Slide 5, in three parts:**
   - the slide-5 still with `slide-05-lead.wav`;
   - a 0.5 s fade through black into the demo segment, which plays with its own audio;
   - a 0.5 s fade back to the slide-5 still, with `slide-05-out.wav`.
3. **Transitions.** Use a 0.4 s video crossfade between slides, and the fades through black around the demo, but no other effects. No Ken Burns, zooms, motion or sound effects: these are text-heavy slides and must stay readable.
   - Audio never overlaps between slides. Each slide's audio starts after the crossfade has finished.
4. **Chapters.** Add MP4 chapter markers at the start of these slides:
   - 1 "Opening";
   - 3 "Related work";
   - 4 "Part I: the product";
   - 5 "Demo" (at the demo segment's start);
   - 9 "Part II: data and models";
   - 17 "Part III: AI-assisted engineering";
   - 32 "Part IV: open question, limits, next steps";
   - 35 "Close".
5. **No title or end cards.** Slide 1 opens the video and slide 36 closes it. Hold slide 36 for 2 s after its audio.

## Audio
- **Clean each slide's WAV:**
  - high-pass at 80 Hz;
  - gentle noise reduction (RNNoise `arnndn` or `afftdn`, chosen by listening to slide 1);
  - no compression that pumps.
- **Loudness.** Normalise the whole programme to −16 LUFS integrated, true peak ≤ −1.5 dBTP, with two-pass `loudnorm`. The demo segment's narration must sit at the same loudness as the slides: measure it, then match it.
- **Room tone.** If clicks or breaths sit at the edges of WAVs, fade each WAV in and out by 30 ms.

## Captions
- Transcribe with local Whisper (faster-whisper or whisper.cpp, `large-v3` on the GPU). Then correct every cue against `presentation-script.md` for the slides and `demo/narration-script.md` for the demo.
  - The words must match the scripts exactly, including spellings such as Asclexis, SQLCipher, Tesseract, Phi-4-mini, Qwen3-4B, gemma3:12b and qwen3:8b.
  - Report the word error rate before correction.
- **Cue layout:** at most 2 lines and 42 characters per line, 1–6 s per cue, no cue across a slide boundary.
- **Output:**
  - `asclexis-presentation-40min.srt` and `.vtt`, as soft captions;
  - burn them into a second export, placed in the bottom 12% of the frame with a semi-opaque dark box, so they never cover slide text. Check slides 10, 15 and 31 especially, since they have the most content near the bottom.

## Export
- `asclexis-presentation-40min.mp4`: no burned captions, soft SRT track, with the chapters.
- `asclexis-presentation-40min-captioned.mp4`: burned captions, with the chapters.
- Both as H.264 at CRF 18, `yuv420p`, 1920×1080 at 30 fps, AAC 160 kbps, `+faststart`. Use `-tune stillimage` for the slide segments.
- Use Remotion's official skills (`npx skills add remotion-dev/skills`) or plain ffmpeg, whichever you set up for the demo. Prefer ffmpeg if Remotion would mean re-rendering text over the stills. Read and pin any third-party skill before installing it, as the Rules say. Nothing may upload media or need a cloud API key.

## Verify before you call it done
Record each command, its exit code and its key output in `senior-report/machine-results/08-presentation.md`.

1. Run `ffprobe` on both MP4s. Report:
   - the duration, which must be under 40:00;
   - the stream specs;
   - the chapter list with timestamps.
2. Run `ffmpeg -af ebur128` over the final audio. Report integrated LUFS, true peak, and loudness range.
3. Make a table of each slide's start time and duration. Compare it with the per-slide target times in `presentation-script.md`, and flag any slide more than 15% off.
4. Extract one frame from the middle of each slide segment and one every 30 s of the demo. Look at them yourself:
   - every still is the right slide, in order;
   - no caption covers slide text;
   - the demo is captioned only once.
5. List any WAV you trimmed by more than 0.5 s, and anything you could not do.

## Stop and wait for me
1. Before you start, if any expected WAV is missing or any slide WAV is under 5 s. That probably means a bad take.
2. After **Split**, if any section is missing or any match is uncertain. Show me the split table either way before assembling.
3. Before anything is called final, so I can watch both MP4s.

## Git
- Never commit video, audio, or caption files. `video/` and media extensions are git-ignored in `senior-report/.gitignore`.
- Commit only `senior-report/machine-results/08-presentation.md`, and ask me before pushing.

When done, tell me where the two MP4s and the caption files are, so I can upload them myself.
