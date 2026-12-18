// AGU-VERIFY-FLOW (HC-EVF-001..): `npm run verify:flow` parses its arguments, refuses unsafe starts, builds the
// Playwright run, and writes a text-only bundle through writeBundle.
//
// Playwright is replaced by a stub (runPlaywright), so no browser, backend or dev server starts. scripts/verify/*.mjs
// are plain .mjs files and tsconfig has no allowJs, so they are loaded by path (same reason as verify-bundle.test.ts).
// writeBundle runs the Python evidence guard on the staged bundle, so these tests need python3 (or HC_PYTHON).
// The patient-data gate is pointed at a temp tree through HC_EVB_TEST_GATE_ROOT, the same test hook bundle.mjs
// has: it is honoured only inside a vitest worker and only for a folder strictly inside the OS temp folder.
// No test writes under docs/evidence: --commit is only ever resolved, never run.

import { describe, it, expect, afterAll, beforeEach, afterEach } from 'vitest';
import { spawnSync } from 'node:child_process';
import { createServer } from 'node:net';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve, sep } from 'node:path';

interface Parsed {
  ok: boolean;
  row?: string;
  out?: string | null;
  commit?: boolean;
  error?: string;
}
interface PlaywrightCall {
  args: string[];
  env: Record<string, string>;
  cwd: string;
}
type RunPlaywright = (call: PlaywrightCall) => Promise<{ status: number; output: string }> | { status: number; output: string };
interface FlowModule {
  parseArgs: (argv: string[]) => Parsed;
  sanitizeName: (file: string, title: string) => string;
  isPortInUse: (port: number, host?: string, timeoutMs?: number, connectFn?: (opts: { port: number; host: string }) => unknown) => Promise<boolean>;
  runFlow: (opts: {
    argv: string[];
    env?: Record<string, string | undefined>;
    runPlaywright?: RunPlaywright;
    ports?: number[];
    stdout?: { write: (s: string) => unknown };
    stderr?: { write: (s: string) => unknown };
  }) => Promise<number>;
  DEFAULT_PORTS: number[];
  FLOW_SPECS: string[];
  REFUSED_ENV: string[];
  REFUSED_ENV_WHY: Record<string, string>;
  REFUSED_ENV_PREFIXES: string[];
  EVIDENCE_DIR: string;
}

// This file works in its own temp folder (TMPDIR is read on every os.tmpdir() call, and flow.mjs and bundle.mjs
// capture their boundary only when they load, which happens after this line). Otherwise the staging folders of
// writeBundle here would show up in verify-bundle.test.ts's "no leftovers in the temp folder" check, which runs
// in a parallel worker.
const ORIGINAL_TMPDIR = process.env.TMPDIR;
const PRIVATE_TMP = mkdtempSync(join(tmpdir(), 'evf-test-'));
process.env.TMPDIR = PRIVATE_TMP;
afterAll(() => {
  if (ORIGINAL_TMPDIR === undefined) delete process.env.TMPDIR;
  else process.env.TMPDIR = ORIGINAL_TMPDIR;
  rmSync(PRIVATE_TMP, { recursive: true, force: true });
});

const SCRIPTS = resolve(__dirname, '../../scripts/verify');
const FRONTEND = resolve(__dirname, '../..');
const REPO = resolve(FRONTEND, '../..');
const load = async (): Promise<FlowModule> => (await import(/* @vite-ignore */ join(SCRIPTS, 'flow.mjs'))) as FlowModule;

const SPECS = [
  'e2e/demo-path-real.spec.ts',
  'e2e/ui-full-verification.spec.ts',
  'e2e/ui-security.spec.ts',
  'e2e/session-lock-now.spec.ts',
  'e2e/recovery-code.spec.ts',
];

let work: string;
let clean: string; // a source-only tree for the patient-data gate to walk
let tempsBefore: string[];
beforeEach(() => {
  tempsBefore = readdirSync(tmpdir()).filter((n) => n.startsWith('evf-'));
  work = mkdtempSync(join(tmpdir(), 'evfx-'));
  clean = join(work, 'tree');
  mkdirSync(join(clean, 'src'), { recursive: true });
  writeFileSync(join(clean, 'src/app.ts'), 'x');
  process.env.HC_EVB_TEST_GATE_ROOT = clean;
});
afterEach(() => {
  delete process.env.HC_EVB_TEST_GATE_ROOT;
  rmSync(work, { recursive: true, force: true });
  // artifacts folders are kept on purpose by the CLI; remove the ones this test made
  for (const n of readdirSync(tmpdir())) if (n.startsWith('evf-') && !tempsBefore.includes(n)) rmSync(join(tmpdir(), n), { recursive: true, force: true });
});

const collector = () => {
  const chunks: string[] = [];
  return { write: (s: string) => chunks.push(s), text: () => chunks.join('') };
};
const evfTemps = () => readdirSync(tmpdir()).filter((n) => n.startsWith('evf-')).sort();
const evidenceEntries = () => readdirSync(join(REPO, 'docs/evidence')).sort();

// A Playwright JSON report: one passed, one failed, one skipped test across two spec files.
function report(): object {
  const test = (status: string, resultStatus: string, duration: number) => ({
    projectName: 'chromium',
    status,
    results: [{ status: resultStatus, duration }],
  });
  return {
    suites: [
      {
        title: 'demo-path-real.spec.ts',
        file: 'demo-path-real.spec.ts',
        specs: [{ title: 'HC-DEMO-001: the demo path works', file: 'demo-path-real.spec.ts', tests: [test('expected', 'passed', 1200.4)] }],
      },
      {
        title: 'recovery-code.spec.ts',
        file: 'recovery-code.spec.ts',
        specs: [{ title: 'recovery code shown once', file: 'recovery-code.spec.ts', tests: [test('unexpected', 'failed', 300)] }],
        suites: [
          {
            title: 'nested describe',
            specs: [{ title: 'skipped on purpose', file: 'recovery-code.spec.ts', tests: [test('skipped', 'skipped', 0)] }],
          },
        ],
      },
    ],
  };
}

const NOISE = [
  'Running 3 tests using 1 worker',
  '[WebServer] INFO:     Started server process [4242]',
  '[WebServer] INFO:     127.0.0.1:5555 - "GET /health HTTP/1.1" 200 OK',
  '[WebServer] Traceback (most recent call last):',
  '[WebServer]   File "x.py", line 1, in <module>',
  '[WebServer] {"key": "value"}',
  '[WebServer] INFO:     {"k": 1}',
  '[WebServer] ',
  '[WebServer] WARNING:  something worth keeping',
  '  1 passed (3s)',
  'INFO: not from the web server',
].join('\n');

interface Stub {
  fn: RunPlaywright;
  calls: PlaywrightCall[];
  dataParentExistedDuringRun: boolean[];
}
function stub(opts: { status?: number; output?: string; results?: object | null; during?: () => void; throws?: boolean } = {}): Stub {
  const calls: PlaywrightCall[] = [];
  const dataParentExistedDuringRun: boolean[] = [];
  const fn: RunPlaywright = (call) => {
    calls.push(call);
    dataParentExistedDuringRun.push(existsSync(join(dirname(call.env.SQLITE_DATABASE_PATH), 'vaults')));
    opts.during?.();
    if (opts.throws) throw new Error('playwright could not start');
    if (opts.results !== null) writeFileSync(call.env.PLAYWRIGHT_JSON_OUTPUT_FILE, JSON.stringify(opts.results ?? report()));
    return { status: opts.status ?? 0, output: opts.output ?? NOISE };
  };
  return { fn, calls, dataParentExistedDuringRun };
}

const flowEnv = (): Record<string, string> => ({ PATH: process.env.PATH ?? '' });

async function run(argv: string[], s: Stub, extra: { env?: Record<string, string | undefined>; ports?: number[] } = {}) {
  const flow = await load();
  const out = collector();
  const err = collector();
  const code = await flow.runFlow({
    argv,
    env: extra.env ?? flowEnv(),
    runPlaywright: s.fn,
    ports: extra.ports ?? [],
    stdout: out,
    stderr: err,
  });
  return { code, out: out.text(), err: err.text() };
}

const freshOut = () => join(work, 'bundle-out');
const read = (p: string) => readFileSync(p, 'utf8');

