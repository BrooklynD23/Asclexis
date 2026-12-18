// AGU-VERIFY-FLOW: `npm run verify:flow -- --row <ID> [--out <dir> | --commit]`.
//
// Runs the real-backend flow specs (demo path, full verification, security, session lock, recovery code) once,
// on a backend whose data folder is a fresh temp folder, and writes ONE text-only bundle through writeBundle.
//
// Owner EVIDENCE-TEXT-ONLY (BATCH-1209A section E): a committed bundle holds manifest.json, summary.json and
// backend.log, nothing else. Playwright traces (and the screenshots of failed tests, which playwright.config.ts
// keeps at only-on-failure; the Playwright CLI has no screenshot flag) go to a separate artifacts folder (a CI
// artifact) that this command prints; they never enter the bundle.
//
// Refuses before Playwright runs (exit 2, nothing written) when:
//   (a) the patient-data gate fails on this repository;
//   (b) an inherited variable could point the backend or the specs at real data or at someone else's servers, turn
//       on an external runner, redirect a gate, echo SQL parameters into backend.log, or switch off or weaken a
//       protection or a limit a spec asserts (audit, headers, encryption, redaction, token revocation, proxy trust,
//       verification and its thresholds, the lock and recovery limits) (REFUSED_ENV, checked case-insensitively because
//       pydantic reads settings names case-insensitively), or any UVICORN_* variable (REFUSED_ENV_PREFIXES: uvicorn
//       reads them as options, and UVICORN_ENV_FILE loads a settings file from anywhere). Each refusal prints the
//       reason for that variable;
//   (c) port 8000 or 3000 does not clearly refuse a connection (it accepts, times out or errors otherwise):
//       playwright.config.ts would REUSE a server there, which could be a developer's real-data backend.
//
// Deviation, on purpose: the backend runs with APP_MODE=server. In the default "local" mode core/config.py
// puts the data folder at src/backend/data (a patient-data gate hit, and a shared folder). Only server mode
// takes the folder from SQLITE_DATABASE_PATH. Server mode also sends HSTS/CSP headers.
//
// Exit code: the specs' exit code when the bundle is written (failed specs included). 2 = refused or bad usage.
// 3 = no bundle was written (writeBundle refused, or Playwright produced no results). Never 0 without a bundle.

