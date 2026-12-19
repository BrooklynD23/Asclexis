/**
 * FRONTEND-DEP-CRUISER: import-boundary checks on the TypeScript compiler API
 * (HC-FDC-001 .. 006). Plan: docs/plans/2026-12-19-modularity-plan.md.
 *
 * The checker parses every product .ts/.tsx under src (no type check), resolves
 * each import the way tsc does (tsconfig paths), and applies four rules:
 *   cycle   - no cycles among static value imports. Type-only edges are erased
 *             at build time and lazy import() edges load later, so both are left
 *             out of this rule only; they still feed every other rule
 *   layer   - services/stores/utils/theme/motion never import components, pages
 *             or hooks; components and hooks never import pages
 *   tests   - product code never imports __tests__ or e2e
 *   entry   - auth, layout and medication-coach are imported through their index
 * Services stay importable by path (owner AGENTIC-UP-Q3), so no entry rule there.
 * Blind spots: an import() with a computed path, and `require()`, are not seen.
 * It takes a map of path to source text so planted cases are in-memory.
 */
import { describe, expect, it } from 'vitest';
import { readFileSync, readdirSync } from 'node:fs';
import { join, posix, resolve } from 'node:path';
import ts from 'typescript';

interface Edge { from: string; to: string; typeOnly: boolean; lazy: boolean }
interface Analysis { fileCount: number; edges: Edge[]; violations: string[] }

const LOWER_LAYERS = ['services', 'stores', 'utils', 'theme', 'motion'];
const ENTRY_FOLDERS = ['components/auth', 'components/layout', 'components/medication-coach'];
const isProduct = (rel: string) => !/(^|\/)__tests__\//.test(rel) && !/\.(test|spec)\./.test(rel);