describe('argument parsing', () => {
  it('HC-EVF-001: accepts --row alone, --row with --out, and --row with --commit', async () => {
    const { parseArgs } = await load();
    expect(parseArgs(['--row', 'AGU-VERIFY-FLOW'])).toMatchObject({ ok: true, row: 'AGU-VERIFY-FLOW', out: null, commit: false });
    expect(parseArgs(['--row', 'X1', '--out', '/tmp/somewhere'])).toMatchObject({ ok: true, row: 'X1', out: '/tmp/somewhere', commit: false });
    expect(parseArgs(['--row', 'X1', '--commit'])).toMatchObject({ ok: true, row: 'X1', commit: true });
  });

  it('HC-EVF-002: a missing --row, or a --row with no value, is a usage error', async () => {
    const { parseArgs } = await load();
    expect(parseArgs([])).toMatchObject({ ok: false });
    expect(parseArgs(['--commit'])).toMatchObject({ ok: false });
    expect(parseArgs(['--row'])).toMatchObject({ ok: false });
    expect(parseArgs(['--row', '--commit'])).toMatchObject({ ok: false });
  });

  it('HC-EVF-003: a --row that is not a row id is refused', async () => {
    const { parseArgs } = await load();
    for (const bad of ['agu-verify-flow', '-X', 'A B', 'A/B', '../x', 'A'.repeat(65), '']) {
      expect(parseArgs(['--row', bad]).ok, `row ${JSON.stringify(bad)}`).toBe(false);
    }
    expect(parseArgs(['--row', 'A'.repeat(64)]).ok).toBe(true);
  });

  it('HC-EVF-004: an unknown flag, a stray argument and a --out with no value are usage errors', async () => {
    const { parseArgs } = await load();
    expect(parseArgs(['--row', 'X1', '--retries', '2']).ok).toBe(false);
    expect(parseArgs(['--row', 'X1', 'extra']).ok).toBe(false);
    expect(parseArgs(['--row', 'X1', '--out']).ok).toBe(false);
    expect(parseArgs(['--row', 'X1', '--row', 'X2']).ok).toBe(false);
  });

  it('HC-EVF-005: --out together with --commit is a usage error', async () => {
    const { parseArgs } = await load();
    expect(parseArgs(['--row', 'X1', '--out', '/tmp/a', '--commit']).ok).toBe(false);
    expect(parseArgs(['--row', 'X1', '--commit', '--out', '/tmp/a']).ok).toBe(false);
  });

  it('HC-EVF-006: --commit resolves to docs/evidence/<ROW>/flow and writes nothing', async () => {
    const flow = await load();
    const before = evidenceEntries();
    // a row id that never has an evidence folder, so this keeps passing after a real bundle is committed
    const parsed = flow.parseArgs(['--row', 'HC-EVF-NEVER-A-ROW', '--commit']);
    expect(parsed).toMatchObject({ ok: true, commit: true, out: join(REPO, 'docs/evidence/HC-EVF-NEVER-A-ROW/flow') });
    expect(flow.EVIDENCE_DIR).toBe(join(REPO, 'docs/evidence'));
    expect(evidenceEntries()).toEqual(before);
    expect(existsSync(join(REPO, 'docs/evidence/HC-EVF-NEVER-A-ROW'))).toBe(false);
  });

  it('HC-EVF-007: a usage error exits 2 with a usage message, runs nothing and writes nothing', async () => {
    const s = stub();
    const before = evfTemps();
    const { code, err } = await run(['--row', 'X1', '--out', freshOut(), '--commit'], s);
    expect(code).toBe(2);
    expect(err).toMatch(/usage/i);
    expect(s.calls).toHaveLength(0);
    expect(evfTemps()).toEqual(before);
    expect(existsSync(freshOut())).toBe(false);
  });

  it('HC-EVF-008: an --out folder that already exists is refused before the run', async () => {
    const s = stub();
    mkdirSync(freshOut());
    const { code, err } = await run(['--row', 'X1', '--out', freshOut()], s);
    expect(code).toBe(2);
    expect(err).toMatch(/already exists/);
    expect(s.calls).toHaveLength(0);
  });
});

describe('refusals before the run', () => {
  it('HC-EVF-009: (a) a failing patient-data gate exits 2, never calls Playwright and writes nothing', async () => {
    mkdirSync(join(clean, 'data')); // a data folder at the root is a gate hit
    const s = stub();
    const before = evfTemps();
    const { code, err } = await run(['--row', 'X1', '--out', freshOut()], s);
    expect(code).toBe(2);
    expect(err).toMatch(/patient-data gate/i);
    expect(err).toContain('data');
    expect(s.calls).toHaveLength(0);
    expect(existsSync(freshOut())).toBe(false);
    expect(evfTemps()).toEqual(before);
  });

  it('HC-EVF-010: (b) each refused inherited variable is refused, whatever its letter case', async () => {
    const flow = await load();
    expect(flow.REFUSED_ENV).toEqual(
      expect.arrayContaining([
        'APP_MODE',
        'SQLITE_DATABASE_PATH',
        'DATABASE_TYPE',
        'HC_E2E_REAL_PDF',
        'HC_E2E_PROFILE_NAME',
        'HC_E2E_PROVIDED_SERVERS',
        'HC_E2E_BASE_URL',
        // e2e/support/auth.ts reads VITE_API_URL: the specs would send every API call to that server
        'VITE_API_URL',
        // vite.config.ts makes it the dev proxy target ahead of VITE_API_URL: the browser's API calls would go to that server
        'VITE_DEV_API_ORIGIN',
        // drops the backend webServer and the global setup
        'PLAYWRIGHT_ASSISTANT_CATEGORY_PROOF',
        // the backend would send redacted prompts to a cloud runner: the run is local-first
        'EXTERNAL_API_PROVIDER',
        'EXTERNAL_API_KEY',
        'EXTERNAL_API_REDACTION_BREAK_GLASS',
        // the test hook that redirects the patient-data gates; never inherited into a real run
        'HC_EVB_TEST_GATE_ROOT',
        // core/config.py (S-1): echo prints every bound SQL parameter, which would land in backend.log
        'SQL_ECHO',
        // switched off, they would let a bundle show the specs passing with the protections absent
        'AUDIT_LOG_ENABLED',
        'SECURITY_HEADERS_ENABLED',
        'DATABASE_ENCRYPTION_ENABLED',
        'DATABASE_ENCRYPTION_REQUIRED',
        'REDACTION_ENABLED',
        'REDACTION_POLICY_LEVEL',
        'JWT_REVOCATION_ENABLED',
        'ALLOW_LEGACY_PLAINTEXT_DOCUMENTS',
        // core/config.py: a proxy header trusted by mistake, and verification switched off
        'TRUSTED_PROXY_ENABLED',
        'TRUSTED_PROXY_CIDRS',
        'VERIFICATION_ENABLED',
        'FORWARDED_ALLOW_IPS',
        // the thresholds of the protections above, and the lock and recovery limits the session-lock and recovery specs assert
        'MIN_FAITHFULNESS_SCORE',
        'MIN_ENTAILMENT_CONFIDENCE',
        'FAIL_ON_CONTRADICTION',
        'MIN_SUPPORTING_SOURCES',
        'AUTO_LOCK_TIMEOUT_MINUTES',
        'RECOVERY_RATE_LIMIT_MAX_ATTEMPTS',
        'RECOVERY_RATE_LIMIT_WINDOW_SECONDS',
      ])
    );
    for (const name of flow.REFUSED_ENV) {
      for (const spelled of [name, name.toLowerCase()]) {
        const s = stub();
        const before = evfTemps();
        const value = 'planted-value-9f3c1e7a';
        const { code, err } = await run(['--row', 'X1', '--out', freshOut()], s, { env: { ...flowEnv(), [spelled]: value } });
        expect(code, spelled).toBe(2);
        expect(err, spelled).toContain(spelled); // printed as the user spelled it, so `unset <name>` clears it
        expect(err, spelled).toContain(flow.REFUSED_ENV_WHY[name]); // every name has its own reason, never none
        expect(err, spelled).not.toContain(value); // the name and the reason only, never the value (EXTERNAL_API_KEY)
        expect(s.calls, spelled).toHaveLength(0);
        expect(existsSync(freshOut()), spelled).toBe(false);
        expect(evfTemps(), spelled).toEqual(before);
      }
    }
  });

  it('HC-EVF-010b: (b) any inherited UVICORN_* variable is refused, whatever its letter case (UVICORN_ENV_FILE loads a settings file from anywhere)', async () => {
    const flow = await load();
    expect(flow.REFUSED_ENV_PREFIXES).toEqual(['UVICORN_']);
    for (const prefix of flow.REFUSED_ENV_PREFIXES) expect(flow.REFUSED_ENV_WHY[prefix], prefix).toMatch(/\S{4,}/); // a prefix prints its own reason
    // uvicorn's CLI reads UVICORN_<OPTION> as that option, so UVICORN_ENV_FILE is --env-file: the file sets every backend
    // setting the other refusals cover, and any this command does not pin, from outside the repository
    for (const spelled of ['UVICORN_ENV_FILE', 'uvicorn_app_dir', 'Uvicorn_Log_Config', 'UVICORN_PORT']) {
      const s = stub();
      const before = evfTemps();
      const { code, err } = await run(['--row', 'X1', '--out', freshOut()], s, { env: { ...flowEnv(), [spelled]: '/somewhere/else/planted-9f3c' } });
      expect(code, spelled).toBe(2);
      expect(err, spelled).toContain(spelled);
      expect(err, spelled).toContain(flow.REFUSED_ENV_WHY.UVICORN_);
      expect(err, spelled).not.toContain('planted-9f3c');
      expect(s.calls, spelled).toHaveLength(0);
      expect(existsSync(freshOut()), spelled).toBe(false);
      expect(evfTemps(), spelled).toEqual(before);
    }
    // not a UVICORN_ name: an unrelated variable is not refused
    const s = stub();
    const { code } = await run(['--row', 'X1', '--out', freshOut()], s, { env: { ...flowEnv(), NOT_UVICORN_ENV_FILE: 'x' } });
    expect(code).toBe(0);
  });

  it('HC-EVF-010c: (b) a refusal states the reason for that variable, not one reason for all of them', async () => {
    const flow = await load();
    const why = (name: string) => flow.REFUSED_ENV_WHY[name];
    // SQL_ECHO is refused for backend.log, not for the data folder or the servers
    expect(why('SQL_ECHO')).toMatch(/bound parameter/);
    expect(why('SQL_ECHO')).toMatch(/backend\.log/);
    expect(why('AUDIT_LOG_ENABLED')).toMatch(/protection/);
    expect(why('SQL_ECHO')).not.toBe(why('APP_MODE'));
    expect(why('AUDIT_LOG_ENABLED')).not.toBe(why('APP_MODE'));
    expect(why('SQL_ECHO')).not.toBe(why('AUDIT_LOG_ENABLED'));
    for (const name of flow.REFUSED_ENV) expect(why(name), name).toMatch(/\S{4,}/);
    const s = stub();
    const { code, err } = await run(['--row', 'X1', '--out', freshOut()], s, { env: { ...flowEnv(), SQL_ECHO: 'true' } });
    expect(code).toBe(2);
    expect(err).toContain(`SQL_ECHO: ${why('SQL_ECHO')}`);
    expect(err).not.toContain('its own local servers'); // the old one-size reason, wrong for this variable
    expect(err).not.toContain(why('APP_MODE'));
  });

  it('HC-EVF-011: (c) a port that accepts a connection is refused; the helper sees a bound port and a free one', async () => {
    const flow = await load();
    expect(flow.DEFAULT_PORTS).toEqual([8000, 3000]);
    const server = createServer();
    await new Promise<void>((ok) => server.listen(0, '127.0.0.1', ok));
    const port = (server.address() as { port: number }).port;
    try {
      expect(await flow.isPortInUse(port)).toBe(true);
      const s = stub();
      const before = evfTemps();
      const { code, err } = await run(['--row', 'X1', '--out', freshOut()], s, { ports: [port] });
      expect(code).toBe(2);
      expect(err).toContain(String(port));
      expect(s.calls).toHaveLength(0);
      expect(existsSync(freshOut())).toBe(false);
      expect(evfTemps()).toEqual(before);
    } finally {
      await new Promise<void>((ok) => server.close(() => ok()));
    }
    expect(await flow.isPortInUse(port)).toBe(false);
  });
});