import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { connect } from 'node:net';
import { tmpdir } from 'node:os';
import { basename, dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { writeBundle } from './bundle.mjs';
import { phiGate } from './phi-gate.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HERE, '../..');
const REPO_ROOT = resolve(FRONTEND, '..', '..');
const REAL_TMPDIR = realpathSync(tmpdir()); // captured once at load, same as bundle.mjs

export const EVIDENCE_DIR = join(REPO_ROOT, 'docs/evidence');
export const DEFAULT_PORTS = [8000, 3000];
export const FLOW_SPECS = [
  'e2e/demo-path-real.spec.ts',
  'e2e/ui-full-verification.spec.ts',
  'e2e/ui-security.spec.ts',
  'e2e/session-lock-now.spec.ts',
  'e2e/recovery-code.spec.ts',
];
// Every refused variable has its own reason, which the refusal prints (plan rule 3: say why a thing is banned).
const WHY_WHERE =
  'it could aim the backend or the specs at real data or at someone else\'s servers; this command sets the backend data folder to a fresh temp folder and starts its own local servers';
const WHY_PROTECTION =
  'it could switch off or weaken a protection (or a limit a spec asserts) that the bundle is meant to show, so a bundle could pass with it off';
const REFUSED_GROUPS = [
  [['APP_MODE', 'SQLITE_DATABASE_PATH', 'DATABASE_TYPE', 'HC_E2E_REAL_PDF', 'HC_E2E_PROFILE_NAME', 'HC_E2E_PROVIDED_SERVERS', 'HC_E2E_BASE_URL'], WHY_WHERE],
  [['VITE_API_URL'], 'e2e/support/auth.ts sends every spec API call (profile create, reset, backup, restore) to it, so the specs would talk to that server'],
  [
    ['VITE_DEV_API_ORIGIN'],
    'vite.config.ts makes it the dev proxy target ahead of VITE_API_URL, so the browser\'s login, profile and upload calls would go to that server, on a port the port check never probes',
  ],
  [['PLAYWRIGHT_ASSISTANT_CATEGORY_PROOF'], 'it drops the backend webServer and the global setup, so the run would not start the backend this command prepares'],
  [['EXTERNAL_API_PROVIDER', 'EXTERNAL_API_KEY', 'EXTERNAL_API_REDACTION_BREAK_GLASS'], 'the run is local-first: no external runner may sit behind the backend'],
  [['HC_EVB_TEST_GATE_ROOT'], 'it is the test hook that redirects the patient-data gates; it is never inherited into a real run'],
  [['SQL_ECHO'], 'echo prints every bound parameter of every SQL statement (names, hashes, lab values) into the backend output, which becomes the committed backend.log'],
  [
    [
      'AUDIT_LOG_ENABLED',
      'SECURITY_HEADERS_ENABLED',
      'DATABASE_ENCRYPTION_ENABLED',
      'DATABASE_ENCRYPTION_REQUIRED',
      'REDACTION_ENABLED',
      'REDACTION_POLICY_LEVEL',
      'JWT_REVOCATION_ENABLED',
      'ALLOW_LEGACY_PLAINTEXT_DOCUMENTS',
      'TRUSTED_PROXY_ENABLED',
      'TRUSTED_PROXY_CIDRS',
      'VERIFICATION_ENABLED',
      'FORWARDED_ALLOW_IPS',
      'MIN_FAITHFULNESS_SCORE',
      'MIN_ENTAILMENT_CONFIDENCE',
      'FAIL_ON_CONTRADICTION',
      'MIN_SUPPORTING_SOURCES',
      'AUTO_LOCK_TIMEOUT_MINUTES',
      'RECOVERY_RATE_LIMIT_MAX_ATTEMPTS',
      'RECOVERY_RATE_LIMIT_WINDOW_SECONDS',
    ],
    WHY_PROTECTION,
  ],
];
// Known pass-through, on purpose: API_RATE_LIMIT_ENABLED and AUTH_RATE_LIMIT_ENABLED. e2e/support/start-backend.mjs
// sets both to 'false' for the e2e backend itself (parallel specs trip the limiter) and no flow spec asserts a 429, so
// refusing an inherited value would only suggest a protection the run never has.
export const REFUSED_ENV = REFUSED_GROUPS.flatMap(([names]) => names);
// uvicorn's CLI reads every UVICORN_<OPTION> variable as that option (auto_envvar_prefix="UVICORN"), and
// start-backend.mjs hands process.env to it. UVICORN_ENV_FILE is --env-file: a settings file from anywhere that sets
// every backend variable this command does not pin, which gets round the names above. The whole family is refused.
export const REFUSED_ENV_PREFIXES = ['UVICORN_'];
export const REFUSED_ENV_WHY = {
  ...Object.fromEntries(REFUSED_GROUPS.flatMap(([names, why]) => names.map((name) => [name, why]))),
  UVICORN_:
    'uvicorn reads every UVICORN_* variable as a command line option, and UVICORN_ENV_FILE loads a settings file from outside the repository that would get round the other refusals',
};
const SYNTHETIC_PROFILES = ['Playwright E2E Profile'];
const SYNTHETIC_PDF = join(FRONTEND, 'e2e/fixtures/synthetic-lab.pdf');
const USAGE = 'usage: npm run verify:flow -- --row <ID> [--out <dir> | --commit]   (a relative --out is relative to the folder you ran npm in)';

// The writer's backend.log line shape. bundle.mjs does not export these, so they are copied; never loosen them
// (the writer re-checks every line anyway). Same patterns as bundle.mjs and the evidence guard.
const LOG_PREFIX =
  /^(?:\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d{1,6})?(?:Z|[+-]\d{2}:?\d{2})?[ \t]+)?(?:DEBUG|INFO|WARN(?:ING|I)?|ERROR|CRIT(?:ICAL|I)?)(?::|[ \t])/;
