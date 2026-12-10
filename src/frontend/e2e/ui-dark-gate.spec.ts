/**
 * UI-DARK-FLIP: the browser half of the dark-mode gate (HC-UIDRK-002 .. 004). The source half, HC-UIDRK-001, is
 * src/__tests__/ui-dark-gate.test.ts.
 *
 *   002  with the OS in dark, every route has data-theme="dark" and axe finds nothing serious or critical; and the
 *        page follows an OS change live, with no reload (UI-DARK-LIVE-Q).
 *   003  in dark, no visible element larger than 40 x 40 px has a light background (a leftover white card).
 *   004  in light, every route looks as it did on origin/main before the flip: committed screenshots, taken in CI
 *        with the flag off, compared with a pixel budget (threshold 0: any changed channel value counts as a pixel).
 *        /trends and /interpret are in 002 and 003 only: no pre-flip baseline exists for them, and both redirect to
 *        /results, which 004 covers.
 *   005  print is always light, whatever the OS says (a printed recovery code must not be light ink on white paper).
 *
 * Runs on the dev server with the mock API (no backend), like ui-micro.spec.ts:
 *   npx playwright test e2e/ui-dark-gate.spec.ts --project=chromium
 *
 * Would not notice: 003 reads background colour only, so a light gradient, image or canvas passes, and a card that
 * is light but alpha-blended into a dark one is judged on the blend. 004 sees nothing under the 0.5 % pixel budget.
 */

import { expect, test, type Page } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import { axeGate, settleFiniteAnimations } from './support/gates';
import { installMockApi, seedMockSession } from './support/mockApi';

/** The authenticated routes in App.tsx (a redirect route, /notifications, ends on /medications?tab=reminders). */
const AUTH_ROUTES = [
  '/overview',
  '/inbox',
  '/verify',
  '/results',
  '/timeline',
  '/search',
  '/medications',
  '/medications/med-fixture-1',
  '/notifications',
  '/care-tasks',
  '/pinboards',
  '/explain',
  '/export',
  '/settings',
];
/** Outside the shell: the profile screens and the public About page. */
const OPEN_ROUTES = ['/setup', '/recover', '/about'];
const ROUTES = [...AUTH_ROUTES, ...OPEN_ROUTES];
/** The two redirect routes (both end on /results). They have no pre-flip baseline, so 004 leaves them out. */
const DARK_ROUTES = [...ROUTES, '/trends', '/interpret'];

const slug = (route: string): string => route.replace(/^\//, '').replace(/\//g, '-');

async function openRoute(page: Page, route: string): Promise<void> {
  await installMockApi(page);
  await seedMockSession(page);
  await page.goto(route);
  // /recover renders no main, so wait for any rendered content, then for the data requests to finish.
  await expect(page.locator('#root')).not.toBeEmpty({ timeout: 15_000 });
  await page.waitForLoadState('networkidle');
}

/** Waits for finite transitions, the web fonts and one frame, so a read or a screenshot is never mid-change. */
async function settle(page: Page): Promise<void> {
  await settleFiniteAnimations(page);
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
  });
}

// ---------------------------------------------------------------------------
// HC-UIDRK-002: dark, every route
// ---------------------------------------------------------------------------

test.describe('HC-UIDRK-002: the OS in dark, every route', () => {
  test.use({ colorScheme: 'dark', viewport: { width: 1440, height: 900 } });

  for (const route of DARK_ROUTES) {
    test(`HC-UIDRK-002: ${route} is data-theme=dark and passes axe`, async ({ page }) => {
      await openRoute(page, route);
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      const { blocking } = await axeGate(page);
      const named = blocking.map(
        (violation) =>
          `${violation.id} (${violation.impact}): ${violation.nodes.map((node) => node.target.join(' ')).slice(0, 4).join(' | ')}`
      );
      expect(named, `axe serious or critical on ${route} in dark`).toEqual([]);
    });
  }
});

