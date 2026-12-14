// HC-FEG-001: ESLint guardrails for agent-written code. The Node API runs the real eslint.config.js.
import { describe, it, expect, vi } from 'vitest';
import { ESLint } from 'eslint';
import { spawnSync } from 'child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { fileURLToPath } from 'url';
import { dirname, relative, resolve } from 'path';

const frontendRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const RULE_ID = 'no-restricted-syntax';
const PLANTED = `import type { Page } from '@playwright/test';
export async function planted(page: Page) {
  await page.waitForTimeout(500);
}
`;

function makeEslint() {
  return new ESLint({ cwd: frontendRoot });
}

// ESLint 9.39 reads eslint-suppressions.json only in the CLI, not in the Node API, so the tree run goes through the CLI.
function lintTreeWithCli(extraArgs: string[], target = 'e2e', filter = waitBanMessages) {
  const run = spawnSync(
    process.execPath,
    [resolve(frontendRoot, 'node_modules/eslint/bin/eslint.js'), target, '--format', 'json', ...extraArgs],
    { cwd: frontendRoot, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 },
  );
  const results = JSON.parse(run.stdout) as ESLint.LintResult[];
  const files = results.filter((r) => filter([r]).length > 0).map((r) => r.filePath);
  return { status: run.status, hits: filter(results), files };
}

function waitBanMessages(results: ESLint.LintResult[]) {
  return results.flatMap((r) => r.messages).filter((m) => m.ruleId === RULE_ID && /waitForTimeout/.test(m.message));
}

function gateWindowMessages(results: ESLint.LintResult[]) {
  return results.flatMap((r) => r.messages).filter((m) => m.ruleId === RULE_ID && /gateWindow/.test(m.message));
}

describe('HC-FEG-001 e2e waitForTimeout ban', () => {
  it('HC-FEG-001a: a planted spec with page.waitForTimeout is rejected with the agent text', async () => {
    const results = await makeEslint().lintText(PLANTED, { filePath: 'e2e/planted.spec.ts' });
    const hits = waitBanMessages(results);
    expect(hits).toHaveLength(1);
    expect(hits[0].message).toContain('Why banned');
    expect(hits[0].message).toContain('Fix');
    expect(hits[0].severity).toBe(2);
  });

  it('HC-FEG-001b: any .waitForTimeout member call is rejected, not only page.', async () => {
    const src = `export async function f(frame: { waitForTimeout(n: number): Promise<void> }) {\n  await frame.waitForTimeout(10);\n}\n`;
    const results = await makeEslint().lintText(src, { filePath: 'e2e/planted-frame.spec.ts' });
    expect(waitBanMessages(results)).toHaveLength(1);
  });

  it('HC-FEG-001c: the timing-gate support file is exempt', async () => {
    const results = await makeEslint().lintText(PLANTED, { filePath: 'e2e/support/gates.ts' });
    expect(waitBanMessages(results)).toHaveLength(0);
  });

  it('HC-FEG-001f: a non-spec e2e helper is covered too, so a sleep cannot hide in a new support file', async () => {
    const results = await makeEslint().lintText(PLANTED, { filePath: 'e2e/support/sleep.ts' });
    const hits = waitBanMessages(results);
    expect(hits).toHaveLength(1);
    expect(hits[0].message).toContain('in e2e code');
  });

  it('HC-FEG-001g: an inline eslint-disable cannot switch the ban off', async () => {
    const src = `import type { Page } from '@playwright/test';
export async function planted(page: Page) {
  // eslint-disable-next-line no-restricted-syntax
  await page.waitForTimeout(500);
}
`;
    const results = await makeEslint().lintText(src, { filePath: 'e2e/planted-disabled.spec.ts' });
    expect(waitBanMessages(results)).toHaveLength(1);
  });

  it('HC-FEG-001d: the real e2e folder has no unsuppressed hit and the suppressions file has no stale entry', () => {
    const { status, hits } = lintTreeWithCli([]);
    expect(hits).toEqual([]);
    expect(status).toBe(0);
  }, 120000);

  it('HC-FEG-001e: a planted waitForTimeout spec on disk in e2e fails the real CLI with suppressions bypassed', () => {
    // The real e2e folder has no site left, so the ban is proven on a spec planted inside the e2e tree on disk.
    const plantedDir = mkdtempSync(resolve(frontendRoot, 'e2e', 'feg-001e-'));
    const dir = mkdtempSync(resolve(tmpdir(), 'eslint-supp-'));
    try {
      const planted = resolve(plantedDir, 'planted.spec.ts');
      writeFileSync(planted, PLANTED);
      const empty = resolve(dir, 'empty.json');
      writeFileSync(empty, '{}');
      const target = relative(frontendRoot, planted);
      const { status, hits, files } = lintTreeWithCli(['--suppressions-location', empty], target);
      expect(hits).toHaveLength(1);
      expect(hits[0].message).toContain('Why banned');
      expect(files).toEqual([planted]);
      expect(status).not.toBe(0);
    } finally {
      rmSync(plantedDir, { recursive: true, force: true });
      rmSync(dir, { recursive: true, force: true });
    }
  }, 120000);
});

