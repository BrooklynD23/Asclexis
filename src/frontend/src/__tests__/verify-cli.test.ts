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
    // the only things it imports are the runners (AGU-VERIFY-UI added ./ui.mjs, AGU-VERIFY-PERF ./perf.mjs)
    const imports = [...text.matchAll(/^\s*import\b[^;]*?from\s+['"]([^'"]+)['"]/gm)].map((m) => m[1]);
    expect(imports).toEqual(['./flow.mjs', './ui.mjs', './perf.mjs']);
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

// ---------------------------------------------------------------------------------------------------------------------
// AGU-VERIFY-PERF (HC-EVP-001..): `npm run verify:perf [-- --repeat <N>]` runs the mocked G3 timing specs N times
// (default 5) against a production build served by `vite preview`, then summarises the miss rate with
// scripts/gate_miss_rate.py (the nightly's own script). It writes NO evidence bundle: its output is the miss-rate
// markdown on stdout plus the report and the markdown in a printed temp artifacts folder.
// Same stub rule as above: the build, the preview, Playwright and the miss-rate call are injected functions, so no
// browser, build or server starts. startPreview's own process handling is tested for real with a fake server command.

interface PerfOpts {
  argv: string[];
  env?: Record<string, string | undefined>;
  runBuild?: (call: PlaywrightCall) => Promise<{ status: number }> | { status: number };
  startPreview?: (call: { outDir: string; env: Record<string, string>; cwd: string }) => Promise<{ stop: () => Promise<void> | void }>;
  runPlaywright?: RunPlaywright;
  runMissRate?: (call: { report: string; out: string }) => Promise<{ status: number }> | { status: number };
  ports?: number[];
  stdout?: { write: (s: string) => unknown };
  stderr?: { write: (s: string) => unknown };
}
interface PerfModule {
  runPerf: (opts: PerfOpts) => Promise<number>;
  parsePerfArgs: (argv: string[]) => { ok: boolean; repeat?: number; error?: string };
  runNode: (script: string, args: string[], opts: { env: Record<string, string | undefined>; cwd: string }) => Promise<{ status: number }>;
  startPreview: (opts: {
    outDir?: string;
    env?: Record<string, string>;
    cwd?: string;
    command?: string;
    args?: string[];
    url?: string;
    timeoutMs?: number;
  }) => Promise<{ stop: () => Promise<void> }>;
  runMissRate: (call: { report: string; out: string }) => { status: number } | Promise<{ status: number }>;
  PERF_PORTS: number[];
  PREVIEW_PORT: number;
  DEFAULT_REPEAT: number;
  MAX_REPEAT: number;
}
const loadPerf = async (): Promise<PerfModule> => (await import(/* @vite-ignore */ join(SCRIPTS, 'perf.mjs'))) as PerfModule;

const MISS_MD = '## Nightly timing gates: miss rate\n\n1 misses in 4 runs across 2 tests. Recording only; this job never fails on a miss.\n';

// Two G3 tests, each run twice (--repeat-each 2); one miss.
function perfReport(): object {
  const test = (results: string[]) => ({
    projectName: 'chromium',
    status: results.includes('failed') ? 'unexpected' : 'expected',
    results: results.map((status) => ({ status, duration: 40 })),
  });
  return {
    suites: [
      {
        title: 'ui-shell.spec.ts',
        file: 'ui-shell.spec.ts',
        specs: [
          { title: 'UI-SHELL gate G3 the shell paints inside 70 ms', file: 'ui-shell.spec.ts', tests: [test(['passed']), test(['failed'])] },
          { title: 'UI-SHELL gate G3 the nav opens inside 70 ms', file: 'ui-shell.spec.ts', tests: [test(['passed']), test(['passed'])] },
        ],
      },
    ],
  };
}

const argAfter = (args: string[], flag: string) => args[args.indexOf(flag) + 1];
const scratchDirs = () => readdirSync(tmpdir()).filter((n) => n.startsWith('evf-data-')).sort();

interface PerfStub {
  events: string[];
  builds: PlaywrightCall[];
  previews: { outDir: string; env: Record<string, string>; cwd: string }[];
  pws: PlaywrightCall[];
  misses: { report: string; out: string }[];
  distExistedAtPreview: boolean[];
  distExistedAtPlaywright: boolean[];
  opts: Pick<PerfOpts, 'runBuild' | 'startPreview' | 'runPlaywright' | 'runMissRate'>;
}
function perfStub(
  o: {
    buildStatus?: number;
    buildThrows?: boolean;
    previewThrows?: boolean;
    pwStatus?: number;
    pwThrows?: boolean;
    report?: object | string | null;
    markdown?: string | null;
    missStatus?: number;
    missThrows?: boolean;
  } = {},
): PerfStub {
  const st: PerfStub = { events: [], builds: [], previews: [], pws: [], misses: [], distExistedAtPreview: [], distExistedAtPlaywright: [], opts: {} };
  st.opts.runBuild = (call) => {
    st.events.push('build');
    st.builds.push(call);
    if (o.buildThrows) throw new Error('build could not start');
    const dist = argAfter(call.args, '--outDir');
    mkdirSync(dist, { recursive: true });
    writeFileSync(join(dist, 'index.html'), '<html></html>');
    return { status: o.buildStatus ?? 0 };
  };
  st.opts.startPreview = async (call) => {
    st.events.push('preview');
    st.previews.push(call);
    st.distExistedAtPreview.push(existsSync(call.outDir));
    if (o.previewThrows) throw new Error('vite preview never answered');
    return {
      stop: async () => {
        st.events.push('stop');
      },
    };
  };
  st.opts.runPlaywright = (call) => {
    st.events.push('playwright');
    st.pws.push(call);
    st.distExistedAtPlaywright.push(existsSync(st.previews[0]?.outDir ?? '/nonexistent'));
    if (o.pwThrows) throw new Error('playwright could not start');
    if (o.report !== null) {
      const body = typeof o.report === 'string' ? o.report : JSON.stringify(o.report ?? perfReport());
      writeFileSync(call.env.PLAYWRIGHT_JSON_OUTPUT_NAME, body);
    }
    return { status: o.pwStatus ?? 0, output: '' };
  };
  st.opts.runMissRate = (call) => {
    st.events.push('missrate');
    st.misses.push(call);
    if (o.missThrows) throw new Error('python3 not found');
    if (o.markdown !== null) writeFileSync(call.out, o.markdown ?? MISS_MD);
    return { status: o.missStatus ?? 0 };
  };
  return st;
}

async function runPerfCli(argv: string[], s: PerfStub, extra: { env?: Record<string, string | undefined>; ports?: number[] } = {}) {
  const perf = await loadPerf();
  const out = collector();
  const err = collector();
  const code = await perf.runPerf({
    argv,
    env: extra.env ?? flowEnv(),
    ...s.opts,
    ports: extra.ports ?? [],
    stdout: out,
    stderr: err,
  });
  return { code, out: out.text(), err: err.text() };
}
const nothingRan = (s: PerfStub) => expect(s.events).toEqual([]);

describe('verify:perf argument parsing', () => {
  it('HC-EVP-001: no argument is the default of 5 repeats; --repeat <N> takes a positive integer up to the cap', async () => {
    const perf = await loadPerf();
    expect(perf.DEFAULT_REPEAT).toBe(5);
    expect(perf.MAX_REPEAT).toBeGreaterThanOrEqual(10); // the nightly's own default is 10
    expect(perf.MAX_REPEAT).toBeLessThanOrEqual(100);
    expect(perf.parsePerfArgs([])).toEqual({ ok: true, repeat: 5 });
    expect(perf.parsePerfArgs(['--repeat', '1'])).toEqual({ ok: true, repeat: 1 });
    expect(perf.parsePerfArgs(['--repeat', '12'])).toEqual({ ok: true, repeat: 12 });
    expect(perf.parsePerfArgs(['--repeat', String(perf.MAX_REPEAT)])).toEqual({ ok: true, repeat: perf.MAX_REPEAT });
    const s = perfStub();
    const { code } = await runPerfCli(['--repeat', '3'], s);
    expect(code).toBe(0);
    expect(s.pws[0].args).toContain('--repeat-each=3');
    const d = perfStub();
    await runPerfCli([], d);
    expect(d.pws[0].args).toContain('--repeat-each=5');
  });

  it('HC-EVP-002: anything else is a usage error: exit 2, usage on stderr, nothing run, no temp folder made', async () => {
    const perf = await loadPerf();
    const bad = [
      ['--repeat'],
      ['--repeat', '0'],
      ['--repeat', '-1'],
      ['--repeat', '2.5'],
      ['--repeat', '1e1'],
      ['--repeat', '05'],
      ['--repeat', ' 3'],
      ['--repeat', 'abc'],
      ['--repeat', ''],
      ['--repeat', String(perf.MAX_REPEAT + 1)],
      ['--repeat', '99999999999999999999'],
      ['--repeat', '3', '--repeat', '4'],
      ['--repeat=3'],
      ['3'],
      ['--row', 'X1'],
      ['--out', '/tmp/x'],
      ['--commit'],
    ];
    for (const argv of bad) {
      const s = perfStub();
      const before = evfTemps();
      const { code, out, err } = await runPerfCli(argv, s);
      expect(code, JSON.stringify(argv)).toBe(2);
      expect(err, JSON.stringify(argv)).toMatch(/^verify:perf: /);
      expect(err, JSON.stringify(argv)).toMatch(/usage: .*verify:perf/);
      expect(out, JSON.stringify(argv)).toBe('');
      nothingRan(s);
      expect(evfTemps(), JSON.stringify(argv)).toEqual(before);
      expect(perf.parsePerfArgs(argv).ok, JSON.stringify(argv)).toBe(false);
    }
  });
});

