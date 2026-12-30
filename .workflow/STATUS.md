# Status

Newest entry on top. Each entry: what moved, the single next step, open questions, the date.

## 2026-12-30
- Decided (owner, verbatim): "Reports are no longer relevant, we are developing this without senior report in any scopes moving forward". Read as the CS4610 senior (capstone) report, not patients' lab reports. No file moved or deleted; `docs/capstone-report/owner-decisions-2026-09-27.md` stays the live decision record.
- Moved: status check only. No open PR and no unfinished queue row is report work. The About page still says "Capstone project" (UI, on hold).
- Next: the owner decides whether backups should include the original files a patient imported.
- Open: main fails its Security Scan on a published Pillow 13.0.0 hole (CVE-2026-137940); the weekly npm audit is still red; #732 and #677 fail the licence gate on ask-first auth files.

## 2026-12-29
- Decided: UI work waits, backend fixes first (owner). That includes the cut-off medicine names (parking lot).
- Moved: on `claude/brave-hopper-savbu6`: exports print an upside-down range low-to-high (RANGE-EXPORT-PRINT-ORDER); two results from one day now give the same "latest" everywhere (SAME-DAY-LATEST); the chat tool's row limit cuts the oldest results, not the newest; a result with no date no longer breaks the doctor summary and the CSV (EXPORT-UNDATED-CRASH).
- Moved: architecture drawings, today and proposed, in `docs/research/2026-12-29-architecture-drawings/`.
- Next: the owner decides whether backups should include the original report files (today they do not, though the Backup screen says so).
- Open: redaction can mask part of a lab range as a phone number (ask-first file); the Explain button's failed-check answers (parking lot).
- Open: go-ahead for #817, #813, #810, #746, #732, #730; Windows checks for #743, #668, #677; #677 also fails three newer checks on main.

## 2026-12-25
- Moved: #820 merged on the owner's word (`d348c13b`). Results screen redesign drawn as a clickable preview, sources and open decisions in `docs/research/2026-12-25-results-monitor-preview/`. No app code changed.
- Decided: dark by default, light version kept (owner).
- Moved: every feature the preview lacked is now drawn in it, with the light version and a comparison with today's app. Still no app code changed.
- Next: the owner says whether to build it, starting with the Medications name fix on phones.
- Open: go-ahead for #817, #813, #810, #746, #732, #730; Windows checks for #743, #668, #677; the export print order fix and the stale flag confirm button are built or half built in the session container only and are not pushed.

## 2026-12-24
- Moved: BATCH-1224A on branch `claude/brave-hopper-savbu6`: plan for RANGE-EXPORT-PRINT-ORDER, queue status sync (#800 and #821 done; #817 and #820 ready for owner merge). No PR merged: every open PR has an owner or human merge gate. Trial merge of the nine others with #677 left out, on main `0ba0a063`: full backend suite 6975 passed, 16 failed, the same 16 fail on plain main in this container (source: local run, 2026-12-24).
- Next: the owner decides on merging #820, the backend repair that the confirm button and the doctor-text fix both wait for.
- Open: merge go-ahead for #820, #817, #813, #810, #746, #732, #730; Windows checks for #743, #668, #677; #677 fails three newer checks on main (two broad excepts in api/profiles.py, two functions over their size baseline); weekly npm audit on main is red.

## YYYY-MM-DD
- Moved:
- Next:
- Open:
