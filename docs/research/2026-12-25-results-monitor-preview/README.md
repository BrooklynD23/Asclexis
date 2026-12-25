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

## Decided

- 2026-12-25, owner: "keep a light version too, dark by default." The light version is not drawn yet. The app follows the
  device setting today (UI-DARK-MODE, UI-DARK-LIVE-Q), so this changes the default.

## In the app today, missing from this preview

Read from `src/frontend/src` on 2026-12-25. The app still has all of it.

- **Results:** any number of tests (the dial holds five); panel tabs; Explain this result, with sources, withheld and
  check-first messages; panel interpretation; questions for the clinician; warning when the printed flag and range
  disagree; a separate range per report; medicines active at the time; undated values and hidden-unit counts; links from
  the stricter mode note to the unchecked values; view the source page; PNG and SVG download; privacy override warning.
- **Review values:** edit a wrong value; view the source page; filter by document; documents needing attention; retry.
- **Medications:** add, edit, delete; detail page; schedules; reminders and history; skip reasons; dose history,
  adherence, streaks, achievements; compare with a document; related lab results.
- **Overview:** first steps for a new user.
- **Shell:** record search page; command palette pages and actions; profile menu with Lock now; the always-visible
  "Educational only, not medical advice" line; Documents in the phone tab bar.
- **Whole screens:** Documents, Ask, Timeline, Pinboards, Follow-ups, Doctor summary and exports, Settings, profile
  setup, unlock and recovery, About.

## Needs an owner decision before any of this is built

- "Above report's range" is a word shorter than the approved "Above the report's range" (UI-RANGE-COPY-Q).
- "In range" is teal here. The app's chip is neutral on purpose.
- New patient-facing sentence: "Being outside the range is not a diagnosis. Your healthcare provider can tell you what it
  means for you."
- The full safety note sits behind "What this changes". SAFETY-NOTE-WORDING asks for it in view on desktop.
- The one-line disclaimer replaces the banner, with the full wording behind "Full notice".
- Inter would be a new bundled font. Ctrl+K opens the app's command palette today and search here.
