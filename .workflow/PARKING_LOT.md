# Parking lot

Ideas parked mid-task so they are not lost and do not derail the work. One line each.
Move an idea out only when the owner picks it up; log the move in the moves log.

| Date | Idea | Why it came up | Source |
|---|---|---|---|
| 2026-12-24 | Lockfile-only row for the npm audit findings (vite and cross-spawn critical; react-router, parse5, ws high) | the scheduled npm audit on main fails; fixes exist, but a lockfile change needs owner verification | npm audit run 2026-12-21 (high+critical = 5); local `npm audit --package-lock-only` 2026-12-24 (4 high, 2 critical) |
