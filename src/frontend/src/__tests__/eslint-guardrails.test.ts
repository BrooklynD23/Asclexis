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
