import { describe, it, expect, vi } from 'vitest';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { DARK_MODE_ENABLED, resolveTheme, currentTheme, watchOsTheme, withLightTheme } from '../theme/theme';

const FRONTEND_ROOT = resolve(__dirname, '..', '..');
const read = (path: string) => readFileSync(resolve(FRONTEND_ROOT, path), 'utf8');

describe('UI-THEME', () => {
  // Contract change (UI-DARK-FLIP, owner answer UI-DARK-MODE "Follow OS setting"): the flag was false until the flip.
  it('HC-UITH-001: dark mode is on, so the OS setting decides; the flag off still resolves to light', () => {
    expect(DARK_MODE_ENABLED).toBe(true);
    expect(currentTheme(undefined, true)).toBe('dark');
    expect(currentTheme(undefined, false)).toBe('light');
    expect(resolveTheme('system', true, false)).toBe('light');
    expect(resolveTheme('dark', true, false)).toBe('light');
  });

  it('HC-UITH-002: when enabled, system follows the OS and explicit pref wins', () => {
    expect(resolveTheme('system', true, true)).toBe('dark');
    expect(resolveTheme('system', false, true)).toBe('light');
    expect(resolveTheme('light', true, true)).toBe('light');
    expect(resolveTheme('dark', false, true)).toBe('dark');
  });

  it('HC-UITH-003: a throwing storage falls back to system and never throws', () => {
    const throwing = {
      getItem: () => {
        throw new Error('blocked');
      },
    } as unknown as Storage;
    // enabled=true + osDark=true: 'dark' proves the fallback pref is 'system'
    expect(currentTheme(throwing, true, true)).toBe('dark');
    expect(currentTheme(throwing, false, true)).toBe('light');
  });
});

/** A MediaQueryList that tests flip by hand: `set(true)` changes `matches` and fires every `change` listener. */
function fakeOsQuery(initial: boolean) {
  const listeners = new Set<(event: { matches: boolean }) => void>();
  const query = {
    matches: initial,
    addEventListener: vi.fn((type: string, listener: (event: { matches: boolean }) => void) => {
      if (type === 'change') listeners.add(listener);
    }),
    removeEventListener: vi.fn((type: string, listener: (event: { matches: boolean }) => void) => {
      if (type === 'change') listeners.delete(listener);
    }),
  };
  return {
    query: query as unknown as MediaQueryList,
    raw: query,
    listeners,
    set(matches: boolean) {
      query.matches = matches;
      listeners.forEach((listener) => listener({ matches }));
    },
  };
}

const noStorage = { getItem: () => null };

