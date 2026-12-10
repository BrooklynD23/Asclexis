/**
 * UI-SHOWCASE-KIT e2e (plan section 7.6, "UI-SHOWCASE-KIT"): BeamBorder (S2), ThinkingOrb (S3), ShowcaseReveal (S1)
 * and EmptyState, in a real browser.
 *
 * The plan asks for "G on a test route; G5 screenshot of each recipe". The kit has no route of its own, so two real
 * routes carry it, both reachable with no backend:
 *  - /about (public, makes no API request): S1 (ShowcaseReveal id "about"), S2 (BeamBorder round "Open Asclexis") and
 *    S3 (ThinkingOrb, 64 px, status "How it reads a report").
 *  - /pinboards (signed in, the shared mock answers an empty list): EmptyState with its required action, which takes
 *    the S1 entrance under the shared id "empty-state".
 * The component rules themselves (HC-UISK-001...006) are pinned in fe/__tests__/ui-showcase.test.tsx under jsdom. This
 * spec checks what jsdom cannot: the running CSS animation, the resolved token colours, the lazy chunk, the real
 * sessionStorage and matchMedia, and the picture.
 *
 * What is here: HC-UISK-001...006 in the browser, G1 (axe, light and dark), G5 (reduced-motion snapshot and one
 * screenshot per recipe, attached and annotated 'gate-g5-screenshot'), G6 (390 and 320), G7.
 * What is not: G2 and G3 (timing, quiet box only; ui-about.spec.ts and ui-documents.spec.ts measure them on the pages
 * that use the kit) and HC-UISK-004's build:check row (it needs a production build, so ui-budget.test.ts asserts it).
 *
 * No test here sleeps. A state is waited for by what it shows (a locator, a poll, an animation list).
 */

import { expect, test, type Page, type TestInfo } from '@playwright/test';
import {
  axeGate,
  consoleAndNetworkGuard,
  noHorizontalScroll,
  reducedMotionSnapshot,
  setTheme,
  settleFiniteAnimations,
  settleTheme,
  type Theme,
} from './support/gates';
import { installMockApi, seedMockSession } from './support/mockApi';

const DESKTOP = { width: 1440, height: 900 };
const PHONE = { width: 390, height: 844 };
const SMALL_PHONE = { width: 320, height: 640 };
const THEMES: Theme[] = ['light', 'dark'];

const ABOUT_GROUP = '[data-about-group="how-it-works"]';
const ORB_STATUS = 'How it reads a report';
const EMPTY_TITLE = 'No pinboards yet';
const EMPTY_ACTION = 'Name a pinboard';
/** The chunk the orb library loads from: the dev server's module name, or a production chunk (see ui-documents.spec.ts). */
const ORB_CHUNK = /thinking-orbs|\/index\.es-/;
/** The S1 starting transform (plan section 2.6): 12 px down. */
const RISE = /translateY\(12px\)/;

type Viewport = { width: number; height: number };

const aboutHeading = (page: Page) => page.getByRole('heading', { level: 1, name: 'About Asclexis' });
const orbStatus = (page: Page) => page.getByRole('status').filter({ hasText: ORB_STATUS });
const emptyTitle = (page: Page) => page.getByRole('heading', { name: EMPTY_TITLE });

async function waitForFonts(page: Page): Promise<void> {
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
}

/** Waits until the effective opacity (the element's own times every ancestor's) of the first match is 1. `text` picks by exact text. */
async function waitForOpaque(page: Page, selector: string, text?: string): Promise<void> {
  await page.waitForFunction(
    ({ sel, wanted }) => {
      const el = Array.from(document.querySelectorAll(sel)).find(
        (candidate) => wanted === null || candidate.textContent?.trim() === wanted
      );
      if (!el) return false;
      let opacity = 1;
      for (let node: Element | null = el; node; node = node.parentElement) opacity *= Number(getComputedStyle(node).opacity);
      return opacity >= 0.99;
    },
    { sel: selector, wanted: text ?? null },
    { polling: 'raf', timeout: 10_000 }
  );
}

