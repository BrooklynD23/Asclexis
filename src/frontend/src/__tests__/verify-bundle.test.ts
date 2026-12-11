// AGU-VERIFY-BUNDLE (HC-EVB-101..118): the evidence-bundle writer and the patient-data gate can refuse.
//
// scripts/verify/*.mjs are plain .mjs files and tsconfig has no allowJs, so they are loaded by path at run time
// (same reason as ui-budget.test.ts). Every bad input is generated here in a temp folder, none is committed.
// writeBundle runs the Python guard (src/backend/tests/test_evidence_bundles.py --check) on the staged bundle
// before it lands, so these tests need python3 (or HC_PYTHON) and no third-party package: the guard imports only
// the standard library and loads redaction.py by path. a test hook points the patient-data gate at a temp tree, so a
// developer's own local data folder cannot fail the tests. That is a test hook (HC_EVB_TEST_GATE_ROOT), not an
// argument: writeBundle ignores it unless VITEST is set and the path is under the OS temp folder.

import { describe, it, expect, beforeEach, afterEach } from 'vitest';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync, existsSync, readdirSync, symlinkSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';

interface Manifest {
  row_id: string;
  git_sha: string;
  mode: string;
  phi_gate: { pass: boolean; hits: string[] };
  synthetic_profiles: string[];
  files: { path: string; size: number; sha256: string }[];
}
interface BundleModule {
  writeBundle: (args: {
    rowId: string;
    sha: string;
    mode: string;
    syntheticProfiles: string[];
    files: { src: string; as: string }[];
    outDir: string;
  }) => Manifest;
  trimLog: (b: Buffer) => Buffer;
  FILE_CAP: number;
  BUNDLE_CAP: number;
  LOG_TAIL: number;
}
interface GateModule {
  phiGate: (root: string) => { pass: boolean; hits: string[]; error?: string };
}

const SCRIPTS = resolve(__dirname, '../../scripts/verify');
const load = async <T,>(name: string): Promise<T> => (await import(/* @vite-ignore */ join(SCRIPTS, name))) as T;

let work: string;
let clean: string; // a source-only tree for the patient-data gate to walk
beforeEach(() => {
  work = mkdtempSync(join(tmpdir(), 'evb-'));
  clean = join(work, 'tree');
  mkdirSync(join(clean, 'src'), { recursive: true });
  writeFileSync(join(clean, 'src/app.ts'), 'x');
  process.env.HC_EVB_TEST_GATE_ROOT = clean;
});
afterEach(() => {
  delete process.env.HC_EVB_TEST_GATE_ROOT;
  rmSync(work, { recursive: true, force: true });
});

function write(name: string, data: Buffer | string): string {
  const p = join(work, name);
  mkdirSync(join(p, '..'), { recursive: true });
  writeFileSync(p, data);
  return p;
}
function args(files: { src: string; as: string }[], over: Record<string, unknown> = {}) {
  return {
    rowId: 'AGU-VERIFY-BUNDLE',
    sha: 'ef8245be',
    mode: 'test',
    syntheticProfiles: ['Playwright E2E Profile'],
    files,
    outDir: join(work, 'out', 'run'),
    ...over,
  };
}
const summaryOf = (names: string[] = ['upload-verify']) =>
  JSON.stringify({
    row_id: 'AGU-VERIFY-BUNDLE',
    mode: 'test',
    git_sha: 'ef8245be',
    results: names.map((name, i) => ({ name, status: 'pass', duration_ms: 100 + i })),
    counts: { passed: names.length, failed: 0, skipped: 0, total: names.length },
  });
const OK_SUMMARY = summaryOf();
const sumFile = () => ({ src: write('sum.json', OK_SUMMARY), as: 'summary.json' });
const landed = () => existsSync(join(work, 'out', 'run'));