/** Import-like specifiers in one file: static, export-from, side-effect, literal import(). */
function readImports(rel: string, text: string): { spec: string; typeOnly: boolean; lazy: boolean }[] {
  const kind = rel.endsWith('x') ? ts.ScriptKind.TSX : ts.ScriptKind.TS;
  const sf = ts.createSourceFile(rel, text, ts.ScriptTarget.Latest, true, kind);
  const out: { spec: string; typeOnly: boolean; lazy: boolean }[] = [];
  const visit = (node: ts.Node) => {
    if (ts.isImportDeclaration(node) && ts.isStringLiteral(node.moduleSpecifier)) {
      const c = node.importClause;
      const named = c?.namedBindings && ts.isNamedImports(c.namedBindings) ? c.namedBindings.elements : [];
      const typeOnly = !!c && (c.isTypeOnly || (!c.name && named.length > 0 && named.every((e) => e.isTypeOnly)));
      out.push({ spec: node.moduleSpecifier.text, typeOnly, lazy: false });
    } else if (ts.isExportDeclaration(node) && node.moduleSpecifier && ts.isStringLiteral(node.moduleSpecifier)) {
      const c = node.exportClause;
      const named = c && ts.isNamedExports(c) ? c.elements : [];
      const typeOnly = node.isTypeOnly || (named.length > 0 && named.every((e) => e.isTypeOnly));
      out.push({ spec: node.moduleSpecifier.text, typeOnly, lazy: false });
    } else if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword) {
      const arg = node.arguments[0];
      if (arg && ts.isStringLiteralLike(arg)) out.push({ spec: arg.text, typeOnly: false, lazy: true });
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return out;
}

/** Compiler options of the real tsconfig, rebased onto `frontendDir` (so fixtures resolve @/ too). */
function compilerOptionsFor(frontendDir: string): ts.CompilerOptions {
  const cfg = ts.readConfigFile(join(FRONTEND_DIR, 'tsconfig.json'), ts.sys.readFile);
  const json = { ...cfg.config, include: undefined, references: undefined, files: [] };
  return ts.parseJsonConfigFileContent(json, ts.sys, frontendDir).options;
}

/** Tarjan: strongly connected components with more than one node (or a self-loop). */
function cycles(nodes: string[], adj: Map<string, string[]>): string[][] {
  const index = new Map<string, number>(), low = new Map<string, number>();
  const stack: string[] = [], on = new Set<string>(), found: string[][] = [];
  let n = 0;
  const connect = (v: string) => {
    index.set(v, n); low.set(v, n); n += 1; stack.push(v); on.add(v);
    for (const w of adj.get(v) ?? []) {
      if (!index.has(w)) { connect(w); low.set(v, Math.min(low.get(v)!, low.get(w)!)); }
      else if (on.has(w)) low.set(v, Math.min(low.get(v)!, index.get(w)!));
    }
    if (low.get(v) === index.get(v)) {
      const scc: string[] = [];
      let w: string;
      do { w = stack.pop()!; on.delete(w); scc.push(w); } while (w !== v);
      if (scc.length > 1 || (adj.get(v) ?? []).includes(v)) found.push(scc);
    }
  };
  for (const v of nodes) if (!index.has(v)) connect(v);
  return found;
}

/** `sources` maps a path relative to src/ to its text. `frontendDir` is the directory holding src/ and e2e/. */
function analyze(sources: Record<string, string>, rootDir: string): Analysis {
  // TS normalizes candidate paths to '/', so a Windows root must too or nothing resolves.
  const frontendDir = rootDir.replace(/\\/g, '/');
  const srcAbs = posix.join(frontendDir, 'src');
  const abs = new Map(Object.entries(sources).map(([rel, text]) => [posix.join(srcAbs, rel), text]));
  const dirs = new Set<string>();
  for (const f of abs.keys()) for (let d = posix.dirname(f); !dirs.has(d); d = posix.dirname(d)) dirs.add(d);
  const host: ts.ModuleResolutionHost = {
    fileExists: (f) => abs.has(f),
    readFile: (f) => abs.get(f),
    directoryExists: (d) => dirs.has(d),
    getCurrentDirectory: () => frontendDir,
    realpath: (p) => p,
  };
  const options = compilerOptionsFor(frontendDir);
  const rel = (f: string) => f.slice(srcAbs.length + 1);
  const edges: Edge[] = [];
  const violations: string[] = [];

  for (const [from, text] of Object.entries(sources)) {
    if (!isProduct(from)) continue;
    for (const imp of readImports(from, text)) {
      const fromAbs = posix.join(srcAbs, from);
      const joined = imp.spec.startsWith('.') ? posix.join(posix.dirname(fromAbs), imp.spec) : '';
      if (joined === `${frontendDir}/e2e` || joined.startsWith(`${frontendDir}/e2e/`)) {
        violations.push(`[tests] ${from} imports e2e code (${imp.spec}): product code must not import tests; move shared code down a layer.`);
        continue;
      }
      const hit = ts.resolveModuleName(imp.spec, fromAbs, options, host).resolvedModule?.resolvedFileName;
      if (hit && hit.startsWith(`${srcAbs}/`) && !edges.some((e) => e.from === from && e.to === rel(hit) && e.typeOnly === imp.typeOnly && e.lazy === imp.lazy)) {
        edges.push({ from, to: rel(hit), typeOnly: imp.typeOnly, lazy: imp.lazy });
      }
    }
  }

  for (const e of edges) {
    const [fromTop, toTop] = [e.from.split('/')[0], e.to.split('/')[0]];
    const note = `${e.from} imports ${e.to}`;
    if (!isProduct(e.to)) violations.push(`[tests] ${note}: product code must not import tests; move shared code down a layer.`);
    if (LOWER_LAYERS.includes(fromTop) && ['components', 'pages', 'hooks'].includes(toTop)) {
      violations.push(`[layer] ${note}: ${fromTop} sits below ${toTop}; move shared code down a layer.`);
    } else if (['components', 'hooks'].includes(fromTop) && toTop === 'pages') {
      violations.push(`[layer] ${note}: ${fromTop} must not import pages; move shared code down a layer.`);
    }
    for (const folder of ENTRY_FOLDERS) {
      const outside = !e.from.startsWith(`${folder}/`);
      if (outside && e.to.startsWith(`${folder}/`) && !/^index\.tsx?$/.test(e.to.slice(folder.length + 1))) {
        violations.push(`[entry] ${note}: import the folder's index (${folder}) instead of a deep path.`);
      }
    }
  }

  const values = edges.filter((e) => !e.typeOnly && !e.lazy);
  const adj = new Map<string, string[]>();
  for (const e of values) adj.set(e.from, [...(adj.get(e.from) ?? []), e.to]);
  const nodes = [...new Set(values.flatMap((e) => [e.from, e.to]))];
  for (const scc of cycles(nodes, adj)) {
    for (const e of values.filter((v) => scc.includes(v.from) && scc.includes(v.to))) {
      violations.push(`[cycle] ${e.from} imports ${e.to} inside the cycle {${scc.sort().join(', ')}}; move shared code down a layer.`);
    }
  }
  return { fileCount: Object.keys(sources).filter(isProduct).length, edges, violations };
}

const FRONTEND_DIR = resolve(__dirname, '..', '..');
const SRC_ROOT = join(FRONTEND_DIR, 'src');

function readRealTree(): Record<string, string> {
  const out: Record<string, string> = {};
  const walk = (dir: string) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const full = join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (/\.tsx?$/.test(entry.name)) {
        out[full.slice(SRC_ROOT.length + 1).split('\\').join('/')] = readFileSync(full, 'utf8');
      }
    }
  };
  walk(SRC_ROOT);
  return out;
}

const FX = '/fx';
const run = (files: Record<string, string>) => analyze(files, FX);

