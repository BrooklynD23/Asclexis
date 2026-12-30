# Parking lot

Ideas parked mid-task so they are not lost and do not derail the work. One line each.
Move an idea out only when the owner picks it up; log the move in the moves log.

| Date | Idea | Why it came up | Source |
|---|---|---|---|
| 2026-12-24 | Lockfile-only row for the npm audit findings (vite and cross-spawn critical; react-router, parse5, ws high) | the scheduled npm audit on main fails; fixes exist, but a lockfile change needs owner verification | npm audit run 2026-12-21 (high+critical = 5); local `npm audit --package-lock-only` 2026-12-24 (4 high, 2 critical) |
| 2026-12-24 | Strict redaction can mask part of a lab range as a phone number when its bounds have 3 or more decimals (`9823.489-697.784` prints `[PHONE-REDACTED].489`) | a doctor could read a damaged range; `modules/redaction.py` is ask-first, so the owner decides | Opus safety review of RANGE-EXPORT-PRINT-ORDER, 2026-12-24 |
| 2026-12-29 | Medicine names are cut off on phones ("Metformin ..." and "Metoprolol ..." can look alike): let the name wrap, `MedicationCard.tsx` line 70, test at 390 and 320 wide | owner said yes, then put UI on hold behind backend fixes | owner messages, 2026-12-29; screenshots of today's app |
| 2026-12-29 | Backups leave out the original report files, though the Backup screen says "your documents" are included | restoring on a new computer would lose the PDFs and photos (results survive); `scripts/backup.py` handles sealed keys, so ask first | `docs/research/2026-12-29-architecture-drawings/README.md` |
| 2026-12-29 | With strict mode off, the Explain button shows an answer that failed its source checks, with a caution badge; chat withholds it | the two paths treat the same failure differently; safety behaviour, so the owner decides | same README |