/** Opens /about and waits until the page is at rest: the orb canvas mounted, fonts loaded, every finite animation done. */
async function openAbout(page: Page, options: { viewport?: Viewport; reduced?: boolean } = {}) {
  await page.setViewportSize(options.viewport ?? DESKTOP);
  if (options.reduced) await page.emulateMedia({ reducedMotion: 'reduce' });
  const guard = consoleAndNetworkGuard(page);
  await page.goto('/about');
  await expect(page).toHaveURL(/\/about$/);
  await expect(aboutHeading(page)).toBeVisible();
  await expect(page.locator('canvas')).toHaveCount(1);
  await waitForFonts(page);
  await waitForOpaque(page, ABOUT_GROUP);
  await settleFiniteAnimations(page);
  return { guard };
}

/** Opens /pinboards with no pinboards, so the page shows the EmptyState, and waits until it is at rest. */
async function openEmptyPinboards(page: Page, options: { viewport?: Viewport; reduced?: boolean } = {}) {
  await page.setViewportSize(options.viewport ?? DESKTOP);
  if (options.reduced) await page.emulateMedia({ reducedMotion: 'reduce' });
  const mock = await installMockApi(page);
  await seedMockSession(page);
  const guard = consoleAndNetworkGuard(page, { mock });
  await page.goto('/pinboards');
  await expect(emptyTitle(page)).toBeVisible();
  await expect(page.getByRole('button', { name: EMPTY_ACTION })).toBeVisible();
  await waitForFonts(page);
  await waitForOpaque(page, 'h3', EMPTY_TITLE);
  await settleFiniteAnimations(page);
  return { guard, mock };
}

/**
 * Records, in the page, the inline transforms and opacity of the element and its ancestors at the moment the element
 * first appears: the React commit, before the first paint and before any animation has started. That is the S1
 * starting state, read without a timer: a rise of 12 px at opacity 0 on a first visit, no rise on a later one.
 * `text` picks one of several matches by its exact text. The init script runs again on a reload, with a clean window.
 */
async function traceFirstPaint(page: Page, selector: string, text?: string): Promise<void> {
  await page.addInitScript(
    ({ sel, wanted }) => {
      const w = window as unknown as { __firstPaint?: { transforms: string[]; opacity: number } };
      const read = (): boolean => {
        if (w.__firstPaint) return true;
        const el = Array.from(document.querySelectorAll<HTMLElement>(sel)).find(
          (candidate) => wanted === null || candidate.textContent?.trim() === wanted
        );
        if (!el) return false;
        const transforms: string[] = [];
        let opacity = 1;
        let depth = 0;
        for (let node: HTMLElement | null = el; node && depth < 5; node = node.parentElement, depth += 1) {
          if (node.style.transform && node.style.transform !== 'none') transforms.push(node.style.transform);
          if (node.style.opacity !== '') opacity = Math.min(opacity, Number(node.style.opacity));
        }
        w.__firstPaint = { transforms, opacity };
        return true;
      };
      new MutationObserver((_records, observer) => {
        if (read()) observer.disconnect();
      }).observe(document, { childList: true, subtree: true });
    },
    { sel: selector, wanted: text ?? null }
  );
}

/** What traceFirstPaint recorded, as one string for the transforms and the lowest inline opacity. */
async function firstPaint(page: Page): Promise<{ transform: string; opacity: number }> {
  await page.waitForFunction(() => (window as unknown as { __firstPaint?: unknown }).__firstPaint !== undefined);
  const trace = await page.evaluate(
    () => (window as unknown as { __firstPaint: { transforms: string[]; opacity: number } }).__firstPaint
  );
  return { transform: trace.transforms.join(' '), opacity: trace.opacity };
}

/** The computed colour of a token as the browser serialises it. A probe element reads it, so no value is copied from the CSS. */
async function resolveToken(page: Page, token: string): Promise<string> {
  return page.evaluate((name) => {
    const probe = document.createElement('span');
    probe.style.color = `var(${name})`;
    document.body.appendChild(probe);
    const colour = getComputedStyle(probe).color;
    probe.remove();
    return colour;
  }, token);
}

