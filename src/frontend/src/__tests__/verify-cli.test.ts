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
    // the only thing it imports is ./flow.mjs
    const imports = [...text.matchAll(/^\s*import\b[^;]*?from\s+['"]([^'"]+)['"]/gm)].map((m) => m[1]);
    expect(imports).toEqual(['./flow.mjs']);
    expect(text).not.toMatch(/\bimport\s*\(|\brequire\s*\(|^\s*import\s+['"]/m);
  });
});
