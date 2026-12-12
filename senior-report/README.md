# Senior report: outputs and run kit

Danny Tran, Cal Poly Pomona CS4610, Asclexis senior project.

## outputs/

| File | What it is |
|---|---|
| `Asclexis-Senior-Report.pdf` | The senior report, with all figures (exported from the master Claude Doc) |
| `Asclexis-Senior-Report.md` | The same report as Markdown; charts appear as `[embedded content: …]` captions |
| `script-40min.md` | Speaker script for the 40-minute talk, with per-slide timings |
| `script-5min.md` | Speaker script for the 5-minute talk |

The slide decks themselves are Claude artifacts and are not stored here.

## figure-data/

The rows behind the report's charts:
- `figures/fig_*.csv` holds one file per chart.
- `smartmatch-load/` holds the local classroom load replay of 2026-11-26.
- `survey/survey_counts.csv` holds the practitioner survey as aggregate counts only; no individual responses are stored.

All accuracy figures in the report are synthetic. No real lab value is stored anywhere in this folder.

## Run kit: measurements and demo videos on the GPU box

`AGENT-PROMPT.md` is a prompt for a Claude Code session on the RTX 3080 dev machine. It runs these stages, each writing a results file to `machine-results/`:
- the full backend suite with the embedding model;
- the hardware benchmark;
- the quiet-box timing runs;
- the end-to-end demo recording with the real local model;
- the live-demo answer timing;
- the real-lab accuracy evaluation, which I run myself while the agent only prepares the commands;
- an edit of the recordings with my own recorded narration, local Whisper captions and simple transitions.

| Folder | Contents |
|---|---|
| `demo/` | `record-e2e.spec.ts` and its Playwright config (run from `src/frontend`), the demo scripts (`scripts.md`) and the feature-to-chapter map (`features.md`) |
| `todo/` | The hardware benchmark plan and scripts (`hardware.md`, `hardware-bench/`), and the local real-lab evaluation (`real_lab_eval.py`, `real_lab_eval.md`) |

## Narrated presentation

`presentation/` holds what is needed for the narrated recording of the 40-minute talk:
- `presentation-script.md` gives the words to read for each slide;
- `stills/` holds the 36 main slides as 1920×1080 PNGs, in talk order.

`PRESENTATION-HANDOFF.md` is the prompt for the GPU box. It times the stills to my per-slide recordings, inserts the 5-minute demo cut at slide 5, and exports the captioned MP4.

Recordings, narration audio and rendered videos are git-ignored here (see `.gitignore`). Upload the finished MP4 files separately.