test.describe('HC-UIDRK-002: the page follows the OS live', () => {
  test.use({ colorScheme: 'light', viewport: { width: 1440, height: 900 } });

  test('HC-UIDRK-002: light to dark to light with no reload, on the OS change alone', async ({ page }) => {
    await openRoute(page, '/overview');
    const html = page.locator('html');
    await expect(html).toHaveAttribute('data-theme', 'light');
    // A marker only a document that was not reloaded still has.
    await page.evaluate(() => {
      (window as unknown as { __noReload: boolean }).__noReload = true;
    });

    await page.emulateMedia({ colorScheme: 'dark' });
    await expect(html).toHaveAttribute('data-theme', 'dark');
    await settle(page);
    const darkBackground = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);

    await page.emulateMedia({ colorScheme: 'light' });
    await expect(html).toHaveAttribute('data-theme', 'light');
    await settle(page);
    const lightBackground = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);

    expect(darkBackground).not.toBe(lightBackground);
    expect(await page.evaluate(() => (window as unknown as { __noReload?: boolean }).__noReload)).toBe(true);
  });
});

// ---------------------------------------------------------------------------
// HC-UIDRK-003: dark, no light card
// ---------------------------------------------------------------------------

interface LightSurface {
  element: string;
  box: string;
  background: string;
  luminance: number;
}

/**
 * Every visible element larger than 40 x 40 px whose background, blended over the backgrounds behind it, has a
 * relative luminance above 0.8. An element with a transparent background is skipped. Colours are read through a
 * canvas, which parses any CSS colour (rgb, color(srgb ...), oklab ...) and blends alpha the way the page does.
 */
async function lightSurfaces(page: Page): Promise<LightSurface[]> {
  return page.evaluate(() => {
    const canvas = document.createElement('canvas');
    canvas.width = 1;
    canvas.height = 1;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    if (!ctx) throw new Error('no 2d canvas');

    /** [r, g, b, a] of a CSS colour, or null when the browser cannot parse it. */
    const parse = (value: string): [number, number, number, number] | null => {
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = '#010203';
      ctx.fillStyle = value;
      if (ctx.fillStyle === '#010203' && value.replace(/\s/g, '') !== 'rgb(1,2,3)') return null;
      ctx.fillRect(0, 0, 1, 1);
      const data = ctx.getImageData(0, 0, 1, 1).data;
      return [data[0] ?? 0, data[1] ?? 0, data[2] ?? 0, (data[3] ?? 0) / 255];
    };

    const channel = (c: number): number => {
      const s = c / 255;
      return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    };

    // The colour under everything: --paper, which <body> paints. Dark is the dark --paper in globals.css.
    const base = document.documentElement.dataset.theme === 'dark' ? '#141412' : '#ffffff';

    /** The element's background blended over every background behind it, as [r, g, b]. */
    const blended = (element: Element): [number, number, number] => {
      const chain: Element[] = [];
      for (let node: Element | null = element; node; node = node.parentElement) chain.unshift(node);
      ctx.globalCompositeOperation = 'source-over';
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = base;
      ctx.fillRect(0, 0, 1, 1);
      for (const node of chain) {
        const background = getComputedStyle(node).backgroundColor;
        if (background === 'rgba(0, 0, 0, 0)' || background === 'transparent') continue;
        ctx.fillStyle = '#010203';
        ctx.fillStyle = background;
        ctx.fillRect(0, 0, 1, 1);
      }
      const data = ctx.getImageData(0, 0, 1, 1).data;
      return [data[0] ?? 0, data[1] ?? 0, data[2] ?? 0];
    };

    const found: Array<{ element: string; box: string; background: string; luminance: number }> = [];
    const skipTags = new Set(['IMG', 'CANVAS', 'SVG', 'VIDEO', 'PICTURE', 'SCRIPT', 'STYLE', 'HEAD', 'HTML']);
    for (const element of Array.from(document.body.querySelectorAll('*'))) {
      if (skipTags.has(element.tagName.toUpperCase())) continue;
      if (element.closest('svg')) continue;
      const style = getComputedStyle(element);
      if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) continue;
      const rect = element.getBoundingClientRect();
      if (rect.width <= 40 || rect.height <= 40) continue;
      const own = parse(style.backgroundColor);
      if (own === null) {
        found.push({
          element: `${element.tagName.toLowerCase()}.${String(element.getAttribute('class') ?? '').slice(0, 60)}`,
          box: `${Math.round(rect.width)}x${Math.round(rect.height)}`,
          background: `unparsable: ${style.backgroundColor}`,
          luminance: -1,
        });
        continue;
      }
      if (own[3] === 0) continue;
      const [r, g, b] = blended(element);
      const luminance = 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
      if (luminance > 0.8) {
        found.push({
          element: `${element.tagName.toLowerCase()}.${String(element.getAttribute('class') ?? '').slice(0, 60)}`,
          box: `${Math.round(rect.width)}x${Math.round(rect.height)}`,
          background: `${style.backgroundColor} -> rgb(${r}, ${g}, ${b})`,
          luminance: Math.round(luminance * 1000) / 1000,
        });
      }
    }
    return found;
  });
}

