/**
 * AGU-E2E-FLAKY-NOTE: the Playwright reporter that annotates tests which only
 * passed on a CI retry. Retries stay at 2; this makes the hidden flake visible.
 */
import { describe, it, expect, vi, afterEach } from 'vitest';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import FlakyAnnotateReporter, {
  collectFlaky,
  escapeData,
  escapeProperty,
  findRepoRoot,
  flakyLines,
  type FlakyTestLike,
} from '../../e2e/support/flaky-annotate';

type Attempt = { status: string; retry: number };
type Outcome = ReturnType<FlakyTestLike['outcome']>;

function fakeTest(
  attempts: Attempt[],
  outcome: Outcome,
  overrides: Partial<FlakyTestLike> = {},
): FlakyTestLike {
  return {
    outcome: () => outcome,
    title: 'opens the vault',
    location: { file: '/repo/src/frontend/e2e/vault.spec.ts', line: 42 },
    titlePath: () => ['', 'chromium', 'vault.spec.ts', 'Vault', 'opens the vault'],
    results: attempts.map((a) => ({ status: a.status, retry: a.retry })),
    parent: { project: () => ({ name: 'chromium' }) },
    ...overrides,
  };
}

const opts = { repoRoot: '/repo' };

describe('flaky-annotate reporter logic', () => {
  it('HC-FLK-001 prints exactly one GitHub warning for a test that passed only on retry', () => {
    const flaky = fakeTest([
      { status: 'failed', retry: 0 },
      { status: 'passed', retry: 1 },
    ], 'flaky');
    const lines = flakyLines([flaky], { ...opts, ci: true });
    expect(lines).toEqual([
      '::warning file=src/frontend/e2e/vault.spec.ts,line=42,title=Passed only on retry::chromium > Vault > opens the vault passed only on retry 1',
    ]);
  });

  it('HC-FLK-002 prints nothing for a first-try pass', () => {
    const clean = fakeTest([{ status: 'passed', retry: 0 }], 'expected');
    expect(collectFlaky(clean)).toBeNull();
    expect(flakyLines([clean], { ...opts, ci: true })).toEqual([]);
    expect(flakyLines([clean], { ...opts, ci: false })).toEqual([]);
  });

  it('HC-FLK-003 prints nothing for a test that still failed after its retries', () => {
    const failed = fakeTest([
      { status: 'failed', retry: 0 },
      { status: 'failed', retry: 1 },
      { status: 'failed', retry: 2 },
    ], 'unexpected');
    expect(collectFlaky(failed)).toBeNull();
    expect(flakyLines([failed], { ...opts, ci: true })).toEqual([]);
  });

  it('HC-FLK-004 reports only the flaky test out of a mixed run, with the last retry number', () => {
    const clean = fakeTest([{ status: 'passed', retry: 0 }], 'expected');
    const flaky = fakeTest(
      [
        { status: 'timedOut', retry: 0 },
        { status: 'failed', retry: 1 },
        { status: 'passed', retry: 2 },
      ],
      'flaky',
      { location: { file: '/repo/src/frontend/e2e/b.spec.ts', line: 7 } },
    );
    const failed = fakeTest([{ status: 'failed', retry: 0 }], 'unexpected');
    const lines = flakyLines([clean, flaky, failed], { ...opts, ci: true });
    expect(lines).toHaveLength(1);
    expect(lines[0]).toContain('file=src/frontend/e2e/b.spec.ts,line=7');
    expect(lines[0]).toContain('passed only on retry 2');
  });

  it('HC-FLK-005 escapes %, CR, LF in the message and also comma and colon in properties', () => {
    expect(escapeData('100%\r\nok: a,b')).toBe('100%25%0D%0Aok: a,b');
    expect(escapeProperty('a,b:c%d\re\nf')).toBe('a%2Cb%3Ac%25d%0De%0Af');

    const flaky = fakeTest(
      [
        { status: 'failed', retry: 0 },
        { status: 'passed', retry: 1 },
      ],
      'flaky',
      {
        title: 'saves 100%, then: ok',
        location: { file: '/repo/src/frontend/e2e/we,ird:name.spec.ts', line: 3 },
        titlePath: () => ['', 'chromium', 'we,ird:name.spec.ts', 'saves 100%, then: ok'],
      },
    );
    const [line] = flakyLines([flaky], { ...opts, ci: true });
    expect(line).toBe(
      '::warning file=src/frontend/e2e/we%2Cird%3Aname.spec.ts,line=3,title=Passed only on retry::chromium > saves 100%25, then: ok passed only on retry 1',
    );
  });

  it('HC-FLK-006 uses a plain [flaky] line outside CI', () => {
    const flaky = fakeTest([
      { status: 'failed', retry: 0 },
      { status: 'passed', retry: 1 },
    ], 'flaky');
    expect(flakyLines([flaky], { ...opts, ci: false })).toEqual([
      '[flaky] src/frontend/e2e/vault.spec.ts:42 chromium > Vault > opens the vault passed only on retry 1',
    ]);
  });

  it('HC-FLK-007 does not annotate serial-group reruns (passed then passed, skipped then passed)', () => {
    // Serial mode retries the whole group, so an earlier test can pass again on retry 1.
    const rerun = fakeTest(
      [
        { status: 'passed', retry: 0 },
        { status: 'passed', retry: 1 },
      ],
      'expected',
    );
    const skippedThenPassed = fakeTest(
      [
        { status: 'skipped', retry: 0 },
        { status: 'passed', retry: 1 },
      ],
      'expected',
    );
    expect(collectFlaky(rerun)).toBeNull();
    expect(collectFlaky(skippedThenPassed)).toBeNull();
    expect(flakyLines([rerun, skippedThenPassed], { ...opts, ci: true })).toEqual([]);
  });

  it('HC-FLK-008 annotates a real flaky test (failed then passed) exactly once', () => {
    const flaky = fakeTest(
      [
        { status: 'failed', retry: 0 },
        { status: 'passed', retry: 1 },
      ],
      'flaky',
    );
    expect(flakyLines([flaky], { ...opts, ci: true })).toHaveLength(1);
  });
});

