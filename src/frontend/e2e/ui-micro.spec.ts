/**
 * UI-MICRO (HC-UIMIC-003): axe `target-size` finds nothing on any route. A pointer target under 24 px (WCAG 2.5.8)
 * is what the row's raw-button and size sweeps remove; the plan names the password eye and the citation chip as
 * the two it saw at 20 px. The source-level checks (lint rules, copy, h1s) are in src/__tests__/ui-micro.test.ts.
 *
 * Runs on the dev server with the mock API (no backend), like ui-shell.spec.ts:
 *   npx playwright test e2e/ui-micro.spec.ts --project=chromium
 */

import { expect, test, type Page } from '@playwright/test';
import { axeGate } from './support/gates';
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

const VIEWPORTS = [
  { name: 'desktop', size: { width: 1440, height: 900 } },
  { name: 'phone', size: { width: 390, height: 844 } },
];

async function openRoute(page: Page, route: string): Promise<void> {
  await installMockApi(page);
  await seedMockSession(page);
  await page.goto(route);
  // /recover renders no main, so wait for any rendered content, then for the data requests to finish.
  await expect(page.locator('#root')).not.toBeEmpty({ timeout: 15_000 });
  await page.waitForLoadState('networkidle');
}

for (const viewport of VIEWPORTS) {
  test.describe(`HC-UIMIC-003 axe target-size on every route (${viewport.name})`, () => {
    test.use({ viewport: viewport.size });

    for (const route of [...AUTH_ROUTES, ...OPEN_ROUTES]) {
      test(`HC-UIMIC-003: ${route} has no pointer target under the minimum size`, async ({ page }) => {
        await openRoute(page, route);
        const { violations } = await axeGate(page);
        const targets = violations.filter((violation) => violation.id === 'target-size');
        const named = targets.flatMap((violation) => violation.nodes.map((node) => node.target.join(' ')));
        expect(named, `target-size violations on ${route}`).toEqual([]);
      });
    }
  });
}