/** Running animations whose target is inside `selector`, as "name (infinite|finite)". */
async function runningAnimationsIn(page: Page, selector: string): Promise<string[]> {
  return page.evaluate((sel) => {
    return document
      .getAnimations()
      .filter((animation) => {
        const target = (animation.effect as KeyframeEffect | null)?.target;
        return animation.playState === 'running' && target instanceof Element && target.closest(sel) !== null;
      })
      .map((animation) => {
        const name = (animation as CSSAnimation).animationName ?? (animation as CSSTransition).transitionProperty ?? 'script';
        return `${name} (${animation.effect?.getComputedTiming().iterations === Infinity ? 'infinite' : 'finite'})`;
      });
  }, selector);
}

/** Attaches a picture to the report and writes it under the test's output directory, annotated for the PR (as ui-documents.spec.ts does). */
async function keep(testInfo: TestInfo, name: string, take: (path: string) => Promise<Buffer>): Promise<void> {
  const path = testInfo.outputPath(`g5-${name}.png`);
  await testInfo.attach(name, { body: await take(path), contentType: 'image/png' });
  testInfo.annotations.push({ type: 'gate-g5-screenshot', description: path });
}

// ---------------------------------------------------------------------------
// S2: BeamBorder
// ---------------------------------------------------------------------------
test.describe('HC-UISK-001 and 002: BeamBorder (S2)', () => {
  test('HC-UISK-001: with full motion an active beam loops 2.4 s linear on the border layer, and the content never animates', async ({
    page,
  }) => {
    // Would not notice: a beam that looks right but sits on the content, or one that stops looping after a while.
    // RED before UI-SHOWCASE-KIT: no .beam-border element.
    const { guard } = await openAbout(page);
    const card = page.locator('.beam-border[data-active="true"]');
    await expect(card).toHaveCount(1);
    await expect(card).toHaveAttribute('data-motion', 'full');
    await expect(card.locator('.beam-border__beam')).toHaveCount(1);
    await expect(card.locator('.beam-border__frame')).toHaveCount(0);

    const beam = await card.locator('.beam-border__beam').evaluate((el) => {
      const spin = el.getAnimations().filter((animation) => (animation as CSSAnimation).animationName === 'beam-spin');
      const timing = spin[0]?.effect?.getComputedTiming();
      return {
        count: spin.length,
        running: spin[0]?.playState === 'running',
        infinite: timing?.iterations === Infinity,
        duration: timing?.duration,
        easing: timing?.easing,
        pointerEvents: getComputedStyle(el).pointerEvents,
        ariaHidden: el.getAttribute('aria-hidden'),
      };
    });
    expect(beam).toEqual({
      count: 1,
      running: true,
      infinite: true,
      duration: 2400,
      easing: 'linear',
      pointerEvents: 'none',
      ariaHidden: 'true',
    });

    // Only the border layer animates: nothing under the content layer runs.
    expect(await runningAnimationsIn(page, '.beam-border__content')).toEqual([]);
    // The content is still a real, usable link.
    await expect(card.getByRole('link', { name: 'Open Asclexis' })).toBeEnabled();
    guard.assertClean();
  });

  test('HC-UISK-001: under reduced motion there is no beam and nothing in the card animates, only a static 1 px accent border', async ({
    page,
  }) => {
    // Would not notice: a beam hidden with `display: none` while the animation still runs. The animation list is read,
    // not the box. RED before UI-SHOWCASE-KIT: no static frame.
    await openAbout(page, { reduced: true });
    const card = page.locator('.beam-border[data-active="true"]');
    await expect(card).toHaveAttribute('data-motion', 'reduced');
    await expect(card.locator('.beam-border__beam')).toHaveCount(0);
    await expect(card.locator('.beam-border__frame')).toHaveCount(1);

    const accent = await resolveToken(page, '--accent');
    const frame = await card.locator('.beam-border__frame').evaluate((el) => {
      const style = getComputedStyle(el);
      return {
        width: style.borderTopWidth,
        style: style.borderTopStyle,
        colour: style.borderTopColor,
        animationName: style.animationName,
      };
    });
    expect(frame).toEqual({ width: '1px', style: 'solid', colour: accent, animationName: 'none' });
    expect(await runningAnimationsIn(page, '.beam-border')).toEqual([]);
  });

  for (const theme of THEMES) {
    test(`HC-UISK-002: the beam and the static frame use only --accent, --accent-ink and --band (${theme})`, async ({ page }) => {
      // Would not notice: a colour that matches a token in one theme only. Both themes are read, and the gradient's
      // colour list is compared with the tokens as the browser resolves them. RED before UI-SHOWCASE-KIT: no beam.
      await openAbout(page);
      await settleTheme(page, theme);
      const [accent, accentInk, band] = await Promise.all([
        resolveToken(page, '--accent'),
        resolveToken(page, '--accent-ink'),
        resolveToken(page, '--band'),
      ]);
      expect(new Set([accent, accentInk, band]).size, 'the three tokens are three different colours').toBe(3);

      const gradient = await page.locator('.beam-border__beam').evaluate((el) => getComputedStyle(el).backgroundImage);
      expect(gradient).toContain('conic-gradient');
      const used = new Set(gradient.match(/rgba?\([^)]*\)/g) ?? []);
      expect([...used].sort(), `gradient colours in ${gradient}`).toEqual([accent, accentInk, band].sort());

      // The reduced-motion frame, same page, same theme.
      await page.emulateMedia({ reducedMotion: 'reduce', colorScheme: theme });
      await expect(page.locator('.beam-border__frame')).toHaveCount(1);
      expect(
        await page.locator('.beam-border__frame').evaluate((el) => getComputedStyle(el).borderTopColor),
        `static frame colour (${theme})`
      ).toBe(accent);
    });
  }
});

