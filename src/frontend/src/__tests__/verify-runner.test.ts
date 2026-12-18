// VERIFY-SHARED-RUNNER (HC-EVR-001..): the pre-flight checks and the scratch cleanup that verify:flow and verify:ui
// share live in scripts/verify/runner.mjs. Each check is pinned here with injected fakes (no browser, no backend, no
// git, no real patient-data walk), and the exact refusal texts are copied from main (flow.mjs / ui.mjs before the
// move), so a text that drifts while moving fails here. The same texts are then checked through runFlow and runUi, so
// a runner that is never called, or called in the wrong order, is seen too.
//
// scripts/verify/*.mjs are plain .mjs files and tsconfig has no allowJs, so they are loaded by path (same reason as
// verify-cli.test.ts). No test writes under docs/evidence.

import { describe, it, expect, afterAll, beforeEach, afterEach } from 'vitest';
import { existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';

interface PreflightOpts {
  env: Record<string, string | undefined>;
  ports?: number[];
  readGitSha?: () => { status: number | null; stdout?: string };
}
type Preflight = { ok: true; sha: string } | { ok: false; text: string };
interface RunnerModule {
  preflight: (opts: PreflightOpts) => Promise<Preflight>;
  withScratch: <T>(fn: (scratch: string) => Promise<T> | T) => Promise<T>;
  REFUSED_ENV: string[];
  REFUSED_ENV_PREFIXES: string[];
  REFUSED_ENV_WHY: Record<string, string>;
  DEFAULT_PORTS: number[];
  isPortInUse: (port: number) => Promise<boolean>;
}
interface PlaywrightCall {
  args: string[];
  env: Record<string, string>;
  cwd: string;
}
type RunPlaywright = (call: PlaywrightCall) => Promise<{ status: number; output: string }> | { status: number; output: string };
interface RunOpts {
  argv: string[];
  env?: Record<string, string | undefined>;
  runPlaywright?: RunPlaywright;
  ports?: number[];
  stdout?: { write: (s: string) => unknown };
  stderr?: { write: (s: string) => unknown };
}
interface FlowModule {
  runFlow: (opts: RunOpts) => Promise<number>;
  isPortInUse: (port: number) => Promise<boolean>;
  DEFAULT_PORTS: number[];
  REFUSED_ENV: string[];
  REFUSED_ENV_PREFIXES: string[];
  REFUSED_ENV_WHY: Record<string, string>;
}
interface UiModule {
  runUi: (opts: RunOpts) => Promise<number>;
}

// Own temp folder, as in verify-cli.test.ts: TMPDIR is read on every os.tmpdir() call, and the modules capture their
// boundary only when they load (after this line), so the folders these tests create cannot show up in another file's
// "no leftovers in the temp folder" check.
const ORIGINAL_TMPDIR = process.env.TMPDIR;
const PRIVATE_TMP = mkdtempSync(join(tmpdir(), 'evr-test-'));
process.env.TMPDIR = PRIVATE_TMP;
afterAll(() => {
  if (ORIGINAL_TMPDIR === undefined) delete process.env.TMPDIR;
  else process.env.TMPDIR = ORIGINAL_TMPDIR;
  rmSync(PRIVATE_TMP, { recursive: true, force: true });
});

const SCRIPTS = resolve(__dirname, '../../scripts/verify');
const loadRunner = async (): Promise<RunnerModule> => (await import(/* @vite-ignore */ join(SCRIPTS, 'runner.mjs'))) as RunnerModule;
const loadFlow = async (): Promise<FlowModule> => (await import(/* @vite-ignore */ join(SCRIPTS, 'flow.mjs'))) as FlowModule;
const loadPhiGate = async () =>
  ((await import(/* @vite-ignore */ join(SCRIPTS, 'phi-gate.mjs'))) as { phiGate: (root: string) => { pass: boolean; hits: string[]; error?: string | null } }).phiGate;
const loadUi = async (): Promise<UiModule> => (await import(/* @vite-ignore */ join(SCRIPTS, 'ui.mjs'))) as UiModule;

// Texts copied from main (flow.mjs and ui.mjs before this change). Do not edit them to match the code.
const GATE_TAIL = 'Evidence may come from synthetic profiles only; run from a fresh source-only worktree.';
const GIT_TEXT = 'refused, could not read the git commit (git rev-parse HEAD).';
const portText = (port: number) =>
  `refused, port ${port} is in use or could not be checked. Playwright would reuse a server there, which could hold real data. Stop it and run again.`;
const envText = (lines: string[]) => `refused, set in the environment:\n${lines.join('\n')}\nUnset them and run again.`;
const WHY_SQL_ECHO =
  'echo prints every bound parameter of every SQL statement (names, hashes, lab values) into the backend output, which becomes the committed backend.log';
const WHY_PROTECTION =
  'it could switch off or weaken a protection (or a limit a spec asserts) that the bundle is meant to show, so a bundle could pass with it off';
const WHY_UVICORN =
  'uvicorn reads every UVICORN_* variable as a command line option, and UVICORN_ENV_FILE loads a settings file from outside the repository that would get round the other refusals';

const SHA = 'abc1234def5678abc1234def5678abc1234def56';

// Every check passes unless a test overrides it. calls records which fakes ran. The patient-data gate, the refusal lists
// and the port probe are the real ones (preflight takes no argument for them); the gate is aimed at the clean tree of
// the beforeEach below through HC_EVB_TEST_GATE_ROOT, the same hook the other verify tests use.
function fakes(over: Partial<PreflightOpts> = {}) {
  const calls: string[] = [];
  const opts: PreflightOpts = {
    env: { PATH: '/bin' },
    ports: [],
    readGitSha: () => {
      calls.push('git');
      return { status: 0, stdout: `${SHA}\n` };
    },
    ...over,
  };
  return { opts, calls };
}

// A listening server on a free local port, and a port nobody listens on.
async function listen() {
  const server = createServer();
  await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
  return { port: (server.address() as { port: number }).port, close: () => new Promise((done) => server.close(done)) };
}
async function freePort() {
  const one = await listen();
  await one.close();
  return one.port;
}
const plant = (name = 'zz-planted.db') => writeFileSync(join(clean, name), 'x');

describe('preflight (a) the patient-data gate', () => {
  it('HC-EVR-001: a failing gate refuses with its hits (sorted), and nothing after it runs', async () => {
    const { preflight } = await loadRunner();
    plant('zz-planted.db');
    plant('a-planted.db');
    const busy = await listen();
    try {
      const { opts, calls } = fakes({ ports: [busy.port], env: { SQL_ECHO: '1' } });
      expect(await preflight(opts)).toEqual({ ok: false, text: `refused, the patient-data gate did not pass (a-planted.db, zz-planted.db). ${GATE_TAIL}` });
      expect(calls).toEqual([]); // git was not read
    } finally {
      await busy.close();
    }
  });

  it('HC-EVR-002: the gate root cannot be moved by a test hook outside a vitest worker: the real repository is gated instead', async () => {
    const { preflight } = await loadRunner();
    const phiGate = await loadPhiGate();
    plant('zz-planted.db');
    const real = phiGate(resolve(SCRIPTS, '../../../..'));
    const worker = process.env.VITEST_WORKER_ID;
    expect(worker, 'vitest sets a worker id in every test worker').toBeDefined();
    delete process.env.VITEST_WORKER_ID;
    let result;
    try {
      result = await preflight(fakes().opts);
    } finally {
      process.env.VITEST_WORKER_ID = worker;
    }
    if (real.pass) expect(result).toEqual({ ok: true, sha: SHA });
    else expect(result).toEqual({ ok: false, text: expect.stringContaining([...real.hits, real.error].filter(Boolean)[0] as string) });
    expect(JSON.stringify(result)).not.toContain('zz-planted.db'); // the planted tree was never looked at
  });

  it('HC-EVR-034: the gate root hook is honoured only strictly inside the temp folder the runner module captured: a tree in the original OS temp folder is never gated', async () => {
    const { preflight } = await loadRunner();
    // PRIVATE_TMP was made inside the original OS temp folder before TMPDIR moved, so its parent is that folder: a sibling
    // of PRIVATE_TMP, outside the REAL_TMPDIR that runner.mjs captured when it loaded.
    const outside = mkdtempSync(join(dirname(PRIVATE_TMP), 'evr-outside-'));
    try {
      mkdirSync(join(outside, 'src'), { recursive: true });
      writeFileSync(join(outside, 'src/app.ts'), 'x');
      writeFileSync(join(outside, 'zz-outside-planted.db'), 'x');
      process.env.HC_EVB_TEST_GATE_ROOT = outside;
      const result = await preflight(fakes().opts);
      expect(JSON.stringify(result)).not.toContain('zz-outside-planted.db'); // the hook was ignored, the real repository was gated instead
    } finally {
      rmSync(outside, { recursive: true, force: true });
    }
  });

  it('HC-EVR-003: a passing gate lets the run go on and returns the git sha', async () => {
    const { preflight } = await loadRunner();
    const { opts, calls } = fakes();
    expect(await preflight(opts)).toEqual({ ok: true, sha: SHA });
    expect(calls).toEqual(['git']);
  });
});

describe('preflight (b) the refused environment', () => {
  it('HC-EVR-004: a refused name refuses with its own reason, printed as spelled, in any letter case', async () => {
    const { preflight } = await loadRunner();
    for (const spelled of ['SQL_ECHO', 'sql_echo', 'Sql_Echo']) {
      const result = await preflight(fakes({ env: { PATH: '/bin', [spelled]: 'true' } }).opts);
      expect(result, spelled).toEqual({ ok: false, text: envText([`  ${spelled}: ${WHY_SQL_ECHO}`]) });
    }
  });

  it('HC-EVR-005: a refused prefix refuses with the prefix reason, in any letter case, and an unrelated name does not', async () => {
    const { preflight } = await loadRunner();
    for (const spelled of ['UVICORN_ENV_FILE', 'uvicorn_port', 'Uvicorn_X']) {
      const result = await preflight(fakes({ env: { [spelled]: '1' } }).opts);
      expect(result, spelled).toEqual({ ok: false, text: envText([`  ${spelled}: ${WHY_UVICORN}`]) });
    }
    const near = await preflight(fakes({ env: { UVICORN: '1', MY_UVICORN_X: '1', SQL_ECHOES: '1', XSQL_ECHO: '1' } }).opts);
    expect(near).toEqual({ ok: true, sha: SHA });
  });

  it('HC-EVR-006: several refused variables are all listed, each with its own reason, in environment order', async () => {
    const { preflight } = await loadRunner();
    const result = await preflight(fakes({ env: { AUDIT_LOG_ENABLED: 'false', PATH: '/bin', SQL_ECHO: '1', UVICORN_ENV_FILE: '/x' } }).opts);
    expect(result).toEqual({
      ok: false,
      text: envText([`  AUDIT_LOG_ENABLED: ${WHY_PROTECTION}`, `  SQL_ECHO: ${WHY_SQL_ECHO}`, `  UVICORN_ENV_FILE: ${WHY_UVICORN}`]),
    });
  });

  it('HC-EVR-007: a refused name that is set to undefined is ignored, a refused name set to an empty string is not', async () => {
    const { preflight } = await loadRunner();
    expect(await preflight(fakes({ env: { SQL_ECHO: undefined } }).opts)).toEqual({ ok: true, sha: SHA });
    expect(await preflight(fakes({ env: { SQL_ECHO: '' } }).opts)).toEqual({ ok: false, text: envText([`  SQL_ECHO: ${WHY_SQL_ECHO}`]) });
  });

  it('HC-EVR-008: every refused name and prefix refuses with its own reason, in upper, lower and mixed case', async () => {
    const { preflight, REFUSED_ENV, REFUSED_ENV_PREFIXES, REFUSED_ENV_WHY } = await loadRunner();
    expect(REFUSED_ENV.length).toBeGreaterThan(20);
    const cases: Array<[string, string]> = [
      ...REFUSED_ENV.map((name): [string, string] => [name, name]),
      ...REFUSED_ENV_PREFIXES.map((prefix): [string, string] => [`${prefix}SOMETHING`, prefix]),
    ];
    for (const [name, reasonKey] of cases) {
      expect(REFUSED_ENV_WHY[reasonKey], `${reasonKey} has a reason`).toMatch(/\S{4,}/);
      const mixed = [...name].map((c, i) => (i % 2 ? c.toLowerCase() : c.toUpperCase())).join('');
      for (const spelled of [name, name.toLowerCase(), mixed]) {
        const result = await preflight(fakes({ env: { [spelled]: 'x' } }).opts);
        expect(result, spelled).toEqual({ ok: false, text: envText([`  ${spelled}: ${REFUSED_ENV_WHY[reasonKey]}`]) });
      }
    }
  });

  it('HC-EVR-009: the reasons for three refusals are the texts from main', async () => {
    const { preflight } = await loadRunner();
    const text = async (env: Record<string, string>) => ((await preflight(fakes({ env }).opts)) as { text: string }).text;
    expect(await text({ SQL_ECHO: '1' })).toBe(envText([`  SQL_ECHO: ${WHY_SQL_ECHO}`]));
    expect(await text({ AUDIT_LOG_ENABLED: 'false' })).toBe(envText([`  AUDIT_LOG_ENABLED: ${WHY_PROTECTION}`]));
    expect(await text({ UVICORN_ENV_FILE: '/x' })).toBe(envText([`  UVICORN_ENV_FILE: ${WHY_UVICORN}`]));
  });

  it('HC-EVR-010: a bad environment stops the run before any port is probed or git is read', async () => {
    const { preflight } = await loadRunner();
    const busy = await listen();
    try {
      const { opts, calls } = fakes({ env: { SQL_ECHO: '1' }, ports: [busy.port] });
      const result = (await preflight(opts)) as { text: string };
      expect(result.text).toContain('refused, set in the environment');
      expect(result.text).not.toContain('is in use');
      expect(calls).toEqual([]);
    } finally {
      await busy.close();
    }
  });
});

describe('preflight (c) ports', () => {
  it('HC-EVR-011: a busy port refuses with that port in the text, and git is not read', async () => {
    const { preflight } = await loadRunner();
    const busy = await listen();
    try {
      const { opts, calls } = fakes({ ports: [busy.port] });
      expect(await preflight(opts)).toEqual({ ok: false, text: portText(busy.port) });
      expect(calls).toEqual([]);
    } finally {
      await busy.close();
    }
  });

  it('HC-EVR-012: the second port busy refuses with the second port; both busy names the first', async () => {
    const { preflight } = await loadRunner();
    const free = await freePort();
    const one = await listen();
    const two = await listen();
    try {
      expect(await preflight(fakes({ ports: [free, two.port] }).opts)).toEqual({ ok: false, text: portText(two.port) });
      expect(await preflight(fakes({ ports: [one.port, two.port] }).opts)).toEqual({ ok: false, text: portText(one.port) });
    } finally {
      await one.close();
      await two.close();
    }
  });

  it('HC-EVR-013: free ports pass, and no ports means no probe', async () => {
    const { preflight } = await loadRunner();
    expect(await preflight(fakes({ ports: [await freePort(), await freePort()] }).opts)).toEqual({ ok: true, sha: SHA });
    expect(await preflight(fakes({ ports: [] }).opts)).toEqual({ ok: true, sha: SHA });
  });
});

describe('preflight (d) the git commit', () => {
  it('HC-EVR-014: a non-zero git exit refuses, even when stdout holds a good sha', async () => {
    const { preflight } = await loadRunner();
    const result = await preflight(fakes({ readGitSha: () => ({ status: 128, stdout: `${SHA}\n` }) }).opts);
    expect(result).toEqual({ ok: false, text: GIT_TEXT });
    expect(await preflight(fakes({ readGitSha: () => ({ status: null, stdout: SHA }) }).opts)).toEqual({ ok: false, text: GIT_TEXT });
  });

  it('HC-EVR-015: a sha that is not 7 to 40 lowercase hex characters refuses, and no stdout refuses', async () => {
    const { preflight } = await loadRunner();
    const bad = ['', 'abc123', 'ABC1234', 'abc123g', `${SHA}0`, 'not a sha', 'abc1234\nabc1234'];
    for (const stdout of bad) {
      const result = await preflight(fakes({ readGitSha: () => ({ status: 0, stdout }) }).opts);
      expect(result, JSON.stringify(stdout)).toEqual({ ok: false, text: GIT_TEXT });
    }
    expect(await preflight(fakes({ readGitSha: () => ({ status: 0 }) }).opts)).toEqual({ ok: false, text: GIT_TEXT });
  });

  it('HC-EVR-016: a 7 character and a 40 character sha pass, trimmed of the trailing newline', async () => {
    const { preflight } = await loadRunner();
    expect(await preflight(fakes({ readGitSha: () => ({ status: 0, stdout: 'abc1234\n' }) }).opts)).toEqual({ ok: true, sha: 'abc1234' });
    expect(await preflight(fakes({ readGitSha: () => ({ status: 0, stdout: `${SHA}\n` }) }).opts)).toEqual({ ok: true, sha: SHA });
  });

  it('HC-EVR-017: without an injected reader, the real git of this repository gives a sha that passes the same check', async () => {
    const { preflight } = await loadRunner();
    const { opts } = fakes();
    delete opts.readGitSha;
    const result = await preflight(opts);
    expect(result.ok).toBe(true);
    expect((result as { sha: string }).sha).toMatch(/^[0-9a-f]{7,40}$/);
  });
});

describe('preflight order', () => {
  it('HC-EVR-018: the gate wins over a bad environment, a busy port and a bad sha, all failing together', async () => {
    const { preflight } = await loadRunner();
    plant();
    const busy = await listen();
    try {
      const { opts } = fakes({ env: { SQL_ECHO: '1' }, ports: [busy.port], readGitSha: () => ({ status: 1, stdout: '' }) });
      const result = (await preflight(opts)) as { text: string };
      expect(result.text).toContain('the patient-data gate did not pass');
      expect(result.text).not.toContain('SQL_ECHO');
    } finally {
      await busy.close();
    }
  });

  it('HC-EVR-019: the environment wins over a busy port and a bad sha', async () => {
    const { preflight } = await loadRunner();
    const busy = await listen();
    try {
      const { opts } = fakes({ env: { SQL_ECHO: '1' }, ports: [busy.port], readGitSha: () => ({ status: 1, stdout: '' }) });
      expect(await preflight(opts)).toEqual({ ok: false, text: envText([`  SQL_ECHO: ${WHY_SQL_ECHO}`]) });
    } finally {
      await busy.close();
    }
  });

  it('HC-EVR-020: a busy port wins over a bad sha, and git is read last', async () => {
    const { preflight } = await loadRunner();
    const busy = await listen();
    try {
      expect(await preflight(fakes({ ports: [busy.port], readGitSha: () => ({ status: 1, stdout: '' }) }).opts)).toEqual({ ok: false, text: portText(busy.port) });
    } finally {
      await busy.close();
    }
    expect(await preflight(fakes({ readGitSha: () => ({ status: 1, stdout: '' }) }).opts)).toEqual({ ok: false, text: GIT_TEXT });
  });
});

describe('withScratch (e) the scratch folder', () => {
  const scratches = () => readdirSync(tmpdir()).filter((n) => n.startsWith('evf-data-'));

  it('HC-EVR-021: the scratch folder is a fresh evf-data- folder in the temp folder, exists during the run and is removed on success', async () => {
    const { withScratch } = await loadRunner();
    expect(scratches()).toEqual([]);
    let seen = '';
    const value = await withScratch((scratch) => {
      seen = scratch;
      writeFileSync(join(scratch, 'f.txt'), 'x');
      mkdirSync(join(scratch, 'data', 'vaults'), { recursive: true });
      expect(existsSync(scratch)).toBe(true);
      return 'value';
    });
    expect(value).toBe('value');
    expect(dirname(seen)).toBe(tmpdir());
    expect(seen.slice(dirname(seen).length + 1)).toMatch(/^evf-data-/);
    expect(existsSync(seen)).toBe(false);
    expect(scratches()).toEqual([]);
  });

  it('HC-EVR-022: the scratch folder is removed when the run returns a non-zero Playwright status', async () => {
    const { withScratch } = await loadRunner();
    let seen = '';
    const code = await withScratch(async (scratch) => {
      seen = scratch;
      writeFileSync(join(scratch, 'results.json'), '{}');
      return 7; // what runFlow returns when Playwright exits with 7
    });
    expect(code).toBe(7);
    expect(existsSync(seen)).toBe(false);
  });

  it('HC-EVR-023: the scratch folder is removed, and the error still reaches the caller, when the run throws (sync or async)', async () => {
    const { withScratch } = await loadRunner();
    let seen = '';
    await expect(
      withScratch((scratch) => {
        seen = scratch;
        throw new Error('sync boom');
      })
    ).rejects.toThrow('sync boom');
    expect(existsSync(seen)).toBe(false);
    await expect(
      withScratch(async (scratch) => {
        seen = scratch;
        writeFileSync(join(scratch, 'f.txt'), 'x');
        throw new Error('async boom');
      })
    ).rejects.toThrow('async boom');
    expect(existsSync(seen)).toBe(false);
    expect(scratches()).toEqual([]);
  });

  it('HC-EVR-024: two runs get two different folders', async () => {
    const { withScratch } = await loadRunner();
    const a = await withScratch((s) => s);
    const b = await withScratch((s) => s);
    expect(a).not.toBe(b);
  });
});

// ---------------------------------------------------------------------------------------------------------------------
// The same checks through runFlow and runUi: both call the runner, with their own prefix and the same exit codes.

let work: string;
let clean: string;
let tempsBefore: string[];
beforeEach(() => {
  tempsBefore = readdirSync(tmpdir()).filter((n) => n.startsWith('evf-'));
  work = mkdtempSync(join(tmpdir(), 'evrx-'));
  clean = join(work, 'tree');
  mkdirSync(join(clean, 'src'), { recursive: true });
  writeFileSync(join(clean, 'src/app.ts'), 'x');
  process.env.HC_EVB_TEST_GATE_ROOT = clean;
});
afterEach(() => {
  delete process.env.HC_EVB_TEST_GATE_ROOT;
  rmSync(work, { recursive: true, force: true });
  for (const n of readdirSync(tmpdir())) if (n.startsWith('evf-') && !tempsBefore.includes(n)) rmSync(join(tmpdir(), n), { recursive: true, force: true });
});

const collector = () => {
  const chunks: string[] = [];
  return { write: (s: string) => chunks.push(s), text: () => chunks.join('') };
};
const flowReport = () => ({
  suites: [
    {
      title: 'demo-path-real.spec.ts',
      file: 'demo-path-real.spec.ts',
      specs: [
        {
          title: 'HC-DEMO-001: the demo path works',
          file: 'demo-path-real.spec.ts',
          tests: [{ projectName: 'chromium', status: 'expected', results: [{ status: 'passed', duration: 1200 }] }],
        },
      ],
    },
  ],
});
const uiReport = () => ({
  suites: [
    {
      title: 'ui-gates.spec.ts',
      file: 'ui-gates.spec.ts',
      specs: [
        {
          title: 'HC-UIG-001 noHorizontalScroll fails a 600 px block',
          file: 'ui-gates.spec.ts',
          tests: [{ projectName: 'chromium', status: 'expected', results: [{ status: 'passed', duration: 800 }] }],
        },
      ],
    },
  ],
});

interface Seen {
  fn: RunPlaywright;
  calls: PlaywrightCall[];
  scratch: string[];
  existedDuring: boolean[];
}
function stub(opts: { status?: number; report?: object; throws?: boolean }): Seen {
  const seen: Seen = { calls: [], scratch: [], existedDuring: [], fn: () => ({ status: 0, output: '' }) };
  seen.fn = (call) => {
    seen.calls.push(call);
    const scratch = dirname(dirname(call.env.SQLITE_DATABASE_PATH));
    seen.scratch.push(scratch);
    seen.existedDuring.push(existsSync(join(scratch, 'data', 'vaults')) && existsSync(join(scratch, 'stage')));
    if (opts.throws) throw new Error('playwright could not start');
    writeFileSync(call.env.PLAYWRIGHT_JSON_OUTPUT_FILE, JSON.stringify(opts.report ?? flowReport()));
    return { status: opts.status ?? 0, output: '[WebServer] INFO:     Started server process [4242]\n' };
  };
  return seen;
}

type Which = 'flow' | 'ui';
async function runWhich(which: Which, extra: { env?: Record<string, string | undefined>; ports?: number[]; argv?: string[]; seen?: Seen }) {
  const out = collector();
  const err = collector();
  const base = {
    argv: extra.argv ?? ['--row', 'X1', '--out', join(work, 'bundle-out')],
    env: extra.env ?? { PATH: process.env.PATH ?? '' },
    runPlaywright: (extra.seen ?? stub({ report: which === 'ui' ? uiReport() : flowReport() })).fn,
    ports: extra.ports ?? [],
    stdout: out,
    stderr: err,
  };
  const code = which === 'flow' ? await (await loadFlow()).runFlow(base) : await (await loadUi()).runUi(base);
  return { code, out: out.text(), err: err.text() };
}

describe.each<Which>(['flow', 'ui'])('verify:%s calls the shared runner', (which) => {
  const prefix = `verify:${which}: `;

  it('HC-EVR-025: a failing gate refuses with exit 2 and runs no Playwright', async () => {
    writeFileSync(join(clean, 'zz-planted.db'), 'x');
    const seen = stub({});
    const r = await runWhich(which, { seen });
    expect(r.code).toBe(2);
    expect(r.err.startsWith(`${prefix}refused, the patient-data gate did not pass (`)).toBe(true);
    expect(r.err).toContain('zz-planted.db');
    expect(r.err.endsWith(`). ${GATE_TAIL}\n`)).toBe(true);
    expect(seen.calls).toEqual([]);
    expect(existsSync(join(work, 'bundle-out'))).toBe(false);
  });

  it('HC-EVR-026: a refused variable refuses with exit 2, its own reason, and the gate coming first', async () => {
    const seen = stub({});
    const r = await runWhich(which, { env: { PATH: '/bin', sql_echo: '1', UVICORN_ENV_FILE: '/x' }, seen });
    expect(r.code).toBe(2);
    expect(r.err).toBe(`${prefix}${envText([`  sql_echo: ${WHY_SQL_ECHO}`, `  UVICORN_ENV_FILE: ${WHY_UVICORN}`])}\n`);
    expect(seen.calls).toEqual([]);
    // the gate is checked first: with a planted file as well, the gate text is the one printed
    writeFileSync(join(clean, 'zz-planted.db'), 'x');
    const both = await runWhich(which, { env: { PATH: '/bin', SQL_ECHO: '1' }, seen, argv: ['--row', 'X1', '--out', join(work, 'bundle-out2')] });
    expect(both.err).toContain('the patient-data gate did not pass');
    expect(both.err).not.toContain('SQL_ECHO');
  });

  it('HC-EVR-027: a busy port refuses with exit 2 and the port in the text', async () => {
    const { createServer } = await import('node:net');
    const server = createServer();
    await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
    const port = (server.address() as { port: number }).port;
    try {
      const seen = stub({});
      const r = await runWhich(which, { ports: [port], seen });
      expect(r.code).toBe(2);
      expect(r.err).toBe(`${prefix}${portText(port)}\n`);
      expect(seen.calls).toEqual([]);
    } finally {
      await new Promise((done) => server.close(done));
    }
  });

  it('HC-EVR-028: the environment is checked before the port: a bad variable and a busy port print the variable', async () => {
    const { createServer } = await import('node:net');
    const server = createServer();
    await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
    const port = (server.address() as { port: number }).port;
    try {
      const r = await runWhich(which, { env: { PATH: '/bin', SQL_ECHO: '1' }, ports: [port] });
      expect(r.err).toContain('refused, set in the environment');
      expect(r.err).not.toContain('is in use');
    } finally {
      await new Promise((done) => server.close(done));
    }
  });

  it('HC-EVR-029: the usage error and the existing-folder refusal come before every check, with their own texts', async () => {
    writeFileSync(join(clean, 'zz-planted.db'), 'x'); // a failing gate too: parsing still comes first
    const bad = await runWhich(which, { argv: [], env: { PATH: '/bin', SQL_ECHO: '1' } });
    expect(bad.code).toBe(2);
    expect(bad.err.startsWith(`${prefix}--row is required\n`)).toBe(true);
    const exists = await runWhich(which, { argv: ['--row', 'X1', '--out', work], env: { PATH: '/bin', SQL_ECHO: '1' } });
    expect(exists.code).toBe(2);
    expect(exists.err).toBe(`${prefix}${work} already exists; write the bundle to a new folder.\n`);
  });

  it('HC-EVR-030: the scratch folder exists during the run and is removed after a run that writes the bundle', async () => {
    const seen = stub({ report: which === 'ui' ? uiReport() : flowReport() });
    const r = await runWhich(which, { seen });
    expect(r.code).toBe(0);
    expect(seen.existedDuring).toEqual([true]);
    expect(existsSync(seen.scratch[0])).toBe(false);
    expect(existsSync(join(work, 'bundle-out', 'summary.json'))).toBe(true);
  });

  it('HC-EVR-031: the scratch folder is removed after a non-zero Playwright exit', async () => {
    const seen = stub({ status: 1, report: which === 'ui' ? uiReport() : flowReport() });
    const r = await runWhich(which, { seen });
    expect(r.code).toBe(1);
    expect(seen.existedDuring).toEqual([true]);
    expect(existsSync(seen.scratch[0])).toBe(false);
  });

  it('HC-EVR-032: the scratch folder is removed when Playwright cannot start (exit 3, no bundle)', async () => {
    const seen = stub({ throws: true });
    const r = await runWhich(which, { seen });
    expect(r.code).toBe(3);
    expect(r.err).toContain(`${prefix}could not run Playwright, no bundle written: playwright could not start`);
    expect(seen.existedDuring).toEqual([true]);
    expect(existsSync(seen.scratch[0])).toBe(false);
    expect(existsSync(join(work, 'bundle-out'))).toBe(false);
  });
});

describe('the lists stay where the other runners and tests read them', () => {
  it('HC-EVR-033: flow.mjs re-exports the very lists, ports and probe that runner.mjs checks', async () => {
    const runner = await loadRunner();
    const flow = await loadFlow();
    expect(flow.REFUSED_ENV).toBe(runner.REFUSED_ENV);
    expect(flow.REFUSED_ENV_PREFIXES).toBe(runner.REFUSED_ENV_PREFIXES);
    expect(flow.REFUSED_ENV_WHY).toBe(runner.REFUSED_ENV_WHY);
    expect(flow.DEFAULT_PORTS).toBe(runner.DEFAULT_PORTS);
    expect(flow.isPortInUse).toBe(runner.isPortInUse);
    expect(runner.DEFAULT_PORTS).toEqual([8000, 3000]);
  });
});
