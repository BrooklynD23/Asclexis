// AGU-VERIFY-UI: `npm run verify:ui -- --row <ID> [--out <dir> | --commit]`.
//
// Runs the UI-GATES self-tests (e2e/ui-gates.spec.ts HC-UIG-001..006, 008..012 and e2e/ui-gates-sampler.spec.ts
// HC-UIG-007; each test names the gate helper it checks, and not every gate has a self-test), the axe accessibility
// spec (e2e/accessibility.spec.ts) and the styles screenshot spec (e2e/tailwind4-styles.spec.ts) once, on a backend
// whose data folder is a fresh temp folder, and writes ONE text-only bundle through writeBundle. Same contract,
// refusals and exit codes as flow.mjs (read its header; the refusal lists are imported from there, so there is one
// copy). The summary lists every gate, axe and styles test by name.
//
// Owner EVIDENCE-TEXT-ONLY: a bundle holds manifest.json, summary.json and backend.log, nothing else. Screenshots and
// traces never enter it. The failed-test screenshots go to the artifacts folder this command prints. The styles spec
// writes its PNGs to src/frontend/test-results/tw4-shots (gitignored); that folder is printed as `screenshots:` and is
// not touched here.
//
// Deviation from flow.mjs, on purpose: no --grep-invert (the specs above hold no "GATE G" timing test, and a filter
// could hide one) and no --trace (the timing self-tests must not run under trace overhead); --project=chromium
// because the specs run in the chromium project only (the other project is real-pdf-local).
//
// Exit code: the specs' exit code when the bundle is written (failed specs included). 2 = refused or bad usage.
// 3 = no bundle was written (writeBundle refused, or Playwright produced no results). Never 0 without a bundle.

import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { writeBundle } from './bundle.mjs';
import {
  DEFAULT_PORTS,
  EVIDENCE_DIR,
  REFUSED_ENV,
  REFUSED_ENV_PREFIXES,
  REFUSED_ENV_WHY,
  isPortInUse,
  parseArgs,
  sanitizeName,
} from './flow.mjs';
import { phiGate } from './phi-gate.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HERE, '../..');
const REPO_ROOT = resolve(FRONTEND, '..', '..');
const REAL_TMPDIR = realpathSync(tmpdir()); // captured once at load, same as bundle.mjs

export const UI_SPECS = [
  'e2e/ui-gates.spec.ts',
  'e2e/ui-gates-sampler.spec.ts',
  'e2e/accessibility.spec.ts',
  'e2e/tailwind4-styles.spec.ts',
];
// The writer's name_context rule reads "ms <word>" as "Ms <Name>", so a title such as "a 30 ms block" refuses the whole
// bundle. A pattern cannot tell that unit from a name that follows it ("30 ms block jane doe"), so the only names verify:ui
// rewrites are these 18, exact and complete. They were derived, not guessed: from
// `npx playwright test <UI_SPECS> --project=chromium --list --reporter=json`, passed through flow.mjs sanitizeName (89 tests,
// 19 hold "<N> ms", 18 of those hold "<N> ms <word>"). A new title of that shape is refused (exit 3) until someone adds its
// name here: fail-closed, like SYNTHETIC_PROFILES. Module-private on purpose; an exported Set could be added to.
const MS_TITLE_ALLOWLIST = new Set([
  'ui-gates-sampler.spec.ts: HC-UIG-007 (a) a 30 ms block inside one sampler read is not a sampling gap',
  'ui-gates-sampler.spec.ts: HC-UIG-007 (b) a 60 ms block inside one sampler read is a sampling gap above 40 ms',
  'ui-gates-sampler.spec.ts: HC-UIG-007 (c) a 55 ms block inside one sampler read during a navigation passes the 70 ms boun',
  'ui-gates-sampler.spec.ts: HC-UIG-007 (d) a 90 ms block during a navigation is a sampling gap above 70 ms',
  'ui-gates-sampler.spec.ts: HC-UIG-007 (e) a 55 ms block inside one sampler read during an overlay open passes the 70 ms b',
  'ui-gates-sampler.spec.ts: HC-UIG-007 (f) the same 55 ms block with no kind (an interaction) still fails the 40 ms bound',
  'ui-gates-sampler.spec.ts: HC-UIG-007 (g) a 75 ms block during an overlay open is a sampling gap above 70 ms',
  'ui-gates.spec.ts: HC-UIG-005 maxEventDuration reports a 120 ms busy click as 100 ms and ignores earlier events',
  'ui-gates.spec.ts: HC-UIG-006 (h2) stillnessProbe fails: the route container re-fades inside the 240 ms window after it h',
  'ui-gates.spec.ts: HC-UIG-006 (l) stillnessProbe fails: nested 150 ms translate of a data-t0 node inside the route-fade w',
  'ui-gates.spec.ts: HC-UIG-006 (n) stillnessProbe fails: the main thread blocks 150 ms during the trigger so the sampler h',
  'ui-gates.spec.ts: HC-UIG-006 pass-2 stillnessProbe passes: navigation with a 200 ms opacity-only route fade then stillne',
  'ui-gates.spec.ts: HC-UIG-006 sampling check rejects too few samples and a gap over 40 ms and passes a 20 ms cadence',
  'ui-gates.spec.ts: HC-UIG-008 sampling check bounds a page change at 70 ms keeps 40 ms elsewhere and keeps the 40 ms mini',
  'ui-gates.spec.ts: HC-UIG-009 sampling check bounds an overlay open at 70 ms with its own text keeps 40 ms elsewhere and',
  'ui-gates.spec.ts: HC-UIG-010 (d) work that blocks the main thread after the trigger still fails the 70 ms gap bound',
  'ui-gates.spec.ts: HC-UIG-010 (f) a settled start page lets a normal 200 ms route fade pass (lazyRoute false)',
  'ui-gates.spec.ts: HC-UIG-010 (f) a settled start page lets a normal 200 ms route fade pass (lazyRoute true)',
]);
// Kept as flow.mjs has it. If the seeding of these specs ever creates another profile name, writeBundle refuses the
// bundle (exit 3); the allowlist is not widened here.
const SYNTHETIC_PROFILES = ['Playwright E2E Profile'];
const SCREENSHOTS = join(FRONTEND, 'test-results', 'tw4-shots'); // SHOTS in e2e/tailwind4-styles.spec.ts, relative to FRONTEND
const USAGE = 'usage: npm run verify:ui -- --row <ID> [--out <dir> | --commit]   (a relative --out is relative to the folder you ran npm in)';

