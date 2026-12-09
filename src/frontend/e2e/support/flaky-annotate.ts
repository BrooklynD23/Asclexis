/**
 * AGU-E2E-FLAKY-NOTE: Playwright reporter that annotates tests which only
 * passed on a retry. CI keeps `retries: 2`; without this a flaky test that
 * passes on attempt 2 or 3 looks identical to a clean pass.
 *
 * In CI it prints a GitHub workflow command (`::warning ...`) so the flake shows
 * on the PR; elsewhere a plain `[flaky]` line. It prints nothing when no test
 * needed a retry, and it never changes the exit status.
 *
 * The collection and formatting logic is exported and structurally typed so
 * vitest can test it without Playwright (src/__tests__/flaky-annotate.test.ts).
 */

import path from 'node:path';
import type { FullResult, Reporter, TestCase } from '@playwright/test/reporter';

/** The slice of Playwright's TestCase this reporter reads. */
export interface FlakyTestLike {
  title: string;
  location: { file: string; line: number };
  titlePath(): string[];
  results: ReadonlyArray<{ status: string; retry: number }>;
  parent: { project(): { name: string } | undefined };
}

export interface FlakyEntry {
  file: string;
  line: number;
  project: string;
  title: string;
  retry: number;
}

export interface FlakyOptions {
  /** Absolute repo root; annotation file paths are made relative to it. */
  repoRoot: string;
  /** True: GitHub workflow command. False: plain line. */
  ci: boolean;
}

/** Escape a workflow-command message: %, CR, LF. */
export function escapeData(value: string): string {
  return value.replace(/%/g, '%25').replace(/\r/g, '%0D').replace(/\n/g, '%0A');
}

/** Escape a workflow-command property value: message escapes plus comma and colon. */
export function escapeProperty(value: string): string {
  return escapeData(value).replace(/:/g, '%3A').replace(/,/g, '%2C');
}

/** The entry for a test whose final attempt passed after at least one retry, else null. */
export function collectFlaky(test: FlakyTestLike, repoRoot = ''): FlakyEntry | null {
  const last = test.results[test.results.length - 1];
  if (!last || last.status !== 'passed' || last.retry <= 0) return null;
  // titlePath() is ['', project, file, ...describes, title]; drop the first three.
  const title = test.titlePath().slice(3).join(' > ') || test.title;
  const file = repoRoot ? path.relative(repoRoot, test.location.file) : test.location.file;
  return {
    file: file.split(path.sep).join('/'),
    line: test.location.line,
    project: test.parent.project()?.name ?? '',
    title,
    retry: last.retry,
  };
}

export function formatFlaky(entry: FlakyEntry, ci: boolean): string {
  const label = entry.project ? `${entry.project} > ${entry.title}` : entry.title;
  const note = `${label} passed only on retry ${entry.retry}`;
  if (ci) {
    return (
      `::warning file=${escapeProperty(entry.file)},line=${entry.line},` +
      `title=${escapeProperty('Passed only on retry')}::${escapeData(note)}`
    );
  }
  return `[flaky] ${entry.file}:${entry.line} ${note}`;
}

/** One output line per flaky test; empty when there are none. */
export function flakyLines(tests: readonly FlakyTestLike[], options: FlakyOptions): string[] {
  const lines: string[] = [];
  for (const test of tests) {
    const entry = collectFlaky(test, options.repoRoot);
    if (entry) lines.push(formatFlaky(entry, options.ci));
  }
  return lines;
}

export default class FlakyAnnotateReporter implements Reporter {
  private readonly tests = new Map<string, TestCase>();

  onTestEnd(test: TestCase): void {
    this.tests.set(test.id, test);
  }

  onEnd(_result: FullResult): void {
    // Playwright runs from src/frontend; GITHUB_WORKSPACE is the repo root in Actions.
    const repoRoot = process.env.GITHUB_WORKSPACE || path.resolve(process.cwd(), '../..');
    const ci = Boolean(process.env.CI || process.env.GITHUB_ACTIONS);
    for (const line of flakyLines([...this.tests.values()], { repoRoot, ci })) {
      console.log(line);
    }
  }
}
