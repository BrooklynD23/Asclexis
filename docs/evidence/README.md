# Evidence bundles

Small, committed proof that a verify run happened and what it saw. Owner decision AGENTIC-UP-Q8 ("Also commit them"): the CI artifacts of a verify run are linked from the PR template, and a trimmed copy is committed here. **Synthetic profiles only. No real patient data, ever.**

Nothing is committed here yet. The first bundles arrive with the verify CLI rows; this folder and its guard exist first so a bad bundle cannot land.

## What a bundle is

A folder under `docs/evidence/` that holds a `manifest.json`. Anything else in the folder is listed in that manifest.

| File | What it is |
|------|-----------|
| `manifest.json` | `row_id`, `git_sha`, `mode`, `phi_gate` (`pass` and `hits`), `synthetic_profiles`, and every other file's `path`, `size` and `sha256` |
| `summary.json` | The run's result as JSON, fixed schema, at most 16 KB: `row_id`, `mode`, `git_sha`, `results` (a list of `{name, status, duration_ms}`) and `counts` (`passed`, `failed`, `skipped`, `total`). Unknown keys are refused, and so is any `"entries"`, `"response"` or `"content"` key (a HAR saved under this name) |
| `backend.log` | The backend log, trimmed to its last 64 KB. The only log name allowed. Every line must start with a level word (INFO, WARNING, ERROR, ...), optionally after an ISO timestamp, as uvicorn, alembic and `logging` write them; a line that starts with `{` or `[`, holds `":`, is blank or is free text (a traceback) is refused. A log that parses as JSON or has an `"entries"`, `"response"` or `"content"` key is refused as a request capture |
| `*.png` | Screenshots. Only the chunks IHDR, PLTE, IDAT, IEND and tRNS are allowed, so no text, EXIF or colour-profile chunk can ride along |

Nothing else is allowed. HAR files and Playwright traces carry full response bodies, so they stay CI artifacts and are never committed. Symlinks are refused anywhere under this folder.

## Where bundles come from

The repository is public, so a bad bundle is public the moment it is pushed. The checks therefore run **before** anything is written under `docs/evidence/`, not only in CI afterwards.

1. The verify CLI refuses to run (exit 2, with the reason) unless the worktree passes the patient-data gate: no `data` or `src/backend/data` folder, and no `*.db`, `*.db-wal`, `*.db-shm` or `.env` anywhere outside `.git` and the synthetic SQLCipher fixtures (`node_modules` is walked). It is the same gate, with the same patterns, as the one the agent harness uses before dispatching subagents (`src/frontend/scripts/verify/phi-gate.mjs`; run `node scripts/verify/phi-gate.mjs` from `src/frontend`). The backend under test therefore starts on an empty data folder and holds only the profiles the run creates from the synthetic fixtures (the synthetic lab PDF and the e2e seed values).
2. The CLI calls `writeBundle` in `src/frontend/scripts/verify/bundle.mjs`. `writeBundle` takes no gate result from its caller: it runs the gate itself and refuses on a failure. It also refuses a profile name that is not a synthetic profile, a disallowed type, a summary or log that breaks its shape, a PNG with a disallowed chunk, a symlinked source, an empty file list or a cap breach. The gate runs on this repository: there is no argument to point it elsewhere. It trims the log, hashes every file and stages the bundle in a temp folder.
3. `writeBundle` then runs the same guard CI runs (`python3 src/backend/tests/test_evidence_bundles.py --check <staged-bundle>`; set `HC_PYTHON` to pick the interpreter) on the staged copy. Only a bundle the guard passes is copied to the output folder. A refused bundle is deleted, never moved. If python or the redaction module cannot load, the writer refuses (fail closed).
4. Nobody edits a bundle by hand. A changed file fails its hash; regenerate the bundle instead.

Data kept **outside** the worktree is not this gate's job: the gate's patterns match the harness's shell gate exactly (owner-set), and it cannot see a database under another name or a data path from the environment. Row AGU-VERIFY-FLOW must start the backend with its data folder set to a fresh temp folder and must refuse an inherited data-path environment variable before it runs.

## Caps

| Cap | Limit (1 KB = 1024 bytes) |
|-----|--------------------------|
| One file | 300 KB |
| One bundle, manifest included | 2 MB |
| Log tail kept | last 64 KB |

No PNG compressor is installed, so the writer does not resize: shrink screenshots at capture time. An oversize PNG is rejected, not shrunk. Do not raise a cap to fit a bundle.

## How the guard works

`src/backend/tests/test_evidence_bundles.py` scans every bundle under this folder in the normal backend test run. It fails when:

- a file is outside any bundle (no manifest), or the manifest is not valid;
- `phi_gate.pass` is not true, or `phi_gate.hits` is not empty, or the gate result is missing;
- a file is not listed, is listed but missing, or its size or SHA-256 differs;
- a file type is outside the table above, a log is not named `backend.log`, looks like a capture or has a line that is not a log line, `summary.json` breaks its schema or cap, a PNG has a chunk outside the allowed five, or a path in the manifest is unsafe;
- anything under this folder is a symlink (file or folder);
- a size cap is exceeded;
- a manifest lists a profile that is not a synthetic profile;
- a text file (manifest, summary or log) holds a person-shaped value that is not in the synthetic allowlist. The guard uses strict redaction (`RedactionEngine` from `modules/redaction.py`, read only, loaded by file path so the guard runs with a bare python3) after masking the allowlisted values. It prints the file, the line and the rule, never the value.

The allowlist is `src/backend/tests/fixtures/evidence/synthetic_allowlist.json`. Every entry names the e2e seed file or fixture that creates the value. Add an entry only when a seed file creates it; never to make the guard pass.

The same test also runs the guard over fixtures: one good bundle that passes and planted bad bundles (a non-synthetic name, a hash mismatch, a missing gate result, a HAR file) that must each fail. `src/frontend/src/__tests__/verify-bundle.test.ts` shows the writer and the gate refuse the same faults.

## What the guarantee is, and what it cannot see

The guarantee is **provenance plus a scan before the write plus a scan in CI**: the writer runs the patient-data gate itself, checks the profile names, and runs the guard on the staged bundle before it lands; CI runs the same guard over everything committed. It is not a proof that no real data is present. Residual risks:

- **Screenshots are not content-scanned.** For them the guarantee is the gate run by the writer plus the profile-name check. The manifest records the gate result the writer saw; the CI guard can only check that it says "pass", not that the run really started clean.
- **Strict redaction finds labelled values** ("Patient:", "Name:", "DOB:", MRN, phone, email, SSN, address). A bare name in a log with no label is not found, and an undashed SSN is not found either: a line such as `INFO full_name=Margaret Okonkwo ssn 123456789 glucose 182` passes the guard. Only `results[].name` in `summary.json` is also refused when it holds a run of 6 or more digits.
- **ISO-style dates are missed**, for example `DOB 1961-03-14` (verified: no finding, with or without a colon). The DOB rule wants a day-first or month-first numeric date.
- **Names with an apostrophe** (O'Brien) are a known gap in the redaction detectors.
- **Data outside the worktree** is out of the gate's reach (see above).
- **A bundle assembled and committed by hand, without the writer, is first checked by CI after the push**, and this repository is public. A pre-commit hook is out of this row's scope.
- A `.log` file is ignored by `.gitignore`. Add a bundle's `backend.log` with `git add -f`, or the bundle commits without it and fails its own manifest check.