describe('verify:perf refusals before the run', () => {
  it('HC-EVP-003: (a) a failing patient-data gate exits 2 with the shared text and runs and writes nothing', async () => {
    mkdirSync(join(clean, 'data')); // a data folder at the root is a gate hit
    const s = perfStub();
    const before = evfTemps();
    const { code, err } = await runPerfCli([], s);
    expect(code).toBe(2);
    expect(err).toMatch(/^verify:perf: refused, the patient-data gate did not pass/);
    nothingRan(s);
    expect(evfTemps()).toEqual(before);
  });

  it('HC-EVP-004: (b) every refused variable of flow.mjs is refused in any letter case, with its own reason, never its value', async () => {
    const flow = await load();
    expect(flow.REFUSED_ENV.length).toBeGreaterThan(30);
    for (const name of flow.REFUSED_ENV) {
      for (const spelled of [name, name.toLowerCase()]) {
        const s = perfStub();
        const before = evfTemps();
        const value = 'planted-value-9f3c1e7a';
        const { code, err } = await runPerfCli([], s, { env: { ...flowEnv(), [spelled]: value } });
        expect(code, spelled).toBe(2);
        expect(err, spelled).toContain(`${spelled}: ${flow.REFUSED_ENV_WHY[name]}`);
        expect(err, spelled).not.toContain(value);
        nothingRan(s);
        expect(evfTemps(), spelled).toEqual(before);
      }
    }
  });

  it('HC-EVP-005: (b) any UVICORN_* variable is refused in any letter case; the variables perf sets for its own child are still refused when inherited', async () => {
    const flow = await load();
    for (const spelled of ['UVICORN_ENV_FILE', 'uvicorn_app_dir', 'Uvicorn_Log_Config']) {
      const s = perfStub();
      const { code, err } = await runPerfCli([], s, { env: { ...flowEnv(), [spelled]: '/somewhere/else/planted-9f3c' } });
      expect(code, spelled).toBe(2);
      expect(err, spelled).toContain(`${spelled}: ${flow.REFUSED_ENV_WHY.UVICORN_}`);
      expect(err, spelled).not.toContain('planted-9f3c');
      nothingRan(s);
    }
    // perf sets these in the CHILD env only; an inherited one is somebody else's server or a switched-off backend
    for (const name of ['HC_E2E_BASE_URL', 'HC_E2E_PROVIDED_SERVERS', 'PLAYWRIGHT_ASSISTANT_CATEGORY_PROOF', 'VITE_API_URL']) {
      const s = perfStub();
      const { code, err } = await runPerfCli([], s, { env: { ...flowEnv(), [name]: 'http://127.0.0.1:9999' } });
      expect(code, name).toBe(2);
      expect(err, name).toContain(`${name}: `);
      nothingRan(s);
    }
    const s = perfStub();
    const { code } = await runPerfCli([], s, { env: { ...flowEnv(), NOT_UVICORN_ENV_FILE: 'x' } });
    expect(code).toBe(0);
  });

  it('HC-EVP-006: (c) a busy port is refused (an injected port bound here); the default ports are the flow ones plus the preview port, never fewer', async () => {
    const server = createServer();
    await new Promise<void>((ok) => server.listen(0, '127.0.0.1', ok));
    const port = (server.address() as { port: number }).port;
    try {
      const s = perfStub();
      const before = evfTemps();
      const { code, err } = await runPerfCli([], s, { ports: [port] });
      expect(code).toBe(2);
      expect(err).toContain(`port ${port} is in use`);
      nothingRan(s);
      expect(evfTemps()).toEqual(before);
    } finally {
      await new Promise<void>((ok) => server.close(() => ok()));
    }
    const flow = await load();
    const perf = await loadPerf();
    expect(perf.PREVIEW_PORT).toBe(4173);
    expect(perf.PERF_PORTS).toEqual([...flow.DEFAULT_PORTS, 4173]);
    expect(read(join(SCRIPTS, 'perf.mjs'))).toMatch(/ports = PERF_PORTS\b/); // the default of runPerf, not a shorter list
  });
});