describe('FlakyAnnotateReporter', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
  });

  it('HC-FLK-009 does not claim stdio, so Playwright still adds its dot/line reporter', () => {
    expect(new FlakyAnnotateReporter().printsToStdio()).toBe(false);
  });

  it('HC-FLK-010 findRepoRoot walks up from the config root to the directory holding .git', () => {
    const root = fs.mkdtempSync(path.join(os.tmpdir(), 'flk-'));
    try {
      fs.writeFileSync(path.join(root, '.git'), 'gitdir: elsewhere');
      const deep = path.join(root, 'src', 'frontend', 'e2e');
      fs.mkdirSync(deep, { recursive: true });
      expect(findRepoRoot(deep)).toBe(root);
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });

  it('HC-FLK-011 prints the annotation from onEnd using config.rootDir', () => {
    vi.stubEnv('CI', 'true');
    vi.stubEnv('GITHUB_WORKSPACE', '');
    const root = fs.mkdtempSync(path.join(os.tmpdir(), 'flk-'));
    try {
      fs.writeFileSync(path.join(root, '.git'), 'gitdir: elsewhere');
      const e2e = path.join(root, 'src', 'frontend', 'e2e');
      fs.mkdirSync(e2e, { recursive: true });
      const log = vi.spyOn(console, 'log').mockImplementation(() => {});
      const reporter = new FlakyAnnotateReporter();
      reporter.onBegin({ rootDir: e2e } as never);
      const flaky = fakeTest(
        [
          { status: 'failed', retry: 0 },
          { status: 'passed', retry: 1 },
        ],
        'flaky',
        { location: { file: path.join(e2e, 'vault.spec.ts'), line: 42 } },
      );
      reporter.onTestEnd({ ...flaky, id: 't1' } as never);
      reporter.onEnd({ status: 'passed' } as never);
      expect(log).toHaveBeenCalledTimes(1);
      expect(String(log.mock.calls[0][0])).toContain('file=src/frontend/e2e/vault.spec.ts,line=42');
    } finally {
      fs.rmSync(root, { recursive: true, force: true });
    }
  });

  it('HC-FLK-012 onEnd never throws: a broken test object logs one line and the run is unaffected', () => {
    const log = vi.spyOn(console, 'log').mockImplementation(() => {});
    const reporter = new FlakyAnnotateReporter();
    const broken = {
      id: 'bad',
      outcome: () => {
        throw new Error('boom');
      },
    };
    reporter.onTestEnd(broken as never);
    expect(() => reporter.onEnd({ status: 'passed' } as never)).not.toThrow();
    expect(log).toHaveBeenCalledTimes(1);
    expect(String(log.mock.calls[0][0])).toContain('flaky-annotate');
  });
});