describe('port check and hooks', () => {
  it('HC-EVF-028: only a refused connection counts as a free port; any other error is "in use" (injected stand-in socket)', async () => {
    const flow = await load();
    // No DNS and no real socket: a stand-in whose 'error' handler is fired by hand with a chosen code.
    const failing = (code: string) => {
      const handlers: Record<string, (arg?: unknown) => void> = {};
      return {
        setTimeout() {},
        once(event: string, cb: (arg?: unknown) => void) {
          handlers[event] = cb;
          if (event === 'error') queueMicrotask(() => cb({ code }));
        },
        destroy() {},
      };
    };
    expect(await flow.isPortInUse(3000, '127.0.0.1', 1000, () => failing('EPERM'))).toBe(true);
    expect(await flow.isPortInUse(3000, '127.0.0.1', 1000, () => failing('ECONNREFUSED'))).toBe(false);
  });

  it('HC-EVF-028b: a connection that times out counts as "in use" (injected stand-in socket, no real wait)', async () => {
    const flow = await load();
    // A firewall drop cannot be staged and a sandbox answers TEST-NET addresses with a refusal, so the connect
    // function is injected: a socket that never connects and never errors. Its timeout callback is fired by hand.
    const sock = {
      ms: -1,
      onTimeout: () => {},
      destroyed: false,
      setTimeout(ms: number, cb: () => void) {
        this.ms = ms;
        this.onTimeout = cb;
      },
      once() {},
      destroy() {
        this.destroyed = true;
      },
    };
    const pending = flow.isPortInUse(3000, '127.0.0.1', 1000, () => sock);
    expect(sock.ms, 'the helper must arm a real, positive timeout').toBeGreaterThan(0);
    sock.onTimeout();
    expect(await pending).toBe(true);
    expect(sock.destroyed).toBe(true);
  });

  it('HC-EVF-029: the gate-root test hook is ignored outside a vitest worker, and a runFlow env that carries it is refused', async () => {
    const dirty = join(work, 'dirty');
    mkdirSync(dirty);
    writeFileSync(join(dirty, 'zz-planted.db'), 'x');
    const files = (name: string) => join(work, name);
    // VITEST unset: the hook is not honoured, the gate walks the real repository, the planted tree is never seen
    process.env.HC_EVB_TEST_GATE_ROOT = dirty;
    const vitest = process.env.VITEST;
    delete process.env.VITEST;
    let first;
    try {
      first = await run(['--row', 'X1', '--out', files('o1')], stub());
    } finally {
      process.env.VITEST = vitest;
    }
    expect(first.err).not.toContain('zz-planted.db');
    // VITEST alone is not enough either: the worker id is needed too
    process.env.HC_EVB_TEST_GATE_ROOT = dirty;
    const worker = process.env.VITEST_WORKER_ID;
    expect(worker, 'vitest sets a worker id in every test worker').toBeDefined();
    delete process.env.VITEST_WORKER_ID;
    let second;
    try {
      second = await run(['--row', 'X1', '--out', files('o2')], stub());
    } finally {
      process.env.VITEST_WORKER_ID = worker;
    }
    expect(second.err).not.toContain('zz-planted.db');
    // and a caller env that carries the hook is refused outright
    const s = stub();
    const refused = await run(['--row', 'X1', '--out', files('o3')], s, { env: { ...flowEnv(), HC_EVB_TEST_GATE_ROOT: dirty } });
    expect(refused.code).toBe(2);
    expect(s.calls).toHaveLength(0);
  });

  it('HC-EVF-030: a relative --out is resolved against the folder the user typed it in (INIT_CWD under npm run)', async () => {
    const flow = await load();
    const init = process.env.INIT_CWD;
    try {
      process.env.INIT_CWD = work;
      expect(flow.parseArgs(['--row', 'X1', '--out', 'rel/bundle'])).toMatchObject({ ok: true, out: join(work, 'rel/bundle') });
      delete process.env.INIT_CWD;
      expect(flow.parseArgs(['--row', 'X1', '--out', 'rel/bundle'])).toMatchObject({ ok: true, out: resolve('rel/bundle') });
    } finally {
      if (init === undefined) delete process.env.INIT_CWD;
      else process.env.INIT_CWD = init;
    }
  });
});

describe('the run Playwright is given', () => {
  it('HC-EVF-012: the backend runs in server mode on a fresh temp data folder, with the synthetic PDF', async () => {
    const s = stub();
    const { code } = await run(['--row', 'X1', '--out', freshOut()], s);
    expect(code).toBe(0);
    expect(s.calls).toHaveLength(1);
    const { env, cwd } = s.calls[0];
    expect(cwd).toBe(FRONTEND);
    expect(env.APP_MODE).toBe('server');
    const db = resolve(env.SQLITE_DATABASE_PATH);
    expect(db.startsWith(resolve(tmpdir()) + sep)).toBe(true);
    expect(db.startsWith(REPO + sep)).toBe(false);
    expect(db.endsWith(join('data', 'asclexis.db'))).toBe(true);
    expect(s.dataParentExistedDuringRun).toEqual([true]); // server mode does not create vaults; the CLI must
    expect(env.HC_E2E_REAL_PDF).toBe(join(FRONTEND, 'e2e/fixtures/synthetic-lab.pdf'));
    expect(existsSync(env.HC_E2E_REAL_PDF)).toBe(true);
    // vite.config.ts loadEnv also reads .env.local / .env.development(.local), which the patient-data gate does not see;
    // a variable in process.env wins over those files, so the dev proxy target is pinned, not only refused when inherited
    expect(env.VITE_DEV_API_ORIGIN).toBe('http://127.0.0.1:8000');
    expect(JSON.parse(env.CORS_ORIGINS)).toEqual(expect.arrayContaining(['http://127.0.0.1:3000', 'http://localhost:3000']));
    expect(env.NO_COLOR).toBe('1');
    expect(env.FORCE_COLOR).toBe('0');
    expect(env.PLAYWRIGHT_JSON_OUTPUT_FILE.startsWith(resolve(tmpdir()) + sep)).toBe(true);
  });

  it('HC-EVF-013: the args hold the 5 flow specs, skip the timing gates, never retry, trace on, and write outside the bundle', async () => {
    const flow = await load();
    expect(flow.FLOW_SPECS).toEqual(SPECS);
    const s = stub();
    await run(['--row', 'X1', '--out', freshOut()], s);
    const { args } = s.calls[0];
    for (const spec of SPECS) expect(args).toContain(spec);
    expect(args.slice(args.indexOf('--grep-invert'), args.indexOf('--grep-invert') + 2)).toEqual(['--grep-invert', 'GATE G']);
    expect(args).toContain('--retries=0');
    expect(args.some((a) => /^--retries(=|$)/.test(a) && a !== '--retries=0')).toBe(false);
    expect(args.slice(args.indexOf('--trace'), args.indexOf('--trace') + 2)).toEqual(['--trace', 'on']);
    expect(args).not.toContain('--project');
    expect(args.some((a) => a.startsWith('--project'))).toBe(false);
    expect(args).toContain('--reporter=line,json');
    const output = args[args.indexOf('--output') + 1];
    expect(resolve(output).startsWith(resolve(tmpdir()) + sep)).toBe(true);
    expect(resolve(output).startsWith(resolve(freshOut()))).toBe(false);
    expect(resolve(output).startsWith(join(REPO, 'docs/evidence'))).toBe(false);
  });

  it('HC-EVF-014: the temp data folder is removed after the run, also when Playwright throws', async () => {
    const ok = stub();
    await run(['--row', 'X1', '--out', freshOut()], ok);
    const dataRoot = dirname(dirname(ok.calls[0].env.SQLITE_DATABASE_PATH));
    expect(existsSync(dataRoot)).toBe(false);

    const bad = stub({ throws: true });
    const { code } = await run(['--row', 'X1', '--out', join(work, 'second')], bad);
    expect(code).not.toBe(0);
    expect(existsSync(dirname(dirname(bad.calls[0].env.SQLITE_DATABASE_PATH)))).toBe(false);
    expect(existsSync(join(work, 'second'))).toBe(false);
  });
});