describe('verify:perf what runs', () => {
  it('HC-EVP-007: Playwright gets exactly the nightly\'s mocked G3 selection, N times, no retries, one worker, with test output in a temp folder', async () => {
    const s = perfStub();
    const { code } = await runPerfCli(['--repeat', '4'], s);
    expect(code).toBe(0);
    expect(s.pws).toHaveLength(1);
    const { args, cwd } = s.pws[0];
    expect(cwd).toBe(FRONTEND);
    expect(args.slice(0, -2)).toEqual([
      '--project=chromium',
      '--retries=0', // a retried miss would exit 0 and hide the miss
      '--workers=1',
      '--repeat-each=4',
      '--grep',
      '\\bG3\\b',
      '--grep-invert',
      'UI-PG-AUTH gate G on',
      '--reporter=line,json',
    ]);
    expect(args[args.length - 2]).toBe('--output');
    const output = resolve(args[args.length - 1]);
    expect(output.startsWith(resolve(tmpdir()) + sep)).toBe(true);
    expect(output.startsWith(REPO + sep)).toBe(false);
    // the same selection as the workflow it mirrors, so a change there shows up here
    const nightly = read(join(REPO, '.github/workflows/nightly-gates.yml'));
    expect(nightly).toContain("--grep '\\bG3\\b' --grep-invert 'UI-PG-AUTH gate G on'");
    expect(nightly).toContain('--retries=0 --workers=1');
    expect(nightly).toContain('--project chromium');
    expect(nightly).toContain('--port 4173');
    expect(nightly).toContain('python3 scripts/gate_miss_rate.py');
  });

  it('HC-EVP-008: the child env sets the preview, provided-servers, category-proof and CI variables and the report file; the build env only the API url', async () => {
    const perf = await loadPerf();
    const s = perfStub();
    await runPerfCli([], s, { env: { ...flowEnv(), SOME_UNRELATED: 'kept' } });
    const { env } = s.pws[0];
    expect(env.HC_E2E_BASE_URL).toBe(`http://127.0.0.1:${perf.PREVIEW_PORT}`);
    expect(env.HC_E2E_PROVIDED_SERVERS).toBe('1');
    expect(env.PLAYWRIGHT_ASSISTANT_CATEGORY_PROOF).toBe('1');
    expect(env.CI).toBe('true');
    expect(resolve(env.PLAYWRIGHT_JSON_OUTPUT_NAME).startsWith(resolve(tmpdir()) + sep)).toBe(true);
    expect(resolve(env.PLAYWRIGHT_JSON_OUTPUT_NAME).startsWith(REPO + sep)).toBe(false);
    expect(env.SOME_UNRELATED).toBe('kept');
    expect(env.HC_EVB_TEST_GATE_ROOT).toBeUndefined(); // only what runPerf was given (the injected env) is passed on
    // the build gets the API url the nightly builds with, and none of the run variables
    const build = s.builds[0];
    expect(build.cwd).toBe(FRONTEND);
    expect(build.env.VITE_API_URL).toBe('http://127.0.0.1:8000/api/v1');
    for (const key of ['HC_E2E_BASE_URL', 'HC_E2E_PROVIDED_SERVERS', 'PLAYWRIGHT_ASSISTANT_CATEGORY_PROOF', 'PLAYWRIGHT_JSON_OUTPUT_NAME']) {
      expect(build.env[key], key).toBeUndefined();
    }
    for (const key of ['VITE_API_URL', 'HC_E2E_BASE_URL', 'HC_E2E_PROVIDED_SERVERS', 'PLAYWRIGHT_ASSISTANT_CATEGORY_PROOF']) {
      expect(s.previews[0].env[key], `preview ${key}`).toBeUndefined();
    }
  });

  it('HC-EVP-009: the order is build, preview up, Playwright, preview stopped, then the miss rate; the preview serves the build folder', async () => {
    const s = perfStub();
    await runPerfCli([], s);
    expect(s.events).toEqual(['build', 'preview', 'playwright', 'stop', 'missrate']);
    expect(argAfter(s.builds[0].args, '--outDir')).toBe(s.previews[0].outDir);
    expect(s.builds[0].args).toContain('--emptyOutDir');
    expect(s.distExistedAtPreview).toEqual([true]);
    expect(s.distExistedAtPlaywright).toEqual([true]);
    expect(s.previews[0].cwd).toBe(FRONTEND);
  });

  it('HC-EVP-010: the build, the report and the test output are in temp folders, never in the repository tree; the scratch folder is removed after the run', async () => {
    const s = perfStub();
    const scratchBefore = scratchDirs();
    const { code, out } = await runPerfCli([], s);
    expect(code).toBe(0);
    const inTemp = (p: string) => resolve(p).startsWith(resolve(tmpdir()) + sep) && !resolve(p).startsWith(REPO + sep);
    expect(inTemp(s.previews[0].outDir)).toBe(true);
    expect(inTemp(s.pws[0].env.PLAYWRIGHT_JSON_OUTPUT_NAME)).toBe(true);
    expect(inTemp(s.misses[0].report)).toBe(true);
    expect(inTemp(s.misses[0].out)).toBe(true);
    expect(existsSync(s.previews[0].outDir)).toBe(false); // the scratch (build folder) is gone
    expect(scratchDirs()).toEqual(scratchBefore);
    // the report and the markdown are kept (a CI artifact), in the printed folder
    const folder = out.match(/^artifacts: (.+)$/m)?.[1] as string;
    expect(inTemp(folder)).toBe(true);
    expect(resolve(s.misses[0].report).startsWith(resolve(folder) + sep)).toBe(true);
    expect(resolve(s.misses[0].out).startsWith(resolve(folder) + sep)).toBe(true);
    expect(existsSync(s.misses[0].report)).toBe(true);
    expect(existsSync(s.misses[0].out)).toBe(true);
  });

  it('HC-EVP-011: the scratch folder is removed and the preview is stopped when any step throws or fails (exit 3, nothing else left)', async () => {
    const cases: [string, Parameters<typeof perfStub>[0], string[]][] = [
      ['build throws', { buildThrows: true }, ['build']],
      ['build fails', { buildStatus: 1 }, ['build']],
      ['preview throws', { previewThrows: true }, ['build', 'preview']],
      ['playwright throws', { pwThrows: true }, ['build', 'preview', 'playwright', 'stop']],
      ['no report', { report: null }, ['build', 'preview', 'playwright', 'stop']],
      ['miss-rate throws', { missThrows: true }, ['build', 'preview', 'playwright', 'stop', 'missrate']],
    ];
    for (const [name, opts, events] of cases) {
      const s = perfStub(opts);
      const scratchBefore = scratchDirs();
      const { code, err, out } = await runPerfCli([], s);
      expect(code, name).toBe(3);
      expect(s.events, name).toEqual(events);
      expect(scratchDirs(), name).toEqual(scratchBefore);
      expect(err, name).toMatch(/^verify:perf: /m);
      expect(out, name).toMatch(/^artifacts: /m);
      expect(out, name).not.toContain('Nightly timing gates');
    }
  });
});