// ---------------------------------------------------------------------------
// S3: ThinkingOrb
// ---------------------------------------------------------------------------
test.describe('HC-UISK-003 and 004: ThinkingOrb (S3)', () => {
  test('HC-UISK-003: the orb announces its status text through role=status, and its canvas is hidden from assistive technology', async ({
    page,
  }) => {
    // Would not notice: an orb whose words sit inside the aria-hidden wrapper (a screen reader would hear nothing).
    // RED before UI-SHOWCASE-KIT: no ThinkingOrb.
    const { guard } = await openAbout(page);
    const status = orbStatus(page);
    await expect(status).toHaveCount(1);
    await expect(status).toBeVisible();
    await expect(status).toHaveText(ORB_STATUS);
    expect(await status.evaluate((el) => el.closest('[aria-hidden="true"]') === null), 'the status is exposed').toBe(true);

    const canvas = page.locator('canvas');
    await expect(canvas).toHaveCount(1);
    const wrapper = await canvas.evaluate((el) => {
      const hidden = el.closest('[aria-hidden="true"]');
      return hidden === null
        ? null
        : { holdsStatus: hidden.querySelector('[role="status"]') !== null, width: hidden.clientWidth, height: hidden.clientHeight };
    });
    expect(wrapper, 'the canvas sits inside an aria-hidden wrapper').not.toBeNull();
    expect(wrapper!.holdsStatus, 'the wrapper does not hold the status text').toBe(false);
    // /about asks for size 64, and the wrapper reserves that box.
    expect({ width: wrapper!.width, height: wrapper!.height }).toEqual({ width: 64, height: 64 });
    guard.assertClean();
  });

  test('HC-UISK-003: under reduced motion the orb still mounts and still says its status', async ({ page }) => {
    // Would not notice: the frame the library draws (the test cannot judge a picture; G5 attaches it). It makes sure
    // a reduced-motion visitor still gets the words and the canvas, with no error from the library.
    const { guard } = await openAbout(page, { reduced: true });
    await expect(orbStatus(page)).toHaveText(ORB_STATUS);
    await expect(page.locator('canvas')).toHaveCount(1);
    guard.assertClean();
  });

  test('HC-UISK-004: thinking-orbs is requested only when an orb mounts: not on /pinboards, yes on /about', async ({ page }) => {
    // Would not notice: a static import from a shared file loading the library on every route (/pinboards is the
    // control). The build:check thinking-orbs row on a real build is ui-budget.test.ts's, not this spec's.
    const asked: string[] = [];
    page.on('request', (request) => {
      if (ORB_CHUNK.test(request.url())) asked.push(request.url());
    });
    await openEmptyPinboards(page);
    await page.waitForLoadState('networkidle');
    expect(asked, 'requested on /pinboards, which has no orb').toEqual([]);

    await page.goto('/about');
    await expect(page.locator('canvas')).toHaveCount(1);
    expect(asked.length, 'requested once an orb mounts on /about').toBeGreaterThan(0);
  });
});

