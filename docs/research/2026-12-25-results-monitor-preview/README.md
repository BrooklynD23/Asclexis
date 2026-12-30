# Results monitor preview

**Status:** design preview, 2026-12-25. Waiting for the owner. Not wired into the app, and nothing in `src/` imports it.

A working React and TypeScript mock-up of the whole app in the matte instrument style the owner asked for, dark by
default with a light version. All data in it is made up. `#compare` shows it beside pictures of today's app. Those
pictures (2 MB) are in the private artifact only, so a local build shows their text descriptions instead.

`src/tokens.css` holds the colours, type sizes and lighting. The four requested parts are `Sidebar`,
`RadialBiomarkerDial`, `BiomarkerTrendChart` and `MeasurementInspector` in `src/components/`.

To build it: `npm ci` in `src/frontend`, then `node build.mjs` here, then serve `out/`. The page loads React and Inter
from the internet. The app must not (local-first), so both would be bundled if this is built for real.

## The order on screen

The owner's second note was that the chart's place was odd and that many readers are not medical or technical. So the
screen now goes: choose a test, read the answer in words, then see the history across the full width.

- Everyday names lead ("Blood sugar"), and the lab's own word follows ("Your report calls it Glucose").
- The sentence on what a test measures is the first sentence of `intent_summary` in `modules/test_intent.py`.
- The chart has no scale to look up. Each point carries its number and date, and the shaded area is named.
- The "lower than last time" arrow moved out of the dial, where it pointed against the arrow on the range badge.

## Where it departs from the brief

| Brief | Here | Why |
|---|---|---|
| Dates and metadata 12px `#6B7484` | 14px `#8E98A8` | The brief's grey is 3.8:1 on the card; AA needs 4.5:1 |
| Dial and chart side by side | Dial and words, then the chart | Second owner note |
| Vertical axis labels and gridlines | A dashed line from each point to its date | Second owner note |
| Curved dial labels, small glyphs, corner marks | Upright words only | Easier to read |
| Glucose, WBC Count, Lipids on the dial | Blood sugar, White blood cells, Cholesterol | Second owner note |
| `Clinical Diagnostics / Results` | `Lab tests / Results` | Second owner note |
| Fasting status and doctor notes in the details | Left out | The app does not store either |

## Decided

- 2026-12-25, owner: "keep a light version too, dark by default." Drawn. The app follows the device setting today
  (UI-DARK-MODE, UI-DARK-LIVE-Q), so this changes the default.
- 2026-12-25, owner: "Restore all missing (with your recs on placement for proper UI/UX)." Drawn, as placed below.

## Where the restored features sit

| How often it is used | Where | What |
|---|---|---|
| Most days | Top of the menu | Overview, Results, Medications, Documents, Ask |
| Around an import or a visit | Below a line in the menu; More on phones | Review values, Timeline, Follow-ups, Pinboards, Doctor summary |
| Rarely | Behind the profile | Settings, About, Lock now; hardware and model choices under Advanced |
| On one result | On that result | Explain, see the page, correct, mark checked, pin, save the chart |

- The dial keeps five tests. "All tests" beside it opens the rest, with groups, a filter and a swap onto the dial.
- Phone tabs: Overview, Results, Medications, Ask, More. Documents leads More, and Overview has "Import a report".

## Drawn, not real

- Files cannot be saved from the preview, and it says so. Password boxes are switched off.
- Explanations and Ask answers are sample text. No AI runs.
- Voice logging, OCR, reminders and the hardware check are drawn as settings or sample results only.

## Compared with today's app

Measured on 2026-12-25 at 390x844 and 1440x900, with similar but not identical sample records.

| What | Today | New |
|---|---|---|
| Lab value on Results, phone | 13px | 34px |
| Smallest text, phone | 11px | 13px |
| Medicine names cut short, phone | 3 of 3 | 0 of 3 |
| Chart points with their number showing | 0 of 4 | 4 of 4 |
| Taps from Results to logging a dose, phone | 3 | 2 |
| Taps from Results to Documents, phone | 1 | 2 |
| Words on the first Results view, computer | 185 | 246 |
| Page length of Results, phone | 1,939px | 2,027px |

Today is better at: the source beside the values on a computer, every test listed beside the chart, three Overview cards
in one view, icons that tell Timeline events apart, the full notice always open, and named menu groups.

## Needs an owner decision before any of this is built

- "Above report's range" is a word shorter than the approved "Above the report's range" (UI-RANGE-COPY-Q).
- "In range" is teal here. The app's chip is neutral on purpose.
- New patient-facing sentence: "Being outside the range is not a diagnosis. Your healthcare provider can tell you what it
  means for you."
- The full safety note sits behind "What this changes". SAFETY-NOTE-WORDING asks for it in view on desktop.
- The one-line disclaimer replaces the banner, with the full wording behind "Full notice".
- Inter would be a new bundled font. Ctrl+K opens the app's command palette today and search here.