describe('verify:perf result and exit code', () => {
  it('HC-EVP-012: a missing, empty, unreadable or result-less report exits 3, never 0, even when Playwright exited 0, and the miss rate is not run', async () => {
    const noTests = { suites: [{ title: 'ui-shell.spec.ts', file: 'ui-shell.spec.ts', specs: [] }] };
    const noResults = { suites: [{ title: 'a.spec.ts', specs: [{ title: 'G3 x', file: 'a.spec.ts', tests: [{ projectName: 'chromium', status: 'skipped', results: [] }] }] }] };
    const skippedTest = { projectName: 'chromium', status: 'skipped', results: [{ status: 'skipped', duration: 0 }] };
    const allSkipped = { suites: [{ title: 'ui-shell.spec.ts', specs: [{ title: 'G3 a', file: 'ui-shell.spec.ts', tests: [skippedTest] }, { title: 'G3 b', file: 'ui-shell.spec.ts', tests: [skippedTest] }] }] };
    const cases: [string, object | string | null][] = [
      ['missing', null],
      ['empty file', ''],
      ['not json', 'not json {'],
      ['json null', 'null'],
      ['empty object', {}],
      ['no suites', { suites: [] }],
      ['suites without tests', noTests],
      ['tests without results', noResults],
      // The shape Playwright really writes for a skipped test: one result with status 'skipped' (gate_miss_rate.py's NOT_RUN).
      ['every test skipped', allSkipped],
      ['skipped, the last attempt of every test', { suites: [{ title: 'a.spec.ts', specs: [{ title: 'G3 x', file: 'a.spec.ts', tests: [skippedTest, skippedTest] }] }] }],
    ];
    for (const [name, report] of cases) {
      for (const pwStatus of [0, 1]) {
        const s = perfStub({ report, pwStatus });
        const { code, err, out } = await runPerfCli([], s);
        expect(code, `${name} ${pwStatus}`).toBe(3);
        expect(err, name).toMatch(/^verify:perf: .*no (usable )?(Playwright )?(results|report|tests)/im);
        expect(s.events, name).toEqual(['build', 'preview', 'playwright', 'stop']);
        expect(out, name).toMatch(/^artifacts: /m);
      }
    }
  });

  it('HC-EVP-013: the exit code is the specs\' exit code once a summary was produced (0 clean, 1 with a miss), and 3 when the summary is missing or empty', async () => {
    for (const pwStatus of [0, 1, 2]) {
      const s = perfStub({ pwStatus });
      const { code } = await runPerfCli([], s);
      expect(code, String(pwStatus)).toBe(pwStatus);
    }
    for (const opts of [{ markdown: null }, { markdown: '' }, { markdown: '   \n' }, { missStatus: 1 }, { missStatus: 2, markdown: MISS_MD }]) {
      const s = perfStub(opts);
      const { code, err, out } = await runPerfCli([], s);
      expect(code, JSON.stringify(opts)).toBe(3);
      expect(err, JSON.stringify(opts)).toMatch(/^verify:perf: .*miss.rate/im);
      expect(out, JSON.stringify(opts)).toMatch(/^artifacts: /m);
    }
  });

  it('HC-EVP-021: skipped tests are not runs: a report with some skipped and some run tests still gets its summary; the exit code is Playwright\'s', async () => {
    const skipped = { projectName: 'chromium', status: 'skipped', results: [{ status: 'skipped', duration: 0 }] };
    const report = perfReport() as { suites: { specs: { tests: object[] }[] }[] };
    report.suites[0].specs[0].tests.push(skipped);
    const s = perfStub({ report });
    const { code, err } = await runPerfCli([], s);
    expect(code, err).toBe(0);
    expect(s.events).toEqual(['build', 'preview', 'playwright', 'stop', 'missrate']);
  });

  it('HC-EVP-022: the exit-code line does not call every non-zero a timing miss: 1 means a G3 test failed, for a miss or for another reason', async () => {
    const s = perfStub({ pwStatus: 1 });
    const { code, out } = await runPerfCli([], s);
    expect(code).toBe(1);
    const line = out.match(/^playwright exit code: .*$/m)?.[0] ?? '';
    expect(line).toMatch(/1 = at least one G3 test failed/);
    expect(line).toMatch(/another failure/);
    expect(line).toMatch(/report/);
    const text = read(join(SCRIPTS, 'perf.mjs'));
    expect(text).not.toMatch(/1 when a timing missed|1 a timing missed/);
  });

  it('HC-EVP-014: the miss-rate markdown and the artifacts folder are printed; nothing is written under docs/evidence', async () => {
    const evidenceBefore = evidenceEntries();
    const s = perfStub({ pwStatus: 1 });
    const { code, out } = await runPerfCli(['--repeat', '2'], s);
    expect(code).toBe(1);
    expect(out).toContain(MISS_MD.trimEnd());
    const folder = out.match(/^artifacts: (.+)$/m)?.[1] as string;
    expect(folder).toBeTruthy();
    expect(readFileSync(s.misses[0].out, 'utf8')).toBe(MISS_MD);
    expect(readdirSync(folder)).toEqual(expect.arrayContaining([resolve(s.misses[0].report).split(sep).pop(), resolve(s.misses[0].out).split(sep).pop()]));
    expect(out).not.toMatch(/bundle/i);
    expect(evidenceEntries()).toEqual(evidenceBefore);
    // verify:perf has no --row / --commit and imports no bundle writer
    const text = read(join(SCRIPTS, 'perf.mjs'));
    expect(text).not.toMatch(/\bwriteBundle\b|from '\.\/bundle\.mjs'|EVIDENCE_DIR|['"]--row['"]|['"]--commit['"]/);
  });

  it('HC-EVP-015: the default miss-rate call runs the repository\'s gate_miss_rate.py on the report and writes the markdown', async () => {
    const perf = await loadPerf();
    const report = join(work, 'report.json');
    const out = join(work, 'miss.md');
    writeFileSync(report, JSON.stringify(perfReport()));
    const r = await perf.runMissRate({ report, out });
    expect(r.status).toBe(0);
    const md = readFileSync(out, 'utf8');
    expect(md).toContain('## Nightly timing gates: miss rate');
    expect(md).toContain('1 misses in 4 runs across 2 tests');
    expect(md).toContain('| 1 / 2 | 50.0% |');
    // gate_miss_rate.py exits 0 for a missing report too (recording policy): perf must not trust that status alone
    const missing = join(work, 'nope.json');
    const out2 = join(work, 'miss2.md');
    expect((await perf.runMissRate({ report: missing, out: out2 })).status).toBe(0);
    expect(readFileSync(out2, 'utf8')).toMatch(/No report to aggregate/);
  });
});

const procAlive = (pid: number): boolean => {
  try {
    const stat = readFileSync(`/proc/${pid}/stat`, 'utf8');
    return stat.slice(stat.lastIndexOf(')') + 2, stat.lastIndexOf(')') + 3) !== 'Z'; // a zombie is dead
  } catch {
    return false;
  }
};
const dies = async (pid: number): Promise<boolean> => {
  for (let i = 0; i < 30 && procAlive(pid); i += 1) await new Promise((ok) => setTimeout(ok, 100)); // the kill is a signal; allow the process a moment to go
  return !procAlive(pid);
};
const FAKE_SERVER = [
  "const http = require('node:http'); const { spawn } = require('node:child_process'); const fs = require('node:fs');",
  'const [port, pidFile] = process.argv.slice(1);',
  "const g = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1000)'], { stdio: 'ignore' });",
  'fs.writeFileSync(pidFile, String(g.pid));',
  "http.createServer((q, r) => r.end('ok')).listen(Number(port), '127.0.0.1');",
].join('\n');
const freePort = async (): Promise<number> => {
  const server = createServer();
  await new Promise<void>((ok) => server.listen(0, '127.0.0.1', ok));
  const port = (server.address() as { port: number }).port;
  await new Promise<void>((ok) => server.close(() => ok()));
  return port;
};

describe.skipIf(process.platform !== 'linux')('verify:perf the preview process', () => {
  it('HC-EVP-016: stop() ends the preview and everything it started (its process group), and the port is free again', async () => {
    const perf = await loadPerf();
    const port = await freePort();
    const pidFile = join(work, 'grandchild.pid');
    const preview = await perf.startPreview({
      command: process.execPath,
      args: ['-e', FAKE_SERVER, String(port), pidFile],
      url: `http://127.0.0.1:${port}/`,
      timeoutMs: 15000,
    });
    const grandchild = Number(read(pidFile));
    expect(procAlive(grandchild)).toBe(true);
    expect((await fetch(`http://127.0.0.1:${port}/`)).status).toBe(200);
    await preview.stop();
    expect(await dies(grandchild)).toBe(true);
    await expect(fetch(`http://127.0.0.1:${port}/`)).rejects.toThrow();
    await preview.stop(); // a second stop is harmless
  });

  it('HC-EVP-017: a preview that never answers (or exits) rejects and leaves nothing running, grandchild included', async () => {
    const perf = await loadPerf();
    const port = await freePort();
    const pidFile = join(work, 'never.pid');
    const never = ["const { spawn } = require('node:child_process'); const fs = require('node:fs');", "const g = spawn(process.execPath, ['-e', 'setInterval(() => {}, 1000)'], { stdio: 'ignore' });", 'fs.writeFileSync(process.argv[1], String(g.pid)); setInterval(() => {}, 1000);'].join('\n');
    await expect(perf.startPreview({ command: process.execPath, args: ['-e', never, pidFile], url: `http://127.0.0.1:${port}/`, timeoutMs: 1500 })).rejects.toThrow(/never answered|did not answer/i);
    expect(await dies(Number(read(pidFile)))).toBe(true);
    // exits at once: rejects without waiting for the timeout
    const t0 = Date.now();
    await expect(perf.startPreview({ command: process.execPath, args: ['-e', 'process.exit(1)'], url: `http://127.0.0.1:${port}/`, timeoutMs: 15000 })).rejects.toThrow(/exited/i);
    expect(Date.now() - t0).toBeLessThan(10000);
  });
});

// A signal (^C, timeout, kill) skips withScratch's finally, so perf's own handler must remove the scratch and stop what it
// started. The child here is the real perf.mjs in its own process, with a stub build that creates the scratch dist and
// then runs a long-lived child through perf's own runNode.
describe.skipIf(process.platform !== 'linux')('verify:perf signals', () => {
  for (const [signal, expected] of [['SIGTERM', 143], ['SIGINT', 130]] as const) {
    it(`HC-EVP-023: ${signal} while building removes the scratch folder, stops the build child and exits ${expected}`, async () => {
      const marker = join(work, `marker-${signal}.json`);
      const sleeper = join(work, 'sleeper.mjs');
      writeFileSync(sleeper, "import { writeFileSync } from 'node:fs'; writeFileSync(process.argv[2], String(process.pid)); setInterval(() => {}, 1000);");
      const driver = join(work, 'driver.mjs');
      writeFileSync(
        driver,
        [
          "import { mkdirSync, writeFileSync } from 'node:fs';",
          "import { join } from 'node:path';",
          `const perf = await import(${JSON.stringify(join(SCRIPTS, 'perf.mjs'))});`,
          'const childPidFile = process.argv[3];',
          'perf.runPerf({',
          "  argv: [], env: { PATH: process.env.PATH ?? '' }, ports: [],",
          '  runBuild: async (call) => {',
          "    const dist = call.args[call.args.indexOf('--outDir') + 1];",
          "    mkdirSync(dist, { recursive: true }); writeFileSync(join(dist, 'index.html'), 'x');",
          '    writeFileSync(process.argv[2], JSON.stringify({ dist }));',
          `    return perf.runNode(${JSON.stringify(sleeper)}, [childPidFile], { env: process.env, cwd: process.cwd() });`,
          '  },',
          '}).then((code) => process.exit(code));',
        ].join('\n'),
      );
      const childPidFile = join(work, `child-${signal}.pid`);
      const { spawn } = await import('node:child_process');
      const proc = spawn(process.execPath, [driver, marker, childPidFile], { env: { ...process.env }, stdio: 'ignore' });
      const exited = new Promise<number | null>((ok) => proc.on('exit', (c) => ok(c)));
      let dist = '';
      let childPid = 0;
      for (let i = 0; i < 150 && !(dist && childPid); i += 1) {
        await new Promise((ok) => setTimeout(ok, 100));
        if (!dist && existsSync(marker)) dist = JSON.parse(readFileSync(marker, 'utf8')).dist;
        if (!childPid && existsSync(childPidFile)) childPid = Number(readFileSync(childPidFile, 'utf8'));
      }
      expect(dist, 'the stub build never started').toBeTruthy();
      expect(childPid, 'the build child never started').toBeGreaterThan(0);
      expect(existsSync(dist)).toBe(true);
      proc.kill(signal);
      expect(await exited).toBe(expected);
      expect(existsSync(dirname(dist))).toBe(false); // the scratch folder is gone
      expect(await dies(childPid)).toBe(true);
    }, 30000);
  }
});

describe('verify:perf cli.mjs and package.json', () => {
  const cli = join(SCRIPTS, 'cli.mjs');
  const node = (args: string[]) => spawnSync(process.execPath, [cli, ...args], { encoding: 'utf8', cwd: FRONTEND });

  it('HC-EVP-018: "perf" with a bad --repeat exits 2 with the verify:perf usage, and the unknown-command usage names flow, ui and perf', () => {
    for (const args of [['perf', '--repeat', '0'], ['perf', '--repeat'], ['perf', '--row', 'X1'], ['perf', 'extra']]) {
      const r = node(args);
      expect(r.status, args.join(' ')).toBe(2);
      expect(r.stderr, args.join(' ')).toMatch(/usage/i);
      expect(r.stderr, args.join(' ')).toMatch(/verify:perf/);
    }
    const r = node(['nope']);
    expect(r.status).toBe(2);
    for (const name of ['flow', 'ui', 'perf']) expect(r.stderr, name).toMatch(new RegExp(`\\b${name}\\b`));
  });

  it('HC-EVP-019: package.json has the verify:perf script; flow and ui are unchanged; cli.mjs dispatches "perf" to runPerf from ./perf.mjs with no dynamic import', () => {
    const pkg = JSON.parse(read(join(FRONTEND, 'package.json')));
    expect(pkg.scripts['verify:perf']).toBe('node scripts/verify/cli.mjs perf');
    expect(pkg.scripts['verify:flow']).toBe('node scripts/verify/cli.mjs flow');
    expect(pkg.scripts['verify:ui']).toBe('node scripts/verify/cli.mjs ui');
    const text = read(cli);
    expect(text).toMatch(/runPerf/);
    expect(text).toMatch(/command === 'perf'/);
    expect(text).toMatch(/from '\.\/perf\.mjs'/);
    expect(text).not.toMatch(/\bimport\s*\(|\brequire\s*\(|^\s*import\s+['"]/m);
  });

  it('HC-EVP-020: perf.mjs takes preflight and withScratch from runner.mjs and carries no copy of the refusal lists, the port probe or the gate root', () => {
    const text = read(join(SCRIPTS, 'perf.mjs'));
    expect(text).toMatch(/import\s*\{[^}]*\bpreflight\b[^}]*\}\s*from '\.\/runner\.mjs'/);
    expect(text).toMatch(/import\s*\{[^}]*\bwithScratch\b[^}]*\}\s*from '\.\/runner\.mjs'/);
    for (const name of ['REFUSED_ENV', 'REFUSED_ENV_PREFIXES', 'REFUSED_ENV_WHY', 'isPortInUse', 'gateRoot', 'phiGate', 'HC_EVB_TEST_GATE_ROOT']) {
      expect(text, name).not.toMatch(new RegExp(`\\b${name}\\b`));
    }
    expect(text).not.toMatch(/\bAUDIT_LOG_ENABLED\b|\bSQL_ECHO\b|\bUVICORN_ENV_FILE\b/);
    expect(text).not.toMatch(/function (?:async )?preflight\b|function (?:async )?withScratch\b/);
    expect(text).not.toMatch(/\bimport\s*\(|\brequire\s*\(/);
  });
});
