# Stage 7: video edit (2026-12-11)

**Status: built, waiting for the owner to watch. Nothing here is final.**

The owner recorded his narration on 2026-12-11 as 24 MP4 files in `C:\Users\DangT\Videos\Asclexis\`. They were C0-C13 and X0-X9, with `x5` and `x8` in lower case. Each file has a black picture and 48 kHz stereo AAC voice. The owner said he improvised where the scripted wording was awkward. So the captions follow the spoken words, not A.3. Every improvised claim is listed below for the owner to decide on. None was cut.

## Outputs

These files are copied to `C:\Users\DangT\Videos\Asclexis\final\` (`cmp` confirmed each one identical to its source). The working copies are in `~/hc-video-work/out/` in WSL. None of them is in git.

| File | ffprobe duration | ebur128 integrated | LRA | true peak | blackdetect (d ≥ 0.3 s, pix_th 0.10) | captions |
|---|---|---|---|---|---|---|
| `asclexis-walkthrough.mp4` (A, C0-C13) | 855.033 s (14:15) | -16.6 LUFS | 5.1 LU | -1.3 dBFS | none | soft, 102 cues |
| `asclexis-demo-5min.mp4` (B) | 297.533 s (4:58) | -16.6 LUFS | 4.6 LU | -1.3 dBFS | none | soft + burned, 53 cues |
| `clip-C5-cited-answer.mp4` | 90.533 s | -16.6 LUFS | 4.8 LU | -1.4 dBFS | none | soft, 10 cues |
| `clip-C11-doctor-summary.mp4` | 80.500 s | -16.7 LUFS | 6.7 LU | -1.4 dBFS | none | soft, 6 cues |
| `asclexis-extras.mp4` (X0-X9, added 2026-12-11) | 538.700 s (8:59) | -16.7 LUFS | 4.6 LU | -1.2 dBFS | none | soft, 63 cues |

All five files share these properties:
- Video: H.264, 1920x1080, 30 fps, yuv420p, CRF 18, `-preset slow`.
- Audio: AAC, 48 kHz, mono, `-b:a 160k`. The measured average bitrate is 54 to 140 kb/s, because the long silent stretches cost almost nothing.
- Subtitles: a `mov_text` track tagged `eng`, plus `+faststart`.
- Each file has an `.srt` and a `.vtt` beside it.

Commands: `scripts/verify.py` runs `ffprobe`, `ffmpeg -af ebur128=peak=true` and `ffmpeg -vf blackdetect=d=0.3:pix_th=0.10` on each output. The table above is its output.

The scripts are in `~/hc-video-work/scripts/`: `clean.py`, `transcribe.py`, `build.py`, `verify.py` and `flags.py`. The Remotion project is in `~/hc-video-work/remotion/`.

## Tools (7.1)

| Tool | Version |
|---|---|
| ffmpeg | 6.1.1-3ubuntu5 |
| faster-whisper / ctranslate2 | 1.2.1 / 4.9.2 (existing venv `~/venvs/whisper`), CUDA on the RTX 3080 (driver 621.24) |
| Whisper model | `Systran/faster-whisper-large-v3` (snapshot `edaa852e`), float16. Cross-check: `mobiuslabsgmbh/faster-whisper-large-v3-turbo` |
| Node | v26.2.0 |
| Remotion | 4.0.549 (`remotion`, `@remotion/cli`, `@remotion/renderer`, `@remotion/bundler`; npm, in `~/hc-video-work/remotion`). Rendering used the existing Chromium `~/.cache/ms-playwright/chromium-1200` binary. Playwright itself was not run. Licence: Remotion's licence is free for individuals; this is an individual's capstone |
| Fonts | Fraunces and Source Sans 3 (OFL), copied from the app's own `@fontsource-variable` packages. For libass, Source Sans 3 was instanced to weight 600 as a TTF |

No agent skills were installed. Remotion's skills and the community skills are optional under Rule 6, and neither was needed. No media left the machine.

## Audio (7.2)

- **Extraction:** `ffmpeg -i Cn.mp4 -vn -ac 1 -ar 48000 -c:a pcm_s24le`. The raw WAVs are in `senior-report/video/narration/Cn.wav` and the cleaned ones in `senior-report/video/narration/clean/` (git-ignored by `senior-report/.gitignore` `video/`). The original MP4s were not modified.
- **Chain:** `highpass=f=80`, then `afftdn=nr=10:nf=-50:tn=1`, then a trim to 0.3 s of silence before and after the speech (silencedetect at -45 dB), then a two-pass `loudnorm=I=-16:TP=-1.5:LRA=11`.
- **Raw input loudness:** -30.5 to -43.1 LUFS. That needs about 24 dB of gain, so `loudnorm` fell back from `linear` to `dynamic` mode on every file. That mode is a gentle AGC plus limiter.
- **Per-file result:** -15.9 to -17.5 LUFS, true peak -1.4 to -1.5 dBFS.
- **Music:** none. The optional music was skipped.

## Picture (7.3)

### Recording layout and chapter cards
- The source is the Stage 4 VP8 recording at 1440x900 and 25 fps. It was converted with `fps=30` (frame duplication, no `minterpolate`), scaled to 1728x1080 with lanczos, and pillarboxed to 1920x1080 on the app's `surface-2` colour `#efede7`.
- **Chapter cards replace the recording's own cards.** The recording already draws a 1.8 s navy title card at the start of every chapter; scene cuts put them at start+1.72 s. Stacking a second card on top would have doubled every chapter opening. So each recorded card is cut out and replaced by a Remotion card in the same slot. The footage windows come from scene detection, not the ±1 s `chapters.json` offsets.
- **Card design.** The cards use the app's light tokens:
  - paper `#f6f5f1`, ink `#1c1b19` / `#4f4c46`, teal accent `#1d6b5e`;
  - Fraunces for titles and Source Sans 3 for text;
  - a small-caps kicker ("Chapter 6 of 14"), a teal rule, the title, one line (the recording's own chapter subtitle, reused word for word), and a footer reading "Asclexis · synthetic data only / Educational, not medical advice";
  - text rises 10 px and fades in. There are no wipes.
- **Card timing:** each card file is 2.8 s and joins the footage with 0.5 s `xfade=fade` dissolves, so it is fully visible for about 1.8 s. The title card is 4.5 s and the end card 5.5 s. Each video fades in from black over 0.5 s and out to black over 0.8 s.

### Lower thirds and overlays
- **"Danny Tran · Narration · Asclexis senior project":** at the start of A, B and the extras. The clips get "Recorded run, 4 December 2026 · Same flow as the live demo · synthetic profile" instead.
- **C11 defect banner, required.** It reads "Known defect, not fixed: the question lines in this summary are not redacted." It is in the caution colours at the top centre, from 637.1 s to 649.8 s of the source. In the outputs that is:
  - A: 11:23 to 11:36;
  - B: 3:48 to 4:01;
  - clip-C11: 0:03 to 0:15.

  The question lines scroll out of view about 2 s before the banner ends, and I left it that way.
- **X1 caption cover.** The recorded caption "Voice logging: speech stays in the browser. Off by default." is covered from 53.95 s to 58.45 s of the source by a box in the same caption style reading "Voice logging: off by default." (as decided in `04-recording.md`). In the extras output that is 0:55.4 to 0:59.9.

### Fitting the narration to the picture
The owner decided on 2026-12-05 (teleprompter): "keep the full footage … on-screen captions carry the quiet stretches". So A and the extras keep every second of footage. Nothing is trimmed and nothing is sped up.

Narration starts 0.5 s into each chapter's footage. Because the improvised narration is longer and ordered differently from A.3, I added the following:

| Chapter | What | Why |
|---|---|---|
| C2 | Holds 10.1 s at 100.6 s (the FHIR import is done) and 7.8 s at 104.0 s (the visit summary is imported) | The upload steps now appear as they are named |
| C3 | Holds 8.0 s at 174.5 s ("Not yet checked") and 4.0 s at 178.9 s | The opening aside about patient data ran 8 s before the first value is mentioned |
| C6 | Hold 13.0 s at 392.6 s, with the suggestions on screen | Covers the opening personal aside, 14 s |
| C11 | 7.0 s of silence inserted before the sentence "The visit prep packet…" | The narration was ahead of the picture |
| C13 | End frame cloned for 4.9 s | The narration (26.3 s) is longer than the footage (23.2 s) |
| X2 | End frame cloned for 14.3 s (history view) | The narration (45.7 s) has a 28 s roadmap aside |
| X4 | 4.5 s of silence inserted before "It unlocks the records…" | The narration was ahead of the picture |
| X5 | Hold 6.0 s at 251.0 s, before the consent dialog | |
| X6 | Hold 31.0 s at 313.0 s, with the model tiers and hardware panel on screen | Covers the 30 s accessibility and "original goal" aside |

Every hold is on a static frame. I checked each one in a still: no spinner and no half-drawn page. None cuts a verify step or an answer step.

### B (five-minute demo)
B follows the live-demo flow: title, C0 intro, then cards "Step 1-6 of 6" for upload (C2), verify (C3), trends (C4), cited answer (C5), doctor summary (C11) and close (C13), then the end card.

B trims dead time after the narration: each chapter's footage ends at about narration + 1.8 s. Two parts are protected:
- C4 is kept to 45 s so that the generated interpretation card is on screen. I checked a still at 2:53.
- The verify click (C3), the cited answer and the dosing refusal (C5), and the strict-redaction preview (C11) all fall inside the kept footage.

Burned captions use libass with Source Sans 3 600, 46 px, white on 84 % ink `#1c1b19` boxes, at the top centre. The recording's own captions are bottom left, so nothing overlaps. While the C11 banner is up, the captions drop to a second row below it. I checked a still at 3:53.

### Clips
`clip-C5` and `clip-C11` are the A chapters on their own: card, the full chapter footage, narration, soft subtitles, and the C11 banner. The narration is kept in them. If they play during the live talk, mute the player.

## Transcript and captions (7.4)

### Transcription
- Each cleaned chapter WAV was transcribed with large-v3 (`beam_size=5`, `word_timestamps=True`, `condition_on_previous_text=False`, `language=en`). The initial prompt held the proper-term list.
- Timestamps were placed on the final timeline with an offset: the chapter's position plus any inserted delay. This replaces transcribing the final mix. It is the same audio, and it avoids cross-chapter bleed.
- Words below 0.6 confidence were re-checked against large-v3-turbo with no prompt.
- The raw output is in `senior-report/video/narration/whisper-large-v3-raw.json`.

### Corrections made
Proper terms: Asclexis (heard as "aslexis", "SLEXIS", "Slexis", "SLEXUS", "As Lexa's"), FHIR, lisinopril, cloud runner.

I also fixed clear mishearings. Each one is listed here so the owner can reverse it:

| Ch | Heard | Caption | Confidence |
|---|---|---|---|
| C0 | "product pad can cause into the cloud" | "product path calls into the cloud" | likely |
| C2 | "users can test our order" | "users can see tests ordered" | **uncertain**; turbo heard "users detest that are ordered" |
| C2 | "start uncheck" | "start unchecked" | sure |
| C3 | "pasting data" | "patient data" | turbo agrees |
| C4 | "the last PDF" | "the lab PDF" | likely |
| C5 | "my own test in here" | "my own tasks. In here" | likely |
| C6 | "node", "test", "data", "stays" | "note", "task", "date", "says" | likely |
| C7 | "Each of the core links … and so whether … would weigh" | "cards … shows … wait" | turbo agrees on "card" |
| C9 | "visit node", "start a dis-improper node" | "visit note", "start lisinopril" | likely |
| C11 | "confirmed, gated," | "confirm-gated" | sure |
| X1 | "streak and batch data", "whether streak counts or so" | "badge dates", "are shown" | likely |
| X2 | "Send text", "the chat that a messages system" | "Send Test", "the chat and messages systems" | likely |
| X3 | "opens the full file", "As soon as a new one" | "opens the profile", "Issuing a new one" | turbo heard "the file" / "Issuing" |
| X5 | "a wrecker" | "a record" | turbo agrees |
| X6 | "training data experts" | "training data exports" | sure |
| X7 | "The confirmation is named the files" | "The confirmation names the file" | likely |
| X8 | "trans", "the result still taps" | "trends", "the Results tab" | likely |
| X9 | "drawaway" | "throwaway" | sure |

Left as heard, for the owner to correct:
- X2 "Metamuse, Flawed Do It, or OpenAI's Dots": three product names I cannot resolve.
- C6 "anything of the mean".
- C3's closing "Thank you." (confidence 0.13; the turbo model heard "You"). It may be a stray take-end; it is captioned because it is in the audio.

## Improvised content to review (not in A.3 or the report)

I did not cut any of these. The timestamps are where the caption starts.

Order: the high-priority items first, then the rest.

| # | Where (A unless noted) | Spoken (as captioned) | Why flagged |
|---|---|---|---|
| 1 | C6, 7:04 | "As someone that struggles with ADHD as well as an influx of medical requirements…" | A personal health disclosure in a public video. Not in the report. Owner's call |
| 2 | C10, 10:50 | "The pin item shows a raw ID instead of a title, that is the only known rough edge." | **Inaccurate.** A.8 and 04-recording list other defects, and the C11 question-line defect is captioned two minutes later. Suggest cutting "the only" or the clause |
| 3 | X2, extras 1:52-2:16 | "One of the many backlog items … when user opt-in for a cloud setup, … integrate it with any of the chat and messages systems … a local assistant be able to actively schedule tasks. Very similar to Metamuse, Flawed Do It, or OpenAI's Dots." | A roadmap claim that is not in the report and leans against the local-first message. It names third-party products. The names are unclear |
| 4 | C13, 13:49 (B 4:31) | "For every single query, it is grounded and cited with its own sources" | Overclaim: in C5 the follow-up abstained with 0/0 claims verified, and an abstain is not cited |
| 5 | C12, 12:58 | "if it were on, a strict redaction **can be** applied" | Weaker than D12 and A.3, where strict redaction applies on every call |
| 6 | C5, 5:58 (B 3:23, clip 0:26) | "because we do not have the authorities to provide medical knowledge" | New reason, worded as "medical knowledge" rather than "medical advice" |
| 7 | C5, 5:45 (B 3:10) | "…tied to a record or the assistant would refuse" | A.3 says "abstains". Refusal is the dosing behaviour, not the grounding behaviour |
| 8 | C8, 9:04 | "Every single answers or queries to the local models … are restricted to whichever user is logged in and whichever key is authorized." | A new isolation claim. It is plausible (ISO rows) but not in A.3 |
| 9 | C7, 8:37 | "…it has to link back to a verified date that are checked" | A.3 says undated items wait in a tray. "Verified date" is a new claim |
| 10 | X6, extras 5:40-6:05 | "This is to ensure accessibility … targeting those without a powerful hardware … The original goal of Asclexis is to provide accessibility for people without medical knowledge…" | A mission and goal statement not in the report. The report's stated motivation is privacy |
| 11 | X6, extras 6:12 | "By selecting the model, you can also run hardware check to see which model your machine could handle" | A new functional claim. The screen does show a "Recommended tier" |
| 12 | X5, extras 4:45 | "Data donations for the sake of development" | A purpose claim not on screen and not in the report |
| 13 | C0, 0:22 | "…nothing in the product path calls into the cloud **unless the user opts in**" | New qualifier. It is accurate (D12 opt-in runner), but wording differs from A.3 |
| 14 | C1, 0:50 / 0:56 | "the user's patient's record cannot be opened. And that is a disclaimer that we would have just to protect privacy." | Awkward wording; no factual change |
| 15 | C3, 3:12 | "accuracy is one of the priorities that we value the most" | New framing; no figure |
| 16 | C11, 11:44 | "My own CSV and JSON downloads are the only exceptions" | Matches D3; listed only because it is reworded |

**Medical advice in the narration:** none found. No diagnosis, no dosing and no "you should take" was spoken; the dosing question is mentioned only as refused.

**Medical-adjacent text on screen.** This is app output, not narration, and it was flagged in Stage 4. The C4 interpretation card reads "Elevated fasting glucose may indicate prediabetes or diabetes. Consult your healthcare provider, who can explain whether further testing is needed." It is visible in:
- A from about 4:52 to 5:32;
- B from 2:41 to the end of the trends step, checked in a still at 2:53.

## Fit between picture and narration

Fits that are weak and still in the cut:
- **X6:** a 31 s freeze on the model-tier page during the aside, then about 20 s with no narration at the end.
- **X2:** a 14.3 s freeze at the end, during the roadmap aside.
- **C6:** the line "tasks exist only if the user accepts it" comes about 15 s after the accept click.
- **C4:** "the explanation is in plain language" is said about 6 s before the card renders.

Several A chapters have long quiet tails, carried by the on-screen captions as the owner decided on 2026-12-05:

| Ch | Narration | Footage |
|---|---|---|
| C3 | 30.7 s | 70.2 s |
| C9 | 24.0 s | 58.2 s |
| C10 | 21.2 s | 48.2 s |
| C11 | 33.0 s | 78.2 s |
| C12 | 29.5 s | 58.2 s |

## Watch-through checklist (7.5)

I checked this from stills and contact sheets, not by watching each video in real time.

| Check | Result |
|---|---|
| Only synthetic profiles | Seen: Demo Patient 2114, Demo Guest 2111 / 2114 / 2106, Demo Extras 2219 (the unlock lists in A around 12:56 to 13:20 and in the extras around 8:20). Values are the synthetic glucose, HbA1c and hemoglobin set. The recording's synthetic recovery code is legible in C1 and C12 |
| Machine details on screen | The X6 Hardware Detection card shows the box's RAM, cores, CPU and GPU. The Environment card's account path was masked during the recording |
| "Questions for Clinician" caption states the known defect | Yes: the banner in A at 11:23-11:36, in B at 3:48-4:01 and in clip-C11 at 0:03-0:15. Checked in stills at A 11:24 and B 3:53 |
| Narration and captions match | Captions come from the spoken audio. Corrections are listed above. Uncertain spots: C2 "see tests ordered", the X2 product names, C6 "of the mean" |
| Loudness about -16 LUFS | -16.6 to -16.7 LUFS integrated on all five (table) |
| Lengths | A 14:15 (target 13-15); B 4:58 (target 4-5); extras 8:59; C5 clip 1:31; C11 clip 1:21 |
| No medical advice spoken or shown | None spoken. The C4 app card wording is flagged above |
| Chapter cards | Looked at a still of every card (A: 15, extras: 11, B: 8, clips: 2). The titles and numbering are right |
| Black frames | blackdetect found no run of 0.3 s or more in any output, so the only black is the 0.5 s fade in and the 0.8 s fade out |

## Not checked
- I did not listen to any audio. Every audio judgement (denoise quality, the pumping that dynamic `loudnorm` can cause, breaths, the possible "thank you" in C3) rests on numbers and transcripts, not on hearing.
- The videos were not played back in real time on Windows, so player compatibility is untested.
- I did not frame-step every transition, or every second of the trimmed B footage beyond the stills named above.
- Caption timing: I spot-checked the first cues and the stills. I did not compare each of the 234 cues against the audio by ear.
- The `.vtt` files were not validated in a browser.
