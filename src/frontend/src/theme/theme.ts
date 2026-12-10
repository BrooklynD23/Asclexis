/**
 * Theme resolution (UI-THEME, UI-DARK-FLIP).
 *
 * Dark mode follows the OS setting (owner answers UI-DARK-MODE and UI-DARK-LIVE-Q): the inline pre-paint script in
 * index.html sets data-theme before first paint, and watchOsTheme() keeps it in step when the OS changes. There is no
 * in-app toggle. The inline script mirrors resolveTheme(); keep them in sync.
 */
export const DARK_MODE_ENABLED = true;

const OS_DARK_QUERY = '(prefers-color-scheme: dark)';

export type ThemePref = 'light' | 'dark' | 'system';

/** Single storage key. No UI writes it yet. */
export const THEME_STORAGE_KEY = 'asclexis-theme';

export function resolveTheme(
  pref: ThemePref,
  osDark: boolean,
  enabled: boolean,
): 'light' | 'dark' {
  if (!enabled) return 'light';
  if (pref === 'system') return osDark ? 'dark' : 'light';
  return pref;
}

/** Missing or invalid value, or a throwing storage, gives 'system'. */
export function readThemePref(
  storage?: Pick<Storage, 'getItem'>,
): ThemePref {
  try {
    const s = storage ?? window.localStorage;
    const v = s.getItem(THEME_STORAGE_KEY);
    return v === 'light' || v === 'dark' || v === 'system' ? v : 'system';
  } catch {
    return 'system';
  }
}

/** Never throws. */
export function currentTheme(
  storage: Pick<Storage, 'getItem'> | undefined,
  osDark: boolean,
  enabled: boolean = DARK_MODE_ENABLED,
): 'light' | 'dark' {
  return resolveTheme(readThemePref(storage), osDark, enabled);
}

export interface WatchOsThemeOptions {
  root?: HTMLElement;
  matchMedia?: (query: string) => MediaQueryList;
  storage?: Pick<Storage, 'getItem'>;
}

/**
 * Sets data-theme on the root now and again on every OS colour-scheme change, so the app follows the OS without a
 * reload (UI-DARK-LIVE-Q). Returns the function that removes the listener; call it on HMR dispose. Never throws: with
 * no matchMedia the pre-paint value stays and the returned function does nothing.
 */
export function watchOsTheme(options: WatchOsThemeOptions = {}): () => void {
  let query: MediaQueryList;
  try {
    const root = options.root ?? document.documentElement;
    query = (options.matchMedia ?? window.matchMedia.bind(window))(OS_DARK_QUERY);
    const apply = (): void => {
      root.dataset.theme = currentTheme(options.storage, query.matches);
    };
    apply();
    query.addEventListener('change', apply);
    return () => query.removeEventListener('change', apply);
  } catch {
    return () => {};
  }
}

/**
 * Runs `fn` with the root forced to the light theme, then puts the root back as it was, also when `fn` throws. A saved
 * file is a document, not a screen (owner answer "Always light"): a chart export reads its colours inside this, so
 * it carries the light token values whatever the app theme is. `fn` must be synchronous and read what it needs
 * (getComputedStyle forces the style recalculation); nothing is painted while the attribute is light, because no frame
 * runs between the two writes.
 */
export function withLightTheme<T>(fn: () => T): T {
  const root = document.documentElement;
  const previous = root.getAttribute('data-theme');
  root.setAttribute('data-theme', 'light');
  try {
    return fn();
  } finally {
    if (previous === null) root.removeAttribute('data-theme');
    else root.setAttribute('data-theme', previous);
  }
}
