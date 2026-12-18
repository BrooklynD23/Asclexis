// VERIFY-SHARED-RUNNER: the pre-flight checks and the scratch cleanup that `verify:flow` (flow.mjs) and `verify:ui`
// (ui.mjs) share, in one place. A third runner (verify:perf) will call these too instead of carrying a third copy.
//
// preflight runs, in this order and stopping at the first refusal:
//   (a) the patient-data gate on this repository (phiGate(gateRoot()));
//   (b) the refused environment (names and prefixes, case-insensitive, each with its own reason);
//   (c) every port refuses a connection (a server there would be reused by playwright.config.ts);
//   (d) the git commit can be read (git rev-parse HEAD) and looks like a sha.
// It returns {ok: true, sha} or {ok: false, text}; the caller prints `text` after its own "verify:<name>: " prefix and
// exits 2. The texts are the ones flow.mjs and ui.mjs printed before this module existed (verify-runner.test.ts pins
// them).
//
// The gate root, the gate, the refusal lists and the port probe are module-private or fixed here, never arguments: a
// caller cannot hand preflight an empty root, a gate that always passes or a shorter list. The only test hooks are the
// same ones the runners had: HC_EVB_TEST_GATE_ROOT (honoured only inside a vitest worker and only inside the OS temp
// folder) and the readGitSha argument. flow.mjs re-exports the lists, DEFAULT_PORTS and isPortInUse for ui.mjs and for
// the tests that read them there.
//
// withScratch is (e): the scratch folder (backend data folder and staged bundle files) is created fresh and is always
// removed, whether the run returns, returns a non-zero status, or throws.

import { spawnSync } from 'node:child_process';
import { mkdtempSync, realpathSync, rmSync } from 'node:fs';
import { connect } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { phiGate } from './phi-gate.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = resolve(HERE, '../../../..'); // scripts/verify -> scripts -> frontend -> src -> repository root
const REAL_TMPDIR = realpathSync(tmpdir()); // captured once at load, same as bundle.mjs

export const DEFAULT_PORTS = [8000, 3000];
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

const defaultReadGitSha = () => spawnSync('git', ['rev-parse', 'HEAD'], { cwd: REPO_ROOT, encoding: 'utf8' });

/**
 * @param {{env: Record<string, string | undefined>, ports?: number[],
 *   readGitSha?: () => {status: number | null, stdout?: string}}} opts
 * @returns {Promise<{ok: true, sha: string} | {ok: false, text: string}>}
 */
export async function preflight({ env, ports = DEFAULT_PORTS, readGitSha = defaultReadGitSha }) {
  // (a) the patient-data gate, on this repository
  const gate = phiGate(gateRoot());
  if (!gate.pass) {
    return {
      ok: false,
      text:
        `refused, the patient-data gate did not pass (${[...gate.hits, gate.error].filter(Boolean).join(', ')}). ` +
        'Evidence may come from synthetic profiles only; run from a fresh source-only worktree.',
    };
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
    return {
      ok: false,
      text: `refused, set in the environment:\n${inherited.map(([name, why]) => `  ${name}: ${why}`).join('\n')}\nUnset them and run again.`,
    };
  }
  // (c) a server already listening would be reused by playwright.config.ts (reuseExistingServer)
  for (const port of ports) {
    if (await isPortInUse(port)) {
      return {
        ok: false,
        text: `refused, port ${port} is in use or could not be checked. Playwright would reuse a server there, which could hold real data. Stop it and run again.`,
      };
    }
  }
  // (d) the commit the bundle is for
  const git = readGitSha();
  const sha = (git.stdout ?? '').trim();
  if (git.status !== 0 || !/^[0-9a-f]{7,40}$/.test(sha)) return { ok: false, text: 'refused, could not read the git commit (git rev-parse HEAD).' };
  return { ok: true, sha };
}

/**
 * (e) Runs fn(scratch) on a fresh temp folder and removes it afterwards, on return and on throw.
 * @template T
 * @param {(scratch: string) => Promise<T> | T} fn
 * @returns {Promise<T>}
 */
export async function withScratch(fn) {
  const scratch = mkdtempSync(join(tmpdir(), 'evf-data-'));
  try {
    return await fn(scratch);
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}
