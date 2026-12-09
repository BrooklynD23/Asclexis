# Evidence bundles

Small, committed proof that a verify run happened and what it saw. Owner decision AGENTIC-UP-Q8 ("Also commit them"): the CI artifacts of a verify run are linked from the PR template, and a trimmed copy is committed here. **Synthetic profiles only. No real patient data, ever.**

Nothing is committed here yet. The first bundles arrive with the verify CLI rows; this folder and its guard exist first so a bad bundle cannot land.

## What a bundle is

A folder under `docs/evidence/` that holds a `manifest.json`. Anything else in the folder is listed in that manifest.

| File | What it is |
|------|-----------|
| `manifest.json` | `row_id`, `git_sha`, `mode`, `phi_gate` (`pass` and `hits`), `synthetic_profiles`, and every other file's `path`, `size` and `sha256` |
| `summary.json` | The run's result as JSON |
| `*.log` | The backend log, trimmed to its last 64 KB |
| `*.png` | Screenshots, plain PNG (no text or EXIF chunks) |

Nothing else is allowed. HAR files and Playwright traces carry full response bodies, so they stay CI artifacts and are never committed.

## Where bundles come from

1. The verify CLI refuses to run (exit 2, with the reason) unless the worktree passes the patient-data gate: no `data` or `src/backend/data` folder, and no `*.db`, `*.db-wal`, `*.db-shm` or `.env` outside the synthetic SQLCipher fixtures. It is the same gate the agent harness uses before dispatching subagents (`src/frontend/scripts/verify/phi-gate.mjs`; run `node scripts/verify/phi-gate.mjs` from `src/frontend`). The backend under test therefore starts on an empty data folder and holds only the profiles the run creates from the synthetic fixtures (the synthetic lab PDF and the e2e seed values).
2. The CLI calls `writeBundle` in `src/frontend/scripts/verify/bundle.mjs`. It refuses, and writes nothing, when the gate did not pass, a file type is not allowed, a PNG is not a plain PNG, or a cap is exceeded. It trims logs, hashes every file and writes the manifest.
3. Nobody edits a bundle by hand. A changed file fails its hash; regenerate the bundle instead.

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
- a file type is outside the table above, a PNG is not plain, or a path in the manifest is unsafe or a symlink;
- a size cap is exceeded;
- a manifest lists a profile that is not a synthetic profile;
- a text file (manifest, summary or log) holds a person-shaped value that is not in the synthetic allowlist. The guard uses strict redaction (`modules.redaction.RedactionEngine`, read only) after masking the allowlisted values. It prints the file, the line and the rule, never the value.

The allowlist is `src/backend/tests/fixtures/evidence/synthetic_allowlist.json`. Every entry names the e2e seed file or fixture that creates the value. Add an entry only when a seed file creates it; never to make the guard pass.

The same test also runs the guard over fixtures: one good bundle that passes and planted bad bundles (a non-synthetic name, a hash mismatch, a missing gate result, a HAR file) that must each fail. `src/frontend/src/__tests__/verify-bundle.test.ts` shows the writer and the gate refuse the same faults.

## What the guard cannot see

- **Screenshots are not content-scanned.** For them the guarantee is the gate result in the manifest plus the profile-name check. The gate result is recorded by the writer; the guard checks that it says "pass", not that the run really started clean.
- **Strict redaction finds labelled values** ("Patient:", "Name:", "DOB:", MRN, phone, email, SSN, address). A bare name in a log with no label is not found.
- A `.log` file is ignored by `.gitignore`. Add a bundle's logs with `git add -f`, or the bundle commits without them and fails its own manifest check.