describe('AGU-VERIFY-BUNDLE writeBundle', () => {
  it('HC-EVB-101: writes allowed files and a manifest whose sizes and hashes are true', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const manifest = writeBundle(
      args([
        { src: write('s.json', OK_SUMMARY), as: 'summary.json' },
        { src: write('b.log', 'INFO started\n'), as: 'backend.log' },
      ])
    );
    expect(manifest.phi_gate).toEqual({ pass: true, hits: [] });
    expect(manifest.synthetic_profiles).toEqual(['Playwright E2E Profile']);
    expect(manifest.files.map((f) => f.path)).toEqual(['backend.log', 'summary.json']);
    const onDisk = JSON.parse(readFileSync(join(work, 'out/run/manifest.json'), 'utf8')) as Manifest;
    expect(onDisk).toEqual(manifest);
    for (const f of onDisk.files) {
      const data = readFileSync(join(work, 'out/run', f.path));
      expect(data.length).toBe(f.size);
      expect(createHash('sha256').update(data).digest('hex')).toBe(f.sha256);
    }
  });

  it('HC-EVB-102: runs the gate itself, ignores a caller-supplied gate result, and writes nothing on failure', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const files = [{ src: write('s.json', OK_SUMMARY), as: 'summary.json' }];
    mkdirSync(join(clean, 'src/backend/data'), { recursive: true });
    const forged = { gateResult: { pass: true, hits: [] } };
    expect(() => writeBundle(args(files, forged))).toThrow(/patient-data gate did not pass/);
    expect(() => writeBundle(args(files))).toThrow(/src\/backend\/data/);
    writeFileSync(join(clean, 'a.db'), 'x');
    expect(() => writeBundle(args(files))).toThrow(/a\.db/);
    expect(existsSync(join(work, 'out'))).toBe(false);
  });

  it('HC-EVB-103: refuses a profile name that is not a synthetic profile', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const files = [{ src: write('s.json', OK_SUMMARY), as: 'summary.json' }];
    expect(() => writeBundle(args(files, { syntheticProfiles: ['Zebediah Quockerwodger'] }))).toThrow(/not a synthetic profile/);
    expect(() => writeBundle(args(files, { syntheticProfiles: ['Playwright E2E Profile', 'Alice Real'] }))).toThrow(/not a synthetic profile/);
    expect(() => writeBundle(args(files, { syntheticProfiles: [] }))).toThrow(/syntheticProfiles/);
    expect(landed()).toBe(false);
  });

  it('HC-EVB-104: refuses HAR files, traces, other types and any log not named backend.log', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    for (const as of ['run.har', 'trace.zip', 'notes.txt', 'data.json', 'sub/summary.json', 'capture.log', 'sub/backend.log']) {
      expect(() => writeBundle(args([{ src: write('f', 'x'), as }])), as).toThrow(/not allowed in a committed bundle/);
    }
    expect(() => writeBundle(args([{ src: write('m', OK_SUMMARY), as: 'manifest.json' }]))).toThrow(/written by writeBundle/);
  });

  it('HC-EVB-105: refuses a backend.log that is a request/response capture', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    for (const body of [
      '{"log": {"version": "1.2", "entries": []}}\n',
      'INFO captured {"request": {}, "response": {"status": 200}}\n',
      'INFO body {"content": "x"}\n',
    ]) {
      expect(() => writeBundle(args([{ src: write('b.log', body), as: 'backend.log' }])), body).toThrow(/request\/response capture/);
    }
    expect(landed()).toBe(false);
  });

  it('HC-EVB-106: the caps are pinned (the Python guard holds the same numbers; raising either is a weakening)', async () => {
    const { FILE_CAP, BUNDLE_CAP } = await load<BundleModule>('bundle.mjs');
    expect([FILE_CAP, BUNDLE_CAP]).toEqual([300 * 1024, 2 * 1024 * 1024]);
  });

  it('HC-EVB-107: refuses every image, recording, trace and capture with the text-only rule, before anything is written', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    // Bytes do not matter: the type is refused. Playwright screenshots and videos stay CI artifacts (EVIDENCE-TEXT-ONLY).
    const names = ['screenshots/inbox.png', 'a.png', 'a.jpg', 'a.jpeg', 'a.gif', 'a.webp', 'a.svg', 'a.webm', 'a.mp4', 'trace.zip', 'run.har'];
    for (const as of names) {
      const attempt = () => writeBundle(args([sumFile(), { src: write('f', 'not text'), as }]));
      expect(attempt, as).toThrow(/not allowed in a committed bundle/);
      expect(attempt, as).toThrow(/Screenshots and recordings stay CI artifacts \(owner EVIDENCE-TEXT-ONLY, 2026-12-09\)/);
    }
    expect(existsSync(join(work, 'out'))).toBe(false);
  });

  it('HC-EVB-108: trims a log to its last 64 KB at a line start', async () => {
    const { writeBundle, trimLog, LOG_TAIL } = await load<BundleModule>('bundle.mjs');
    const lines = Array.from({ length: 6000 }, (_, i) => `INFO line ${String(i).padStart(5, '0')} padding padding\n`).join('');
    const out = trimLog(Buffer.from(lines)).toString('utf8');
    expect(out.startsWith('[trimmed to the last 64 KB]\n')).toBe(true);
    expect(out.length).toBeLessThanOrEqual(LOG_TAIL + 40);
    expect(out.endsWith('line 05999 padding padding\n')).toBe(true);
    expect(out.split('\n')[1]).toMatch(/^INFO line \d{5} padding padding$/);
    const manifest = writeBundle(args([sumFile(), { src: write('big.log', lines), as: 'backend.log' }]));
    expect(manifest.files[0].size).toBeLessThan(lines.length);
  });

  it('HC-EVB-109: refuses unsafe names, duplicate names, invalid JSON, bad sha and an existing folder', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const ok = write('s.json', OK_SUMMARY);
    for (const as of ['../x.log', '/abs.log', 'a\\b.log', 'a/../b.log']) {
      expect(() => writeBundle(args([{ src: ok, as }])), as).toThrow(/unsafe file name/);
    }
    expect(() => writeBundle(args([{ src: ok, as: 'summary.json' }, { src: ok, as: 'summary.json' }]))).toThrow(/listed twice/);
    expect(() => writeBundle(args([{ src: write('bad.json', '{nope'), as: 'summary.json' }]))).toThrow();
    expect(() => writeBundle(args([{ src: ok, as: 'summary.json' }], { sha: 'HEAD' }))).toThrow(/sha/);
    writeBundle(args([{ src: ok, as: 'summary.json' }]));
    expect(() => writeBundle(args([{ src: ok, as: 'summary.json' }]))).toThrow(/already exists/);
    expect(readdirSync(join(work, 'out'))).toEqual(['run']);
  });

  it('HC-EVB-110: refuses a symlinked source file', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const real = write('real.log', 'INFO ok\n');
    const link = join(work, 'link.log');
    symlinkSync(real, link);
    expect(() => writeBundle(args([{ src: link, as: 'backend.log' }]))).toThrow(/symlink/);
    expect(landed()).toBe(false);
  });

  it('HC-EVB-111: runs the Python guard on the staged bundle and never lands a bundle it refuses', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const before = readdirSync(tmpdir()).filter((n) => n.startsWith('evb-stage-'));
    const bad = summaryOf(['Patient: Zebediah Quockerwodger', 'DOB: 03/14/1961']);
    let message = '';
    try {
      writeBundle(args([{ src: write('s.json', bad), as: 'summary.json' }]));
    } catch (err) {
      message = (err as Error).message;
    }
    expect(message).toMatch(/evidence guard refused/);
    expect(message).toMatch(/person-shaped value outside the synthetic allowlist/);
    expect(message).not.toMatch(/Zebediah|Quockerwodger/);
    expect(landed()).toBe(false);
    expect(existsSync(join(work, 'out'))).toBe(false);
    const leftovers = readdirSync(tmpdir()).filter((n) => n.startsWith('evb-stage-'));
    expect(leftovers).toEqual(before); // the staged copy is deleted, not moved
  });

  it('HC-EVB-112: fails closed when python is not available', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const saved = process.env.HC_PYTHON;
    process.env.HC_PYTHON = join(work, 'no-such-python');
    try {
      expect(() => writeBundle(args([{ src: write('s.json', OK_SUMMARY), as: 'summary.json' }]))).toThrow(/evidence guard could not run/);
    } finally {
      if (saved === undefined) delete process.env.HC_PYTHON;
      else process.env.HC_PYTHON = saved;
    }
    expect(landed()).toBe(false);
  });

  it('HC-EVB-115: refuses an empty file list with a clear message', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    expect(() => writeBundle(args([]))).toThrow(/no files: a bundle needs at least a summary\.json/);
    expect(() => writeBundle(args([{ src: write('b.log', 'INFO x\n'), as: 'backend.log' }]))).toThrow(/summary\.json is required/);
    expect(landed()).toBe(false);
  });

  it('HC-EVB-116: a caller cannot redirect the gate: repoRoot is ignored, and so is the hook outside a test run', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const dirty = join(work, 'dirty');
    mkdirSync(dirty);
    writeFileSync(join(dirty, 'zz-planted.db'), 'x');
    const files = [{ src: write('s.json', OK_SUMMARY), as: 'summary.json' }];
    // a dirty repoRoot argument changes nothing: the gate still walks the hook tree (clean), so this succeeds
    expect(() => writeBundle(args(files, { repoRoot: dirty }))).not.toThrow();
    rmSync(join(work, 'out'), { recursive: true });
    // outside a test run the hook is not honoured: the gate walks the real repository, never the planted tree
    process.env.HC_EVB_TEST_GATE_ROOT = dirty;
    const vitest = process.env.VITEST;
    delete process.env.VITEST;
    let message = '';
    try {
      writeBundle(args(files));
    } catch (err) {
      message = (err as Error).message;
    } finally {
      process.env.VITEST = vitest;
    }
    expect(message).not.toContain('zz-planted.db');

    // and the hook needs a vitest worker too: VITEST alone (set by a caller's own environment) is not enough
    process.env.HC_EVB_TEST_GATE_ROOT = dirty;
    const worker = process.env.VITEST_WORKER_ID;
    expect(worker, 'vitest sets a worker id in every test worker').toBeDefined();
    delete process.env.VITEST_WORKER_ID;
    message = '';
    try {
      writeBundle(args(files));
    } catch (err) {
      message = (err as Error).message;
    } finally {
      process.env.VITEST_WORKER_ID = worker;
    }
    expect(message).not.toContain('zz-planted.db');
  });

  it('HC-EVB-117: refuses a backend.log line that is not a backend log line', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const summary = write('s.json', OK_SUMMARY);
    const attempt = (body: string) => () =>
      writeBundle(args([{ src: summary, as: 'summary.json' }, { src: write('b.log', body), as: 'backend.log' }], { outDir: join(work, 'out', `r${Math.random()}`) }));
    for (const body of [
      'INFO GET /api/profile 200\n{"full_name": "Zebediah Quockerwodger", "ssn": "123-45-6789"}\n',
      '[{"a": 1}]\n',
      'INFO a\n\nINFO after a blank line\n',
      'no level word first\n',
      'INFO name={"k": 1}\n',
      '  File "x.py", line 3, in f\n',
    ]) {
      expect(attempt(body), body).toThrow(/is not a backend log line|request\/response capture/);
    }
    const real =
      '[trimmed to the last 64 KB]\n' +
      'INFO:     127.0.0.1:50000 - "GET /api/v1/profiles/ HTTP/1.1" 200 OK\n' +
      'INFO  [alembic.runtime.migration] Context impl SQLiteImpl.\n' +
      'WARNI [alembic.runtime.migration] Will assume non-transactional DDL.\n' +
      'INFO:core.auth:session started\n' +
      '2026-12-08T10:00:00.123Z ERROR job failed\n';
    expect(attempt(real)).not.toThrow();
  });

  it('HC-EVB-119: refuses a base64 blob or an over-long line in backend.log, and still takes ordinary log lines', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const summary = write('s.json', OK_SUMMARY);
    let n = 0;
    const attempt = (body: string) => () =>
      writeBundle(args([{ src: summary, as: 'summary.json' }, { src: write('b.log', body), as: 'backend.log' }], { outDir: join(work, 'out', `r${n++}`) }));
    const blob = Buffer.from('\x89PNG\r\n\x1a\n'.repeat(400), 'latin1').toString('base64');
    expect(blob.length).toBeGreaterThan(1000);
    for (const body of [
      `INFO ${blob}\n`,
      `INFO ${'AbCd'.repeat(60)}\n`, // a base64 run alone, line well under the cap
      `INFO ${'word '.repeat(210)}\n`, // over the line cap alone
      `INFO data:image/png;base64,${'A'.repeat(200)}\n`,
      `INFO ${'a'.repeat(100)}${'-'.repeat(100)}\n`, // url-safe characters count
    ]) {
      expect(attempt(body), body.slice(0, 30)).toThrow(/line 1 is not a backend log line/);
    }
    const spaced = `INFO ${'word '.repeat(300)}`;
    expect(attempt(`${spaced.slice(0, 1001)}\n`)).toThrow(/is not a backend log line/);
    expect(attempt(`${spaced.slice(0, 1000)}\n`)).not.toThrow();
    expect(attempt(`INFO ${'a'.repeat(199)} tail\n`)).not.toThrow();
    expect(attempt(`INFO ${'a'.repeat(200)}\n`)).toThrow(/is not a backend log line/);
    expect(
      attempt(
        'INFO:     127.0.0.1:50000 - "GET /api/v1/observations/?profile_id=1&analyte=Glucose&from=2026-01-01 HTTP/1.1" 200 OK\n' +
          'INFO  [alembic.runtime.migration] Running upgrade 0001_initial -> 0002_add_feedback, add feedback tables\n'
      )
    ).not.toThrow();
  });

  it('HC-EVB-120: rowId and mode must be plain ids, as in summary.json', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const files = [sumFile()];
    for (const rowId of ['Margaret Okonkwo seen at clinic', 'agu-verify-bundle', '', 'X'.repeat(65)]) {
      expect(() => writeBundle(args(files, { rowId })), rowId).toThrow(/rowId must be a row id/);
    }
    for (const mode of ['free text about a patient', 'Upper', '', 'x'.repeat(33)]) {
      expect(() => writeBundle(args(files, { mode })), mode).toThrow(/mode must be a short lowercase word/);
    }
    expect(landed()).toBe(false);
    expect(() => writeBundle(args(files, { rowId: 'AGU-VERIFY-BUNDLE', mode: 'test-1_a' }))).not.toThrow();
  });

  it('HC-EVB-118: summary.json follows the fixed schema, and a HAR saved as summary.json is refused', async () => {
    const { writeBundle } = await load<BundleModule>('bundle.mjs');
    const ok = JSON.parse(OK_SUMMARY) as Record<string, unknown>;
    const attempt = (doc: unknown, over: Record<string, unknown> = {}) =>
      writeBundle(args([{ src: write('s.json', typeof doc === 'string' ? doc : JSON.stringify(doc)), as: 'summary.json' }], over));
    const har = { log: { version: '1.2', entries: [{ request: {}, response: { status: 200, content: { text: '{}' } } }] } };
    expect(() => attempt(har)).toThrow(/request\/response capture/);
    expect(() => attempt({ ...ok, note: 'x' })).toThrow(/unknown top-level key 'note'/);
    expect(() => attempt({ row_id: ok.row_id })).toThrow(/missing top-level key/);
    const results = ok.results as Record<string, unknown>[];
    expect(() => attempt({ ...ok, results: [{ ...results[0], body: 'x' }] })).toThrow(/results\[0\] has unknown key 'body'/);
    expect(() => attempt({ ...ok, results: [{ ...results[0], status: 'Patient: x' }] })).toThrow(/results\[0\]\.status/);
    expect(() => attempt({ ...ok, results: [{ ...results[0], duration_ms: '12' }] })).toThrow(/results\[0\]\.duration_ms/);
    expect(() => attempt({ ...ok, results: [{ ...results[0], name: 'x": {"y' }] })).toThrow(/results\[0\]\.name/);
    expect(() => attempt({ ...ok, results: [{ ...results[0], name: 'Margaret Okonkwo 123456789' }] })).toThrow(/results\[0\]\.name/);
    expect(() => attempt({ ...ok, results: [{ ...results[0], name: 'step 12345 of 99999' }] }, { outDir: join(work, 'ok', 'run') }), 'five digits are fine').not.toThrow();
    expect(() => attempt({ ...ok, counts: { ssn: 1 } })).toThrow(/counts has unknown key 'ssn'/);
    expect(() => attempt({ ...ok, git_sha: 'HEAD' })).toThrow(/git_sha/);
    const many = { ...ok, results: Array.from({ length: 400 }, () => ({ name: 'a', status: 'pass', duration_ms: 1 })) };
    expect(() => attempt(many)).toThrow(/16384-byte summary cap/);
    expect(landed()).toBe(false);
  });
});