// ---------------------------------------------------------------------------
// S1: ShowcaseReveal
// ---------------------------------------------------------------------------
test.describe('HC-UISK-005: ShowcaseReveal (S1)', () => {
  test('HC-UISK-005: the first visit starts each group 12 px down and transparent, ends in place, and records that it played', async ({
    page,
  }) => {
    // Would not notice: an entrance that plays but is not remembered; the next test reads that memory's effect.
    await traceFirstPaint(page, ABOUT_GROUP);
    await openAbout(page);
    const start = await firstPaint(page);
    expect(start.transform, 'the starting transform').toMatch(RISE);
    expect(start.opacity, 'the starting opacity').toBe(0);
    expect(await page.evaluate(() => window.sessionStorage.getItem('showcase-reveal:about'))).toBe('1');
    // It ends in place: full opacity and no leftover rise.
    const end = await page.locator(ABOUT_GROUP).evaluate((el) => {
      const group = getComputedStyle(el.parentElement!);
      return { transform: group.transform, opacity: group.opacity };
    });
    expect(end.opacity).toBe('1');
    expect(end.transform).toMatch(/^(none|matrix\(1, 0, 0, 1, 0, 0\))$/);
  });

  test('HC-UISK-005: once per session: the second visit has no transform and the content is there at once', async ({ page }) => {
    // Would not notice: a replay on every mount (the first-paint read would show the rise again).
    await traceFirstPaint(page, ABOUT_GROUP);
    await openAbout(page);
    expect((await firstPaint(page)).transform).toMatch(RISE);

    // A reload keeps sessionStorage and runs the init script again with a clean window.
    await page.reload();
    await expect(aboutHeading(page)).toBeVisible();
    expect((await firstPaint(page)).transform, 'no rise on the second mount').not.toMatch(/translate/);
    await expect(page.locator(ABOUT_GROUP)).toBeVisible();
    await waitForOpaque(page, ABOUT_GROUP);
  });

  test('HC-UISK-005: under reduced motion the first visit fades in with no transform at all', async ({ page }) => {
    // Would not notice: a reduced-motion rise (G5 sees one only after it has ended; this reads the starting state).
    await traceFirstPaint(page, ABOUT_GROUP);
    await openAbout(page, { reduced: true });
    const start = await firstPaint(page);
    expect(start.transform, 'no translate on the first render').not.toMatch(/translate/);
    expect(start.opacity, 'opacity only: it starts transparent').toBe(0);
  });

  test('HC-UISK-005: with sessionStorage blocked the content still renders (and the entrance plays)', async ({ page }) => {
    // Would not notice: a throw on a browser that blocks storage, which blanks the page. Reading
    // window.sessionStorage throws here, as it does there.
    await page.addInitScript(() => {
      Object.defineProperty(window, 'sessionStorage', {
        configurable: true,
        get() {
          throw new DOMException('The operation is insecure.', 'SecurityError');
        },
      });
    });
    await traceFirstPaint(page, ABOUT_GROUP);
    const { guard } = await openAbout(page);
    await expect(page.locator(ABOUT_GROUP)).toBeVisible();
    await expect(page.getByRole('heading', { level: 2 }).first()).toBeVisible();
    expect((await firstPaint(page)).transform, 'the entrance plays when nothing can be remembered').toMatch(RISE);
    guard.assertClean();
  });
});

