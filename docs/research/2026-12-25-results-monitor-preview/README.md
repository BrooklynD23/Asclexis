# Results monitor preview

**Status:** design preview, 2026-12-25. Waiting for the owner. Not wired into the app, and nothing in `src/` imports it.

A working React and TypeScript mock-up of the Results screen in the matte instrument style the owner asked for, with
Overview, Medications and Review values drawn in the same style. All data in it is made up.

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

## Needs an owner decision before any of this is built

- Dark only, or keep a light version. The app follows the device setting today (UI-DARK-MODE, UI-DARK-LIVE-Q).
- "Above report's range" is a word shorter than the approved "Above the report's range" (UI-RANGE-COPY-Q).
- "In range" is teal here. The app's chip is neutral on purpose.
- New patient-facing sentence: "Being outside the range is not a diagnosis. Your healthcare provider can tell you what it
  means for you."
- The full safety note sits behind "What this changes". SAFETY-NOTE-WORDING asks for it in view on desktop.
- The one-line disclaimer replaces the banner, with the full wording behind "Full notice".
- Inter would be a new bundled font. Ctrl+K opens the app's command palette today and search here.