describe('UI-DARK-FLIP: the theme follows the OS live (UI-DARK-LIVE-Q)', () => {
  it('HC-UITH-006: sets data-theme on start and follows each OS change without a reload', () => {
    const os = fakeOsQuery(false);
    const root = document.createElement('html');
    const matchMedia = vi.fn(() => os.query);
    const stop = watchOsTheme({ root, matchMedia, storage: noStorage });
    expect(matchMedia).toHaveBeenCalledWith('(prefers-color-scheme: dark)');
    expect(root.dataset.theme).toBe('light');
    os.set(true);
    expect(root.dataset.theme).toBe('dark');
    os.set(false);
    expect(root.dataset.theme).toBe('light');
    stop();
  });

  it('HC-UITH-007: the stop function removes the very listener it added, once', () => {
    const os = fakeOsQuery(true);
    const root = document.createElement('html');
    const stop = watchOsTheme({ root, matchMedia: () => os.query, storage: noStorage });
    expect(root.dataset.theme).toBe('dark');
    expect(os.listeners.size).toBe(1);
    const added = os.raw.addEventListener.mock.calls[0]?.[1];
    stop();
    expect(os.listeners.size).toBe(0);
    expect(os.raw.removeEventListener).toHaveBeenCalledWith('change', added);
    os.set(false);
    expect(root.dataset.theme).toBe('dark');
  });

  it('HC-UITH-008: a stored light or dark pref still wins over a changing OS; a missing matchMedia never throws', () => {
    const os = fakeOsQuery(false);
    const root = document.createElement('html');
    const stop = watchOsTheme({ root, matchMedia: () => os.query, storage: { getItem: () => 'light' } });
    os.set(true);
    expect(root.dataset.theme).toBe('light');
    stop();

    const bare = document.createElement('html');
    bare.dataset.theme = 'light';
    const noop = watchOsTheme({
      root: bare,
      matchMedia: (() => {
        throw new Error('no matchMedia');
      }) as unknown as typeof window.matchMedia,
      storage: noStorage,
    });
    expect(() => noop()).not.toThrow();
    expect(bare.dataset.theme).toBe('light');
  });

  it('HC-UITH-009: the pre-paint script in index.html is switched on with the flag and has the same query and key', () => {
    const html = read('index.html');
    expect(html).toMatch(/var enabled = true;\s*\/\/ DARK_MODE_ENABLED/);
    expect(html).toContain("matchMedia('(prefers-color-scheme: dark)')");
    expect(html).toContain("getItem('asclexis-theme')");
  });

  it('HC-UITH-010: index.html has a light and a dark theme-color meta, the dark one the dark paper token', () => {
    const html = read('index.html');
    const css = read('src/styles/globals.css');
    const darkBlock = css.slice(css.indexOf(":root[data-theme='dark']"));
    const darkPaper = /--paper:\s*(#[0-9a-fA-F]{6})/.exec(darkBlock)?.[1]?.toLowerCase();
    const lightPaper = /--paper:\s*(#[0-9a-fA-F]{6})/.exec(css)?.[1]?.toLowerCase();
    const metas = [...html.matchAll(/<meta\s+name="theme-color"[^>]*>/g)].map((m) => m[0]);
    expect(metas).toHaveLength(2);
    const dark = metas.find((m) => m.includes('prefers-color-scheme: dark'));
    const light = metas.find((m) => !m.includes('media='));
    expect(dark?.toLowerCase()).toContain(`content="${darkPaper}"`);
    expect(light?.toLowerCase()).toContain(`content="${lightPaper}"`);
  });
});

describe('UI-DARK-FLIP: print and export are always light', () => {
  it('HC-UITH-012: withLightTheme runs fn on a light root, returns its value, and restores the theme (also on a throw)', () => {
    const root = document.documentElement;
    root.dataset.theme = 'dark';
    try {
      expect(withLightTheme(() => root.dataset.theme)).toBe('light');
      expect(root.dataset.theme).toBe('dark');
      expect(() =>
        withLightTheme(() => {
          throw new Error('boom');
        }),
      ).toThrow('boom');
      expect(root.dataset.theme).toBe('dark');
      delete root.dataset.theme;
      expect(withLightTheme(() => root.dataset.theme)).toBe('light');
      expect(root.hasAttribute('data-theme')).toBe(false);
    } finally {
      delete root.dataset.theme;
    }
  });

  it('HC-UITH-013: the dark token block sits inside @media screen, so print resolves to the light tokens', () => {
    const css = read('src/styles/globals.css').replace(/\/\*[\s\S]*?\*\//g, '');
    const at = css.indexOf(":root[data-theme='dark']");
    expect(at).toBeGreaterThan(-1);
    // Walk the text before the block, keeping the stack of open `{` preludes.
    const stack: string[] = [];
    let prelude = '';
    for (const ch of css.slice(0, at)) {
      if (ch === '{') {
        stack.push(prelude.trim());
        prelude = '';
      } else if (ch === '}') {
        stack.pop();
        prelude = '';
      } else if (ch === ';') {
        prelude = '';
      } else {
        prelude += ch;
      }
    }
    expect(stack).toContain('@media screen');
    // Only the one dark block, and no @media print rule redefines a token.
    expect(css.match(/:root\[data-theme='dark'\]\s*\{/g)).toHaveLength(1);
    expect(css).not.toMatch(/@media\s+print[^{]*\{[^@]*--paper/);
  });
});