test.describe('HC-UIDRK-003: dark, no light card', () => {
  test.use({ colorScheme: 'dark', viewport: { width: 1440, height: 900 } });

  for (const route of DARK_ROUTES) {
    test(`HC-UIDRK-003: ${route} has no visible element over 40 x 40 px with a light background`, async ({ page }) => {
      await openRoute(page, route);
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      await settle(page);
      const found = await lightSurfaces(page);
      expect(found.map((item) => `${item.element} ${item.box} ${item.background} L=${item.luminance}`)).toEqual([]);
    });
  }

  test('HC-UIDRK-003: the check fires on a white card, a half-opaque white card, and not on a dark or tinted one', async ({
    page,
  }) => {
    await openRoute(page, '/about');
    await settle(page);
    await page.evaluate(() => {
      const add = (id: string, background: string) => {
        const card = document.createElement('div');
        card.className = id;
        card.style.cssText = `position:fixed;top:10px;left:10px;width:80px;height:80px;background:${background}`;
        document.body.appendChild(card);
      };
      add('probe-white', '#ffffff');
      add('probe-half-white', 'rgba(255, 255, 255, 0.9)');
      add('probe-color-mix', 'color-mix(in srgb, white 95%, transparent)');
      add('probe-dark', '#1c1c19');
      add('probe-tint', 'rgba(255, 255, 255, 0.04)');
    });
    const found = await lightSurfaces(page);
    const flagged = found.filter((item) => item.element.startsWith('div.probe-')).map((item) => item.element);
    expect(flagged).toEqual(['div.probe-white', 'div.probe-half-white', 'div.probe-color-mix']);
  });
});

// ---------------------------------------------------------------------------
// HC-UIDRK-005: print is always light
// ---------------------------------------------------------------------------

test.describe('HC-UIDRK-005: print is always light', () => {
  test.use({ colorScheme: 'dark', viewport: { width: 1280, height: 800 } });

  test('HC-UIDRK-005: under print media in dark, the tokens and the page colours are the light ones; on screen they are dark', async ({
    page,
  }) => {
    await openRoute(page, '/about');
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    const read = () =>
      page.evaluate(() => ({
        ink: getComputedStyle(document.documentElement).getPropertyValue('--ink-1').trim(),
        text: getComputedStyle(document.body).color,
        paper: getComputedStyle(document.body).backgroundColor,
      }));
    await settle(page);
    expect(await read()).toEqual({ ink: '#eeece6', text: 'rgb(238, 236, 230)', paper: 'rgb(20, 20, 18)' });

    await page.emulateMedia({ media: 'print', colorScheme: 'dark' });
    await settle(page);
    // data-theme is still dark; only the media changed, so this is the CSS keeping print light.
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    expect(await read()).toEqual({ ink: '#1c1b19', text: 'rgb(28, 27, 25)', paper: 'rgb(246, 245, 241)' });
  });
});

// ---------------------------------------------------------------------------
// HC-UIDRK-004: light is unchanged
// ---------------------------------------------------------------------------

const SHOTS = 'test-results/tw4-shots';
/** One instant for every shot, so a date or a "next dose" never moves the pixels. */
const FIXED_TIME = new Date('2026-03-15T10:00:00');

test.describe('HC-UIDRK-004: light looks as it did before the flip', () => {
  test.use({
    colorScheme: 'light',
    viewport: { width: 1280, height: 800 },
    contextOptions: { reducedMotion: 'reduce' },
  });

  for (const route of ROUTES) {
    test(`HC-UIDRK-004: ${route} in light matches the committed screenshot`, async ({ page }) => {
      await page.clock.setFixedTime(FIXED_TIME);
      await openRoute(page, route);
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
      await settle(page);
      const shot = await page.screenshot({ fullPage: true, animations: 'disabled' });
      // The tw4-shots folder is what CI uploads. A copy here is how the actuals reach a person when the baseline is
      // missing or moved, since a snapshot diff alone stays inside test-results.
      mkdirSync(SHOTS, { recursive: true });
      writeFileSync(`${SHOTS}/uidrk-${slug(route)}.png`, shot);
      expect(shot).toMatchSnapshot(`uidrk-${slug(route)}.png`, { threshold: 0, maxDiffPixelRatio: 0.005 });
    });
  }
});
