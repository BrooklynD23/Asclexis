/**
 * Source scanner for unmigrated colour (UI-DARK-PREP HC-UIDRK-P-*, UI-DARK-FLIP HC-UIDRK-001).
 *
 * One list of patterns and one walker, shared by both tests so the prep scan and the flip gate cannot drift apart.
 * It lives under __tests__/support, which the walker skips, so the patterns' own bad samples are never scanned.
 *
 * Would not notice: a colour built at run time (a template string, a canvas fillStyle).
 */
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';

export const SRC_ROOT = resolve(__dirname, '..', '..');

/** App source: every .ts and .tsx under src/ except tests (__tests__ and *.test.* / *.spec.*). */
export function appSourceFiles(dir: string = SRC_ROOT): string[] {
  return walk(dir, /\.tsx?$/, true);
}

/** Every .css under src/. */
export function cssFiles(dir: string = SRC_ROOT): string[] {
  return walk(dir, /\.css$/, false);
}

function walk(dir: string, match: RegExp, skipTests: boolean): string[] {
  const files: string[] = [];
  for (const entry of readdirSync(dir)) {
    const path = join(dir, entry);
    if (statSync(path).isDirectory()) {
      if (entry !== '__tests__') files.push(...walk(path, match, skipTests));
    } else if (match.test(entry) && !(skipTests && /\.(test|spec)\.tsx?$/.test(entry))) {
      files.push(path);
    }
  }
  return files;
}

const PALETTE =
  'gray|slate|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose';

/** Every Tailwind utility prefix that takes a colour. */
const COLOUR_UTILITY =
  'bg|text|border(?:-[trblxyse])?|divide|ring(?:-offset)?|outline|shadow|from|via|to|fill|stroke|placeholder|decoration|accent|caret';

/** The CSS named colours, minus transparent and currentcolor, which follow the theme. */
const NAMED_COLOURS =
  'aliceblue|antiquewhite|aqua|aquamarine|azure|beige|bisque|black|blanchedalmond|blue|blueviolet|brown|burlywood|' +
  'cadetblue|chartreuse|chocolate|coral|cornflowerblue|cornsilk|crimson|cyan|darkblue|darkcyan|darkgoldenrod|darkgray|' +
  'darkgreen|darkgrey|darkkhaki|darkmagenta|darkolivegreen|darkorange|darkorchid|darkred|darksalmon|darkseagreen|' +
  'darkslateblue|darkslategray|darkslategrey|darkturquoise|darkviolet|deeppink|deepskyblue|dimgray|dimgrey|dodgerblue|' +
  'firebrick|floralwhite|forestgreen|fuchsia|gainsboro|ghostwhite|gold|goldenrod|gray|green|greenyellow|grey|honeydew|' +
  'hotpink|indianred|indigo|ivory|khaki|lavender|lavenderblush|lawngreen|lemonchiffon|lightblue|lightcoral|lightcyan|' +
  'lightgoldenrodyellow|lightgray|lightgreen|lightgrey|lightpink|lightsalmon|lightseagreen|lightskyblue|lightslategray|' +
  'lightslategrey|lightsteelblue|lightyellow|lime|limegreen|linen|magenta|maroon|mediumaquamarine|mediumblue|' +
  'mediumorchid|mediumpurple|mediumseagreen|mediumslateblue|mediumspringgreen|mediumturquoise|mediumvioletred|' +
  'midnightblue|mintcream|mistyrose|moccasin|navajowhite|navy|oldlace|olive|olivedrab|orange|orangered|orchid|' +
  'palegoldenrod|palegreen|paleturquoise|palevioletred|papayawhip|peachpuff|peru|pink|plum|powderblue|purple|' +
  'rebeccapurple|red|rosybrown|royalblue|saddlebrown|salmon|sandybrown|seagreen|seashell|sienna|silver|skyblue|' +
  'slateblue|slategray|slategrey|snow|springgreen|steelblue|tan|teal|thistle|tomato|turquoise|violet|wheat|white|' +
  'whitesmoke|yellow|yellowgreen';

/** The style properties (camelCase in a style object, kebab-case in CSS) whose value is or holds a colour. */
const STYLE_PROP =
  '(?:[A-Za-z]*Color|color|background|border[A-Za-z]*|outline[A-Za-z]*|fill|stroke|boxShadow|textShadow)';
const CSS_PROP = '(?:[a-z-]*color|background|border[a-z-]*|outline[a-z-]*|fill|stroke|box-shadow|text-shadow)';