describe('the bundle', () => {
  it('HC-EVF-015: holds exactly manifest.json, summary.json and backend.log, with the stub counts', async () => {
    const s = stub();
    const { code, out } = await run(['--row', 'AGU-VERIFY-FLOW', '--out', freshOut()], s);
    expect(code).toBe(0);
    expect(readdirSync(freshOut()).sort()).toEqual(['backend.log', 'manifest.json', 'summary.json']);
    const summary = JSON.parse(read(join(freshOut(), 'summary.json')));
    expect(summary).toMatchObject({ row_id: 'AGU-VERIFY-FLOW', mode: 'flow', counts: { passed: 1, failed: 1, skipped: 1, total: 3 } });
    expect(summary.git_sha).toMatch(/^[0-9a-f]{40}$/);
    expect(summary.results).toEqual([
      { name: 'demo-path-real.spec.ts: HC-DEMO-001: the demo path works', status: 'pass', duration_ms: 1200 },
      { name: 'recovery-code.spec.ts: recovery code shown once', status: 'fail', duration_ms: 300 },
      { name: 'recovery-code.spec.ts: skipped on purpose', status: 'skipped', duration_ms: 0 },
    ]);
    const manifest = JSON.parse(read(join(freshOut(), 'manifest.json')));
    expect(manifest.synthetic_profiles).toEqual(['Playwright E2E Profile']);
    expect(manifest.mode).toBe('flow');
    expect(manifest.phi_gate).toEqual({ pass: true, hits: [] });
    expect(manifest.files.map((f: { path: string }) => f.path)).toEqual(['backend.log', 'summary.json']);
    expect(out).toContain(freshOut()); // the bundle path is printed
  });

  it('HC-EVF-016: backend.log holds only the WebServer lines that look like log lines, prefix stripped', async () => {
    const s = stub();
    await run(['--row', 'X1', '--out', freshOut()], s);
    const lines = read(join(freshOut(), 'backend.log')).split('\n').filter(Boolean);
    expect(lines).toEqual([
      'INFO:     Started server process [4242]',
      'INFO:     127.0.0.1:5555 - "GET /health HTTP/1.1" 200 OK',
      'WARNING:  something worth keeping',
    ]);
  });

  it('HC-EVF-017: with no usable log line the bundle has no backend.log and a warning is printed', async () => {
    const s = stub({ output: 'Running 3 tests\n[WebServer] Traceback (most recent call last):\n' });
    const { code, err } = await run(['--row', 'X1', '--out', freshOut()], s);
    expect(code).toBe(0);
    expect(readdirSync(freshOut()).sort()).toEqual(['manifest.json', 'summary.json']);
    expect(err).toMatch(/warning.*backend\.log/i);
  });

  it('HC-EVF-018: a line over the writer limits is dropped, not loosened', async () => {
    const long = `[WebServer] INFO:     ${'a'.repeat(1100)}`;
    const blob = `[WebServer] INFO:     ${'QUJD'.repeat(60)}`;
    const s = stub({ output: `${long}\n${blob}\n[WebServer] INFO:     kept\n` });
    await run(['--row', 'X1', '--out', freshOut()], s);
    expect(read(join(freshOut(), 'backend.log'))).toBe('INFO:     kept\n');
  });

  it('HC-EVF-027: terminal control codes the line reporter puts before a WebServer line do not hide it', async () => {
    // Seen in the real run: Playwright's line reporter writes "ESC[1A ESC[2K" before "[WebServer] ...".
    const esc = '\u001b[1A\u001b[2K';
    const s = stub({
      output: [
        `${esc}[WebServer] WARNI [core.auth] Authentication failed: profile not found`,
        `${esc}${esc}[WebServer] INFO:     Application startup complete.\r`,
        `${esc}[chromium] › e2e/x.spec.ts:1:1 › a test`,
        `${esc}[WebServer] Traceback (most recent call last):`,
      ].join('\n'),
    });
    await run(['--row', 'X1', '--out', freshOut()], s);
    expect(read(join(freshOut(), 'backend.log')).split('\n').filter(Boolean)).toEqual([
      'WARNI [core.auth] Authentication failed: profile not found',
      'INFO:     Application startup complete.',
    ]);
  });

  it('HC-EVF-019: the exit code is the specs exit code when the bundle is written, failed specs included', async () => {
    for (const status of [0, 1]) {
      const out = join(work, `out-${status}`);
      const { code } = await run(['--row', 'X1', '--out', out], stub({ status }));
      expect(code, `status ${status}`).toBe(status);
      expect(existsSync(join(out, 'manifest.json')), `status ${status}`).toBe(true);
    }
  });

  it('HC-EVF-031: a flaky test (failed, then passed on retry) is a fail, never a pass', async () => {
    const flaky = {
      suites: [
        {
          title: 'x.spec.ts',
          file: 'x.spec.ts',
          specs: [
            {
              title: 'flaky one',
              file: 'x.spec.ts',
              tests: [{ status: 'flaky', results: [{ status: 'failed', duration: 5 }, { status: 'passed', duration: 5 }] }],
            },
          ],
        },
      ],
    };
    await run(['--row', 'X1', '--out', freshOut()], stub({ results: flaky }));
    const summary = JSON.parse(read(join(freshOut(), 'summary.json')));
    expect(summary.results).toEqual([{ name: 'x.spec.ts: flaky one', status: 'fail', duration_ms: 10 }]);
    expect(summary.counts).toEqual({ passed: 0, failed: 1, skipped: 0, total: 1 });
  });

  it('HC-EVF-020: a refusal by writeBundle prints its reason and exits 3, never 0', async () => {
    // The gate passes before the run; a data folder appears during the run, so the writer's own gate refuses.
    const s = stub({ during: () => mkdirSync(join(clean, 'data')) });
    const { code, err } = await run(['--row', 'X1', '--out', freshOut()], s);
    expect(code).toBe(3);
    expect(err).toMatch(/bundle: refused/);
    expect(existsSync(freshOut())).toBe(false);
  });

  it('HC-EVF-021: no results.json, or a report with no tests, writes nothing and exits 3', async () => {
    const none = await run(['--row', 'X1', '--out', freshOut()], stub({ results: null }));
    expect(none.code).toBe(3);
    expect(none.err).toMatch(/results/i);
    expect(existsSync(freshOut())).toBe(false);

    const empty = await run(['--row', 'X1', '--out', freshOut()], stub({ results: { suites: [] } }));
    expect(empty.code).toBe(3);
    expect(existsSync(freshOut())).toBe(false);
  });

  it('HC-EVF-022: the artifacts folder is printed, is not inside the bundle and is kept', async () => {
    const s = stub();
    const { out } = await run(['--row', 'X1', '--out', freshOut()], s);
    const artifacts = resolve(s.calls[0].args[s.calls[0].args.indexOf('--output') + 1], '..');
    expect(out).toContain(artifacts);
    expect(existsSync(artifacts)).toBe(true);
  });
});

describe('name sanitizing', () => {
  it('HC-EVF-023: names are "<spec basename>: <title>" in the summary alphabet, no digit run of 6, at most 120', async () => {
    const { sanitizeName } = await load();
    const re = /^[A-Za-z0-9][A-Za-z0-9 _.:/()-]{0,119}$/;
    expect(sanitizeName('e2e/ui-security.spec.ts', 'HC-UISEC-001: shows "Incorrect password"')).toBe(
      'ui-security.spec.ts: HC-UISEC-001: shows Incorrect password'
    );
    expect(sanitizeName('a.spec.ts', "it's   a\ttitle")).toBe('a.spec.ts: it s a title');
    const digits = sanitizeName('a.spec.ts', 'profile 1234567890 created 12345 times');
    expect(digits).not.toMatch(/\d{6,}/);
    const long = sanitizeName('a.spec.ts', 'x'.repeat(500));
    expect(long.length).toBeLessThanOrEqual(120);
    for (const name of [digits, long, sanitizeName('x.ts', '!!!')]) expect(name).toMatch(re);
  });

  it('HC-EVF-024: a title that sanitizes to a long digit run or only symbols still gives a valid name', async () => {
    const { sanitizeName } = await load();
    const re = /^[A-Za-z0-9][A-Za-z0-9 _.:/()-]{0,119}$/;
    for (const title of ['', '   ', '"""', '9'.repeat(130), 'é ñ 日本語']) {
      const name = sanitizeName('dir/x.spec.ts', title);
      expect(name, JSON.stringify(title)).toMatch(re);
      expect(name, JSON.stringify(title)).not.toMatch(/\d{6,}/);
    }
  });
});