// HC-FEG-004 (GATEWINDOW-GUARD): gateWindow takes only a window name written as a string literal, and only as a direct call.
const GATE_IMPORT = `import { gateWindow } from './support/gates';`;
function gateSpec(body: string, importLine = GATE_IMPORT) {
  return `import type { Page } from '@playwright/test';
${importLine}
export async function f(page: Page) {
${body}
}
`;
}

async function gateHits(code: string, filePath = 'e2e/planted.spec.ts') {
  return gateWindowMessages(await makeEslint().lintText(code, { filePath }));
}

describe('HC-FEG-004 gateWindow takes only a literal window name', () => {
  it('HC-FEG-004a: a cast number is rejected with the agent text', async () => {
    const hits = await gateHits(gateSpec(`  await gateWindow(page, 500 as never);`));
    expect(hits).toHaveLength(1);
    expect(hits[0].severity).toBe(2);
    expect(hits[0].message).toContain('gateWindow');
    expect(hits[0].message).toContain('Why banned');
    expect(hits[0].message).toContain('Fix');
    expect(hits[0].message).toContain('Do not add an eslint-disable or a suppression');
    expect(hits[0].message).not.toContain('waitForTimeout');
  });

  it.each([
    ['an angle-bracket cast', `  await gateWindow(page, <never>500);`],
    ['a double cast', `  await gateWindow(page, 500 as unknown as 'probeScrollSettle');`],
    ['an any cast', `  await gateWindow(page, 500 as any);`],
    ['a variable', `  const w = 500 as never;\n  await gateWindow(page, w);`],
    ['a number', `  await gateWindow(page, 500);`],
    ['a template literal', '  await gateWindow(page, `probeScrollSettle`);'],
    ['a spread', `  await gateWindow(...([page, 500] as never as [Page, 'probeScrollSettle']));`],
  ])('HC-FEG-004b: %s as the window argument is rejected', async (_name, body) => {
    expect(await gateHits(gateSpec(body))).toHaveLength(1);
  });

  it.each([
    ['a cast of the function', `  await (gateWindow as unknown as (p: Page, n: number) => Promise<void>)(page, 500);`, GATE_IMPORT],
    ['.call', `  await gateWindow.call(undefined, page, 500 as never);`, GATE_IMPORT],
    ['an alias', `  const gw = gateWindow;\n  await gw(page, 'probeScrollSettle');`, GATE_IMPORT],
    ['a namespace import', `  await gates.gateWindow(page, 500 as never);`, `import * as gates from './support/gates';`],
  ])('HC-FEG-004c: %s is rejected', async (_name, body, importLine) => {
    expect((await gateHits(gateSpec(body, importLine))).length).toBeGreaterThanOrEqual(1);
  });

  it('HC-FEG-004d: an aliased import is rejected', async () => {
    const code = gateSpec(`  await gw(page, 500 as never);`, `import { gateWindow as gw } from './support/gates';`);
    expect(await gateHits(code)).toHaveLength(1);
  });

  it('HC-FEG-004e: a literal window name is clean, and the gates.ts file itself is exempt', async () => {
    for (const name of ['probeScrollSettle', 'bareTimerSample']) {
      const results = await makeEslint().lintText(gateSpec(`  await gateWindow(page, '${name}');`), { filePath: 'e2e/planted.spec.ts' });
      expect(results.flatMap((r) => r.messages)).toEqual([]);
    }
    expect(await gateHits(gateSpec(`  await gateWindow(page, 500 as never);`), 'e2e/support/gates.ts')).toHaveLength(0);
  });

  it('HC-FEG-004f: an inline eslint-disable cannot switch the guard off', async () => {
    const code = gateSpec(`  // eslint-disable-next-line no-restricted-syntax\n  await gateWindow(page, 500 as never);`);
    expect(await gateHits(code)).toHaveLength(1);
  });

  it('HC-FEG-004g: with suppressions bypassed the real e2e tree has no gateWindow hit, and both callers are linted', async () => {
    const dir = mkdtempSync(resolve(tmpdir(), 'eslint-supp-'));
    try {
      const empty = resolve(dir, 'empty.json');
      writeFileSync(empty, '{}');
      const { status, hits } = lintTreeWithCli(['--suppressions-location', empty], 'e2e', gateWindowMessages);
      expect(hits).toEqual([]);
      expect(status).toBe(0);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
    // The Node API does not read eslint-suppressions.json, so its per-file results show the callers were linted and clean.
    const results = await makeEslint().lintFiles(['e2e']);
    const linted = results.map((r) => r.filePath);
    for (const caller of ['ui-results.spec.ts', 'ui-settings.spec.ts']) {
      expect(linted).toContain(resolve(frontendRoot, 'e2e', caller));
    }
    expect(gateWindowMessages(results)).toEqual([]);
  }, 120000);

  it('HC-FEG-004h: at runtime gateWindow refuses anything that is not a name in its table', async () => {
    const { gateWindow } = await import('../../e2e/support/gates');
    const waitForTimeout = vi.fn().mockResolvedValue(undefined);
    const fake = { waitForTimeout } as unknown as Parameters<typeof gateWindow>[0];
    await expect(gateWindow(fake, 500 as never)).rejects.toThrow(/window name/);
    await expect(gateWindow(fake, 'toString' as never)).rejects.toThrow(/window name/);
    expect(waitForTimeout).not.toHaveBeenCalled();
    await gateWindow(fake, 'probeScrollSettle');
    expect(waitForTimeout).toHaveBeenCalledTimes(1);
    expect(waitForTimeout.mock.calls[0][0]).toBeGreaterThan(0);
  });
});

// HC-FEG-002 (AGU-FE-ANY-DEPS): no-explicit-any and react-hooks/exhaustive-deps are errors, not warnings.
const ANY_RULE = '@typescript-eslint/no-explicit-any';
const DEPS_RULE = 'react-hooks/exhaustive-deps';
const PLANTED_ANY = `export function planted(value: any): string {\n  return String(value);\n}\n`;
const PLANTED_DEPS = `import { useEffect, useState } from 'react';
export function usePlanted(id: string) {
  const [seen, setSeen] = useState('');
  useEffect(() => {
    setSeen(id);
  }, []);
  return seen;
}
`;

async function ruleHits(code: string, filePath: string, ruleId: string) {
  const results = await makeEslint().lintText(code, { filePath });
  return results.flatMap((r) => r.messages).filter((m) => m.ruleId === ruleId);
}

function lintWholeTreeWithCli(extraArgs: string[]) {
  const run = spawnSync(
    process.execPath,
    [resolve(frontendRoot, 'node_modules/eslint/bin/eslint.js'), '.', '--format', 'json', ...extraArgs],
    { cwd: frontendRoot, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024 },
  );
  const results = JSON.parse(run.stdout) as ESLint.LintResult[];
  const hits = results.flatMap((r) =>
    r.messages
      .filter((m) => m.ruleId === ANY_RULE || m.ruleId === DEPS_RULE)
      .map((m) => `${r.filePath.slice(frontendRoot.length + 1).replace(/\\/g, '/')}|${m.ruleId}|${m.severity}`),
  );
  return { status: run.status, hits: hits.sort(), fileCount: results.length };
}

describe('HC-FEG-002 no-explicit-any and exhaustive-deps are errors', () => {
  it.each(['src/planted.ts', 'src/__tests__/planted.test.ts', 'e2e/planted.spec.ts'])(
    'HC-FEG-002a: a planted any in %s is an error',
    async (filePath) => {
      const hits = await ruleHits(PLANTED_ANY, filePath, ANY_RULE);
      expect(hits).toHaveLength(1);
      expect(hits[0].severity).toBe(2);
    },
  );

  it.each(['src/hooks/usePlanted.ts', 'src/pages/Planted.tsx'])(
    'HC-FEG-002b: a planted effect with a missing dependency in %s is an error',
    async (filePath) => {
      const hits = await ruleHits(PLANTED_DEPS, filePath, DEPS_RULE);
      expect(hits).toHaveLength(1);
      expect(hits[0].message).toContain("'id'");
      expect(hits[0].severity).toBe(2);
    },
  );

  it('HC-FEG-002c: useEffect itself is not banned (a complete dependency list is clean)', async () => {
    const results = await makeEslint().lintText(PLANTED_DEPS.replace('}, []);', '}, [id]);'), {
      filePath: 'src/hooks/usePlanted.ts',
    });
    expect(results.flatMap((r) => r.messages)).toEqual([]);
  });

  it('HC-FEG-002d: the real tree has no hit on either rule and eslint exits 0', () => {
    const { status, hits, fileCount } = lintWholeTreeWithCli([]);
    expect(fileCount).toBeGreaterThan(100);
    expect(hits).toEqual([]);
    expect(status).toBe(0);
  }, 180000);

  // The inline disables that exist today are the whole baseline. It may shrink; a new one fails here.
  it('HC-FEG-002e: with inline disables ignored, only the three known sites are hit, each as an error', () => {
    const { hits } = lintWholeTreeWithCli(['--no-inline-config']);
    expect(hits).toEqual([
      `src/__tests__/support/secretRetention.ts|${ANY_RULE}|2`,
      `src/__tests__/support/secretRetention.ts|${ANY_RULE}|2`,
      `src/pages/PinboardsPage.tsx|${DEPS_RULE}|2`,
    ]);
  }, 180000);
});

// HC-FEG-003 (AGU-FE-TIMER-BAN): raw setTimeout/setInterval are banned in product src outside src/hooks and tests.
const TIMER_BAN_TEXT = /Raw setTimeout\/setInterval in a component/;
// The 13 sites plan BATCH-1208C §J sanctions for eslint-suppressions.json (owner AGENTIC-UP-Q4). Reason: they predate
// the ban; AGU-FE-TIMER-MIGRATE moves 10 of them to the hooks. A count may shrink; a new file or a higher count fails.
const TIMER_BASELINE: Record<string, number> = {
  'src/components/layout/CommandPalette.tsx': 2,
  'src/components/medication-coach/BadgeToast.tsx': 1,
  'src/components/medication-coach/DoseLoggingModal.tsx': 1,
  'src/components/profile/RecoveryCodeCard.tsx': 1,
  'src/pages/AboutPage.tsx': 1,
  'src/pages/DocumentInbox.tsx': 2,
  'src/pages/ExplainAssistant.tsx': 1,
  'src/pages/ExportPage.tsx': 1,
  'src/pages/ProfileSetup.tsx': 1,
  'src/pages/ResultsPage.tsx': 1,
  'src/pages/VerificationWorkbench.tsx': 1,
};
const plantedTimer = (call: string) => `export function planted(done: () => void) {\n  ${call}(done, 500);\n}\n`;
const PLANTED_HOOK_USER = `import { useTimeout } from '@/hooks/useTimeout';
export function usePlantedCopy(reset: () => void) {
  const { schedule } = useTimeout(reset, 2000);
  return schedule;
}
`;

async function restrictedHits(code: string, filePath: string) {
  return ruleHits(code, filePath, RULE_ID);
}

function lintSrcTimersWithCli(extraArgs: string[]) {
  const run = spawnSync(
    process.execPath,
    [resolve(frontendRoot, 'node_modules/eslint/bin/eslint.js'), 'src', '--format', 'json', ...extraArgs],
    { cwd: frontendRoot, encoding: 'utf8', maxBuffer: 256 * 1024 * 1024 },
  );
  const results = JSON.parse(run.stdout) as ESLint.LintResult[];
  const counts: Record<string, number> = {};
  for (const r of results) {
    const n = r.messages.filter((m) => m.ruleId === RULE_ID && TIMER_BAN_TEXT.test(m.message)).length;
    if (n > 0) counts[r.filePath.slice(frontendRoot.length + 1).replace(/\\/g, '/')] = n;
  }
  return { status: run.status, counts };
}

describe('HC-FEG-003 raw timer ban in product src', () => {
  it.each(['setTimeout', 'setInterval', 'window.setTimeout', 'globalThis.setInterval', "window['setTimeout']"])(
    'HC-FEG-003a: a planted %s call in a page is rejected with the agent text',
    async (call) => {
      const hits = (await restrictedHits(plantedTimer(call), 'src/pages/Planted.tsx')).filter((m) =>
        TIMER_BAN_TEXT.test(m.message),
      );
      expect(hits).toHaveLength(1);
      expect(hits[0].severity).toBe(2);
      expect(hits[0].message).toContain('Why banned');
      expect(hits[0].message).toContain('Fix: use useTimeout, useIdlePrewarm or useFlag from src/hooks');
      expect(hits[0].message).toContain('Do not add an eslint-disable or a suppression');
    },
  );

  it.each(['src/components/ui/Planted.tsx', 'src/lib/planted.ts', 'src/App.tsx'])(
    'HC-FEG-003b: the ban covers %s, not only pages',
    async (filePath) => {
      const hits = await restrictedHits(plantedTimer('setTimeout'), filePath);
      expect(hits.filter((m) => TIMER_BAN_TEXT.test(m.message))).toHaveLength(1);
    },
  );

  it('HC-FEG-003c: the hooks folder may call the raw timers', async () => {
    for (const call of ['setTimeout', 'window.setInterval']) {
      expect(await restrictedHits(plantedTimer(call), 'src/hooks/usePlanted.ts')).toEqual([]);
    }
  });

  it('HC-FEG-003d: a component that uses the useTimeout hook is clean', async () => {
    const results = await makeEslint().lintText(PLANTED_HOOK_USER, { filePath: 'src/pages/Planted.tsx' });
    expect(results.flatMap((r) => r.messages)).toEqual([]);
  });

  it.each(['src/__tests__/planted.test.ts', 'src/pages/Planted.test.tsx', 'e2e/planted.spec.ts'])(
    'HC-FEG-003e: tests are outside the ban (%s)',
    async (filePath) => {
      expect(await restrictedHits(plantedTimer('setTimeout'), filePath)).toEqual([]);
    },
  );

  it('HC-FEG-003f: clearTimeout and a non-call mention of setTimeout are not hits', async () => {
    const src = `export function f(t: ReturnType<typeof setTimeout>) {\n  clearTimeout(t);\n}\n`;
    expect(await restrictedHits(src, 'src/pages/Planted.tsx')).toEqual([]);
  });

  // Flat config replaces no-restricted-syntax per file, so the timer selectors must not have displaced the UI-MICRO ones.
  it('HC-FEG-003g: the class and raw-button bans still fire beside the timer ban, in the hooks folder too', async () => {
    const src = `export function Planted() {\n  return <button className="transition-all">x</button>;\n}\n`;
    for (const filePath of ['src/pages/Planted.tsx', 'src/hooks/Planted.tsx']) {
      const messages = (await restrictedHits(src, filePath)).map((m) => m.message);
      expect(messages).toHaveLength(2);
      expect(messages.some((m) => m.includes('transition-all'))).toBe(true);
      expect(messages.some((m) => m.includes('<button className'))).toBe(true);
    }
    const ui = await restrictedHits(src, 'src/components/ui/Planted.tsx');
    expect(ui.map((m) => m.message.includes('transition-all'))).toEqual([true]);
  });

  it('HC-FEG-003h: the real src tree has no unsuppressed timer hit and eslint exits 0', () => {
    const { status, counts } = lintSrcTimersWithCli([]);
    expect(counts).toEqual({});
    expect(status).toBe(0);
  }, 180000);

  it('HC-FEG-003i: with suppressions and inline disables bypassed, the hits are the sanctioned sites and nothing else', () => {
    const dir = mkdtempSync(resolve(tmpdir(), 'eslint-supp-'));
    try {
      const empty = resolve(dir, 'empty.json');
      writeFileSync(empty, '{}');
      const { counts } = lintSrcTimersWithCli(['--suppressions-location', empty, '--no-inline-config']);
      expect(Object.keys(counts).length).toBeGreaterThan(0);
      for (const [file, n] of Object.entries(counts)) {
        expect(`${file}: ${n <= (TIMER_BASELINE[file] ?? 0) ? 'within' : 'over'} the baseline`).toBe(`${file}: within the baseline`);
      }
      // Each src suppression is exactly that file's timer count, so a suppression cannot hide another banned pattern.
      const file = JSON.parse(readFileSync(resolve(frontendRoot, 'eslint-suppressions.json'), 'utf8')) as Record<
        string,
        Record<string, { count: number }>
      >;
      const srcEntries = Object.fromEntries(Object.entries(file).filter(([path]) => path.startsWith('src/')));
      expect(srcEntries).toEqual(
        Object.fromEntries(Object.entries(counts).map(([path, n]) => [path, { [RULE_ID]: { count: n } }])),
      );
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  }, 180000);
});