// Copied unchanged from flow.mjs (not exported there); never loosen them (the writer re-checks every line anyway).
const LOG_PREFIX =
  /^(?:\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d{1,6})?(?:Z|[+-]\d{2}:?\d{2})?[ \t]+)?(?:DEBUG|INFO|WARN(?:ING|I)?|ERROR|CRIT(?:ICAL|I)?)(?::|[ \t])/;
const JSON_PAIR = /"\s*:/;
const LOG_LINE_MAX = 1000;
const BASE64_RUN = /[A-Za-z0-9+/=_-]{200,}/;
const WEBSERVER = '[WebServer] ';
const TERMINAL_CODES = /\u001b\[[0-9;?]*[A-Za-z]/g;

/** flow.mjs parseArgs, with --commit pointed at docs/evidence/<ROW>/ui. Same result shape. */
export function parseUiArgs(argv) {
  const parsed = parseArgs(argv);
  if (parsed.ok && parsed.commit) parsed.out = join(EVIDENCE_DIR, parsed.row, 'ui');
  return parsed;
}

// Copied from flow.mjs gateRoot. Test hook, never an argument: same rule as bundle.mjs.
function gateRoot() {
  const hook = process.env.HC_EVB_TEST_GATE_ROOT;
  if (!hook || !process.env.VITEST || !process.env.VITEST_WORKER_ID) return REPO_ROOT;
  try {
    const real = realpathSync(resolve(hook));
    return real.startsWith(REAL_TMPDIR + sep) ? real : REPO_ROOT;
  } catch {
    return REPO_ROOT;
  }
}

// Copied from flow.mjs summaryStatus.
function summaryStatus(test) {
  const last = test.results?.[test.results.length - 1]?.status;
  if (test.status === 'skipped') return 'skipped';
  if (test.status === 'expected') return 'pass';
  if (test.status === 'unexpected' || test.status === 'flaky') return 'fail';
  if (last === 'passed') return 'pass';
  if (last === 'skipped') return 'skipped';
  return 'fail'; // failed, timedOut, interrupted, or anything unknown: the stricter direction
}

// Copied from flow.mjs collectResults.
function collectResults(suites, out = []) {
  for (const suite of suites ?? []) {
    for (const spec of suite.specs ?? []) {
      for (const test of spec.tests ?? []) {
        out.push({
          name: sanitizeName(spec.file ?? suite.file ?? '', spec.title ?? ''),
          status: summaryStatus(test),
          duration_ms: Math.round((test.results ?? []).reduce((sum, r) => sum + (r.duration ?? 0), 0)),
        });
      }
    }
    collectResults(suite.suites, out);
  }
  return out;
}

// Copied from flow.mjs backendLog: the "[WebServer] " lines that pass the writer's backend.log line shape.
function backendLog(output) {
  const kept = [];
  for (const raw of output.replace(TERMINAL_CODES, '').split('\n')) {
    const line = raw.replace(/\r$/, '');
    if (!line.startsWith(WEBSERVER)) continue;
    const text = line.slice(WEBSERVER.length);
    if (LOG_PREFIX.test(text) && !JSON_PAIR.test(text) && text.length <= LOG_LINE_MAX && !BASE64_RUN.test(text)) kept.push(text);
  }
  return kept.length ? kept.join('\n') + '\n' : null;
}

// Copied from flow.mjs defaultRunPlaywright.
function defaultRunPlaywright({ args, env, cwd }) {
  return new Promise((done, fail) => {
    const child = spawn('npx', ['playwright', 'test', ...args], {
      cwd,
      env,
      stdio: ['ignore', 'pipe', 'pipe'],
      shell: process.platform === 'win32',
    });
    const chunks = [];
    child.stdout.on('data', (d) => {
      chunks.push(d);
      process.stdout.write(d);
    });
    child.stderr.on('data', (d) => {
      chunks.push(d);
      process.stderr.write(d);
    });
    child.on('error', fail);
    child.on('close', (status) => done({ status: status ?? 1, output: Buffer.concat(chunks).toString('utf8') }));
  });
}

/**
 * @param {{argv: string[], env?: Record<string, string | undefined>,
 *   runPlaywright?: (call: {args: string[], env: Record<string, string>, cwd: string}) => Promise<{status: number, output: string}> | {status: number, output: string},
 *   ports?: number[], stdout?: {write: Function}, stderr?: {write: Function}}} opts
 * @returns {Promise<number>} the process exit code
 */
export async function runUi({
  argv,
  env = process.env,
  runPlaywright = defaultRunPlaywright,
  ports = DEFAULT_PORTS,
  stdout = process.stdout,
  stderr = process.stderr,
}) {
  const say = (text) => stdout.write(`${text}\n`);
  const refuse = (text, usage = false) => {
    stderr.write(`verify:ui: ${text}\n${usage ? `${USAGE}\n` : ''}`);
    return 2;
  };

  const parsed = parseUiArgs(argv);
  if (!parsed.ok) return refuse(parsed.error, true);
  const { row, commit } = parsed;
  const outDir = parsed.out ?? join(tmpdir(), `evf-bundle-${row}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
  if (existsSync(outDir)) return refuse(`${outDir} already exists; write the bundle to a new folder.`);

  // (a) the patient-data gate, on this repository
  const gate = phiGate(gateRoot());
  if (!gate.pass) {
    return refuse(
      `refused, the patient-data gate did not pass (${[...gate.hits, gate.error].filter(Boolean).join(', ')}). ` +
        'Evidence may come from synthetic profiles only; run from a fresh source-only worktree.'
    );
  }
  // (b) inherited variables that could aim the run at real data or at someone else's servers (lists: flow.mjs)
  const inherited = [];
  for (const key of Object.keys(env)) {
    if (env[key] === undefined) continue;
    const upper = key.toUpperCase();
    const prefix = REFUSED_ENV_PREFIXES.find((p) => upper.startsWith(p));
    // printed as spelled, so the user can `unset` it; its own reason, never another variable's
    if (REFUSED_ENV.includes(upper)) inherited.push([key, REFUSED_ENV_WHY[upper]]);
    else if (prefix) inherited.push([key, REFUSED_ENV_WHY[prefix]]);
  }
  if (inherited.length) {
    return refuse(
      `refused, set in the environment:\n${inherited.map(([name, why]) => `  ${name}: ${why}`).join('\n')}\nUnset them and run again.`
    );
  }
  // (c) a server already listening would be reused by playwright.config.ts (reuseExistingServer)
  for (const port of ports) {
    if (await isPortInUse(port)) {
      return refuse(
        `refused, port ${port} is in use or could not be checked. Playwright would reuse a server there, which could hold real data. Stop it and run again.`
      );
    }
  }
  const git = spawnSync('git', ['rev-parse', 'HEAD'], { cwd: REPO_ROOT, encoding: 'utf8' });
  const sha = (git.stdout ?? '').trim();
  if (git.status !== 0 || !/^[0-9a-f]{7,40}$/.test(sha)) return refuse('refused, could not read the git commit (git rev-parse HEAD).');

  // Everything below writes only to temp folders, until writeBundle copies the checked bundle to outDir.
  const scratch = mkdtempSync(join(tmpdir(), 'evf-data-')); // the backend data folder and the staged bundle files; always removed
  const artifacts = mkdtempSync(join(tmpdir(), 'evf-artifacts-')); // failure screenshots and the json report; a CI artifact, kept
  try {
    mkdirSync(join(scratch, 'data', 'vaults'), { recursive: true }); // server mode does not create these
    mkdirSync(join(scratch, 'stage'));
    const resultsFile = join(artifacts, 'results.json');
    const args = [
      ...UI_SPECS,
      '--project=chromium',
      '--retries=0', // a flake must show as a failure
      '--output', join(artifacts, 'test-results'),
      '--reporter=line,json',
    ];
    const childEnv = {
      ...env,
      APP_MODE: 'server',
      SQLITE_DATABASE_PATH: join(scratch, 'data', 'asclexis.db'),
      CORS_ORIGINS: '["http://127.0.0.1:3000","http://localhost:3000"]',
      // a variable in process.env wins over vite's .env.local files, which phi-gate.mjs does not see
      VITE_DEV_API_ORIGIN: 'http://127.0.0.1:8000',
      PLAYWRIGHT_JSON_OUTPUT_FILE: resultsFile,
      NO_COLOR: '1',
      FORCE_COLOR: '0',
    };

    // The shots folder is shared and gitignored: say how many files it held before this run, so none is taken for this run's.
    let shotsBefore = 0;
    try {
      shotsBefore = existsSync(SCREENSHOTS) ? readdirSync(SCREENSHOTS).length : 0;
    } catch {
      shotsBefore = 0;
    }

    let run;
    try {
      run = await runPlaywright({ args, env: childEnv, cwd: FRONTEND });
    } catch (err) {
      stderr.write(`verify:ui: could not run Playwright, no bundle written: ${err.message}\n`);
      say(`artifacts: ${artifacts}`);
      return 3;
    }

    let results = [];
    try {
      // A name in MS_TITLE_ALLOWLIST (compared whole) has "<N> ms" written "<N>ms", so the writer does not read it as
      // "Ms <Name>". Every other name reaches the guard unchanged, and the guard refuses what it refuses. No result is dropped.
      results = collectResults(JSON.parse(readFileSync(resultsFile, 'utf8')).suites).map((r) => ({
        ...r,
        name: MS_TITLE_ALLOWLIST.has(r.name) ? r.name.replace(/(\d) ms\b/g, '$1ms') : r.name,
      }));
    } catch (err) {
      stderr.write(`verify:ui: no usable Playwright results (${err.message}), no bundle written.\n`);
      say(`artifacts: ${artifacts}`);
      return 3;
    }
    if (results.length === 0) {
      stderr.write('verify:ui: Playwright reported no tests, no bundle written.\n');
      say(`artifacts: ${artifacts}`);
      return 3;
    }
    const count = (status) => results.filter((r) => r.status === status).length;
    const summary = {
      row_id: row,
      mode: 'ui',
      git_sha: sha,
      results,
      counts: { passed: count('pass'), failed: count('fail'), skipped: count('skipped'), total: results.length },
    };
    const files = [];
    // Compact, not pretty: ~89 results pretty-printed pass the writer's 16 KB summary cap. Results are never trimmed.
    writeFileSync(join(scratch, 'stage', 'summary.json'), JSON.stringify(summary) + '\n');
    files.push({ src: join(scratch, 'stage', 'summary.json'), as: 'summary.json' });
    const log = backendLog(run.output);
    if (log === null) {
      stderr.write('verify:ui: warning, no backend log lines were captured, so the bundle has no backend.log.\n');
    } else {
      writeFileSync(join(scratch, 'stage', 'backend.log'), log);
      files.push({ src: join(scratch, 'stage', 'backend.log'), as: 'backend.log' });
    }

    try {
      writeBundle({ rowId: row, sha, mode: 'ui', syntheticProfiles: SYNTHETIC_PROFILES, files, outDir });
    } catch (err) {
      stderr.write(`verify:ui: ${err.message}\nverify:ui: no bundle written.\n`);
      say(`artifacts: ${artifacts}`);
      return 3;
    }
    say(`specs: ${summary.counts.passed} passed, ${summary.counts.failed} failed, ${summary.counts.skipped} skipped (exit ${run.status})`);
    for (const r of results) say(`  ${r.status}: ${r.name}`);
    say(`bundle: ${outDir}${commit ? ' (evidence folder, not committed to git)' : ''}`);
    say(`artifacts: ${artifacts}`);
    say(`screenshots: ${SCREENSHOTS}${shotsBefore ? ` (also holds ${shotsBefore} item${shotsBefore === 1 ? '' : 's'} from before this run)` : ''}`);
    return run.status;
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}