const JSON_PAIR = /"\s*:/;
const LOG_LINE_MAX = 1000;
const BASE64_RUN = /[A-Za-z0-9+/=_-]{200,}/;
const ROW_ID = /^[A-Z0-9][A-Z0-9-]{0,63}$/;
const RESULT_NAME = /^[A-Za-z0-9][A-Za-z0-9 _.:/()-]{0,119}$/;
const WEBSERVER = '[WebServer] ';
// Playwright's line reporter puts cursor codes (ESC[1A ESC[2K) before "[WebServer] ..." on the same line, so they are
// removed first. Terminal control codes only; the line shape checks below are not touched.
const TERMINAL_CODES = /\u001b\[[0-9;?]*[A-Za-z]/g;

/** @returns {{ok: true, row: string, out: string | null, commit: boolean} | {ok: false, error: string}} */
export function parseArgs(argv) {
  let row = null;
  let out = null;
  let commit = false;
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--commit') {
      if (commit) return { ok: false, error: '--commit given twice' };
      commit = true;
    } else if (arg === '--row' || arg === '--out') {
      const value = argv[i + 1];
      if (value === undefined || value.startsWith('--')) return { ok: false, error: `${arg} needs a value` };
      i++;
      if (arg === '--row') {
        if (row !== null) return { ok: false, error: '--row given twice' };
        row = value;
      } else {
        if (out !== null) return { ok: false, error: '--out given twice' };
        // npm run starts the script in src/frontend; INIT_CWD is where the user typed the command
        out = resolve(process.env.INIT_CWD ?? process.cwd(), value);
      }
    } else {
      return { ok: false, error: `unknown argument '${arg}'` };
    }
  }
  if (row === null) return { ok: false, error: '--row is required' };
  if (!ROW_ID.test(row)) return { ok: false, error: `--row '${row}' is not a row id such as AGU-VERIFY-FLOW` };
  if (commit && out !== null) return { ok: false, error: '--out and --commit cannot be used together' };
  if (commit) out = join(EVIDENCE_DIR, row, 'flow');
  return { ok: true, row, out, commit };
}

/** "<spec basename>: <title>" in the summary.json name alphabet (see summaryProblem in bundle.mjs). */
export function sanitizeName(file, title) {
  const clean = (text) =>
    text
      .replace(/[^A-Za-z0-9 _.:/()-]/g, ' ')
      .replace(/\d{6,}/g, '') // an id, SSN or phone number shape; the writer refuses a run of 6 digits
      .replace(/\s+/g, ' ')
      .trim();
  const name = clean(`${basename(String(file).replace(/\\/g, '/'))}: ${title}`)
    .replace(/^[^A-Za-z0-9]+/, '')
    .slice(0, 120)
    .trimEnd();
  return RESULT_NAME.test(name) ? name : 'unnamed test';
}

/**
 * True unless the connection is clearly refused. A connection that is accepted, times out or fails any other way
 * (EPERM, unreachable) counts as in use: a run that cannot tell must not go ahead and reuse a server.
 */
export function isPortInUse(port, host = '127.0.0.1', timeoutMs = 1000, connectFn = connect) {
  return new Promise((done) => {
    const socket = connectFn({ port, host });
    const finish = (inUse) => {
      socket.destroy();
      done(inUse);
    };
    socket.setTimeout(timeoutMs, () => finish(true));
    socket.once('connect', () => finish(true));
    socket.once('error', (err) => finish(err.code !== 'ECONNREFUSED'));
  });
}

// Test hook, never an argument: same rule as bundle.mjs. A vitest worker may point the pre-run gate at a temp tree
// strictly inside the OS temp folder as it was when this module loaded.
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

function summaryStatus(test) {
  const last = test.results?.[test.results.length - 1]?.status;
  if (test.status === 'skipped') return 'skipped';
  if (test.status === 'expected') return 'pass';
  if (test.status === 'unexpected' || test.status === 'flaky') return 'fail';
  if (last === 'passed') return 'pass';
  if (last === 'skipped') return 'skipped';
  return 'fail'; // failed, timedOut, interrupted, or anything unknown: the stricter direction
}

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