describe('AGU-VERIFY-BUNDLE phiGate', () => {
  it('HC-EVB-113: passes a clean tree and ignores only .git and the SQLCipher fixtures', async () => {
    const { phiGate } = await load<GateModule>('phi-gate.mjs');
    write('src/app.ts', 'x');
    write('.git/objects/a.db', 'x');
    write('src/backend/tests/fixtures/sqlcipher/vault.db', 'x');
    expect(phiGate(work)).toEqual({ pass: true, hits: [] });
    // node_modules is NOT skipped: the shell gate in the harness page walks it, and parity is the point.
    write('node_modules/pkg/data/x.db', 'x');
    expect(phiGate(work)).toEqual({ pass: false, hits: ['node_modules/pkg/data/x.db'] });
  });

  it('HC-EVB-114: fails on a data folder, src/backend/data, *.db, *.db-wal, *.db-shm and .env', async () => {
    const { phiGate } = await load<GateModule>('phi-gate.mjs');
    write('data/keep', 'x');
    write('src/backend/data/keep', 'x');
    write('a.db', 'x');
    write('deep/er/b.db-wal', 'x');
    write('deep/c.db-shm', 'x');
    write('src/.env', 'x');
    const result = phiGate(work);
    expect(result.pass).toBe(false);
    expect(result.hits).toEqual(['a.db', 'data', 'deep/c.db-shm', 'deep/er/b.db-wal', 'src/.env', 'src/backend/data']);
  });
});
