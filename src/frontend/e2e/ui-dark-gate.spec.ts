/**
 * UI-DARK-FLIP baseline run (throwaway): only HC-UIDRK-004, on origin/main, so CI writes the light screenshots and
 * uploads them in the tw4-shots artifact. Not for merge.
 */

import { expect, test, type Page } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import { settleFiniteAnimations } from './support/gates';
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
      expect(shot).toMatchSnapshot(`uidrk-${slug(route)}.png`, { maxDiffPixelRatio: 0.005 });
    });
  }
});
