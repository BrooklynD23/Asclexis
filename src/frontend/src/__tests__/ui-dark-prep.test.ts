/**
 * UI-DARK-PREP: every hard-coded colour in app source is a theme token (HC-UIDRK-P-001 .. 006).
 *
 * The prep half of UI-DARK-FLIP (plan docs/plans/2026-10-23-frontend-revamp-plan.md, HC-UIDRK-001). It does not turn
 * dark mode on. It makes the flip safe: with data-theme="dark" no component keeps a white card, a black hairline that
 * disappears, or a raw palette hue. Light mode renders the same pixels, because --tint is #000000 and --scrim is
 * #000000 there.
 *
 * Would not notice: a colour built at run time (a template string, a canvas fillStyle). ResultsPage.tsx keeps one
 * '#ffffff' canvas fallback, pinned by HC-UIRES-006, and is the only file exempted, for that one literal.
 */
import { describe, expect, it } from 'vitest';
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { createElement } from 'react';
import { render } from '@testing-library/react';
import { CategoryBadge } from '@/components/documents/CategoryBadge';

const SRC_ROOT = resolve(__dirname, '..');
const STYLES_PATH = join(SRC_ROOT, 'styles', 'globals.css');
const css = readFileSync(STYLES_PATH, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');

/** Bodies of every rule whose selector matches `selector` (a regex), in file order. */
function ruleBodies(source: string, selector: RegExp): string[] {
  const opener = new RegExp(`${selector.source}\\s*\\{`, 'g');
  const bodies: string[] = [];
  for (const match of source.matchAll(opener)) {
    const start = (match.index ?? 0) + match[0].length;
    let depth = 1;
    let i = start;
    while (i < source.length && depth > 0) {
      if (source[i] === '{') depth += 1;
      else if (source[i] === '}') depth -= 1;
      i += 1;
    }
    bodies.push(source.slice(start, i - 1));
  }
  return bodies;
}

function declarations(body: string): Map<string, string> {
  const map = new Map<string, string>();
  for (const match of body.matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) {
    map.set(match[1] ?? '', (match[2] ?? '').trim());
  }
  return map;
}

/** App source: every .ts and .tsx under src/ except tests (__tests__ and *.test.* / *.spec.*). */
function appSourceFiles(dir: string = SRC_ROOT): string[] {
  const files: string[] = [];
  for (const entry of readdirSync(dir)) {
    const path = join(dir, entry);
    if (statSync(path).isDirectory()) {
      if (entry !== '__tests__') files.push(...appSourceFiles(path));
    } else if (/\.tsx?$/.test(entry) && !/\.(test|spec)\.tsx?$/.test(entry)) {
      files.push(path);
    }
  }
  return files;
}

// ---------------------------------------------------------------------------
// The patterns. Each one has a bad sample in the self-check below.
// ---------------------------------------------------------------------------

const PALETTE =
  'gray|slate|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose';

const PATTERNS: Record<string, RegExp> = {
  // bg-white, text-black/50, hover:bg-white: a utility that is a raw white or black fill or text.
  'black or white fill or text': /(?<![\w-])(?:bg|text)-(?:white|black)(?![\w-])/,
  // border-black/6, divide-black/4, ring-white, outline-black/10, shadow-black/20, from-black.
  'black or white border, divide, ring, outline, shadow or gradient':
    /(?<![\w-])(?:border(?:-[trblxyse])?|divide|ring|outline|shadow|from|via|to|fill|stroke)-(?:white|black)(?![\w-])/,
  // text-blue-700, bg-amber-50, border-gray-200 and the like.
  'raw palette hue': new RegExp(
    `(?<![\\w-])(?:bg|text|border|ring|fill|stroke)-(?:${PALETTE})-\\d+(?![\\w-])`
  ),
  // bg-[#fff], text-[#1c1b19].
  'arbitrary hex in a class name': /\[#[0-9a-fA-F]{3,8}\]/,
  // style={{ color: '#fff' }}, fill="#123456".
  'hex literal in a string': /['"`]#[0-9a-fA-F]{3,8}['"`]/,
  // rgb(…), rgba(…), hsl(…), hsla(…), oklch(…) in source.
  'colour function': /(?<![\w-])(?:rgba?|hsla?|oklch|oklab)\(/,
  // dark:bg-surface follows the OS media query, not data-theme, so it is the wrong switch (plan §2.2).
  'dark: variant': /(?<![\w-])(?:[\w[\]-]+:)*dark:[\w[!-]/,
};

/** The one literal the scan leaves alone: ResultsPage's canvas fillStyle fallback (HC-UIRES-006). */
const EXEMPT_LINE = { file: 'pages/ResultsPage.tsx', text: "context.fillStyle = surface || '#ffffff';" };

function findings(): string[] {
  const hits: string[] = [];
  for (const path of appSourceFiles()) {
    const rel = relative(SRC_ROOT, path).split('\\').join('/');
    readFileSync(path, 'utf8')
      .split('\n')
      .forEach((line, index) => {
        if (rel === EXEMPT_LINE.file && line.includes(EXEMPT_LINE.text)) return;
        for (const [label, pattern] of Object.entries(PATTERNS)) {
          if (pattern.test(line)) hits.push(`${rel}:${index + 1} [${label}] ${line.trim().slice(0, 120)}`);
        }
      });
  }
  return hits;
}

describe('HC-UIDRK-P-001: no unmigrated colour in app source', () => {
  it('finds no raw white, black, palette hue, hex, colour function or dark: variant', () => {
    expect(findings()).toEqual([]);
  });

  it('the exemption is exactly one line and that line still exists', () => {
    const source = readFileSync(join(SRC_ROOT, EXEMPT_LINE.file), 'utf8');
    expect(source.split('\n').filter((line) => line.includes(EXEMPT_LINE.text))).toHaveLength(1);
  });
});

describe('HC-UIDRK-P-002: the patterns fire on a bad sample each', () => {
  const BAD: Array<[string, string]> = [
    ['black or white fill or text', 'className="bg-white p-4"'],
    ['black or white fill or text', 'className="hover:text-black/50"'],
    ['black or white fill or text', 'className="bg-black/40 backdrop-blur-xs"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="border border-black/8"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="divide-y divide-black/4"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="ring-white"'],
    ['black or white border, divide, ring, outline, shadow or gradient', 'className="border-t-black/6"'],
    ['raw palette hue', "{ bg: 'bg-blue-50', text: 'text-blue-700' }"],
    ['raw palette hue', 'className="border-gray-200"'],
    ['arbitrary hex in a class name', 'className="bg-[#fff]"'],
    ['hex literal in a string', "style={{ color: '#ff0000' }}"],
    ['hex literal in a string', '<path fill="#123456" />'],
    ['colour function', "style={{ background: 'rgba(0, 0, 0, 0.5)' }}"],
    ['dark: variant', 'className="bg-black/5 dark:bg-white/5"'],
    ['dark: variant', 'className="md:dark:bg-surface"'],
  ];

  it.each(BAD)('%s matches %s', (label, sample) => {
    expect(PATTERNS[label]?.test(sample)).toBe(true);
  });

  const GOOD = [
    'className="bg-surface-elevated text-ink border-border"',
    'className="border border-tint/8 bg-scrim/40 hover:bg-tint/4"',
    'className="bg-accent text-[var(--on-accent)]"',
    'className="bg-[var(--thumb)] shadow-soft"',
    'className="text-whitespace-nowrap"',
    '// PR #476 and issue #1234',
    "const darkness = 'dark'; // not a variant",
  ];

  it.each(GOOD)('no pattern matches the token-based sample %s', (sample) => {
    const hit = Object.entries(PATTERNS).filter(([, pattern]) => pattern.test(sample));
    expect(hit.map(([label]) => label)).toEqual([]);
  });
});

describe('HC-UIDRK-P-003: --tint, --scrim and --thumb exist in both themes', () => {
  const LIGHT = new Map<string, string>();
  for (const body of ruleBodies(css, /:root(?!\[)/)) {
    for (const [name, value] of declarations(body)) LIGHT.set(name, value);
  }
  const DARK = new Map<string, string>();
  for (const body of ruleBodies(css, /:root\[data-theme=['"]dark['"]\]/)) {
    for (const [name, value] of declarations(body)) DARK.set(name, value);
  }

  it.each([
    ['--tint', '#000000', '#ffffff'],
    ['--scrim', '#000000', '#000000'],
    ['--thumb', '#ffffff', '#c2beb5'],
  ])('%s is %s in light and %s in dark', (name, light, dark) => {
    expect(LIGHT.get(name)).toBe(light);
    expect(DARK.get(name)).toBe(dark);
  });

  it('declares color-scheme: dark under the dark theme', () => {
    const dark = ruleBodies(css, /:root\[data-theme=['"]dark['"]\]/).join('\n');
    expect(dark).toMatch(/color-scheme\s*:\s*dark\s*;/);
  });

  it('light --tint and --scrim stay pure black, so bg-black/N and bg-tint/N are the same pixels', () => {
    expect(parseInt((LIGHT.get('--tint') ?? '').slice(1), 16)).toBe(0);
    expect(parseInt((LIGHT.get('--scrim') ?? '').slice(1), 16)).toBe(0);
  });
});

describe('HC-UIDRK-P-004: the @theme block points colour utilities at the new tokens', () => {
  const theme = declarations(ruleBodies(css, /@theme/)[0] ?? '');

  it.each([
    ['--color-tint', 'var(--tint)'],
    ['--color-scrim', 'var(--scrim)'],
  ])('%s is %s', (name, value) => {
    expect(theme.get(name)).toBe(value);
  });
});

describe('HC-UIDRK-P-005: CategoryBadge uses status token pairs, not raw hues', () => {
  const EXPECTED: Array<[string, string, string]> = [
    ['imaging', 'bg-status-info-subtle', 'text-status-info'],
    ['pathology', 'bg-accent-subtle', 'text-accent'],
    ['visit_notes', 'bg-status-verified-subtle', 'text-status-verified'],
    ['lab', 'bg-status-caution-subtle', 'text-status-caution'],
    ['unknown', 'bg-surface-muted', 'text-ink-tertiary'],
  ];

  it.each(EXPECTED)('%s renders %s and %s', (category, bg, text) => {
    const { container } = render(createElement(CategoryBadge, { category }));
    const badge = container.firstElementChild as HTMLElement;
    expect(badge.className.split(/\s+/)).toEqual(expect.arrayContaining([bg, text]));
  });

  it('an unrecognised category falls back to the unknown style and label', () => {
    const { container } = render(createElement(CategoryBadge, { category: 'something-else' }));
    const badge = container.firstElementChild as HTMLElement;
    expect(badge.className).toContain('bg-surface-muted');
    expect(badge.textContent).toBe('Uncategorized');
  });
});
