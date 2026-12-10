// HC-UIMIC: UI-MICRO, part 3 of 3 (lint rules, nav entry, copy). HC-UIMIC-003 (axe target-size on every route)
// needs a browser and lives in e2e/ui-micro.spec.ts. The page-level pins for the six pages part 2 swept stay in
// ui-micro-pages.test.ts; HC-UIMIC-004 here covers the nav pages part 2 did not pin.
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { ESLint } from 'eslint';
import ts from 'typescript';
import { describe, expect, it } from 'vitest';
import { navGroups, navTabs } from '../components/layout/navConfig';

const here = dirname(fileURLToPath(import.meta.url));
const frontendRoot = resolve(here, '../..');
const srcRoot = resolve(here, '..');

function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name);
    return statSync(full).isDirectory() ? walk(full) : [full];
  });
}

// ---------------------------------------------------------------------------
// HC-UIMIC-001: the lint rules exist and fire. A clean repo proves nothing, so each rule is run on a code string.
// ---------------------------------------------------------------------------
describe('HC-UIMIC-001 eslint no-restricted-syntax rules', () => {
  const eslint = new ESLint({ cwd: frontendRoot });

  /** The no-restricted-syntax messages for `code` linted as if it lived at `filePath` (relative to the frontend root). */
  async function restricted(code: string, filePath: string): Promise<string[]> {
    const [result] = await eslint.lintText(code, { filePath: resolve(frontendRoot, filePath) });
    return result.messages.filter((m) => m.ruleId === 'no-restricted-syntax').map((m) => m.message);
  }

  const SRC = 'src/pages/Sample.tsx';

  it.each([
    ['transition-all in a string', `export const a = 'rounded transition-all';`],
    ['transition-all in a template literal', 'export const a = `rounded ${1} transition-all duration-300`;'],
    ['transition-all in a JSX className', `export const A = () => <div className="p-2 transition-all" />;`],
    ['text-[10px] in a string', `export const a = 'text-[10px] font-bold';`],
    ['text-[10px] in a template literal', 'export const a = `text-[10px] ${1}`;'],
    ['text-[9px] in a JSX className', `export const A = () => <p className="text-[9px]" />;`],
  ])('fires on %s', async (_name, code) => {
    expect(await restricted(code, SRC)).toHaveLength(1);
  });

  it('does not fire on named transitions or text-xs', async () => {
    const code = `export const a = 'transition-colors text-xs transition-[border-color,box-shadow] text-[11px]';`;
    expect(await restricted(code, SRC)).toEqual([]);
  });

  it('fires on a <button className=> in app source', async () => {
    const code = `export const A = () => <button className="px-2">Go</button>;`;
    expect(await restricted(code, SRC)).toHaveLength(1);
    expect(await restricted(code, 'src/components/documents/Sample.tsx')).toHaveLength(1);
  });

  it('does not fire on a <button> with no className, or on the Button primitive', async () => {
    expect(await restricted(`export const A = () => <button type="button">Go</button>;`, SRC)).toEqual([]);
    expect(await restricted(`export const A = () => <Button className="px-2">Go</Button>;`, SRC)).toEqual([]);
  });

  it('allows a <button className=> inside src/components/ui/ but still bans transition-all there', async () => {
    const code = `export const A = () => <button className="px-2">Go</button>;`;
    expect(await restricted(code, 'src/components/ui/Sample.tsx')).toEqual([]);
    expect(await restricted(`export const a = 'transition-all';`, 'src/components/ui/Sample.tsx')).toHaveLength(1);
  });

  it('leaves test files alone (they name the banned classes in assertions)', async () => {
    expect(await restricted(`export const a = 'transition-all';`, 'src/__tests__/Sample.test.ts')).toEqual([]);
  });

  it('keeps the e2e waitForTimeout ban, and does not apply the app-source bans to e2e', async () => {
    const wait = `export async function f(page: { waitForTimeout(n: number): Promise<void> }) { await page.waitForTimeout(1); }`;
    expect(await restricted(wait, 'e2e/sample.spec.ts')).toHaveLength(1);
    expect(await restricted(`export const a = 'transition-all';`, 'e2e/sample.spec.ts')).toEqual([]);
  });

  it('keeps the e2e ban out of app source', async () => {
    const wait = `export async function f(page: { waitForTimeout(n: number): Promise<void> }) { await page.waitForTimeout(1); }`;
    expect(await restricted(wait, SRC)).toEqual([]);
  });
});

// ---------------------------------------------------------------------------
// HC-UIMIC-002: no "abnormal" or "AI-powered" in user-visible strings. A source scan of JSX text and string
// literals. Identifiers, API field names (is_abnormal, abnormal_count), type literals, object keys and comments
// are code, not copy, and are not scanned.
// ---------------------------------------------------------------------------
const FORBIDDEN = [/\babnormal\b/i, /\bai[- ]powered\b/i];