// ---------------------------------------------------------------------------
// EmptyState
// ---------------------------------------------------------------------------
test.describe('HC-UISK-006: EmptyState', () => {
  test('HC-UISK-006: the action is a real, working button, and the sentence takes the S1 entrance on the first visit', async ({
    page,
  }) => {
    // Would not notice: an action that looks like a button but is a div (the role query would not find it), or one
    // with no handler (the click is followed). The name input is focused on load when the list is empty, so it is
    // blurred first; otherwise the click could pass without doing anything.
    await traceFirstPaint(page, 'h3', EMPTY_TITLE);
    const { guard } = await openEmptyPinboards(page);
    expect((await firstPaint(page)).transform, 'the entrance starts 12 px down').toMatch(RISE);

    const action = page.getByRole('button', { name: EMPTY_ACTION });
    await expect(action).toHaveCount(1);
    const input = page.getByRole('textbox', { name: 'New pinboard name' });
    await input.evaluate((el) => (el as HTMLInputElement).blur());
    await expect(input).not.toBeFocused();
    await action.click();
    await expect(input).toBeFocused();
    guard.assertClean();
  });

  test('HC-UISK-006: the layout is the title, then its sentence, then the action', async ({ page }) => {
    // Would not notice: an action rendered above the title. Vertical order is read from the boxes.
    await openEmptyPinboards(page);
    const boxes = await page.evaluate(
      ({ title, action }) => {
        const h3 = Array.from(document.querySelectorAll('h3')).find((el) => el.textContent?.trim() === title);
        const button = Array.from(document.querySelectorAll('button')).find((el) => el.textContent?.trim() === action);
        const description = h3?.nextElementSibling;
        if (!h3 || !button || !description) return null;
        return {
          titleBottom: h3.getBoundingClientRect().bottom,
          descriptionTop: description.getBoundingClientRect().top,
          descriptionBottom: description.getBoundingClientRect().bottom,
          actionTop: button.getBoundingClientRect().top,
          description: description.textContent?.trim() ?? '',
        };
      },
      { title: EMPTY_TITLE, action: EMPTY_ACTION }
    );
    expect(boxes, 'the title, its sentence and the action all exist').not.toBeNull();
    expect(boxes!.description.length, 'a sentence').toBeGreaterThan(10);
    expect(boxes!.descriptionTop).toBeGreaterThanOrEqual(boxes!.titleBottom - 0.5);
    expect(boxes!.actionTop).toBeGreaterThanOrEqual(boxes!.descriptionBottom - 0.5);
  });

  test('HC-UISK-006: the second visit in a session has no rise', async ({ page }) => {
    // Would not notice: an empty state that replays on every page that has one (they share the id "empty-state").
    await traceFirstPaint(page, 'h3', EMPTY_TITLE);
    await openEmptyPinboards(page);
    expect((await firstPaint(page)).transform).toMatch(RISE);
    await page.reload();
    await expect(emptyTitle(page)).toBeVisible();
    expect((await firstPaint(page)).transform, 'second mount').not.toMatch(/translate/);
  });

  test('HC-UISK-006: under reduced motion the first visit is opacity only', async ({ page }) => {
    await traceFirstPaint(page, 'h3', EMPTY_TITLE);
    await openEmptyPinboards(page, { reduced: true });
    const start = await firstPaint(page);
    expect(start.transform, 'no translate on the first render').not.toMatch(/translate/);
    expect(start.opacity).toBe(0);
  });
});