/** Patterns that apply to a class name, a style object, an SVG attribute or a CSS declaration alike. */
export const COMMON_PATTERNS: Record<string, RegExp> = {
  // bg-white, text-black/50, hover:bg-white: a utility that is a raw white or black fill or text.
  'black or white fill or text': /(?<![\w-])(?:bg|text)-(?:white|black)(?![\w-])/,
  // border-black/6, divide-black/4, ring-white, ring-offset-white, outline-black/10, from-black, placeholder-white.
  'black or white border, divide, ring, outline, shadow or gradient': new RegExp(
    `(?<![\\w-])(?:${COLOUR_UTILITY})-(?:white|black)(?![\\w-])`
  ),
  // text-blue-700, bg-amber-50, border-gray-200, ring-offset-gray-100, from-blue-500, placeholder-gray-400.
  'raw palette hue': new RegExp(`(?<![\\w-])(?:${COLOUR_UTILITY})-(?:${PALETTE})-\\d+(?![\\w-])`),
  // bg-[#fff], text-[#1c1b19].
  'arbitrary hex in a class name': /\[#[0-9a-fA-F]{3,8}\]/,
  // rgb(…), rgba(…), hsl(…), hsla(…), oklch(…) in source.
  'colour function': /(?<![\w-])(?:rgba?|hsla?|oklch|oklab)\(/,
  // dark:bg-surface follows the OS media query, not data-theme, so it is the wrong switch (plan §2.2).
  'dark: variant': /(?<![\w-])(?:[\w[\]-]+:)*dark:[\w[!-]/,
};

/** style={{ color: 'white' }}, fill="black", border: '1px solid white'. */
export const NAMED_COLOUR_IN_STYLE: Record<string, RegExp> = {
  'named colour in a style or SVG attribute': new RegExp(
    `(?<![\\w-])${STYLE_PROP}\\s*[:=]\\s*\\{?\\s*['"\`][^'"\`]*\\b(?:${NAMED_COLOURS})\\b`
  ),
};

/** Any quoted hex literal: strict, so it needs an exemption for ResultsPage's canvas fallback. */
export const HEX_ANYWHERE: Record<string, RegExp> = {
  // style={{ color: '#fff' }}, fill="#123456", but also any other quoted hex.
  'hex literal in a string': /['"`]#[0-9a-fA-F]{3,8}['"`]/,
};

/** A hex literal that is the value of a style property or an SVG attribute. Leaves a canvas fillStyle alone. */
export const HEX_IN_STYLE: Record<string, RegExp> = {
  'hex literal in a style or SVG attribute': new RegExp(
    `(?<![\\w-])${STYLE_PROP}\\s*[:=]\\s*\\{?\\s*['"\`][^'"\`]*#[0-9a-fA-F]{3,8}\\b`
  ),
};

export interface Exemption {
  file: string;
  text: string;
}

/** One finding per (line, pattern): `path:line [label] text`. */
export function scanSource(patterns: Record<string, RegExp>, exempt?: Exemption): string[] {
  const hits: string[] = [];
  for (const path of appSourceFiles()) {
    const rel = relative(SRC_ROOT, path).split('\\').join('/');
    readFileSync(path, 'utf8')
      .split('\n')
      .forEach((line, index) => {
        if (exempt && rel === exempt.file && line.includes(exempt.text)) return;
        for (const [label, pattern] of Object.entries(patterns)) {
          if (pattern.test(line)) hits.push(`${rel}:${index + 1} [${label}] ${line.trim().slice(0, 120)}`);
        }
      });
  }
  return hits;
}

/** The token blocks that may hold raw colour: @theme, :root and :root[data-theme='dark']. */
const TOKEN_BLOCK = /(?:@theme(?:\s+inline)?|:root(?:\[data-theme=['"]dark['"]\])?)\s*\{/g;

/** CSS with comments and every token block removed. Line numbers are kept (a removed block leaves its newlines). */
export function stripTokenBlocks(css: string): string {
  const source = css.replace(/\/\*[\s\S]*?\*\//g, (comment) => comment.replace(/[^\n]/g, ' '));
  let out = '';
  let cursor = 0;
  for (const match of source.matchAll(TOKEN_BLOCK)) {
    const start = match.index ?? 0;
    if (start < cursor) continue;
    let depth = 1;
    let i = start + match[0].length;
    while (i < source.length && depth > 0) {
      if (source[i] === '{') depth += 1;
      else if (source[i] === '}') depth -= 1;
      i += 1;
    }
    out += source.slice(cursor, start) + source.slice(start, i).replace(/[^\n]/g, ' ');
    cursor = i;
  }
  return out + source.slice(cursor);
}

/** The patterns for a CSS declaration: the common ones, a hex literal, and a named colour after a colour property. */
export const CSS_PATTERNS: Record<string, RegExp> = {
  ...COMMON_PATTERNS,
  'hex colour in CSS': /#[0-9a-fA-F]{3,8}\b(?![\w-])/,
  'named colour in CSS': new RegExp(`(?<![\\w-])${CSS_PROP}\\s*:[^;{}]*\\b(?:${NAMED_COLOURS})\\b`),
};

/** Every .css under src/, outside its token blocks. */
export function scanCss(): string[] {
  const hits: string[] = [];
  for (const path of cssFiles()) {
    const rel = relative(SRC_ROOT, path).split('\\').join('/');
    stripTokenBlocks(readFileSync(path, 'utf8'))
      .split('\n')
      .forEach((line, index) => {
        for (const [label, pattern] of Object.entries(CSS_PATTERNS)) {
          if (pattern.test(line)) hits.push(`${rel}:${index + 1} [${label}] ${line.trim().slice(0, 120)}`);
        }
      });
  }
  return hits;
}
