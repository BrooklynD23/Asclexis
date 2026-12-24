# Parking lot

Ideas parked mid-task so they are not lost and do not derail the work. One line each.
Move an idea out only when the owner picks it up; log the move in the moves log.

| Date | Idea | Why it came up | Source |
|---|---|---|---|
| 2026-12-24 | Lockfile-only row for the npm audit findings (vite and cross-spawn critical; react-router, parse5, ws high) | the scheduled npm audit on main fails; fixes exist, but a lockfile change needs owner verification | npm audit run 2026-12-21 (high+critical = 5); local `npm audit --package-lock-only` 2026-12-24 (4 high, 2 critical) |
| 2026-12-24 | Strict redaction can mask part of a lab range as a phone number when its bounds have 3 or more decimals (`9823.489-697.784` prints `[PHONE-REDACTED].489`) | a doctor could read a damaged range; `modules/redaction.py` is ask-first, so the owner decides | Opus safety review of RANGE-EXPORT-PRINT-ORDER, 2026-12-24 |
