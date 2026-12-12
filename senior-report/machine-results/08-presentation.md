# 08 — Narrated 40-minute presentation

Date: 2026-12-12. Machine: WSL2, RTX 3080. Status: both MP4s built, waiting for the owner to watch them. Not final.

## Inputs actually received

The owner recorded 12 MP4 files with a black picture and 48 kHz stereo AAC voice, not one `presentation-take.wav`.
They are in `C:\Users\DangT\Videos\PResentation Record\`: `1`, `2`, `3`, `4`, `5.1 lead`, `5.2 Out`, `6`, `7`, `8`, `9`, `10 - 30`, `31-35`.
The originals were not modified.

| Step | Command | Exit | Key output |
|---|---|---|---|
| Extract audio | `ffmpeg -i "<n>.mp4" -vn -c:a pcm_s16le video/presentation-audio/source/<n>.wav` (12 files) | 0 | 12 WAVs, 58:30 in total |
| Gap count | `ffmpeg -i <n>.wav -af silencedetect=noise=-35dB:d=3 -f null -` | 0 | `10_-_30`: 22 gaps for 21 sections; `31-35`: 3 gaps for 6 sections; single files 0–1 |
| ASR pass 1 | faster-whisper 1.2.1, large-v3, CUDA fp16, word timestamps | 0 | repetition loops in the long file ("Citation Marker" ×14, "github" ×9) |
| ASR pass 2 (`10_-_30`) | same, plus `vad_filter=True`, `condition_on_previous_text=False` | 0 | loops gone; it recovered the slide-24 opening that pass 1 dropped (1554.8 s) |
| Cut | `ffmpeg -i <src>.wav -ss <s> -to <e> -c:a pcm_s16le <section>.wav` | 0 | 37 files in `video/presentation-audio/` |

Sections were matched by their opening and closing sentences, not by gap count. No section is missing, and no re-read was found, so no segment was discarded.
Repeated phrases in pass 1 were Whisper loops, not re-reads. Pass 2 did not show them.
Cuts sit at the middle of each gap. Each clip keeps up to 0.5 s of the gap at each end, as cut, with no processing.

## Split table

Times are positions in the source file. "Off" compares the clip with the "Est. at 145 wpm" column.

| Section | Source file | Start | End | Duration | Est. 145 wpm | Off | Flag >30% | Match | Note |
|---|---|---|---|---|---|---|---|---|---|
| slide-01 | 1.wav | 0:00.2 | 0:45.9 | 0:45.7 | 0:21.0 | +118% | FLAG | high |  |
| slide-02 | 2.wav | 0:01.9 | 2:11.1 | 2:09.2 | 1:03.0 | +105% | FLAG | high | ends 'Thank you for watching this video.' |
| slide-03 | 3.wav | 0:00.0 | 2:35.5 | 2:35.5 | 1:02.0 | +151% | FLAG | high |  |
| slide-04 | 4.wav | 0:00.3 | 1:40.7 | 1:40.4 | 0:52.0 | +93% | FLAG | high |  |
| slide-05-lead | 5.1_lead.wav | 0:00.3 | 0:28.4 | 0:28.0 | 0:21.0 | +34% | FLAG | high |  |
| slide-05-out | 5.2_Out.wav | 0:00.2 | 0:37.3 | 0:37.1 | 0:19.0 | +95% | FLAG | high |  |
| slide-06 | 6.wav | 0:01.8 | 2:02.9 | 2:01.1 | 0:58.0 | +109% | FLAG | high |  |
| slide-07 | 7.wav | 0:00.9 | 1:35.5 | 1:34.6 | 0:58.0 | +63% | FLAG | high |  |
| slide-08 | 8.wav | 0:01.1 | 1:31.8 | 1:30.7 | 0:57.0 | +59% | FLAG | high |  |
| slide-09 | 9.wav | 0:01.3 | 1:12.6 | 1:11.3 | 0:44.0 | +62% | FLAG | high |  |
| slide-10 | 10_-_30.wav | 0:01.1 | 1:53.7 | 1:52.5 | 1:16.0 | +48% | FLAG | high |  |
| slide-11 | 10_-_30.wav | 1:57.0 | 4:30.3 | 2:33.4 | 1:07.0 | +129% | FLAG | high | opens with its title, then a 3 s pause |
| slide-12 | 10_-_30.wav | 4:33.7 | 6:58.5 | 2:24.8 | 1:05.0 | +123% | FLAG | high |  |
| slide-13 | 10_-_30.wav | 7:03.3 | 8:21.9 | 1:18.6 | 0:53.0 | +48% | FLAG | high |  |
| slide-14 | 10_-_30.wav | 8:31.9 | 10:03.4 | 1:31.5 | 1:05.0 | +41% | FLAG | high |  |
| slide-15 | 10_-_30.wav | 10:21.0 | 12:02.4 | 1:41.4 | 1:14.0 | +37% | FLAG | high |  |
| slide-16 | 10_-_30.wav | 12:12.8 | 13:34.9 | 1:22.1 | 0:46.0 | +78% | FLAG | high |  |
| slide-17 | 10_-_30.wav | 13:40.4 | 15:12.1 | 1:31.7 | 0:58.0 | +58% | FLAG | medium | 2.0 s gap before slide 18 |
| slide-18 | 10_-_30.wav | 15:13.1 | 17:00.0 | 1:46.9 | 0:47.0 | +127% | FLAG | high |  |
| slide-19 | 10_-_30.wav | 17:02.8 | 19:16.1 | 2:13.3 | 0:52.0 | +156% | FLAG | high |  |
| slide-20 | 10_-_30.wav | 19:20.9 | 20:30.7 | 1:09.8 | 0:47.0 | +49% | FLAG | high |  |
| slide-21 | 10_-_30.wav | 20:35.4 | 22:44.2 | 2:08.8 | 0:51.0 | +153% | FLAG | high |  |
| slide-22 | 10_-_30.wav | 22:54.1 | 24:16.5 | 1:22.3 | 1:10.0 | +18% |  | high |  |
| slide-23 | 10_-_30.wav | 24:20.1 | 25:50.0 | 1:29.9 | 0:50.0 | +80% | FLAG | high |  |
| slide-24 | 10_-_30.wav | 25:54.3 | 27:09.6 | 1:15.3 | 1:06.0 | +14% |  | high |  |
| slide-25 | 10_-_30.wav | 27:16.0 | 28:42.1 | 1:26.1 | 0:49.0 | +76% | FLAG | high |  |
| slide-26 | 10_-_30.wav | 28:45.7 | 30:31.0 | 1:45.3 | 1:12.0 | +46% | FLAG | low | no pause before slide 27: cut mid-flow before 'So what did the harness do' |
| slide-27 | 10_-_30.wav | 30:31.0 | 31:57.7 | 1:26.7 | 1:08.0 | +27% |  | medium | starts with no pause; ends 'quality of, quote...' |
| slide-28 | 10_-_30.wav | 32:05.7 | 33:21.4 | 1:15.7 | 0:46.0 | +65% | FLAG | medium | starts mid-sentence 'of the data we did record' |
| slide-29 | 10_-_30.wav | 33:30.3 | 34:40.8 | 1:10.5 | 0:47.0 | +50% | FLAG | high |  |
| slide-30 | 10_-_30.wav | 34:43.2 | 36:16.7 | 1:33.4 | 1:02.0 | +51% | FLAG | high |  |
| slide-31 | 31-35.wav | 0:00.2 | 1:05.1 | 1:04.9 | 0:46.0 | +41% | FLAG | high |  |
| slide-32 | 31-35.wav | 1:10.3 | 2:34.4 | 1:24.1 | 0:54.0 | +56% | FLAG | high |  |
| slide-33 | 31-35.wav | 2:39.1 | 4:28.0 | 1:48.9 | 1:21.0 | +34% | FLAG | high |  |
| slide-34 | 31-35.wav | 4:29.3 | 5:25.9 | 0:56.6 | 0:43.0 | +32% | FLAG | high | 2.3 s gap before |
| slide-35 | 31-35.wav | 5:27.3 | 7:00.8 | 1:33.5 | 1:00.0 | +56% | FLAG | medium | 1.8 s gap before slide 36 |
| slide-36 | 31-35.wav | 7:01.6 | 7:21.2 | 0:19.6 | 0:06.0 | +227% | FLAG | medium | 'And again, thank you for watching...' |

Total voice 56:01.2 across 37 clips; flagged 34

## Blockers found at Split

1. **Length.** The voice totals 56:01. With the 4:58 demo cut and transitions, the video would be about 61:30, so it can't stay under 40:00 without cutting the owner's audio, and the brief forbids that.
2. **Script match.** The narration is largely improvised. The brief says captions must match `presentation-script.md` exactly, but that can't be done without captions that differ from the audio. The demo precedent (`07-video.md`) captioned the spoken words.
3. **Pause-less boundaries.** The 26→27 and 27→28 boundaries have no 3 s gap, so those cuts have low or medium confidence.

## Owner decisions after Split (2026-12-12)

- Captions follow the spoken words. Only misheard words are fixed.
- Assemble now. The video may run over 40:00. Shorten it where possible without cutting speech.
- Add short on-screen explanation notes for dense slides. This was added mid-build.

## Assembly

Work folder: `~/hc-pres-work/` in WSL, outside git. Scripts: `clean.py`, `assemble.py`, `captions.py`, `tx.py`.

| Step | Command | Exit | Key output |
|---|---|---|---|
| Caption-free demo | `python3 build_nocap.py B` (copy of `~/hc-video-work/scripts/build.py`, two lines changed: no subtitle burn, new name) | 0 | `asclexis-demo-5min-nocaptions.mp4`, 297.533 s, same as the captioned original |
| Clean | `python3 clean.py`: `highpass=f=80,afftdn=nr=10:nf=-50:tn=1` (the same chain as the demo narration), edge silence trimmed to 0.3 s, pauses of 2.0 s or more shortened to 1.2 s, 30 ms edge fades, fixed gain to -16 LUFS per clip | 0 | 3361.2 s in, 3324.0 s out (-37.2 s) |
| Transcribe | `tx.py`: faster-whisper large-v3, CUDA fp16, VAD, `condition_on_previous_text=False`, on the cleaned clips | 0 | 37 JSONs with word timestamps |
| Correct | A Sonnet agent fixed misheard terms only. Audit trail in `~/hc-pres-work/txt/fixed/CHANGES.md` | 0 | 187 word changes; `um` and `uh` removed |
| Captions | `python3 captions.py` | 0 | 770 cues; WER before correction 3.4% (247/7194 words, raw Whisper against the corrected spoken text); 3 cues under 1.0 s |
| Plan | `python3 assemble.py plan` | 0 | 75 segments, 60:52.93 |
| Video | `python3 assemble.py render master` and `render captioned`: one x264 segment per still or transition (`-tune stillimage`, CRF 18), joined with `concat -c copy` | 0 | 109,588 frames = 3652.933 s, matching the plan |
| Audio | `python3 assemble.py audio`: each clip at fixed gain to -16 LUFS; demo audio gain -16 - I(demo) - 1.6 dB; programme pre-gain +3.8 dB, then `alimiter=limit=0.70:attack=5:release=50`, then two-pass `loudnorm=I=-16:TP=-1.8:LRA=11` | 0 | pass 1 I -16.09, TP -2.22; pass 2 `linear` |
| Mux | `python3 assemble.py mux ...` | 0 | both MP4s 3652.933 s |


### Chapters (both MP4s)

| Start | Title |
|---|---|
| 0:00.00 | Opening |
| 2:54.53 | Related work |
| 5:30.40 | Part I: the product |
| 7:39.23 | Demo |
| 18:18.57 | Part II: data and models |
| 32:10.57 | Part III: AI-assisted engineering |
| 54:50.63 | Part IV: open question, limits, next steps |
| 59:00.37 | Close |

### Clips trimmed by more than 0.5 s

The trims cut only silence: the clip edges, and pauses inside clips that were 2.0 s or longer, each shortened to 1.2 s.

| Clip | Edge silence cut (s) | Pause time cut (s) |
|---|---|---|
| slide-01 | 0.78 | 0 |
| slide-02 | 1.14 | 0 |
| slide-04 | 0.76 | 0 |
| slide-05-lead | 0.62 | 0 |
| slide-06 | 0.91 | 2.76 |
| slide-07 | 0.78 | 0 |
| slide-08 | 0.92 | 0 |
| slide-10 | 1.67 | 0.93 |
| slide-11 | 0.96 | 2.92 |
| slide-12 | 0.81 | 0 |
| slide-13 | 0.94 | 0 |
| slide-14 | 0.53 | 0 |
| slide-16 | 0.84 | 0 |
| slide-20 | 0.76 | 0 |
| slide-21 | 0.72 | 0 |
| slide-22 | 0.07 | 0.97 |
| slide-23 | 0.79 | 0 |
| slide-25 | 0.52 | 0 |
| slide-27 | 0.16 | 1.15 |
| slide-28 | 0.32 | 1.2 |
| slide-30 | 0.77 | 1.8 |
| slide-31 | 0.2 | 1.4 |
| slide-33 | 1.29 | 0 |
| slide-34 | 0.78 | 0 |
| slide-35 | 0.76 | 1.84 |
| slide-36 | 0.7 | 0 |

### Per-slide timing against the script targets

All 37 sections are more than 15% over target. The narration runs about 1.7 times the script.

| Section | Start | Duration | Target | Off | >15% |
|---|---|---|---|---|---|
| slide-01 | 0:00.00 | 0:45.33 | 0:25 | +81% | FLAG |
| slide-02 | 0:45.73 | 2:08.40 | 0:55 | +133% | FLAG |
| slide-03 | 2:54.53 | 2:35.47 | 0:55 | +183% | FLAG |
| slide-04 | 5:30.40 | 1:40.10 | 0:50 | +100% | FLAG |
| slide-05-lead | 7:10.90 | 0:27.83 | 0:15 to 0:25 | +39% | FLAG |
| slide-05-out | 12:37.27 | 0:37.37 | 0:10 to 0:15 | +199% | FLAG |
| slide-06 | 13:15.03 | 1:57.87 | 0:55 | +114% | FLAG |
| slide-07 | 15:13.30 | 1:34.23 | 0:55 | +71% | FLAG |
| slide-08 | 16:47.93 | 1:30.23 | 0:55 | +64% | FLAG |
| slide-09 | 18:18.57 | 1:11.70 | 0:45 | +59% | FLAG |
| slide-10 | 19:30.67 | 1:50.33 | 1:10 | +58% | FLAG |
| slide-11 | 21:21.40 | 2:29.87 | 1:00 | +150% | FLAG |
| slide-12 | 23:51.67 | 2:24.40 | 1:05 | +122% | FLAG |
| slide-13 | 26:16.47 | 1:18.07 | 0:55 | +42% | FLAG |
| slide-14 | 27:34.93 | 1:31.37 | 1:05 | +41% | FLAG |
| slide-15 | 29:06.70 | 1:41.40 | 1:15 | +35% | FLAG |
| slide-16 | 30:48.50 | 1:21.67 | 0:50 | +63% | FLAG |
| slide-17 | 32:10.57 | 1:31.73 | 1:00 | +53% | FLAG |
| slide-18 | 33:42.70 | 1:46.83 | 0:50 | +114% | FLAG |
| slide-19 | 35:29.93 | 2:13.57 | 0:55 | +143% | FLAG |
| slide-20 | 37:43.90 | 1:09.47 | 0:50 | +39% | FLAG |
| slide-21 | 38:53.77 | 2:08.53 | 0:55 | +134% | FLAG |
| slide-22 | 41:02.70 | 1:21.70 | 1:10 | +17% | FLAG |
| slide-23 | 42:24.80 | 1:29.50 | 0:55 | +63% | FLAG |
| slide-24 | 43:54.70 | 1:15.27 | 1:05 | +16% | FLAG |
| slide-25 | 45:10.37 | 1:25.93 | 0:55 | +56% | FLAG |
| slide-26 | 46:36.70 | 1:45.47 | 1:15 | +41% | FLAG |
| slide-27 | 48:22.57 | 1:25.73 | 1:10 | +22% | FLAG |
| slide-28 | 49:48.70 | 1:14.57 | 0:50 | +49% | FLAG |
| slide-29 | 51:03.67 | 1:10.83 | 0:50 | +42% | FLAG |
| slide-30 | 52:14.90 | 1:31.27 | 1:05 | +40% | FLAG |
| slide-31 | 53:46.57 | 1:03.67 | 0:50 | +27% | FLAG |
| slide-32 | 54:50.63 | 1:24.30 | 1:00 | +40% | FLAG |
| slide-33 | 56:15.33 | 1:48.00 | 1:25 | +27% | FLAG |
| slide-34 | 58:03.73 | 0:56.23 | 0:40 | +41% | FLAG |
| slide-35 | 59:00.37 | 1:31.27 | 0:55 | +66% | FLAG |
| slide-36 | 60:32.03 | 0:20.90 | 0:10 | +109% | FLAG |

## Audio chain: what went wrong and what shipped

1. **First build (wrong).** A `pkill` I ran killed the shell that held the edit to `clean.py`, so the fixed-gain change never applied. Every clip stayed on dynamic loudnorm, and a -6 dBFS limiter followed it. The audit found this: the limiter was acting all the time, a median 4.5 dB on 3350 of 3652 one-second windows.
2. **Measured cause.** At -16 LUFS, the owner's speech windows (100 ms) peak at a median of -6 dBFS and a 90th percentile of about 0 dBFS. That is about 16 dB above the average, against the 14.5 dB that -16 LUFS with a -1.5 dBTP ceiling allows. So some peak reduction is needed whichever chain is used.
3. **Tried.** A 2:1 compressor above -22 dBFS, then 2.5:1 above -10 dBFS, each followed by the limiter. Both reduced more: 84% of windows, median 6.8 dB. Rejected.
4. **Shipped.** Fixed gain per clip, +3.6 dB programme pre-gain, then a fast lookahead limiter (5 ms attack, 50 ms release) at -3.1 dBFS. It reduces 58% of 100 ms speech windows by a median 4.4 dB (90th percentile 8.5 dB). Two-pass loudnorm then runs **linear**, adding +0.1 dB.
5. **Option for the owner.** A target of -18 LUFS would need much less limiting, but it is outside the brief's -16 LUFS.

## Verification (final files, 2026-12-12)

| Check | Command | Exit | Result |
|---|---|---|---|
| Duration | `ffprobe -show_entries format=duration` | 0 | 3652.933 s (60:52.9) for both. **Over 40:00, as the owner accepted** |
| Streams, plain | `ffprobe -show_entries stream=...` | 0 | H.264 High 1920×1080 yuv420p 30/1 · AAC LC 48 kHz mono, about 168 kb/s · mov_text (eng) · chapter data track |
| Streams, captioned | same | 0 | H.264 · AAC · chapter data track |
| Faststart | atom order | 0 | `ftyp, moov, free, mdat` for both |
| Chapters | `ffprobe -show_chapters` | 0 | 8 in both (table above) |
| Loudness | `ffmpeg -i <mp4> -map 0:a -af ebur128=peak=true -f null -` | 0 | **I -16.0 LUFS, true peak -2.0 dBTP, LRA 4.1 LU** (both) |
| Demo vs slides | `ebur128` on time windows | 0 | demo -15.5, slides 1–4 -15.8, slides 6–36 -16.0 LUFS (within 0.5 LU) |
| Captions | `captions.py` checks | 0 | 770 cues; none over 2 lines, 42 characters per line or 6 s; none crosses a slide boundary; 3 cues of 0.93–0.98 s, under the 1 s minimum |
| Frames | one frame mid-slide (37), one every 30 s of the demo (10), one at each note (44) | 0 | I viewed all mid-slide and demo sheets: every slide is the right one, in order; no caption covers slide text (checked 10, 15 and 31); the demo is captioned once. The audit viewed the note frames: no note covers text or the caption band |
| Independent audit | Opus reviewer, read-only | — | Fixed: the audio chain; Northlight → Northline; LMM → LLM. The rest is open below |

## Deviations from the brief

- **Length** is 60:53, not under 40:00 (owner accepted). Only silence was cut: edge silence to 0.3 s, and pauses of 2.0 s or more to 1.2 s (-37.2 s in total).
- **Captions** follow the spoken words, with misheard terms fixed (owner decision), not the script's exact words.
- **Explanation notes** (44) are burned into both MP4s, including the "no captions" one (owner request during the build). They fade in 0.35 s and out 0.25 s, show for 4 to 8 s, and sit in empty areas of the slide.
- **Fade through black** at the demo: the slide fades to black over 0.5 s, then the demo master's own 0.5 s fade-in plays. Coming out, the demo's 0.8 s fade-out plays, then black fades to the slide over 0.5 s. That is about 1 s of black each way, not 0.5 s.
- **The demo segment** is the existing 4:58 cut. It includes the C0 and C13 chapters and its own title and end cards, not only C2, C3, C4, C5 and C11.
- **Audio** is mono, as recorded. The AAC bitrate measures about 168 kb/s against the 160k setting.
- **Denoise.** The same `afftdn` chain as the demo, chosen for consistency. I did not choose it by listening to slide 1: the agent cannot listen.
- **True-peak target.** -1.8 dBTP in loudnorm, so that AAC overshoot still meets -1.5.

## Spoken words that differ from the slide (not changed; the owner decides)

From the note-drafting agent's comparison. Captions keep what was said.

| Slide | Said | Slide or script |
|---|---|---|
| 03 | "I have never used a harness before" | 36 skills, gates, a catalogue |
| 06 | "no patient's data can escape … properly encrypted" | master database is plain SQLite |
| 10 | interval "minus 9.2" | −9.9 |
| 14 | "a huge improvement" | one run, not an effect |
| 15 | "15–35%", "Jeff" | 15 to 30%; Laya |
| 19 | "It definitely speeded up" | untested |
| 23 | "two of them do not hold" | three claims |
| 24 | "that one was not true" | no record; can't rule out |
| 30 | "the skills I developed … got into SmartMatch" | "did not establish that either project influenced the other" |
| 31 | "36,600 score pairs"; "the target is 0.5" | 3,600; no target |
| 36 | "CS 4620" (captioned; the two Whisper passes heard 4620 and 3620) | the cover says CS4610 |

## Not done or not checked

- Nobody has listened to either file. The limiting, the edge trims and any clipped quiet words need the owner's ears.
- Audio/video sync was checked only through frame counts, which match the plan exactly. No playback check.
- The timing of each note against the moment its term is spoken was estimated from transcript position, not checked.
- 3 caption cues are just under 1.0 s.
- Uncertain caption words left as Whisper heard them: "Jeff" (slide 15) and "Smart Match on code" (slide 31).
