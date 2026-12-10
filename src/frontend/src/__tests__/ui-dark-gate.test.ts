/**
 * UI-DARK-FLIP, HC-UIDRK-001: the source scan that gates the flip. No allowlist.
 *
 * Plan docs/plans/2026-10-23-frontend-revamp-plan.md, UI-DARK-FLIP. Dark mode follows the OS only if no unmigrated
 * colour is left in app source: a white card, a black hairline that vanishes, a raw palette hue. The patterns are the
 * ones UI-DARK-PREP's HC-UIDRK-P-001 uses (./support/colourScan.ts), plus the review gaps from PR #722: named colours
 * in a style object, and the ring-offset, placeholder, gradient and decoration palette utilities.
 *
 * Out of scope by L0 ruling: ResultsPage.tsx's canvas `context.fillStyle = surface || '#ffffff'` fallback. The plan
 * names style and SVG attributes, and HC-UIRES-006 pins that line, so the hex rule here reads style properties and
 * SVG attributes, not every quoted hex. That is a rule, not an exemption: the scan has no file or line to skip.
 *
 * Would not notice: a colour built at run time (a template string, a canvas fillStyle), or a token whose dark value
 * is wrong. The browser half (HC-UIDRK-002..004, e2e/ui-dark-gate.spec.ts) renders the pages and reads them.
 */
import { describe, expect, it } from 'vitest';
import {
  appSourceFiles,
  COMMON_PATTERNS,
  CSS_PATTERNS,
  HEX_IN_STYLE,
  NAMED_COLOUR_IN_STYLE,
  cssFiles,
  scanCss,
  scanSource,
  stripTokenBlocks,
} from './support/colourScan';

const GATE_PATTERNS: Record<string, RegExp> = { ...COMMON_PATTERNS, ...HEX_IN_STYLE, ...NAMED_COLOUR_IN_STYLE };

describe('HC-UIDRK-001: no unmigrated colour in app source or CSS', () => {
  // A walker that finds nothing would pass the two scans below for the wrong reason.
  it('the walker sees the app: over 100 ts/tsx files (143 today), none a test, and the stylesheets', () => {
    const files = appSourceFiles();
    expect(files.length).toBeGreaterThan(100);
    expect(files.some((file) => /\.(test|spec)\.tsx?$|__tests__/.test(file))).toBe(false);
    expect(files.some((file) => file.endsWith('pages/ResultsPage.tsx'))).toBe(true);
    const css = cssFiles().map((file) => file.split(/[\\/]/).pop());
    expect(css).toEqual(expect.arrayContaining(['globals.css', 'showcase.css']));
  });

  it('finds none in src/**/*.{ts,tsx}', () => {
    expect(scanSource(GATE_PATTERNS)).toEqual([]);
  });

  it('finds none in src/**/*.css outside the token blocks', () => {
    expect(scanCss()).toEqual([]);
  });
});