describe('frontend import boundaries', () => {
  it('HC-FDC-001: the real src tree has no violation', () => {
    expect(analyze(readRealTree(), FRONTEND_DIR).violations).toEqual([]);
  });

  it('HC-FDC-002: two files importing each other are reported as a cycle', () => {
    const v = run({
      'services/a.ts': "import { b } from './b';\nexport const a = b;",
      'services/b.ts': "import { a } from './a';\nexport const b = a;",
    }).violations;
    expect(v.some((m) => /cycle/.test(m) && m.includes('services/a.ts') && m.includes('services/b.ts'))).toBe(true);
    // By design a type-only edge is not part of a cycle (it vanishes at build time).
    expect(run({
      'services/a.ts': "import type { B } from './b';\nexport type A = B;",
      'services/b.ts': "import { x } from './a';\nexport type B = typeof x;",
    }).violations).toEqual([]);
    // Same for a cycle closed only by lazy import() edges.
    expect(run({
      'services/a.ts': "export const a = () => import('./b');",
      'services/b.ts': "export const b = () => import('./a');",
    }).violations).toEqual([]);
  });

  it('HC-FDC-003: a service importing a component and a component importing a page are reported', () => {
    const v = run({
      'services/api.ts': "import { Button } from '@/components/ui/Button';\nexport const x = Button;",
      'components/ui/Button.tsx': 'export const Button = 1;',
      'components/Card.tsx': "import { Home } from '../pages/Home';\nexport const Card = Home;",
      'pages/Home.tsx': 'export const Home = 1;',
    }).violations;
    expect(v.some((m) => m.includes('services/api.ts') && m.includes('components/ui/Button.tsx'))).toBe(true);
    expect(v.some((m) => m.includes('components/Card.tsx') && m.includes('pages/Home.tsx'))).toBe(true);
    // Type-only and lazy edges still feed the layer rule.
    const t = run({
      'services/types.ts': "import type { Props } from '../components/Card';\nexport type P = Props;",
      'components/Card.tsx': "export type Props = {};\nexport const L = () => import('../pages/Home');",
      'pages/Home.tsx': 'export const Home = 1;',
    }).violations;
    expect(t.some((m) => /layer/.test(m) && m.includes('services/types.ts') && m.includes('components/Card.tsx'))).toBe(true);
    expect(t.some((m) => /layer/.test(m) && m.includes('components/Card.tsx') && m.includes('pages/Home.tsx'))).toBe(true);
  });

  it('HC-FDC-004: a product file importing from __tests__ is reported', () => {
    const v = run({
      'components/Foo.tsx': "import { helper } from '../__tests__/helpers';\nexport const Foo = helper;",
      '__tests__/helpers.ts': 'export const helper = 1;',
    }).violations;
    expect(v.some((m) => m.includes('components/Foo.tsx') && m.includes('__tests__/helpers.ts'))).toBe(true);
    // e2e sits beside src/, outside it, so it is caught from the relative path.
    const e2e = run({ 'components/Bar.tsx': "import { t } from '../../e2e/helpers';\nexport const Bar = t;" }).violations;
    expect(e2e.some((m) => m.includes('components/Bar.tsx') && m.includes('e2e'))).toBe(true);
    const bare = run({ 'components/Baz.tsx': "import '../../e2e';" }).violations;
    expect(bare.some((m) => m.includes('components/Baz.tsx') && m.includes('e2e'))).toBe(true);
  });

  it('HC-FDC-005: a deep import into a listed component folder is reported; a service by path is not', () => {
    const files = {
      'components/auth/index.ts': "export * from './ProtectedRoute';",
      'components/auth/ProtectedRoute.tsx': 'export const ProtectedRoute = 1;',
      'services/api.ts': 'export const api = 1;',
      'pages/Deep.tsx': "import { ProtectedRoute } from '@components/auth/ProtectedRoute';\nexport const D = ProtectedRoute;",
      'pages/Ok.tsx': "import { ProtectedRoute } from '@components/auth';\nimport { api } from '@services/api';\nexport const O = [ProtectedRoute, api];",
    };
    const v = run(files).violations;
    expect(v.some((m) => m.includes('pages/Deep.tsx') && m.includes('components/auth/ProtectedRoute.tsx'))).toBe(true);
    expect(v.some((m) => m.includes('pages/Ok.tsx'))).toBe(false);
  });

  it('HC-FDC-006: the resolver works', () => {
    expect(analyze(readRealTree(), FRONTEND_DIR).edges.length).toBeGreaterThan(400);
    const { edges } = run({
      'pages/A.tsx': "import { x } from '@/utils/x';\nexport const A = x;",
      'pages/B.tsx': "import { x } from '../utils/x';\nexport const B = x;",
      'utils/x.ts': 'export const x = 1;',
    });
    const target = (from: string) => edges.find((e) => e.from === from)?.to;
    expect(target('pages/A.tsx')).toBe('utils/x.ts');
    expect(target('pages/B.tsx')).toBe('utils/x.ts');
  });

  it('HC-FDC-006b: a Windows-style backslash root still resolves', () => {
    const { edges } = analyze({
      'pages/A.tsx': "import { x } from '@/utils/x';\nexport const A = x;",
      'utils/x.ts': 'export const x = 1;',
    }, 'C:\\Users\\o\\frontend');
    expect(edges.map((e) => `${e.from}>${e.to}`)).toEqual(['pages/A.tsx>utils/x.ts']);
  });
});
