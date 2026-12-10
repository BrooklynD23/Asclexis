// HC-UIMIC-PAGES: UI-MICRO, part 2 of 3 (the six pages). Source pins: the pages under src/pages that
// this part sweeps hold no raw <button>, carry the nav-name h1s and use the "outside the reference range
// (per report)" wording. The rendered behaviour of each page stays with its own test file and the e2e specs.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const pages = resolve(__dirname, '../pages');
const read = (name: string) => readFileSync(resolve(pages, name), 'utf8');

const SWEPT = [
  'ExplainAssistant.tsx',
  'ExportPage.tsx',
  'PinboardsPage.tsx',
  'ResultsPage.tsx',
  'VerificationWorkbench.tsx',
  'DocumentInbox.tsx',
];

/** The text of every <h1>...</h1> in a source file, whitespace collapsed. */
const h1s = (src: string) =>
  [...src.matchAll(/<h1\b[^>]*>([\s\S]*?)<\/h1>/g)].map((m) => m[1].replace(/\s+/g, ' ').trim());

describe('HC-UIMIC-PAGES-001 no raw <button> in the swept pages', () => {
  // ProfileSetup.tsx: the owner approved the password show/hide toggle only (2026-12-10).
  it.each([...SWEPT, 'ProfileSetup.tsx'])('%s uses the ui/ primitives', (file) => {
    expect(read(file)).not.toMatch(/<button[\s>]/);
  });
});

// ProfileSetup's h1 "Welcome to Asclexis" is exempt: it is the auth screen, with no nav entry.
describe('HC-UIMIC-PAGES-004 page h1s equal their nav names', () => {
  it.each([
    ['DocumentInbox.tsx', 'Documents'],
    ['VerificationWorkbench.tsx', 'Review values'],
    ['ExplainAssistant.tsx', 'Ask'],
    ['ExportPage.tsx', 'Doctor summary'],
    ['PinboardsPage.tsx', 'Pinboards'],
    ['ResultsPage.tsx', 'Results'],
  ])('%s has only the h1 "%s"', (file, name) => {
    const found = h1s(read(file));
    expect(found.length).toBeGreaterThan(0);
    expect(new Set(found)).toEqual(new Set([name]));
  });
});

describe('HC-UIMIC-PAGES-002 forbidden words in user-visible page copy', () => {
  it('ExportPage shows no "abnormal" in rendered text', () => {
    // Identifiers such as summary.abnormal_count are code, not copy: strip them first.
    const text = read('ExportPage.tsx').replace(/\b\w*abnormal\w*\b/g, (m) => (m === 'abnormal' ? m : ''));
    expect(text.replace(/\/\/.*$/gm, '')).not.toMatch(/\babnormal\b/);
  });
  it('no swept page says "AI-powered"', () => {
    for (const file of SWEPT) expect(read(file)).not.toMatch(/ai-powered/i);
  });
});