/** The "[WebServer] " lines of the run, prefix stripped, that pass the writer's backend.log line shape. */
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
export async function runFlow({
  argv,
  env = process.env,
  runPlaywright = defaultRunPlaywright,
  ports = DEFAULT_PORTS,
  stdout = process.stdout,
  stderr = process.stderr,
}) {
  const say = (text) => stdout.write(`${text}\n`);
  const refuse = (text, usage = false) => {
    stderr.write(`verify:flow: ${text}\n${usage ? `${USAGE}\n` : ''}`);
    return 2;
  };

  const parsed = parseArgs(argv);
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
  // (b) inherited variables that could aim the run at real data or at someone else's servers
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
  const artifacts = mkdtempSync(join(tmpdir(), 'evf-artifacts-')); // traces and screenshots; a CI artifact, kept
  try {
    mkdirSync(join(scratch, 'data', 'vaults'), { recursive: true }); // server mode does not create these
    mkdirSync(join(scratch, 'stage'));
    const resultsFile = join(artifacts, 'results.json');
    const args = [
      ...FLOW_SPECS,
      '--grep-invert', 'GATE G', // the G1..G10 timing gates belong to a quiet box (verify:ui and verify:perf)
      '--retries=0', // a flake must show as a failure
      '--trace', 'on',
      '--output', join(artifacts, 'test-results'),
      '--reporter=line,json',
    ];
    const childEnv = {
      ...env,
      APP_MODE: 'server',
      SQLITE_DATABASE_PATH: join(scratch, 'data', 'asclexis.db'),
      CORS_ORIGINS: '["http://127.0.0.1:3000","http://localhost:3000"]',
      HC_E2E_REAL_PDF: SYNTHETIC_PDF,
      // vite.config.ts loadEnv also reads .env.local and .env.development(.local), which phi-gate.mjs does not see; a
      // variable in process.env wins over those files, so pin the proxy target to the backend this command starts
      VITE_DEV_API_ORIGIN: 'http://127.0.0.1:8000',
      PLAYWRIGHT_JSON_OUTPUT_FILE: resultsFile,
      NO_COLOR: '1',
      FORCE_COLOR: '0',
    };

    let run;
    try {
      run = await runPlaywright({ args, env: childEnv, cwd: FRONTEND });
    } catch (err) {
      stderr.write(`verify:flow: could not run Playwright, no bundle written: ${err.message}\n`);
      say(`artifacts: ${artifacts}`);
      return 3;
    }

    let results = [];
    try {
      results = collectResults(JSON.parse(readFileSync(resultsFile, 'utf8')).suites);
    } catch (err) {
      stderr.write(`verify:flow: no usable Playwright results (${err.message}), no bundle written.\n`);
      say(`artifacts: ${artifacts}`);
      return 3;
    }
    if (results.length === 0) {
      stderr.write('verify:flow: Playwright reported no tests, no bundle written.\n');
      say(`artifacts: ${artifacts}`);
      return 3;
    }
    const count = (status) => results.filter((r) => r.status === status).length;
    const summary = {
      row_id: row,
      mode: 'flow',
      git_sha: sha,
      results,
      counts: { passed: count('pass'), failed: count('fail'), skipped: count('skipped'), total: results.length },
    };
    const files = [];
    writeFileSync(join(scratch, 'stage', 'summary.json'), JSON.stringify(summary, null, 2) + '\n');
    files.push({ src: join(scratch, 'stage', 'summary.json'), as: 'summary.json' });
    const log = backendLog(run.output);
    if (log === null) {
      stderr.write('verify:flow: warning, no backend log lines were captured, so the bundle has no backend.log.\n');
    } else {
      writeFileSync(join(scratch, 'stage', 'backend.log'), log);
      files.push({ src: join(scratch, 'stage', 'backend.log'), as: 'backend.log' });
    }

    try {
      writeBundle({ rowId: row, sha, mode: 'flow', syntheticProfiles: SYNTHETIC_PROFILES, files, outDir });
    } catch (err) {
      stderr.write(`verify:flow: ${err.message}\nverify:flow: no bundle written.\n`);
      say(`artifacts: ${artifacts}`);
      return 3;
    }
    say(`specs: ${summary.counts.passed} passed, ${summary.counts.failed} failed, ${summary.counts.skipped} skipped (exit ${run.status})`);
    say(`bundle: ${outDir}${commit ? ' (evidence folder, not committed to git)' : ''}`);
    say(`artifacts: ${artifacts}`);
    return run.status;
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}