describe('HC-UIDRK-001: every pattern fires on a bad sample', () => {
  const BAD: Array<[string, string]> = [
    ['black or white fill or text', 'className="bg-white p-4"'],
    ['black or white fill or text', 'className="hover:text-black/50"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="border border-black/8"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="ring-offset-white"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="ring-offset-black/50"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="placeholder-white"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="decoration-black"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="from-white to-black"'],
    ['raw palette hue', 'className="text-blue-700"'],
    ['raw palette hue', 'className="ring-offset-gray-100"'],
    ['raw palette hue', 'className="placeholder-gray-400"'],
    ['raw palette hue', 'className="bg-gradient-to-r from-blue-500 via-sky-300 to-teal-200"'],
    ['raw palette hue', 'className="underline decoration-red-500"'],
    ['raw palette hue', 'className="accent-green-600 caret-rose-500 outline-zinc-300"'],
    ['arbitrary hex in a class name', 'className="bg-[#fff]"'],
    ['colour function', "style={{ background: 'rgba(0, 0, 0, 0.5)' }}"],
    ['dark: variant', 'className="bg-black/5 dark:bg-white/5"'],
    ['hex literal in a style or SVG attribute', "style={{ color: '#ff0000' }}"],
    ['hex literal in a style or SVG attribute', '<path fill="#123456" />'],
    ['hex literal in a style or SVG attribute', '<stop stopColor="#fff" />'],
    ['hex literal in a style or SVG attribute', "style={{ border: '1px solid #ccc' }}"],
    ['named colour in a style or SVG attribute', "style={{ color: 'white' }}"],
    ['named colour in a style or SVG attribute', 'style={{ backgroundColor: "black" }}'],
    ['named colour in a style or SVG attribute', '<circle fill="red" stroke="navy" />'],
    ['named colour in a style or SVG attribute', "style={{ border: '1px solid white' }}"],
    ['named colour in a style or SVG attribute', "style={{ boxShadow: '0 0 0 2px gold' }}"],
    ['named colour in a style or SVG attribute', "style={{ textDecorationColor: 'red' }}"],
    ['named colour in a style or SVG attribute', "style={{ WebkitTextFillColor: 'white' }}"],
    ['hex literal in a style or SVG attribute', "style={{ columnRuleColor: '#ccc' }}"],
    ['hex colour in CSS', '  color: #fff;'],
    ['hex colour in CSS', '  -webkit-text-fill-color: #fff;'],
    ['named colour in CSS', '  text-decoration-color: red;'],
    ['named colour in CSS', '  column-rule-color: black;'],
    ['named colour in CSS', '  background-color: white;'],
    ['named colour in CSS', '  border: 1px solid black;'],
    ['colour function', '  background: rgb(255 255 255 / 0.5);'],
  ];

  const ALL: Record<string, RegExp> = { ...GATE_PATTERNS, ...CSS_PATTERNS };

  it.each(BAD)('%s matches %s', (label, sample) => {
    expect(ALL[label]?.test(sample)).toBe(true);
  });

  const GOOD = [
    'className="bg-surface-elevated text-ink border-border ring-offset-surface"',
    'className="border border-tint/8 bg-scrim/40 hover:bg-tint/4 placeholder:text-ink-tertiary"',
    'className="from-accent-subtle to-surface decoration-accent"',
    'className="bg-accent text-[var(--on-accent)]"',
    "style={{ color: 'var(--ink-2)', background: 'transparent', fill: 'currentColor' }}",
    "style={{ borderColor: 'var(--line)', outline: 'none' }}",
    '<path fill="none" stroke="currentColor" />',
    "context.fillStyle = surface || '#ffffff';",
    'className="text-whitespace-nowrap"',
    "const redacted = 'red flag'; // prose",
    "{ name: 'Tan', color: 'var(--accent)' }",
  ];

  it.each(GOOD)('no pattern matches the token-based sample %s', (sample) => {
    const hit = Object.entries(GATE_PATTERNS).filter(([, pattern]) => pattern.test(sample));
    expect(hit.map(([label]) => label)).toEqual([]);
  });
});

describe('HC-UIDRK-001: the CSS scan reads outside the token blocks only', () => {
  const SAMPLE = [
    '@theme {',
    '  --color-x: #123456;',
    '}',
    '@layer base {',
    '  :root {',
    '    --paper: #f6f5f1;',
    '    --shadow-soft: 0 2px 8px rgba(0, 0, 0, 0.04);',
    '  }',
    "  :root[data-theme='dark'] {",
    '    --paper: #141412;',
    '  }',
    '  .leak {',
    '    color: #fff;',
    '  }',
    '}',
  ].join('\n');

  it('removes @theme, :root and the dark :root, keeps every other rule, and keeps line numbers', () => {
    const stripped = stripTokenBlocks(SAMPLE);
    expect(stripped.split('\n')).toHaveLength(SAMPLE.split('\n').length);
    expect(stripped).not.toContain('#123456');
    expect(stripped).not.toContain('#f6f5f1');
    expect(stripped).not.toContain('#141412');
    expect(stripped).not.toContain('rgba(');
    expect(stripped).toContain('color: #fff;');
  });

  it('a hex literal in a rule that is not a token block is found', () => {
    const hits = stripTokenBlocks(SAMPLE)
      .split('\n')
      .filter((line) => CSS_PATTERNS['hex colour in CSS']?.test(line));
    expect(hits).toEqual(['    color: #fff;']);
  });
});