describe('cli.mjs', () => {
  const cli = join(SCRIPTS, 'cli.mjs');
  const node = (args: string[]) => spawnSync(process.execPath, [cli, ...args], { encoding: 'utf8', cwd: FRONTEND });

  it('HC-EVF-025: "flow" with no --row, an unknown command and no command all exit 2 with a usage message', () => {
    for (const args of [['flow'], ['flow', '--row', 'bad id'], ['nope'], []]) {
      const r = node(args);
      expect(r.status, args.join(' ')).toBe(2);
      expect(r.stderr, args.join(' ')).toMatch(/usage/i);
    }
  });

  it('HC-EVF-026: package.json has the verify:flow script and cli.mjs only dispatches to runFlow', () => {
    const pkg = JSON.parse(read(join(FRONTEND, 'package.json')));
    expect(pkg.scripts['verify:flow']).toBe('node scripts/verify/cli.mjs flow');
    const text = read(cli);
    expect(text).toMatch(/runFlow/);
    // the only things it imports are the runners (AGU-VERIFY-UI added ./ui.mjs)
    const imports = [...text.matchAll(/^\s*import\b[^;]*?from\s+['"]([^'"]+)['"]/gm)].map((m) => m[1]);
    expect(imports).toEqual(['./flow.mjs', './ui.mjs']);
    expect(text).not.toMatch(/\bimport\s*\(|\brequire\s*\(|^\s*import\s+['"]/m);
  });
});

// ---------------------------------------------------------------------------------------------------------------------
// AGU-VERIFY-UI (HC-EVU-001..): `npm run verify:ui` runs the UI-GATES self-tests (ui-gates.spec.ts and
// ui-gates-sampler.spec.ts), the axe spec (accessibility.spec.ts) and the styles screenshot spec
// (tailwind4-styles.spec.ts) once, on a fresh temp backend, into the same kind of text-only bundle as verify:flow.
// Same stub rule as above: no browser, no backend, no dev server. The refusal lists are the flow.mjs ones, so
// these tests loop over flow.REFUSED_ENV and do not copy it.

interface UiModule {
  runUi: FlowModule['runFlow'];
  parseUiArgs: (argv: string[]) => Parsed;
  UI_SPECS: string[];
}
const loadUi = async (): Promise<UiModule> => (await import(/* @vite-ignore */ join(SCRIPTS, 'ui.mjs'))) as UiModule;

const UI_SPECS = [
  'e2e/ui-gates.spec.ts',
  'e2e/ui-gates-sampler.spec.ts',
  'e2e/accessibility.spec.ts',
  'e2e/tailwind4-styles.spec.ts',
];

async function runUiCli(argv: string[], s: Stub, extra: { env?: Record<string, string | undefined>; ports?: number[] } = {}) {
  const ui = await loadUi();
  const out = collector();
  const err = collector();
  const code = await ui.runUi({
    argv,
    env: extra.env ?? flowEnv(),
    runPlaywright: s.fn,
    ports: extra.ports ?? [],
    stdout: out,
    stderr: err,
  });
  return { code, out: out.text(), err: err.text() };
}

// One test per spec file the command runs: a gate self-test, the sampler, an axe route, and a styles test.
function uiReport(): object {
  const one = (file: string, title: string, status = 'expected', result = 'passed', duration = 800.6) => ({
    title,
    file,
    tests: [{ projectName: 'chromium', status, results: [{ status: result, duration }] }],
  });
  return {
    suites: [
      { title: 'ui-gates.spec.ts', file: 'ui-gates.spec.ts', specs: [one('ui-gates.spec.ts', 'HC-UIG-001 noHorizontalScroll fails a 600 px block')] },
      { title: 'ui-gates-sampler.spec.ts', file: 'ui-gates-sampler.spec.ts', specs: [one('ui-gates-sampler.spec.ts', 'HC-UIG-007 (a) a 30 ms block inside one sampler read is not a sampling gap')] },
      {
        title: 'accessibility.spec.ts',
        file: 'accessibility.spec.ts',
        suites: [{ title: 'routes', specs: [one('accessibility.spec.ts', 'E2E-A11Y /inbox has no serious axe violations', 'unexpected', 'failed', 90)] }],
      },
      { title: 'tailwind4-styles.spec.ts', file: 'tailwind4-styles.spec.ts', specs: [one('tailwind4-styles.spec.ts', 'TW4-001 the inbox keeps its styles', 'skipped', 'skipped', 0)] },
    ],
  };
}

const tree = (dir: string): string[] =>
  readdirSync(dir, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? tree(join(dir, e.name)).map((f) => join(e.name, f)) : [e.name]));

describe('verify:ui argument parsing', () => {
  it('HC-EVU-001: --row is required and must be a row id; --row alone, with --out and with --commit parse', async () => {
    const { parseUiArgs, runUi } = await loadUi();
    expect(parseUiArgs(['--row', 'AGU-VERIFY-UI'])).toMatchObject({ ok: true, row: 'AGU-VERIFY-UI', out: null, commit: false });
    expect(parseUiArgs(['--row', 'X1', '--out', '/tmp/somewhere'])).toMatchObject({ ok: true, out: '/tmp/somewhere', commit: false });
    expect(parseUiArgs(['--row', 'X1', '--commit'])).toMatchObject({ ok: true, commit: true });
    for (const bad of [[], ['--commit'], ['--row'], ['--row', '--commit'], ['--row', 'agu-verify-ui'], ['--row', 'A B'], ['--row', '../x'], ['--row', 'X1', 'extra'], ['--row', 'X1', '--retries', '2']]) {
      expect(parseUiArgs(bad).ok, JSON.stringify(bad)).toBe(false);
    }
    // through the runner: exit 2 with the verify:ui usage, the stub never called
    const s = stub();
    const before = evfTemps();
    const { code, err } = await runUiCli(['--row', 'bad id'], s);
    expect(runUi).toBeTypeOf('function');
    expect(code).toBe(2);
    expect(err).toMatch(/usage: npm run verify:ui/);
    expect(s.calls).toHaveLength(0);
    expect(evfTemps()).toEqual(before);
  });

  it('HC-EVU-002: --out together with --commit is a usage error that runs nothing and writes nothing', async () => {
    const { parseUiArgs } = await loadUi();
    expect(parseUiArgs(['--row', 'X1', '--out', '/tmp/a', '--commit']).ok).toBe(false);
    expect(parseUiArgs(['--row', 'X1', '--commit', '--out', '/tmp/a']).ok).toBe(false);
    const s = stub();
    const before = evfTemps();
    const { code, err } = await runUiCli(['--row', 'X1', '--out', freshOut(), '--commit'], s);
    expect(code).toBe(2);
    expect(err).toMatch(/usage/i);
    expect(s.calls).toHaveLength(0);
    expect(evfTemps()).toEqual(before);
    expect(existsSync(freshOut())).toBe(false);
  });

  it('HC-EVU-003: --commit resolves to docs/evidence/<ROW>/ui (not /flow) and nothing is written', async () => {
    const { parseUiArgs } = await loadUi();
    const before = evidenceEntries();
    // a row id that never has an evidence folder, so this keeps passing after a real bundle is committed
    const parsed = parseUiArgs(['--row', 'HC-EVU-NEVER-A-ROW', '--commit']);
    expect(parsed).toMatchObject({ ok: true, commit: true, out: join(REPO, 'docs/evidence/HC-EVU-NEVER-A-ROW/ui') });
    expect(evidenceEntries()).toEqual(before);
    expect(existsSync(join(REPO, 'docs/evidence/HC-EVU-NEVER-A-ROW'))).toBe(false);
  });

  it('HC-EVU-004: an --out folder that already exists is refused before the run', async () => {
    const s = stub();
    mkdirSync(freshOut());
    const { code, err } = await runUiCli(['--row', 'X1', '--out', freshOut()], s);
    expect(code).toBe(2);
    expect(err).toMatch(/already exists/);
    expect(s.calls).toHaveLength(0);
  });
});

describe('verify:ui refusals before the run', () => {
  it('HC-EVU-005: (a) a failing patient-data gate exits 2, never calls Playwright and writes nothing', async () => {
    mkdirSync(join(clean, 'data')); // a data folder at the root is a gate hit
    const s = stub();
    const before = evfTemps();
    const { code, err } = await runUiCli(['--row', 'X1', '--out', freshOut()], s);
    expect(code).toBe(2);
    expect(err).toMatch(/patient-data gate/i);
    expect(err).toMatch(/^verify:ui: /);
    expect(s.calls).toHaveLength(0);
    expect(existsSync(freshOut())).toBe(false);
    expect(evfTemps()).toEqual(before);
  });

  it('HC-EVU-006: (b) every refused variable of flow.mjs is refused here in any letter case, each with its own reason, never its value', async () => {
    const flow = await load();
    expect(flow.REFUSED_ENV.length).toBeGreaterThan(30); // the shared list is read, not an empty one
    for (const name of flow.REFUSED_ENV) {
      for (const spelled of [name, name.toLowerCase()]) {
        const s = stub();
        const before = evfTemps();
        const value = 'planted-value-9f3c1e7a';
        const { code, err } = await runUiCli(['--row', 'X1', '--out', freshOut()], s, { env: { ...flowEnv(), [spelled]: value } });
        expect(code, spelled).toBe(2);
        expect(err, spelled).toContain(`${spelled}: ${flow.REFUSED_ENV_WHY[name]}`);
        expect(err, spelled).not.toContain(value);
        expect(s.calls, spelled).toHaveLength(0);
        expect(existsSync(freshOut()), spelled).toBe(false);
        expect(evfTemps(), spelled).toEqual(before);
      }
    }
  });

  it('HC-EVU-007: (b) any UVICORN_* variable is refused in any letter case with the prefix reason; an unrelated name is not', async () => {
    const flow = await load();
    for (const spelled of ['UVICORN_ENV_FILE', 'uvicorn_app_dir', 'Uvicorn_Log_Config', 'UVICORN_PORT']) {
      const s = stub();
      const before = evfTemps();
      const { code, err } = await runUiCli(['--row', 'X1', '--out', freshOut()], s, { env: { ...flowEnv(), [spelled]: '/somewhere/else/planted-9f3c' } });
      expect(code, spelled).toBe(2);
      expect(err, spelled).toContain(`${spelled}: ${flow.REFUSED_ENV_WHY.UVICORN_}`);
      expect(err, spelled).not.toContain('planted-9f3c');
      expect(s.calls, spelled).toHaveLength(0);
      expect(evfTemps(), spelled).toEqual(before);
    }
    const s = stub();
    const { code } = await runUiCli(['--row', 'X1', '--out', freshOut()], s, { env: { ...flowEnv(), NOT_UVICORN_ENV_FILE: 'x' } });
    expect(code).toBe(0);
  });

  it('HC-EVU-008: (c) a busy port is refused (an injected port bound here; the real 8000/3000 are never bound by a test)', async () => {
    const server = createServer();
    await new Promise<void>((ok) => server.listen(0, '127.0.0.1', ok));
    const port = (server.address() as { port: number }).port;
    try {
      const s = stub();
      const before = evfTemps();
      const { code, err } = await runUiCli(['--row', 'X1', '--out', freshOut()], s, { ports: [port] });
      expect(code).toBe(2);
      expect(err).toContain(String(port));
      expect(s.calls).toHaveLength(0);
      expect(existsSync(freshOut())).toBe(false);
      expect(evfTemps()).toEqual(before);
    } finally {
      await new Promise<void>((ok) => server.close(() => ok()));
    }
  });
});

describe('verify:ui run Playwright is given', () => {
  it('HC-EVU-009: the args hold exactly the 4 specs, chromium only, no retries, an output folder outside the bundle, line and json reporters', async () => {
    const ui = await loadUi();
    expect(ui.UI_SPECS).toEqual(UI_SPECS);
    const s = stub({ results: uiReport() });
    await runUiCli(['--row', 'X1', '--out', freshOut()], s);
    expect(s.calls).toHaveLength(1);
    const { args, cwd } = s.calls[0];
    expect(cwd).toBe(FRONTEND);
    expect(args.filter((a) => /\.spec\.ts$/.test(a))).toEqual(UI_SPECS); // exactly these, no more
    for (const spec of UI_SPECS) expect(existsSync(join(FRONTEND, spec)), spec).toBe(true);
    expect(args.filter((a) => a.startsWith('--project'))).toEqual(['--project=chromium']);
    expect(args.filter((a) => a.startsWith('--retries'))).toEqual(['--retries=0']);
    expect(args).toContain('--reporter=line,json');
    expect(args).not.toContain('--grep-invert'); // verify:ui runs the gate SELF-TESTS (UI_SPECS); the GATE G page checks in e2e/ui-*.spec.ts are not in UI_SPECS
    expect(args).not.toContain('--grep');
    const output = args[args.indexOf('--output') + 1];
    expect(resolve(output).startsWith(resolve(tmpdir()) + sep)).toBe(true);
    expect(resolve(output).startsWith(resolve(freshOut()))).toBe(false);
    expect(resolve(output).startsWith(join(REPO, 'docs/evidence'))).toBe(false);
  });

  it('HC-EVU-010: the env pins server mode, a fresh temp data folder, the dev proxy target and the json report file', async () => {
    const s = stub({ results: uiReport() });
    const { code } = await runUiCli(['--row', 'X1', '--out', freshOut()], s);
    expect(code).toBe(0);
    const { env } = s.calls[0];
    expect(env.APP_MODE).toBe('server');
    const db = resolve(env.SQLITE_DATABASE_PATH);
    expect(db.startsWith(resolve(tmpdir()) + sep)).toBe(true);
    expect(db.startsWith(REPO + sep)).toBe(false);
    expect(db.endsWith(join('data', 'asclexis.db'))).toBe(true);
    expect(s.dataParentExistedDuringRun).toEqual([true]); // server mode does not create vaults; the CLI must
    expect(env.VITE_DEV_API_ORIGIN).toBe('http://127.0.0.1:8000');
    expect(JSON.parse(env.CORS_ORIGINS)).toEqual(expect.arrayContaining(['http://127.0.0.1:3000', 'http://localhost:3000']));
    expect(env.PLAYWRIGHT_JSON_OUTPUT_FILE.startsWith(resolve(tmpdir()) + sep)).toBe(true);
    expect(env.NO_COLOR).toBe('1');
    // nothing inherited is passed on that a refusal would have stopped
    for (const key of ['HC_EVB_TEST_GATE_ROOT', 'SQL_ECHO']) expect(env[key], key).toBeUndefined();
  });

  it('HC-EVU-011: the temp data folder is removed after the run, also when Playwright throws (exit 3, no bundle)', async () => {
    const ok = stub({ results: uiReport() });
    await runUiCli(['--row', 'X1', '--out', freshOut()], ok);
    expect(existsSync(dirname(dirname(ok.calls[0].env.SQLITE_DATABASE_PATH)))).toBe(false);

    const bad = stub({ throws: true });
    const second = join(work, 'second');
    const { code, err, out } = await runUiCli(['--row', 'X1', '--out', second], bad);
    expect(code).toBe(3);
    expect(err).toMatch(/could not run Playwright/);
    expect(out).toMatch(/artifacts: /);
    expect(existsSync(dirname(dirname(bad.calls[0].env.SQLITE_DATABASE_PATH)))).toBe(false);
    expect(existsSync(second)).toBe(false);
  });
});

describe('verify:ui bundle', () => {
  it('HC-EVU-012: holds exactly manifest.json, summary.json and backend.log; mode is ui; results are "<spec>: <title>" per gate, axe and styles test', async () => {
    const s = stub({ results: uiReport(), status: 1 });
    const { code, out } = await runUiCli(['--row', 'AGU-VERIFY-UI', '--out', freshOut()], s);
    expect(code).toBe(1); // a failed axe test: the specs' exit code, bundle written
    expect(readdirSync(freshOut()).sort()).toEqual(['backend.log', 'manifest.json', 'summary.json']);
    const summary = JSON.parse(read(join(freshOut(), 'summary.json')));
    expect(summary).toMatchObject({ row_id: 'AGU-VERIFY-UI', mode: 'ui', counts: { passed: 2, failed: 1, skipped: 1, total: 4 } });
    expect(summary.git_sha).toMatch(/^[0-9a-f]{40}$/);
    expect(summary.results).toEqual([
      { name: 'ui-gates.spec.ts: HC-UIG-001 noHorizontalScroll fails a 600 px block', status: 'pass', duration_ms: 801 },
      { name: 'ui-gates-sampler.spec.ts: HC-UIG-007 (a) a 30ms block inside one sampler read is not a sampling gap', status: 'pass', duration_ms: 801 }, // a listed title: "30 ms" is written "30ms", see HC-EVU-020
      { name: 'accessibility.spec.ts: E2E-A11Y /inbox has no serious axe violations', status: 'fail', duration_ms: 90 },
      { name: 'tailwind4-styles.spec.ts: TW4-001 the inbox keeps its styles', status: 'skipped', duration_ms: 0 },
    ]);
    const manifest = JSON.parse(read(join(freshOut(), 'manifest.json')));
    expect(manifest.mode).toBe('ui');
    expect(manifest.synthetic_profiles).toEqual(['Playwright E2E Profile']);
    expect(manifest.phi_gate).toEqual({ pass: true, hits: [] });
    expect(manifest.files.map((f: { path: string }) => f.path)).toEqual(['backend.log', 'summary.json']);
    expect(out).toContain(`bundle: ${freshOut()}`);
    expect(out).toMatch(/specs: 2 passed, 1 failed, 1 skipped \(exit 1\)/);
    // backend.log is the same filtered WebServer lines as verify:flow
    expect(read(join(freshOut(), 'backend.log')).split('\n').filter(Boolean)).toEqual([
      'INFO:     Started server process [4242]',
      'INFO:     127.0.0.1:5555 - "GET /health HTTP/1.1" 200 OK',
      'WARNING:  something worth keeping',
    ]);
  });

  it('HC-EVU-013: a flaky test (failed, then passed on retry) is a fail, never a pass', async () => {
    const flaky = {
      suites: [
        {
          title: 'accessibility.spec.ts',
          file: 'accessibility.spec.ts',
          specs: [
            {
              title: 'E2E-A11Y /setup flaky',
              file: 'accessibility.spec.ts',
              tests: [{ status: 'flaky', results: [{ status: 'failed', duration: 5 }, { status: 'passed', duration: 5 }] }],
            },
          ],
        },
      ],
    };
    await runUiCli(['--row', 'X1', '--out', freshOut()], stub({ results: flaky }));
    const summary = JSON.parse(read(join(freshOut(), 'summary.json')));
    expect(summary.results).toEqual([{ name: 'accessibility.spec.ts: E2E-A11Y /setup flaky', status: 'fail', duration_ms: 10 }]);
    expect(summary.counts).toEqual({ passed: 0, failed: 1, skipped: 0, total: 1 });
  });

  it('HC-EVU-014: the exit code is the specs code when a bundle is written (0 and 1), and 3 when none is (no results, empty report, writer refusal)', async () => {
    for (const status of [0, 1]) {
      const out = join(work, `out-${status}`);
      const { code } = await runUiCli(['--row', 'X1', '--out', out], stub({ status, results: uiReport() }));
      expect(code, `status ${status}`).toBe(status);
      expect(existsSync(join(out, 'manifest.json')), `status ${status}`).toBe(true);
    }
    const none = await runUiCli(['--row', 'X1', '--out', freshOut()], stub({ results: null, status: 0 }));
    expect(none.code).toBe(3); // never 0 without a bundle, even when the specs exited 0
    expect(none.err).toMatch(/results/i);
    expect(existsSync(freshOut())).toBe(false);
    const empty = await runUiCli(['--row', 'X1', '--out', freshOut()], stub({ results: { suites: [] }, status: 0 }));
    expect(empty.code).toBe(3);
    expect(existsSync(freshOut())).toBe(false);
    // the gate passes before the run; a data folder appears during it, so the writer's own gate refuses
    const refused = await runUiCli(['--row', 'X1', '--out', freshOut()], stub({ results: uiReport(), during: () => mkdirSync(join(clean, 'data')) }));
    expect(refused.code).toBe(3);
    expect(refused.err).toMatch(/bundle: refused/);
    expect(existsSync(freshOut())).toBe(false);
  });

  it('HC-EVU-015: no image or trace ever enters the bundle; the artifacts and screenshots folders are printed and kept, files the run did not make are left alone', async () => {
    const results = join(FRONTEND, 'test-results');
    const shots = join(results, 'tw4-shots');
    const marker = join(shots, 'evu-test-marker-not-ours.txt');
    // remove only what this test created: a developer's earlier Playwright output in test-results must survive
    const hadResults = existsSync(results);
    const hadShots = existsSync(shots);
    mkdirSync(shots, { recursive: true });
    writeFileSync(marker, 'not made by the run');
    try {
      const s = stub({
        results: uiReport(),
        during: () => {
          // what Playwright leaves in --output on a failed test, and a trace: the writer would refuse them, the CLI must not stage them
          const output = s.calls[0].args[s.calls[0].args.indexOf('--output') + 1];
          mkdirSync(join(output, 'a11y-failed'), { recursive: true });
          writeFileSync(join(output, 'a11y-failed', 'test-failed-1.png'), 'png');
          writeFileSync(join(output, 'a11y-failed', 'trace.zip'), 'zip');
        },
      });
      const { code, out } = await runUiCli(['--row', 'X1', '--out', freshOut()], s);
      expect(code).toBe(0);
      expect(tree(freshOut()).sort()).toEqual(['backend.log', 'manifest.json', 'summary.json']);
      expect(tree(freshOut()).filter((f) => /\.(png|jpe?g|webp|zip|trace|har)$/i.test(f))).toEqual([]);
      const artifacts = resolve(s.calls[0].args[s.calls[0].args.indexOf('--output') + 1], '..');
      expect(out).toContain(`artifacts: ${artifacts}`);
      expect(existsSync(join(artifacts, 'test-results', 'a11y-failed', 'test-failed-1.png'))).toBe(true); // kept
      expect(artifacts.startsWith(resolve(freshOut()))).toBe(false);
      // the folder is shared and may hold files from earlier runs (here at least the marker): the output says so
      expect(out).toContain(`screenshots: ${shots} (also holds `);
      expect(out).toMatch(/\(also holds \d+ items? from before this run\)/);
      expect(existsSync(marker)).toBe(true); // a file the run did not create is not deleted
    } finally {
      rmSync(marker, { force: true });
      if (!hadShots) rmSync(shots, { recursive: true, force: true });
      if (!hadResults) rmSync(results, { recursive: true, force: true });
    }
  });

  it('HC-EVU-016: the summary is compact JSON, so every one of 89 results with the longest names still fits the 16 KB cap, none trimmed', async () => {
    // 89 tests were listed in the 4 specs when this row was built (npx playwright test <4 specs> --project=chromium --list)
    const long = (i: number) => `HC-UIG-${String(i).padStart(3, '0')} ${'lorem ipsum dolor '.repeat(8)}`;
    const many = {
      suites: [
        {
          title: 'accessibility.spec.ts',
          file: 'accessibility.spec.ts',
          specs: Array.from({ length: 89 }, (_, i) => ({
            title: long(i),
            file: 'accessibility.spec.ts',
            tests: [{ status: 'expected', results: [{ status: 'passed', duration: 123456 }] }],
          })),
        },
      ],
    };
    const { code } = await runUiCli(['--row', 'AGU-VERIFY-UI', '--out', freshOut()], stub({ results: many }));
    expect(code).toBe(0);
    const text = read(join(freshOut(), 'summary.json'));
    expect(Buffer.byteLength(text)).toBeLessThanOrEqual(16 * 1024);
    expect(Buffer.byteLength(JSON.stringify(JSON.parse(text), null, 2))).toBeGreaterThan(16 * 1024); // pretty-printed it would not fit
    const summary = JSON.parse(text);
    expect(summary.results).toHaveLength(89);
    expect(summary.counts).toEqual({ passed: 89, failed: 0, skipped: 0, total: 89 });
    expect(summary.results.every((r: { name: string }) => r.name.length === 120)).toBe(true);
  });
});

describe('verify:ui result names', () => {
  // The 18 names verify:ui glues ("<N> ms" -> "<N>ms"), copied from the real `playwright test <4 specs> --project=chromium
  // --list --reporter=json` run through flow.mjs sanitizeName. Written out here, not imported, so a change to the list in
  // ui.mjs fails this test.
  const LISTED = [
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
  ];
  const glue = (name: string) => name.replace(/(\d) ms\b/g, '$1ms');
  const oneTest = (file: string, title: string) => ({
    suites: [
      {
        title: file,
        file,
        specs: [{ title, file, tests: [{ status: 'expected', results: [{ status: 'passed', duration: 5 }] }] }],
      },
    ],
  });

  it('HC-EVU-020: the 18 real titles that hold "<N> ms <word>" are written "<N>ms" (the writer reads "ms <word>" as Ms <Name>); the other real titles are unchanged', async () => {
    // Seen in the first real run: the evidence guard (name_context) refused the bundle (exit 3) on titles such as "a 30 ms block".
    // The guard is not loosened. These are the 21 real (file, title) pairs from `--list` that hold "<N> ms" (89 tests, 19 hold
    // "<N> ms", 18 of those "<N> ms <word>", plus 3 more used here): only real titles prove the guard accepts the glued names.
    const sampler = 'ui-gates-sampler.spec.ts';
    const gates = 'ui-gates.spec.ts';
    const pairs: [string, string][] = [
      [sampler, 'HC-UIG-007 (a) a 30 ms block inside one sampler read is not a sampling gap'],
      [sampler, 'HC-UIG-007 (b) a 60 ms block inside one sampler read is a sampling gap above 40 ms'],
      [sampler, 'HC-UIG-007 (c) a ~55 ms block inside one sampler read during a navigation passes the 70 ms bound'],
      [sampler, 'HC-UIG-007 (d) a ~90 ms block during a navigation is a sampling gap above 70 ms'],
      [sampler, 'HC-UIG-007 (e) a ~55 ms block inside one sampler read during an overlay open passes the 70 ms bound'],
      [sampler, 'HC-UIG-007 (f) the same ~55 ms block with no kind (an interaction) still fails the 40 ms bound'],
      [sampler, 'HC-UIG-007 (g) a ~75 ms block during an overlay open is a sampling gap above 70 ms'],
      [gates, 'HC-UIG-005 maxEventDuration reports a 120 ms busy click as >= 100 ms and ignores earlier events'],
      [gates, 'HC-UIG-006 (g) stillnessProbe fails: route fade that takes longer than 240 ms'],
      [gates, 'HC-UIG-006 (h2) stillnessProbe fails: the route container re-fades inside the 240 ms window, after it had settled'],
      [gates, 'HC-UIG-006 (l) stillnessProbe fails: nested 150 ms translate of a [data-t0] node inside the route-fade window'],
      [gates, 'HC-UIG-006 (m) stillnessProbe fails: lazy route: a fetch that starts after the trigger returns, then a [data-t0] transform after the 800 ms window'],
      [gates, 'HC-UIG-006 (n) stillnessProbe fails: the main thread blocks 150 ms during the trigger, so the sampler has a gap'],
      [gates, 'HC-UIG-006 pass-2 stillnessProbe passes: navigation with a 200 ms opacity-only route fade, then stillness'],
      [gates, 'HC-UIG-006 pass-3 stillnessProbe passes: lazy route: a fetch that starts after the trigger returns and takes 1200 ms, then stillness'],
      [gates, 'HC-UIG-006 sampling check rejects too few samples and a gap over 40 ms, and passes a 20 ms cadence'],
      [gates, 'HC-UIG-008 sampling check bounds a page change at 70 ms, keeps 40 ms elsewhere, and keeps the 40 ms minimum'],
      [gates, 'HC-UIG-009 sampling check bounds an overlay open at 70 ms with its own text, keeps 40 ms elsewhere, and keeps the 40 ms minimum'],
      [gates, 'HC-UIG-010 (d) work that blocks the main thread after the trigger still fails the 70 ms gap bound'],
      [gates, 'HC-UIG-010 (f) a settled start page lets a normal 200 ms route fade pass (lazyRoute false)'],
      [gates, 'HC-UIG-010 (f) a settled start page lets a normal 200 ms route fade pass (lazyRoute true)'],
    ];
    const bySpec = new Map<string, unknown[]>();
    for (const [file, title] of pairs) {
      bySpec.set(file, [...(bySpec.get(file) ?? []), { title, file, tests: [{ status: 'expected', results: [{ status: 'passed', duration: 5 }] }] }]);
    }
    const rep = { suites: [...bySpec].map(([file, specs]) => ({ title: file, file, specs })) };
    const { code, err } = await runUiCli(['--row', 'X1', '--out', freshOut()], stub({ results: rep }));
    expect(err).not.toMatch(/refused/);
    expect(code).toBe(0);
    const names = JSON.parse(read(join(freshOut(), 'summary.json'))).results.map((r: { name: string }) => r.name);
    const flowMod = await load();
    const sanitized = pairs.map(([file, title]) => flowMod.sanitizeName(file, title));
    // every one of the 18 listed names must come out of sanitizeName as listed (the list is real, not paraphrased)
    expect(sanitized.filter((n: string) => LISTED.includes(n))).toHaveLength(18);
    expect([...names].sort()).toEqual(sanitized.map((n: string) => (LISTED.includes(n) ? glue(n) : n)).sort());
    expect(names).toHaveLength(21);
    expect(names.filter((n: string) => LISTED.includes(glue(n)) && n !== glue(n))).toEqual([]); // none left unglued
    expect(names).toContain(glue(LISTED[0]));
    // a real title that is not listed is accepted as it is, with its "240 ms" untouched
    const g = 'ui-gates.spec.ts: HC-UIG-006 (g) stillnessProbe fails: route fade that takes longer than 240 ms';
    expect(names).toContain(g);
  });

  it('HC-EVU-021: only the exact listed titles are rewritten; any other name after "ms" (any case, "ms:", "ms.", appended) is refused with exit 3 and no bundle', async () => {
    const report = (title: string, file = 'a.spec.ts') => oneTest(file, title);
    // None of these is a listed title, so none is rewritten and the guard reads "ms <word>" as "Ms <Name>" and refuses it.
    for (const title of [
      'shows the Patient Name Jane Doe',
      'a 30 ms Jane Doe check',
      'a 30 ms jane doe check',
      'a 30 ms: Jane Doe check',
      'a 30 ms. Jane Doe check',
      'a 30 ms: jane doe check',
      'a 30 ms with Jane Doe',
      'a 30 ms block Jane Doe check',
      'a 30 ms route Smith',
      'a 30 ms with Mary',
      'a 30 ms with jane doe',
      'a 30 ms block jane doe',
      'a 30 ms block check', // looks like a unit, is not a listed title
    ]) {
      const { code, err } = await runUiCli(['--row', 'X1', '--out', freshOut()], stub({ results: report(title) }));
      expect(code, title).toBe(3);
      expect(err, title).toMatch(/evidence guard refused/);
      expect(existsSync(freshOut()), title).toBe(false);
    }
    // a listed title with words appended is a different name: it is not rewritten and is refused
    // (the listed title is well under 120 characters, so the appended words survive sanitizeName)
    const listed = 'HC-UIG-007 (a) a 30 ms block inside one sampler read is not a sampling gap';
    const spec = 'ui-gates-sampler.spec.ts';
    const bad = await runUiCli(['--row', 'X1', '--out', freshOut()], stub({ results: report(`${listed} jane doe`, spec) }));
    expect(bad.code).toBe(3);
    expect(bad.err).toMatch(/evidence guard refused/);
    expect(existsSync(freshOut())).toBe(false);
    // the exact listed title is rewritten and accepted
    const ok = await runUiCli(['--row', 'X1', '--out', freshOut()], stub({ results: report(listed, spec) }));
    expect(ok.code).toBe(0);
    expect(JSON.parse(read(join(freshOut(), 'summary.json'))).results[0].name).toBe(
      'ui-gates-sampler.spec.ts: HC-UIG-007 (a) a 30ms block inside one sampler read is not a sampling gap',
    );
  });
});

describe('verify:ui cli.mjs and package.json', () => {
  const cli = join(SCRIPTS, 'cli.mjs');
  const node = (args: string[]) => spawnSync(process.execPath, [cli, ...args], { encoding: 'utf8', cwd: FRONTEND });

  it('HC-EVU-017: "ui" with no --row, a bad --row, and both --out and --commit exit 2 with the verify:ui usage', () => {
    for (const args of [['ui'], ['ui', '--row', 'bad id'], ['ui', '--row', 'X1', '--out', '/tmp/x-evu', '--commit']]) {
      const r = node(args);
      expect(r.status, args.join(' ')).toBe(2);
      expect(r.stderr, args.join(' ')).toMatch(/usage/i);
      expect(r.stderr, args.join(' ')).toMatch(/verify:ui/);
    }
    // the unknown-command usage names both commands
    const r = node(['nope']);
    expect(r.status).toBe(2);
    expect(r.stderr).toMatch(/\bflow\b/);
    expect(r.stderr).toMatch(/\bui\b/);
  });

  it('HC-EVU-018: package.json has the verify:ui script and cli.mjs dispatches "ui" to runUi from ./ui.mjs, with no dynamic import', () => {
    const pkg = JSON.parse(read(join(FRONTEND, 'package.json')));
    expect(pkg.scripts['verify:ui']).toBe('node scripts/verify/cli.mjs ui');
    expect(pkg.scripts['verify:flow']).toBe('node scripts/verify/cli.mjs flow'); // unchanged
    const text = read(cli);
    expect(text).toMatch(/runUi/);
    expect(text).toMatch(/command === 'ui'/);
    expect(text).toMatch(/from '\.\/ui\.mjs'/);
    expect(text).not.toMatch(/\bimport\s*\(|\brequire\s*\(|^\s*import\s+['"]/m);
  });

  it('HC-EVU-019: ui.mjs takes the refusal lists from flow.mjs by import and does not carry its own copy', () => {
    const text = read(join(SCRIPTS, 'ui.mjs'));
    expect(text).toMatch(/from '\.\/flow\.mjs'/); // DEFAULT_PORTS, EVIDENCE_DIR, parseArgs and sanitizeName still come from flow.mjs
    expect(text).toMatch(/import\s*\{[^}]*\bpreflight\b[^}]*\}\s*from '\.\/runner\.mjs'/); // the lists are checked inside runner.mjs preflight
    for (const name of ['REFUSED_ENV', 'REFUSED_ENV_PREFIXES', 'REFUSED_ENV_WHY', 'isPortInUse']) expect(text, name).not.toMatch(new RegExp(`\\b${name}\\b`));
    expect(text).not.toMatch(/\bAUDIT_LOG_ENABLED\b|\bSQL_ECHO\b|\bUVICORN_ENV_FILE\b/); // the names themselves live only in flow.mjs
    expect(text).not.toMatch(/\bimport\s*\(|\brequire\s*\(/);
  });

  it('HC-EVU-022: each helper ui.mjs copies from flow.mjs is the same text there (a fix to one reaches the other, or this test fails)', () => {
    const flowText = read(join(SCRIPTS, 'flow.mjs'));
    const uiText = read(join(SCRIPTS, 'ui.mjs'));
    const fn = (text: string, name: string) => text.match(new RegExp(`^(?:export )?(?:async )?function ${name}\\b[\\s\\S]*?^}$`, 'm'))?.[0].replace(/^export /, '');
    const constant = (text: string, name: string) => text.match(new RegExp(`^(?:export )?const ${name} =[\\s\\S]*?;$`, 'm'))?.[0].replace(/^export /, '');
    for (const name of ['summaryStatus', 'collectResults', 'backendLog', 'defaultRunPlaywright']) {
      expect(fn(flowText, name), `${name} in flow.mjs`).toBeTruthy();
      expect(fn(uiText, name), name).toBe(fn(flowText, name));
    }
    for (const name of ['LOG_PREFIX', 'JSON_PAIR', 'LOG_LINE_MAX', 'BASE64_RUN', 'WEBSERVER', 'TERMINAL_CODES']) {
      expect(constant(flowText, name), `${name} in flow.mjs`).toBeTruthy();
      expect(constant(uiText, name), name).toBe(constant(flowText, name));
    }
    // The gate root is private to runner.mjs (preflight): neither runner carries its own copy.
    for (const [file, text] of [['flow.mjs', flowText], ['ui.mjs', uiText]]) {
      expect(text, `${file} imports preflight from runner.mjs`).toMatch(/import\s*\{[^}]*\bpreflight\b[^}]*\}\s*from '\.\/runner\.mjs'/);
      expect(text, `${file} has no gateRoot copy`).not.toMatch(/^(?:export )?(?:async )?function gateRoot\b/m);
    }
  });
});