function userVisibleStrings(name: string, code: string): Array<{ line: number; text: string }> {
  const source = ts.createSourceFile(name, code, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const found: Array<{ line: number; text: string }> = [];
  const add = (node: ts.Node, text: string) =>
    found.push({ line: source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1, text });

  const visit = (node: ts.Node): void => {
    // Not copy: a type position ('abnormal' as a union member) and a module specifier.
    if (ts.isLiteralTypeNode(node) || ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) return;
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
      const parent = node.parent;
      const isKey = (ts.isPropertyAssignment(parent) && parent.name === node) || (ts.isPropertySignature(parent) && parent.name === node);
      const isLookup = ts.isElementAccessExpression(parent) && parent.argumentExpression === node;
      if (!isKey && !isLookup) add(node, node.text);
    } else if (ts.isTemplateHead(node) || ts.isTemplateMiddle(node) || ts.isTemplateTail(node)) {
      add(node, node.text);
    } else if (ts.isJsxText(node)) {
      add(node, node.text);
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
  return found;
}

describe('HC-UIMIC-002 forbidden words in user-visible strings', () => {
  const files = walk(srcRoot).filter(
    (file) => /\.tsx?$/.test(file) && !relative(srcRoot, file).startsWith('__tests__') && !/\.test\.tsx?$/.test(file)
  );

  it('scans the app source', () => {
    expect(files.length).toBeGreaterThan(100);
  });

  it('the scan sees copy and skips code (a seeded sample)', () => {
    const sample = `const k = { is_abnormal: 1, 'abnormal': 2 }; type T = 'abnormal'; // abnormal
      export const A = () => <p title="AI-powered insights">Abnormal lab {x.is_abnormal}</p>;`;
    const texts = userVisibleStrings('sample.tsx', sample).map((s) => s.text);
    expect(texts.filter((t) => FORBIDDEN.some((re) => re.test(t))).sort()).toEqual(['AI-powered insights', 'Abnormal lab ']);
  });

  it('finds no "abnormal" or "AI-powered" in any rendered string', () => {
    const offenders: string[] = [];
    for (const file of files) {
      for (const { line, text } of userVisibleStrings(file, readFileSync(file, 'utf8'))) {
        if (FORBIDDEN.some((re) => re.test(text))) offenders.push(`${relative(srcRoot, file)}:${line} ${JSON.stringify(text)}`);
      }
    }
    expect(offenders).toEqual([]);
  });
});

// ---------------------------------------------------------------------------
// HC-UIMIC-004: every nav route's page h1 equals its navConfig label. Part 2 pinned six pages in
// ui-micro-pages.test.ts (HC-UIMIC-PAGES-004); this covers the rest, from App.tsx and navConfig.ts, so a label
// change or a new nav entry is caught without editing a list here.
// ---------------------------------------------------------------------------
const PART_2_PAGES = new Set([
  'DocumentInbox', 'VerificationWorkbench', 'ExplainAssistant', 'ExportPage', 'PinboardsPage', 'ResultsPage',
]);

const h1s = (src: string) =>
  [...src.matchAll(/<h1\b[^>]*>([\s\S]*?)<\/h1>/g)].map((m) => m[1].replace(/\s+/g, ' ').trim());

/** Route path -> page component name, from `<Route path="x" element={lazyRoute(<Name />` in App.tsx. */
function routeComponents(): Map<string, string> {
  const app = readFileSync(resolve(srcRoot, 'App.tsx'), 'utf8');
  const map = new Map<string, string>();
  for (const m of app.matchAll(/<Route\s+path="([^"]+)"\s+element=\{(?:lazyRoute\()?(?:<RouteBoundary>)?<(\w+)/g)) {
    map.set(`/${m[1].replace(/^\//, '')}`, m[2]);
  }
  return map;
}

describe('HC-UIMIC-004 page h1 equals the nav label', () => {
  const navItems = navGroups.flatMap((group) => group.items);
  const components = routeComponents();

  it('every nav destination maps to a page component in App.tsx', () => {
    for (const item of navItems) expect(components.get(item.to), `${item.label} (${item.to})`).toBeTruthy();
  });

  it('the six part 2 pages are still nav destinations under the names part 2 pinned', () => {
    const labels = new Set(navItems.map((item) => item.label));
    for (const name of ['Documents', 'Review values', 'Ask', 'Doctor summary', 'Pinboards', 'Results']) {
      expect(labels.has(name), name).toBe(true);
    }
  });

  it.each(navItems.filter((item) => !PART_2_PAGES.has(components.get(item.to) ?? '')).map((item) => [item.label, item.to]))(
    '%s (%s) renders only that h1',
    (label, to) => {
      const component = components.get(to)!;
      const file = join(srcRoot, 'pages', `${component}.tsx`);
      const found = h1s(readFileSync(file, 'utf8'));
      expect(found.length).toBeGreaterThan(0);
      expect(new Set(found)).toEqual(new Set([label]));
    }
  );
});

describe('nav entries (UI-MICRO removes the transition Reminders entry)', () => {
  it('has no Reminders entry in the sidebar or the tab bar; Reminders is a Medications tab', () => {
    const labels = [...navGroups.flatMap((g) => g.items), ...navTabs].map((item) => item.label);
    expect(labels).not.toContain('Reminders');
    expect([...navGroups.flatMap((g) => g.items)].some((item) => item.to === '/notifications')).toBe(false);
  });

  it('the /notifications route still redirects to the Medications reminders tab', () => {
    const redirect = readFileSync(resolve(srcRoot, 'pages/NotificationSettings.tsx'), 'utf8');
    expect(redirect).toContain("tab: 'reminders'");
    expect(routeComponents().get('/notifications')).toBe('NotificationSettings');
  });
});
