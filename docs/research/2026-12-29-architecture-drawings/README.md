# Architecture drawings, 2026-12-29

**Last Updated:** 2026-12-29
**Owner:** repository owner
**Refresh Trigger:** a merge of #732, #677, #668 or #264, or an owner decision on what a backup holds
**Baseline:** main at `d348c13b`

Editable draw.io files, drawn with the [drawio-design](https://github.com/MitchStares/drawio-design) skill the owner chose.
Open a `.drawio` file in draw.io or diagrams.net to move boxes; the pictures are copies of the same pages.
The hand-kept diagrams of the running system stay in [`docs/architecture/`](../../architecture/README.md).

| File | Page | What it answers |
|---|---|---|
| `current-architecture.drawio` | 1, [picture](current-1-system-today.png) | What runs on the computer, where data lives, what can reach the internet |
| | 2, [picture](current-2-report-to-answer.png) | How a report becomes an answer, and which checks sit on each path |
| `proposed-architecture.drawio` | 1, [picture](proposed-1-what-would-change.png) | Seven changes, each marked built, approved or design only |
| | 2, [picture](proposed-2-system-after.png) | The same system with those changes in place |

"Proposed" means changes already written down in open pull requests, plans or owner decisions. Nothing was invented.
"Built" rests on the pull requests' own descriptions; their tests were not rerun for these drawings.

## Where the documents and the code disagreed

The drawings follow the code.

- A backup copies the databases and the sealed keys, not the original report files in `docs/` (`scripts/backup.py`,
  `_discover_databases` and `_discover_key_files`). The Backup screen says it includes "your documents"
  (`BackupCard.tsx`). Open: owner decides.
- With strict mode off, the Explain button shows an answer that failed its source checks, with a caution badge
  (`api/interpretations.py`). Chat withholds such answers. Advice wording is always replaced on both.
- `docs/architecture/pipelines.md` leaves out the Explain button's language-model path.
