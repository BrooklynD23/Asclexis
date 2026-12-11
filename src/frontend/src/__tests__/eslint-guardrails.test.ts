// HC-FEG-001: ESLint guardrails for agent-written code. The Node API runs the real eslint.config.js.
import { describe, it, expect } from 'vitest';
import { ESLint } from 'eslint';
import { spawnSync } from 'child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'fs';
import { tmpdir } from 'os';
import { fileURLToPath } from 'url';
import { dirname, resolve } from 'path';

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
function lintTreeWithCli(extraArgs: string[]) {
  const run = spawnSync(
    process.execPath,
    [resolve(frontendRoot, 'node_modules/eslint/bin/eslint.js'), 'e2e', '--format', 'json', ...extraArgs],
    { cwd: frontendRoot, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 },
  );
  const results = JSON.parse(run.stdout) as ESLint.LintResult[];
  return { status: run.status, hits: waitBanMessages(results) };
}

function waitBanMessages(results: ESLint.LintResult[]) {
  return results.flatMap((r) => r.messages).filter((m) => m.ruleId === RULE_ID && /waitForTimeout/.test(m.message));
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

  it('HC-FEG-001e: the rule does fire on the real e2e specs when suppressions are bypassed', () => {
    const dir = mkdtempSync(resolve(tmpdir(), 'eslint-supp-'));
    try {
      const empty = resolve(dir, 'empty.json');
      writeFileSync(empty, '{}');
      const { hits } = lintTreeWithCli(['--suppressions-location', empty]);
      expect(hits.length).toBeGreaterThan(0);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  }, 120000);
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
