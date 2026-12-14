# Evidence bundles

Small, committed proof that a verify run happened and what it saw. Owner decision AGENTIC-UP-Q8 ("Also commit them"): the CI artifacts of a verify run are linked from the PR template, and a trimmed text copy is committed here.

**Text only.** Owner decision EVIDENCE-TEXT-ONLY (2026-12-09): commit only text the guard scans (`manifest.json`, `summary.json`, `backend.log`). Screenshots and recordings (PNG, JPG, GIF, WebM, MP4, ...), Playwright traces and HAR files stay CI artifacts and are never committed. Both the writer and the guard refuse them.

**Synthetic profiles only. No real patient data, ever.**

Nothing is committed here yet. The first bundles arrive with the verify CLI rows; this folder and its guard exist first so a bad bundle cannot land.

## What a bundle is

A folder under `docs/evidence/` that holds a `manifest.json`. Every other file in the folder is listed in that manifest.

| File | What it is |
|------|-----------|
| `manifest.json` | Fixed schema: `row_id`, `git_sha`, `mode`, `phi_gate` (`pass` and `hits`), `synthetic_profiles`, and `files` (each `{path, size, sha256}`). Any other key at any of those three levels is refused. `row_id` and `mode` follow the same patterns as in `summary.json`; `size` is an integer and `sha256` is 64 lowercase hex characters |
| `summary.json` | The run's result as JSON, fixed schema, at most 16 KB: `row_id`, `mode`, `git_sha`, `results` (a list of `{name, status, duration_ms}`) and `counts` (`passed`, `failed`, `skipped`, `total`). Unknown keys are refused, and so is any `"entries"`, `"response"` or `"content"` key (a HAR saved under this name) |
| `backend.log` | The backend log, trimmed to its last 64 KB. The only log name allowed. Every line must start with a level word (INFO, WARNING, ERROR, ...), optionally after an ISO timestamp, as uvicorn, alembic and `logging` write them; a line that starts with `{` or `[`, holds `":`, is blank or is free text (a traceback) is refused, and so is a line over 1000 characters or one holding a run of 200 or more base64-like characters (`A-Z a-z 0-9 + / = _ -`), which is how an image or file would be hidden in a log. A log that parses as JSON or has an `"entries"`, `"response"` or `"content"` key is refused as a request capture |

Nothing else is allowed, by file name and type. Screenshots and recordings stay CI artifacts (EVIDENCE-TEXT-ONLY). HAR files and Playwright traces carry full response bodies, so they stay CI artifacts too. Symlinks are refused anywhere under this folder.

## Where bundles come from

The repository is public, so a bad bundle is public the moment it is pushed. The checks therefore run **before** anything is written under `docs/evidence/`, not only in CI afterwards.

1. The verify CLI refuses to run (exit 2, with the reason) unless the worktree passes the patient-data gate: no `data` or `src/backend/data` folder, and no `*.db`, `*.db-wal`, `*.db-shm` or `.env` anywhere outside `.git` and the synthetic SQLCipher fixtures (`node_modules` is walked). It is the same gate, with the same patterns, as the one the agent harness uses before dispatching subagents (`src/frontend/scripts/verify/phi-gate.mjs`; run `node scripts/verify/phi-gate.mjs` from `src/frontend`). The backend under test therefore starts on an empty data folder and holds only the profiles the run creates from the synthetic fixtures (the synthetic lab PDF and the e2e seed values).
2. The CLI calls `writeBundle` in `src/frontend/scripts/verify/bundle.mjs`. `writeBundle` takes no gate result from its caller: it runs the gate itself and refuses on a failure. It also refuses a profile name that is not a synthetic profile, a disallowed type (any image or recording included), a summary or log that breaks its shape, a symlinked source, an empty file list or a cap breach. The gate runs on this repository: there is no argument to point it elsewhere. It trims the log, hashes every file and stages the bundle in a temp folder.
3. `writeBundle` then runs the same guard CI runs (`python3 src/backend/tests/test_evidence_bundles.py --check <staged-bundle>`; set `HC_PYTHON` to pick the interpreter) on the staged copy. Only a bundle the guard passes is copied to the output folder. A refused bundle is deleted, never moved. If python or the redaction module cannot load, the writer refuses (fail closed).
4. Nobody edits a bundle by hand. A changed file fails its hash; regenerate the bundle instead.

Data kept **outside** the worktree is not this gate's job: the gate's patterns match the harness's shell gate exactly (owner-set), and it cannot see a database under another name or a data path from the environment. Row AGU-VERIFY-FLOW must start the backend with its data folder set to a fresh temp folder and must refuse an inherited data-path environment variable before it runs.

## Caps

| Cap | Limit (1 KB = 1024 bytes) |
|-----|--------------------------|
| One file | 300 KB |
| One bundle, manifest included | 2 MB |
| Log tail kept | last 64 KB |

Do not raise a cap to fit a bundle. The caps are a backstop: with three text files the writer's own limits (16 KB summary, 64 KB log) stay far below them.

## How the guard works

`src/backend/tests/test_evidence_bundles.py` scans every bundle under this folder in the normal backend test run. It fails when:

- a file is outside any bundle (no manifest), or the manifest is not valid;
- `phi_gate.pass` is not true, or `phi_gate.hits` is not empty, or the gate result is missing;
- the manifest has a key outside its fixed schema, or a `row_id`, `mode`, `size` or `sha256` of the wrong shape;
- a file is not listed, is listed but missing, or its size or SHA-256 differs;
- a file type is outside the table above, a log is not named `backend.log`, looks like a capture or has a line that is not a log line (including an over-long line or a base64-like run), `summary.json` breaks its schema or cap, or a path in the manifest is unsafe;
- anything under this folder is a symlink (file or folder);
- a size cap is exceeded;
- a manifest lists a profile that is not a synthetic profile;
- a text file (manifest, summary or log) holds a person-shaped value that is not in the synthetic allowlist. The guard uses strict redaction (`RedactionEngine` from `modules/redaction.py`, read only, loaded by file path so the guard runs with a bare python3) after masking the allowlisted values. It prints the file, the line and the rule, never the value.

The allowlist is `src/backend/tests/fixtures/evidence/synthetic_allowlist.json`. Every entry names the e2e seed file or fixture that creates the value. Add an entry only when a seed file creates it; never to make the guard pass.

The same test also runs the guard over fixtures: one good bundle that passes and planted bad bundles (a non-synthetic name, a hash mismatch, a missing gate result, a HAR file, a PNG, a JSON line in the log, a HAR saved as summary.json) that must each fail. `src/frontend/src/__tests__/verify-bundle.test.ts` shows the writer and the gate refuse the same faults.

## Pre-commit hook

`scripts/hooks/pre-commit` blocks a `git commit` that adds or changes anything under `docs/evidence/` unless the guard passes for every touched bundle. Install it once per clone, from the clone's root (the script finds its clone from its own path, so any path to it works):

```sh
scripts/install_hooks.sh
```

The script writes a small shim into `<clone>/.git/hc-hooks/` (not versioned, so a branch cannot add hooks to it: pointing `core.hooksPath` at `scripts/hooks` itself would run any `post-checkout` a PR branch put there) and sets `core.hooksPath` to that folder in the clone's shared config. The shim runs the work tree's `scripts/hooks/pre-commit`. One install covers every worktree of the clone. Git then ignores the folder it read before (`.git/hooks`, or the folder of an earlier `core.hooksPath` from your global, system or local config), so the script warns by name about any hook of yours there that stops running in this clone. It prints what it did (and the old value, if it replaced one) and can be run again safely. Re-run `scripts/install_hooks.sh` after moving or renaming the clone: the path is absolute, and once the folder is gone git runs no hook and says nothing. The shim starts the hook with `sh`, so a hook that lost its execute bit still runs. A commit that touches nothing under `docs/evidence/` is not slowed down: the hook exits before it starts python. Otherwise it copies the **staged** files (the index, not the working tree) to a temp folder and runs `python3 src/backend/tests/test_evidence_bundles.py --check <bundle>` on each touched bundle, so a bad file that was staged and then fixed only in the working tree is still refused. A staged file outside any bundle is refused too (the root `README.md` is the one exception), and deleting a whole bundle passes. If the guard cannot run (no python, or strict redaction did not load) the commit is refused (fail closed); set `HC_PYTHON` to a python3 that can run the guard, the same variable the writer reads. The guard, its allowlist and `redaction.py` run as they are in the working tree, so an unstaged local edit to them changes the verdict; CI uses the committed files. A hook is local and can be skipped, so the CI guard stays the backstop.

## What the guarantee is, and what it cannot see

The guarantee is **provenance plus a scan before the write plus a scan in CI**: the writer runs the patient-data gate itself, checks the profile names, and runs the guard on the staged bundle before it lands; CI runs the same guard over everything committed. It is not a proof that no real data is present. Residual risks:

- **No image or recording is committed**, so there are no pixels the scan cannot read. The type rule looks at file names. The one place bytes could still ride along is a text file, so a log line over 1000 characters or with a base64-like run of 200 or more characters is refused. These rules catch an accidental single-line blob, such as a logged response body or a `data:` URL. They do not catch a deliberate encoding spread across lines: base64 split into short or spaced pieces, a hex dump or Ascii85 can carry a whole image inside the 64 KB log tail (verified: a 5 KB PNG split into 199-character `INFO` lines passes). The defences against that are provenance (the writer builds the log from the run), PR review and the EVIDENCE-PRECOMMIT hook row, not the scan. The manifest records the gate result the writer saw; the CI guard can only check that it says "pass", not that the run really started clean.
- **Strict redaction finds labelled values** ("Patient:", "Name:", "DOB:", MRN, phone, email, SSN, address). Until row REDACT-STRICT-GAPS lands, these still pass the guard: a bare name in a log with no label, an undashed SSN, an ISO-style date (`DOB 1961-03-14`) and a name with an apostrophe (O'Brien). Example: `INFO full_name=Margaret Okonkwo ssn 123456789 glucose 182` passes. Only `results[].name` in `summary.json` is also refused when it holds a run of 6 or more digits.
- **Data outside the worktree** is out of the gate's reach (see above).
- **A bundle assembled and committed by hand, without the writer, is checked only after the push** (by CI), and this repository is public. The versioned pre-commit hook (see Pre-commit hook, above) blocks unscanned evidence on a `git commit` in a clone that has installed it. It does not run on `git merge`, `git cherry-pick`, `git rebase` or `git am`, which can bring evidence in unchecked (a follow-up row would add a `pre-merge-commit` shim). In a worktree whose branch lacks `scripts/hooks/pre-commit` the shim finds no hook and runs nothing. The hook itself comes from the branch you commit on, so it is code you are already running. A clone that has not installed it, or a commit made with hooks skipped, is still checked only by CI, so always use the writer.
- A `.log` file is ignored by `.gitignore`. Add a bundle's `backend.log` with `git add -f`, or the bundle commits without it and fails its own manifest check.