// ---------------------------------------------------------------------------
// Gate G on the two routes that carry the kit
// ---------------------------------------------------------------------------
test.describe('Gate G on /about and /pinboards (the kit)', () => {
  for (const theme of THEMES) {
    test(`G1 /about (${theme}): axe finds no serious or critical violation with the beam and the orb on screen`, async ({ page }) => {
      await openAbout(page);
      const axe = await axeGate(page, { theme });
      expect(axe.blocking.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(', ')}`), `G1 ${theme}`).toEqual([]);
    });

    test(`G1 /pinboards (${theme}): axe finds no serious or critical violation on the empty state`, async ({ page }) => {
      await openEmptyPinboards(page);
      const axe = await axeGate(page, { theme });
      expect(axe.blocking.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(' ')).join(', ')}`), `G1 ${theme}`).toEqual([]);
    });
  }

  for (const viewport of [PHONE, SMALL_PHONE]) {
    test(`G6 /about at ${viewport.width}x${viewport.height}: no horizontal scroll`, async ({ page }) => {
      await openAbout(page, { viewport });
      expect((await noHorizontalScroll(page)).ok, `G6 ${viewport.width}`).toBe(true);
    });

    test(`G6 /pinboards at ${viewport.width}x${viewport.height}: no horizontal scroll, and the action is inside the viewport`, async ({
      page,
    }) => {
      await openEmptyPinboards(page, { viewport });
      expect((await noHorizontalScroll(page)).ok, `G6 ${viewport.width}`).toBe(true);
      const box = await page.getByRole('button', { name: EMPTY_ACTION }).boundingBox();
      expect(box, 'the action has a box').not.toBeNull();
      expect(box!.x).toBeGreaterThanOrEqual(0);
      expect(box!.x + box!.width).toBeLessThanOrEqual(viewport.width);
    });
  }

  test('G7 /pinboards: no console error, no outside request, no unmocked API call', async ({ page }) => {
    const { guard } = await openEmptyPinboards(page);
    guard.assertClean();
  });

  test('G5 /about: no element holds a transform under reduced motion, and one screenshot per recipe is attached (S1, S2, S3)', async ({
    page,
  }, testInfo) => {
    // Would not notice: a recipe that looks wrong. The test cannot judge a picture; it makes sure each one is taken
    // from the right state (the static frame is there instead of the beam, the canvas is attached) and attaches it for
    // the PR. Each theme starts from a first visit, so S1's reduced entrance is in the page when the snapshot reads.
    const seen = { '.beam-border__frame': 0, canvas: 0 };
    for (const theme of THEMES) {
      const offenders = await reducedMotionSnapshot(
        page,
        async () => {
          await page.setViewportSize(DESKTOP);
          await page.goto('/about');
          await page.evaluate(() => window.sessionStorage.clear());
          await page.reload();
          await expect(aboutHeading(page)).toBeVisible();
          await expect(page.locator('canvas')).toHaveCount(1);
          await setTheme(page, theme);
        },
        seen
      );
      expect(offenders, `G5 /about (${theme})`).toEqual([]);
      expect(seen['.beam-border__frame'], 'the static frame was on screen when the snapshot started').toBeGreaterThan(0);
      expect(seen.canvas, 'the orb canvas was on screen when the snapshot started').toBeGreaterThan(0);
      await waitForOpaque(page, ABOUT_GROUP);
      await settleFiniteAnimations(page);
      await expect(page.locator('.beam-border__beam')).toHaveCount(0);
      await keep(testInfo, `s1-about-groups-${theme}-reduced-motion`, (path) => page.locator(ABOUT_GROUP).screenshot({ path }));
      await keep(testInfo, `s2-beam-border-${theme}-reduced-motion`, (path) => page.locator('.beam-border').screenshot({ path }));
      await keep(testInfo, `s3-thinking-orb-${theme}-reduced-motion`, (path) => orbStatus(page).locator('..').screenshot({ path }));
    }
  });

  test('G5 /pinboards: no element holds a transform under reduced motion, and the empty state is attached', async ({ page }, testInfo) => {
    const mock = await installMockApi(page);
    await seedMockSession(page);
    const seen = { h3: 0 };
    for (const theme of THEMES) {
      const offenders = await reducedMotionSnapshot(
        page,
        async () => {
          await page.setViewportSize(DESKTOP);
          await page.goto('/pinboards');
          await page.evaluate(() => window.sessionStorage.clear());
          await page.reload();
          await expect(emptyTitle(page)).toBeVisible();
          await expect(page.getByRole('button', { name: EMPTY_ACTION })).toBeVisible();
          await setTheme(page, theme);
        },
        seen
      );
      expect(offenders, `G5 /pinboards (${theme})`).toEqual([]);
      expect(seen.h3, 'the empty state was on screen when the snapshot started').toBeGreaterThan(0);
      await waitForOpaque(page, 'h3', EMPTY_TITLE);
      await settleFiniteAnimations(page);
      await keep(testInfo, `empty-state-${theme}-reduced-motion`, (path) => page.screenshot({ path, fullPage: true }));
    }
    expect(mock.unmocked, 'every API call was answered by a fixture').toEqual([]);
  });
});
