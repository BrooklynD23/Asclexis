import { test, expect } from '@playwright/test';

test.describe('UI-THEME', () => {
  test.use({ colorScheme: 'dark' });

  // Contract change (UI-DARK-FLIP, owner answer UI-DARK-MODE "Follow OS setting"): this asserted light until the flip.
  test('HC-UITH-004: OS dark preference yields data-theme=dark before paint', async ({ page }) => {
    await page.addInitScript(() => {
      document.addEventListener('DOMContentLoaded', () => {
        (window as unknown as { __themeAtDcl: string | null }).__themeAtDcl =
          document.documentElement.getAttribute('data-theme');
      });
    });
    await page.goto('/');
    await page.waitForLoadState('domcontentloaded');
    const recorded = await page.evaluate(
      () => (window as unknown as { __themeAtDcl: string | null }).__themeAtDcl,
    );
    expect(recorded).toBe('dark');
  });

  // UI-DARK-LIVE-Q "Live switch": the OS changes while the app is open and the theme follows, with no reload.
  test('HC-UITH-011: an OS change from dark to light flips data-theme live, and back', async ({ page }) => {
    await page.goto('/');
    const html = page.locator('html');
    await expect(html).toHaveAttribute('data-theme', 'dark');
    await page.evaluate(() => {
      (window as unknown as { __noReload: boolean }).__noReload = true;
    });
    await page.emulateMedia({ colorScheme: 'light' });
    await expect(html).toHaveAttribute('data-theme', 'light');
    await page.emulateMedia({ colorScheme: 'dark' });
    await expect(html).toHaveAttribute('data-theme', 'dark');
    expect(await page.evaluate(() => (window as unknown as { __noReload?: boolean }).__noReload)).toBe(true);
  });

  test('HC-UITH-005: /favicon.svg is served as SVG, not the SPA fallback', async ({ request }) => {
    const res = await request.get('/favicon.svg');
    expect(res.status()).toBe(200);
    expect(res.headers()['content-type']).toContain('svg');
    expect(await res.text()).toContain('<svg');
  });
});
