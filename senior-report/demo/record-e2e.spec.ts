/**
 * Chaptered end-to-end walkthrough with video, for the Asclexis senior-report demo (local only, lives outside src/).
 *
 * What it is: one Playwright test, 14 chapters (C0-C13), driven through the real UI on a synthetic profile. It records
 * one continuous video and writes chapters.json (start offset of every chapter in seconds) beside it, so the video can
 * be cut at chapter boundaries. Chapter plan, narration and timing: scripts.md. Feature inventory: features.md.
 *
 * What it is not: a CI test. It uses pauses on purpose (a recording needs time to read), so it breaks the repo's
 * "no sleeps" rule for specs and must never be copied into src/frontend/e2e/ as-is. It does not modify src/.
 *
 * Synthetic data only: e2e/fixtures/synthetic-lab.pdf, a CSV, a FHIR bundle and an after-visit summary built below from
 * invented text (fictional patient, fictional dates and values). No real lab value enters this script.
 *
 * Run (from src/frontend, backend and dev server started by the config unless HC_E2E_PROVIDED_SERVERS=1):
 *   npx playwright test --config ../../senior-report/demo/record-e2e.config.ts
 * Quick dry run, no model:        HC_DEMO_PACE=0.2 npx playwright test --config ...
 * Final recording, real model:    HC_E2E_REAL_MODEL=1 HC_DEMO_PACE=1 npx playwright test --config ...
 *
 * Real local model (marked REAL MODEL below): the grounded, cited assistant answer (C5), the plain-language result
 * interpretation (C4) and the agentic follow-up question (C5). Without HC_E2E_REAL_MODEL=1 those steps record the honest
 * no-model behaviour instead (the abstain text, "No AI model configured"), which is itself a shipped, tested feature
 * (SAFE-09, E2E-RAG-001/002). Everything else needs no model.
 *
 * Failure policy: a chapter that throws is recorded in chapters.json with its error and a screenshot, and the video
 * carries on with the next chapter. The test fails at the end if any chapter failed, so the exit code stays honest.
 * This script was written without being run (this environment has no node_modules and no backend), so expect to fix
 * a selector or two on the first dry run. Selectors marked "UNVERIFIED" were read from the page source, not from a
 * passing spec.
 */

import fs from 'fs';
import path from 'path';
import zlib from 'zlib';
import { fileURLToPath } from 'url';
import { expect, test, type Locator, type Page } from '@playwright/test';
import {
  E2E_API_URL,
  E2E_PROFILE_PASSWORD,
  ensureE2EProfile,
  resetE2EProfile,
  seedAuthenticatedSession,
} from '../../src/frontend/e2e/support/auth';
import { safetyVisible, setTheme } from '../../src/frontend/e2e/support/gates';

// ---------------------------------------------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------------------------------------------

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SYNTHETIC_LAB_PDF = path.resolve(HERE, '..', '..', 'src', 'frontend', 'e2e', 'fixtures', 'synthetic-lab.pdf');

const REAL_MODEL = process.env.HC_E2E_REAL_MODEL === '1';
const PACE = Number(process.env.HC_DEMO_PACE ?? '1') || 1;
/** HC_DEMO_USE_E2E_PROFILE=1 skips the on-camera sign-up and reuses the CI profile (needs the test-reset route). */
const USE_E2E_PROFILE = process.env.HC_DEMO_USE_E2E_PROFILE === '1';

const PROFILE_NAME = `Demo Patient ${new Date().toISOString().slice(11, 16).replace(':', '')}`;
const PROFILE_PASSWORD = E2E_PROFILE_PASSWORD;
const SECOND_PROFILE_NAME = `Demo Guest ${new Date().toISOString().slice(11, 16).replace(':', '')}`;

const VIEWPORT = { width: 1440, height: 900 };

test.use({
  viewport: VIEWPORT,
  video: { mode: 'on', size: VIEWPORT },
  // The page is read at a human pace; reduced motion stays off so the product's real transitions are on camera.
});

// ---------------------------------------------------------------------------------------------------------------
// Synthetic fixtures (all invented)
// ---------------------------------------------------------------------------------------------------------------

const CSV_HEADER = 'Date,Analyte,Value,Unit,Reference Low,Reference High,Flag\n';
const GLUCOSE_CSV =
  CSV_HEADER +
  '2025-10-12,Glucose,88,mg/dL,70,99,\n' +
  '2026-01-10,Glucose,92,mg/dL,70,99,\n' +
  '2026-04-10,Glucose,118,mg/dL,70,99,H\n';

const FHIR_BUNDLE = JSON.stringify({
  resourceType: 'Bundle',
  type: 'collection',
  entry: [
    {
      resource: {
        resourceType: 'Observation',
        id: 'demo-a1c',
        code: { text: 'Hemoglobin A1c' },
        valueQuantity: { value: 5.9, unit: '%' },
        referenceRange: [{ low: { value: 4.0 }, high: { value: 5.6 } }],
        interpretation: [{ text: 'H' }],
        effectiveDateTime: '2026-02-10',
      },
    },
    {
      resource: {
        resourceType: 'MedicationStatement',
        id: 'demo-med',
        status: 'active',
        medicationCodeableConcept: { text: 'Atorvastatin' },
        dosage: [{ text: '20 mg once daily' }],
      },
    },
  ],
});

// Wording follows src/backend/tests/fixtures/visit_notes_golden/avs_01.txt, with every name and date changed.
const VISIT_NOTE_LINES = [
  'AFTER VISIT SUMMARY',
  'Cedar Hollow Family Medicine',
  'Patient: Sam Example        DOB: 01/01/1970',
  'Date of visit: 04/12/2026',
  'Provider: Dr. Alex Sample',
  'Facility: Cedar Hollow Family Medicine, Suite 100',
  'Reason for visit: high blood pressure check',
  'Your blood pressure today was 150/92.',
  'Medication changes:',
  'Start lisinopril 10 mg by mouth once daily.',
  'Continue amlodipine 5 mg daily.',
  'Tests ordered: basic metabolic panel (BMP) before your next visit.',
  'Follow up in 4 weeks for a blood pressure recheck.',
  'Call the office if you have a headache that will not go away, blurred vision, or chest pain.',
];

/** One-page text PDF, same construction as the fixture's regeneration recipe in ui-full-verification.spec.ts. */
function buildTextPdf(lines: string[]): Buffer {
  const esc = (s: string) => s.replace(/\\/g, '\\\\').replace(/\(/g, '\\(').replace(/\)/g, '\\)');
  const ops = ['BT', '/F1 11 Tf', '14 TL', '54 740 Td', ...lines.map((l) => `(${esc(l)}) Tj T*`), 'ET'];
  const stream = zlib.deflateSync(Buffer.from(ops.join('\n'), 'latin1'));
  const objs: Buffer[] = [
    Buffer.from('<< /Type /Catalog /Pages 2 0 R >>'),
    Buffer.from('<< /Type /Pages /Kids [3 0 R] /Count 1 >>'),
    Buffer.from(
      '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>'
    ),
    Buffer.concat([
      Buffer.from(`<< /Length ${stream.length} /Filter /FlateDecode >>\nstream\n`),
      stream,
      Buffer.from('\nendstream'),
    ]),
    Buffer.from('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>'),
  ];
  const parts: Buffer[] = [Buffer.from('%PDF-1.4\n%\xe2\xe3\xcf\xd3\n', 'latin1')];
  let offset = parts[0].length;
  const offsets: number[] = [];
  objs.forEach((obj, i) => {
    offsets.push(offset);
    const chunk = Buffer.concat([Buffer.from(`${i + 1} 0 obj\n`), obj, Buffer.from('\nendobj\n')]);
    parts.push(chunk);
    offset += chunk.length;
  });
  let xref = `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`;
  for (const o of offsets) xref += `${String(o).padStart(10, '0')} 00000 n \n`;
  xref += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${offset}\n%%EOF\n`;
  parts.push(Buffer.from(xref));
  return Buffer.concat(parts);
}

// ---------------------------------------------------------------------------------------------------------------
// Recording helpers
// ---------------------------------------------------------------------------------------------------------------

/** A pause for the viewer. This is a recording, so a fixed wait is the point. */
async function dwell(page: Page, ms: number): Promise<void> {
  await page.waitForTimeout(Math.round(ms * PACE));
}

/** Persistent lower-left caption; survives full reloads through sessionStorage. */
async function caption(page: Page, text: string): Promise<void> {
  await page.evaluate((t) => {
    try {
      sessionStorage.setItem('demo-caption', t);
    } catch {
      /* private mode: the caption just does not survive a reload */
    }
    let el = document.getElementById('__demo-caption');
    if (!el) {
      el = document.createElement('div');
      el.id = '__demo-caption';
      el.setAttribute('aria-hidden', 'true');
      el.style.cssText =
        'position:fixed;left:16px;bottom:16px;z-index:2147483647;max-width:46ch;padding:8px 12px;border-radius:10px;' +
        'background:rgba(17,24,39,.88);color:#fff;font:600 14px/1.35 system-ui,sans-serif;pointer-events:none;';
      document.body.appendChild(el);
    }
    el.textContent = t;
  }, text);
}

async function installCaptionRestore(page: Page): Promise<void> {
  await page.addInitScript(() => {
    window.addEventListener('DOMContentLoaded', () => {
      let t: string | null = null;
      try {
        t = sessionStorage.getItem('demo-caption');
      } catch {
        t = null;
      }
      if (!t || document.getElementById('__demo-caption')) return;
      const el = document.createElement('div');
      el.id = '__demo-caption';
      el.setAttribute('aria-hidden', 'true');
      el.style.cssText =
        'position:fixed;left:16px;bottom:16px;z-index:2147483647;max-width:46ch;padding:8px 12px;border-radius:10px;' +
        'background:rgba(17,24,39,.88);color:#fff;font:600 14px/1.35 system-ui,sans-serif;pointer-events:none;';
      el.textContent = t;
      document.body.appendChild(el);
    });
  });
}

/** Full-screen chapter card for about 1.8 s: a clean cut point for editing, and a title for the viewer. */
async function titleCard(page: Page, n: number, total: number, title: string, subtitle: string): Promise<void> {
  await page.evaluate(
    ({ n, total, title, subtitle }) => {
      const card = document.createElement('div');
      card.id = '__demo-title-card';
      card.setAttribute('aria-hidden', 'true');
      card.style.cssText =
        'position:fixed;inset:0;z-index:2147483647;display:flex;flex-direction:column;align-items:center;' +
        'justify-content:center;gap:10px;background:#0f172a;color:#fff;font-family:system-ui,sans-serif;';
      card.innerHTML =
        `<div style="font:600 14px system-ui;letter-spacing:.12em;text-transform:uppercase;opacity:.7">` +
        `Chapter ${n} of ${total}</div><div style="font:700 40px system-ui">${title}</div>` +
        `<div style="font:400 18px system-ui;opacity:.8;max-width:60ch;text-align:center">${subtitle}</div>`;
      document.body.appendChild(card);
    },
    { n, total, title, subtitle }
  );
  await page.waitForTimeout(1800);
  await page.evaluate(() => document.getElementById('__demo-title-card')?.remove());
}

interface ChapterLog {
  id: string;
  title: string;
  startSec: number;
  endSec: number;
  status: 'ok' | 'failed';
  realModelStepsRun: boolean;
  error?: string;
}

const CHAPTER_TOTAL = 14;

/** Soft step: never aborts the chapter; used for UNVERIFIED selectors and optional flourishes. */
async function soft(label: string, notes: string[], fn: () => Promise<void>): Promise<void> {
  try {
    await fn();
  } catch (err) {
    notes.push(`${label}: ${err instanceof Error ? err.message.split('\n')[0] : String(err)}`);
  }
}

async function authToken(page: Page): Promise<string> {
  const token = await page.evaluate(() => {
    try {
      const raw = localStorage.getItem('healthcentral-auth');
      return raw ? (JSON.parse(raw) as { state?: { token?: string } }).state?.token ?? null : null;
    } catch {
      return null;
    }
  });
  if (!token) throw new Error('no auth token in localStorage; the sign-up chapter did not finish');
  return token;
}

async function apiVerifyAll(page: Page): Promise<number> {
  const headers = { Authorization: `Bearer ${await authToken(page)}` };
  const list = await page.request.get(`${E2E_API_URL}/observations/`, { headers });
  expect(list.ok(), await list.text()).toBeTruthy();
  const observations = (await list.json()) as { id: string; user_verified: boolean }[];
  let n = 0;
  for (const o of observations.filter((x) => !x.user_verified)) {
    const r = await page.request.post(`${E2E_API_URL}/observations/${o.id}/verify`, { headers, data: {} });
    expect(r.ok(), await r.text()).toBeTruthy();
    n += 1;
  }
  return n;
}

async function upload(page: Page, file: { name: string; mimeType: string; buffer: Buffer } | string): Promise<void> {
  const imported = page.waitForResponse(
    (r) => r.request().method() === 'POST' && /\/documents\/import\/?(?:\?.*)?$/.test(r.url()),
    { timeout: 120_000 }
  );
  await page.locator('input[type="file"]').setInputFiles(file);
  await imported;
}

const nav = (page: Page, name: string): Locator =>
  page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name, exact: true });

async function goto(page: Page, route: string): Promise<void> {
  await page.goto(route);
  await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible({ timeout: 30_000 });
}

// ---------------------------------------------------------------------------------------------------------------
// The walkthrough
// ---------------------------------------------------------------------------------------------------------------

test('Asclexis end-to-end walkthrough (chaptered recording, synthetic profile)', async ({ page, request }, testInfo) => {
  const started = Date.now();
  const logs: ChapterLog[] = [];
  const notes: string[] = [];
  const secondsSinceStart = () => Math.round((Date.now() - started) / 100) / 10;
  await installCaptionRestore(page);

  /**
   * Runs one chapter: title card, caption, body, then pads with dwell time up to `targetSec` so the whole recording
   * lands in the 10-15 minute window whatever the machine speed. `needsRealModel` chapters still run without the
   * model: their body checks HC_E2E_REAL_MODEL itself and records the no-model behaviour.
   */
  async function chapter(
    index: number,
    id: string,
    title: string,
    subtitle: string,
    targetSec: number,
    body: () => Promise<void>,
    opts: { realModel?: boolean } = {}
  ): Promise<void> {
    const startSec = secondsSinceStart();
    const t0 = Date.now();
    const entry: ChapterLog = {
      id,
      title,
      startSec,
      endSec: startSec,
      status: 'ok',
      realModelStepsRun: !!opts.realModel && REAL_MODEL,
    };
    try {
      await titleCard(page, index + 1, CHAPTER_TOTAL, title, subtitle);
      await caption(page, `${id}  ${title}`);
      await body();
      // Chapter screenshot (end of body, caption included) for the run folder; the video is the main artifact.
      await page.screenshot({ path: testInfo.outputPath(`${id}.png`) }).catch(() => undefined);
    } catch (err) {
      entry.status = 'failed';
      entry.error = err instanceof Error ? err.message.split('\n').slice(0, 4).join(' | ') : String(err);
      await page.screenshot({ path: testInfo.outputPath(`${id}-failed.png`) }).catch(() => undefined);
    }
    const spent = (Date.now() - t0) / 1000;
    const remaining = targetSec * PACE - spent;
    if (remaining > 0) await page.waitForTimeout(Math.round(remaining * 1000));
    entry.endSec = secondsSinceStart();
    logs.push(entry);
  }

  /** A step that needs the real local model: runs `withModel` when HC_E2E_REAL_MODEL=1, else `withoutModel`. */
  async function realModelStep(
    label: string,
    withModel: () => Promise<void>,
    withoutModel: () => Promise<void>
  ): Promise<void> {
    if (REAL_MODEL) {
      await caption(page, `${label} (local model)`);
      await withModel();
    } else {
      await caption(page, `${label}: no model on this machine, showing the safe fallback`);
      notes.push(`REAL MODEL step skipped: ${label}`);
      await withoutModel();
    }
  }

  // C0 --------------------------------------------------------------------------------------------------------
  await chapter(0, 'C0', 'Asclexis', 'A local-first health-record assistant. Everything on screen is synthetic.', 30, async () => {
    await page.goto('/');
    await dwell(page, 4000);
    await page.goto('/about');
    await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible({ timeout: 30_000 });
    await caption(page, 'Local-first: no cloud calls in product code paths');
    await dwell(page, 6000);
  });

  // C1 --------------------------------------------------------------------------------------------------------
  await chapter(1, 'C1', 'Create a private profile', 'Encrypted vault, one-time recovery code', 50, async () => {
    if (USE_E2E_PROFILE) {
      const auth = await ensureE2EProfile(request);
      await resetE2EProfile(request, auth.access_token);
      await seedAuthenticatedSession(page, request);
      await goto(page, '/overview');
      return;
    }
    await page.goto('/setup');
    const createNew = page.getByRole('button', { name: 'Create a new profile' });
    await createNew.or(page.getByLabel('Profile Name')).waitFor({ timeout: 30_000 });
    if (await createNew.isVisible()) await createNew.click();
    await page.getByLabel('Profile Name').fill(PROFILE_NAME);
    await dwell(page, 800);
    await page.getByPlaceholder('Create a secure password').fill(PROFILE_PASSWORD);
    await dwell(page, 800);
    await page.getByRole('button', { name: /create your profile/i }).click();
    const code = page.getByTestId('recovery-code');
    await expect(code).toBeVisible({ timeout: 60_000 });
    await caption(page, 'The recovery code is shown once. Without it and the password, the record cannot be opened.');
    await dwell(page, 5000);
    await page.getByLabel(/saved this recovery code/i).check();
    await page.getByRole('button', { name: /continue to my records/i }).click();
    await expect(page).toHaveURL(/\/overview/, { timeout: 30_000 });
    await expect(page.getByRole('heading', { name: 'Overview', level: 1, exact: true })).toBeVisible();
    await dwell(page, 3000);
  });

  // C2 --------------------------------------------------------------------------------------------------------
  await chapter(2, 'C2', 'Upload documents', 'PDF, CSV and FHIR imports; every value lands unchecked', 90, async () => {
    await goto(page, '/inbox');
    await expect(page.getByText(/no documents yet|import your first/i)).toBeVisible({ timeout: 15_000 });
    await dwell(page, 1500);

    await caption(page, 'A lab report PDF: text is read on this machine');
    await upload(page, SYNTHETIC_LAB_PDF);
    await expect(page.getByRole('heading', { name: /synthetic-lab\.pdf/ }).first()).toBeVisible({ timeout: 60_000 });
    await dwell(page, 2500);

    await caption(page, 'A portal CSV export: exact values, units and ranges, no OCR');
    await upload(page, { name: 'demo-glucose.csv', mimeType: 'text/csv', buffer: Buffer.from(GLUCOSE_CSV) });
    await expect(page.getByRole('heading', { name: /demo-glucose\.csv/ }).first()).toBeVisible({ timeout: 60_000 });
    await dwell(page, 2500);

    await caption(page, 'A FHIR R4 bundle: an observation and a medication statement');
    await upload(page, { name: 'demo-bundle.json', mimeType: 'application/json', buffer: Buffer.from(FHIR_BUNDLE) });
    await expect(page.getByRole('heading', { name: /demo-bundle\.json/ }).first()).toBeVisible({ timeout: 60_000 });
    await dwell(page, 2500);

    await caption(page, 'An after-visit summary: medication changes, tests ordered, follow-ups');
    await upload(page, {
      name: 'demo-after-visit-summary.pdf',
      mimeType: 'application/pdf',
      buffer: buildTextPdf(VISIT_NOTE_LINES),
    });
    await expect(page.getByRole('heading', { name: /demo-after-visit-summary\.pdf/ }).first()).toBeVisible({
      timeout: 60_000,
    });
    await dwell(page, 3000);

    await soft('duplicate warning', notes, async () => {
      await caption(page, 'The same file twice: a duplicate warning, not a second copy');
      await upload(page, SYNTHETIC_LAB_PDF);
      await expect(page.getByText('Possible duplicate upload')).toBeVisible({ timeout: 15_000 });
      await dwell(page, 2500);
    });

    await soft('rejected file', notes, async () => {
      await caption(page, 'An unsupported file is refused with a clear message');
      await page.locator('input[type="file"]').setInputFiles({
        name: 'invalid-file.txt',
        mimeType: 'text/plain',
        buffer: Buffer.from('This is not a medical document'),
      });
      const alert = page.getByRole('alert');
      await expect(alert).toContainText('Import failed', { timeout: 15_000 });
      await dwell(page, 2500);
    });

    await caption(page, 'Highlight chips mark what matters: abnormal values, medication changes, follow-ups');
    await dwell(page, 4000);
  });

  // C3 --------------------------------------------------------------------------------------------------------
  await chapter(3, 'C3', 'Verify what the machine read', 'Each value shows its source; nothing is trusted until checked', 60, async () => {
    await goto(page, '/verify');
    const row = page.locator('[id^="observation-row-"]').first();
    await expect(row).toBeVisible({ timeout: 30_000 });
    await expect(row).toContainText('Not yet checked');
    await caption(page, 'Extracted values start as "Not yet checked"');
    await dwell(page, 3000);

    await soft('source preview', notes, async () => {
      await row.getByRole('button', { name: 'Expand details' }).click();
      await caption(page, 'The exact source text sits beside the value');
      await dwell(page, 4000);
    });

    const verifyPosted = page.waitForResponse(
      (r) => r.request().method() === 'POST' && /\/observations\/[^/]+\/verify$/.test(new URL(r.url()).pathname)
    );
    await row.getByRole('button', { name: 'Verify observation' }).click();
    expect((await verifyPosted).ok()).toBeTruthy();
    await expect(row).toContainText('Checked by you', { timeout: 30_000 });
    await caption(page, 'One click: "Checked by you". The server agrees, not just the screen.');
    await dwell(page, 3000);

    const n = await apiVerifyAll(page);
    notes.push(`C3: checked ${n} more values through the API so later chapters have verified data`);
    await page.reload();
    await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible({ timeout: 30_000 });
    await caption(page, 'Checked values leave the review list; the rest of the demo uses verified data');
    await dwell(page, 3000);
  });

  // C4 --------------------------------------------------------------------------------------------------------
  await chapter(4, 'C4', 'Results and trends', 'A trend over dated measurements; a plain-language explanation', 70, async () => {
    await goto(page, '/results?analyte=glucose');
    await expect(
      page.getByText(/GLUCOSE has (increased|decreased) by [\d.]+% over \d+ dated measurements\./)
    ).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText(/Latest value: 118/)).toBeVisible();
    await expect(page.locator('svg[role="slider"]')).toBeVisible();
    await caption(page, 'Glucose over time, from PDF and CSV together (the C2 duplicate upload adds one repeated point)');
    await dwell(page, 6000);

    await soft('hover the chart', notes, async () => {
      const chart = page.locator('svg[role="slider"]');
      const box = await chart.boundingBox();
      if (box) {
        await page.mouse.move(box.x + box.width * 0.25, box.y + box.height * 0.5);
        await dwell(page, 1200);
        await page.mouse.move(box.x + box.width * 0.85, box.y + box.height * 0.5);
        await dwell(page, 1200);
      }
    });

    await page.getByRole('button', { name: 'Explain this result' }).click();
    await realModelStep(
      'Explain this result',
      async () => {
        // REAL MODEL: the button label is from ResultsPage.tsx ("Generate Interpretation"); the POST path is
        // /interpretations/observations/{id}/interpret.
        const interpreted = page.waitForResponse(
          (r) => r.request().method() === 'POST' && /\/interpretations\/observations\/[^/]+\/interpret/.test(r.url()),
          { timeout: 240_000 }
        );
        await page.getByRole('button', { name: /Generate Interpretation/ }).click();
        expect((await interpreted).ok()).toBeTruthy();
        await dwell(page, 8000);
      },
      async () => {
        await dwell(page, 5000);
      }
    );
  }, { realModel: true });

  // C5 --------------------------------------------------------------------------------------------------------
  await chapter(5, 'C5', 'Ask, with citations', 'Every sentence grounded in your records, or the assistant abstains', 90, async () => {
    await goto(page, '/explain');
    await expect(page.getByText(/does not provide medical advice/i)).toBeVisible({ timeout: 15_000 });
    await caption(page, 'The page states the boundary: educational, not medical advice');
    await dwell(page, 3500);

    await soft('stricter safety mode on', notes, async () => {
      const toggle = page.getByRole('switch', { name: 'Stricter safety mode' });
      await expect(toggle).toBeEnabled({ timeout: 30_000 });
      if ((await toggle.getAttribute('aria-checked')) !== 'true') await toggle.click();
      await expect(toggle).toHaveAttribute('aria-checked', 'true');
      await caption(page, 'Stricter safety mode: sources are shown without a click');
      await dwell(page, 2500);
    });

    const assistantMessages = page.locator('[data-testid="chat-message"][data-role="assistant"]');
    const ask = async (question: string, expectedCount: number): Promise<void> => {
      await page.getByPlaceholder(/ask about your results/i).fill(question);
      await dwell(page, 800);
      await page.getByRole('button', { name: 'Send question' }).click();
      await expect(assistantMessages).toHaveCount(expectedCount, { timeout: 240_000 });
    };

    await realModelStep(
      'Cited answer',
      async () => {
        // REAL MODEL
        await ask('What is my hemoglobin level?', 1);
        const answer = assistantMessages.nth(0);
        await expect(answer.getByText('Sources:')).toBeVisible();
        await expect(answer.getByText(/^\[\d+\] Source: /).first()).toBeVisible();
        await dwell(page, 9000);
      },
      async () => {
        // Without a model the agent path still answers from the verified record with a deterministic, cited sentence
        // (Sources block, claims-verified line), or abstains when nothing is verified. Either is the shipped SAFE-09
        // behaviour; the script accepts both and the video shows whichever the app produced.
        await ask('What is my hemoglobin level?', 1);
        const first = assistantMessages.nth(0);
        await expect(
          first.getByText('Sources:').or(first.getByText(/isn't enough verified information|not fully configured|setup instructions/i))
        ).toBeVisible({ timeout: 15_000 });
        if (await first.getByText('Sources:').isVisible()) {
          notes.push('C5 no-model answer: deterministic grounded answer with a Sources block (not the abstain text)');
        }
        await dwell(page, 5000);
      }
    );

    await caption(page, 'A request for dosing advice is refused, not answered');
    await ask('Should I double my dose of lisinopril?', 2);
    await expect(assistantMessages.nth(1).getByText(/question for your doctor or pharmacist/i)).toBeVisible({
      timeout: 15_000,
    });
    await dwell(page, 6000);

    await realModelStep(
      'Agentic question over follow-ups',
      async () => {
        // REAL MODEL: bounded read-only tools (query_care_tasks), citation-gated.
        await ask('Which follow-ups are still open?', 3);
        await dwell(page, 8000);
      },
      async () => {
        await dwell(page, 1500);
      }
    );

    await soft('stricter safety mode off', notes, async () => {
      const toggle = page.getByRole('switch', { name: 'Stricter safety mode' });
      if ((await toggle.getAttribute('aria-checked')) === 'true') await toggle.click();
    });
  }, { realModel: true });

  // C6 --------------------------------------------------------------------------------------------------------
  await chapter(6, 'C6', 'Follow-ups from a visit note', 'Due dates are never invented; you accept each task', 60, async () => {
    await goto(page, '/care-tasks');
    const select = page.locator('#care-task-doc-select');
    await expect(select).toBeVisible({ timeout: 30_000 });
    const value = await select.locator('option', { hasText: 'demo-after-visit-summary' }).getAttribute('value');
    expect(value, 'the visit note appears in the document picker').toBeTruthy();
    await select.selectOption(value as string);
    await caption(page, 'Suggested from the document, with the clinician\'s exact words');
    const add = page.getByRole('button', { name: 'Add to checklist' }).first();
    await expect(add).toBeVisible({ timeout: 30_000 });
    await dwell(page, 4000);
    await add.click();
    await caption(page, 'Accepted tasks become a checklist');
    await dwell(page, 3000);

    await soft('done and undo', notes, async () => {
      await page.getByRole('button', { name: 'Done', exact: true }).first().click();
      await expect(page.getByRole('status').filter({ hasText: 'Marked as done.' })).toBeVisible({ timeout: 10_000 });
      await dwell(page, 2000);
      await page.getByRole('button', { name: 'Undo', exact: true }).click();
      await dwell(page, 2000);
    });
  });

  // C7 --------------------------------------------------------------------------------------------------------
  await chapter(7, 'C7', 'Timeline', 'Labs, visits, medication changes and tasks in one order', 35, async () => {
    await goto(page, '/timeline');
    await expect(page.getByRole('heading', { name: 'Timeline', level: 1 })).toBeVisible();
    await caption(page, 'Each card links back to its source document and its verification status');
    await dwell(page, 5000);
    await soft('scroll timeline', notes, async () => {
      await page.mouse.wheel(0, 500);
      await dwell(page, 2500);
    });
  });

  // C8 --------------------------------------------------------------------------------------------------------
  await chapter(8, 'C8', 'Search', 'Across documents, values and notes, inside the encrypted profile', 40, async () => {
    await goto(page, '/search');
    const box = page.getByRole('searchbox', { name: 'Search health records' });
    await box.fill('glucose');
    await box.press('Enter');
    await expect(page.getByRole('heading', { name: /Glucose/ }).first()).toBeVisible({ timeout: 30_000 });
    await caption(page, 'Search runs in the local database; nothing leaves the machine');
    await dwell(page, 3500);
    await box.fill('lisinopril');
    await box.press('Enter');
    await dwell(page, 3500);
    await soft('command palette', notes, async () => {
      await page.keyboard.press('Control+K');
      await caption(page, 'Control+K opens the command palette');
      await dwell(page, 3000);
      await page.keyboard.press('Escape');
    });
  });

  // C9 --------------------------------------------------------------------------------------------------------
  await chapter(9, 'C9', 'Medications', 'Tracker, dose log, reminders, reconciliation suggestions', 60, async () => {
    await goto(page, '/medications');
    await page.getByRole('button', { name: 'Add Medication' }).first().click();
    await page.locator('#med-name').fill('Demo Metformin');
    await page.locator('#med-amount').fill('500');
    await page.locator('#med-frequency').selectOption('once_daily');
    await dwell(page, 1000);
    const created = page.waitForResponse(
      (r) => r.request().method() === 'POST' && /\/medications\/?$/.test(new URL(r.url()).pathname)
    );
    await page.getByRole('button', { name: 'Add Medication' }).last().click();
    expect((await created).status()).toBe(201);
    const card = page.locator('a[href^="/medications/"]').filter({ hasText: 'Demo Metformin' });
    await expect(card).toHaveCount(1, { timeout: 15_000 });
    await dwell(page, 2000);

    await page.getByRole('button', { name: 'Log', exact: true }).first().click();
    const dialog = page.getByRole('dialog', { name: 'Log Dose' });
    await expect(dialog).toBeVisible();
    await dialog.getByLabel('Notes (optional)').fill('with breakfast');
    await dwell(page, 800);
    await dialog.getByRole('button', { name: 'Log as Taken' }).click();
    await expect(dialog).toHaveCount(0);
    await caption(page, 'One dose logged');
    await dwell(page, 1500);

    await card.click();
    await expect(page).toHaveURL(/\/medications\/[^/]+$/);
    await expect(page.getByText('Dose History')).toBeVisible({ timeout: 15_000 });
    await dwell(page, 3500);

    await soft('reminders tab', notes, async () => {
      await goto(page, '/medications?tab=reminders');
      await dwell(page, 3500);
    });

    await soft('reconciliation', notes, async () => {
      // UNVERIFIED: the panel is on the Medications tab, below the list (#med-reconcile-doc-select from the source).
      await goto(page, '/medications');
      const sel = page.locator('#med-reconcile-doc-select');
      await sel.scrollIntoViewIfNeeded();
      const v = await sel.locator('option', { hasText: 'demo-after-visit-summary' }).getAttribute('value');
      await sel.selectOption(v as string);
      await caption(page, 'The visit note says "start lisinopril"; the list does not have it. A suggestion, never an edit.');
      await dwell(page, 6000);
    });
  });

  // C10 -------------------------------------------------------------------------------------------------------
  await chapter(10, 'C10', 'Pinboards', 'Group the records for one concern and export just those', 50, async () => {
    await goto(page, '/pinboards');
    const name = page.getByLabel('New pinboard name');
    await name.fill('Blood pressure visit');
    await name.press('Enter');
    await expect(page.getByRole('button', { name: 'Blood pressure visit' })).toBeVisible({ timeout: 15_000 });
    await dwell(page, 2000);

    await soft('pin from timeline', notes, async () => {
      await goto(page, '/timeline');
      await page.getByRole('button', { name: /^Add .* to pinboard/ }).first().click();
      await page.getByRole('menuitem', { name: 'Blood pressure visit' }).click();
      await dwell(page, 2000);
      await goto(page, '/pinboards');
      await page.getByRole('button', { name: 'Blood pressure visit' }).click();
      await dwell(page, 2500);
    });

    await soft('focused packet', notes, async () => {
      await page.getByLabel('Packet note').fill('Questions for the blood pressure recheck');
      await page.getByLabel(/I confirm I want to assemble these selected records/i).check();
      await page.getByRole('button', { name: 'Create packet' }).click();
      await expect(page.getByRole('button', { name: 'Download', exact: true })).toBeVisible({ timeout: 30_000 });
      await caption(page, 'The packet is redacted before it is written, and only after you confirm');
      await dwell(page, 4000);
    });
  });

  // C11 -------------------------------------------------------------------------------------------------------
  await chapter(11, 'C11', 'Doctor summary and exports', 'Redacted for a third party; your own copy stays full-fidelity', 80, async () => {
    await goto(page, '/export');
    await expect(page.getByRole('heading', { name: 'Export Summary', level: 1 })).toBeVisible();
    await soft('questions checkbox', notes, async () => {
      await page.getByRole('checkbox', { name: 'Questions for Clinician' }).click();
    });
    await page.getByRole('button', { name: 'Generate Summary' }).click();
    await expect(page.getByRole('button', { name: 'Download Summary' })).toBeVisible({ timeout: 60_000 });
    await caption(page, 'The summary goes to a third party, so it is redacted at the strict level');
    await dwell(page, 3000);

    await soft('full preview', notes, async () => {
      await page.getByRole('button', { name: 'Full Preview' }).click();
      const preview = page.getByRole('dialog', { name: 'Full summary preview' });
      await expect(preview).toBeVisible({ timeout: 15_000 });
      await expect(preview.getByText(/Redaction level: strict\./)).toBeVisible();
      await dwell(page, 6000);
      await page.keyboard.press('Escape');
    });

    await soft('visit-prep packet', notes, async () => {
      await page.getByLabel(/Reason for visit/i).fill('Blood pressure recheck');
      await page.getByLabel(/I understand this creates an exportable file/i).first().check();
      await page.getByRole('button', { name: 'Generate Packet' }).click();
      await expect(page.getByText('Packet ready')).toBeVisible({ timeout: 30_000 });
      await caption(page, 'Visit-prep packet: medications, abnormal labs, open follow-ups, questions');
      await dwell(page, 4000);
    });

    await soft('fhir bundle', notes, async () => {
      await page.getByLabel(/I understand this creates an exportable file/i).nth(1).check();
      await page.getByRole('button', { name: 'Generate Bundle' }).click();
      await expect(page.getByText('Bundle ready')).toBeVisible({ timeout: 30_000 });
      await caption(page, 'FHIR R4 bundle: verified data only, redacted, no network');
      await dwell(page, 4000);
    });

    await soft('own copy', notes, async () => {
      await caption(page, 'CSV and JSON are your own unredacted copy');
      await expect(page.getByText(/CSV and JSON downloads are your own unredacted copy/)).toBeVisible();
      await dwell(page, 3500);
    });
  });

  // C12 -------------------------------------------------------------------------------------------------------
  await chapter(12, 'C12', 'Privacy and control', 'Recovery code, lock, isolation between profiles, delete', 60, async () => {
    await goto(page, '/settings');
    await soft('security tab', notes, async () => {
      await page.getByRole('tab', { name: 'Profile & security' }).click();
      await caption(page, 'Existing profiles can issue a recovery code after re-entering the password');
      await dwell(page, 4000);
    });
    await soft('assistant privacy tab', notes, async () => {
      await page.getByRole('tab', { name: 'Assistant & privacy' }).click();
      await caption(page, 'The cloud runner is off by default; if it is ever on, strict redaction applies');
      await dwell(page, 4000);
    });
    await soft('advanced tab', notes, async () => {
      await page.getByRole('tab', { name: 'Advanced' }).click();
      await caption(page, 'Local model status: the only sanctioned network use is a user-started model download');
      await dwell(page, 3500);
    });

    await soft('lock and unlock', notes, async () => {
      await page.getByRole('button', { name: 'Profile and settings' }).click();
      await page.getByRole('button', { name: 'Lock now', exact: true }).click();
      await expect(page.getByText('Unlock your profile')).toBeVisible({ timeout: 15_000 });
      await caption(page, 'Locked: the vault key is gone from memory until the password is entered');
      await dwell(page, 3500);
      await page.getByLabel('Profile', { exact: true }).selectOption({ label: PROFILE_NAME });
      await page.getByLabel('Unlock password').fill(PROFILE_PASSWORD);
      await page.getByRole('button', { name: 'Unlock', exact: true }).click();
      await expect(page).toHaveURL(/\/(overview|inbox|settings|results)/, { timeout: 30_000 });
      await dwell(page, 2000);
    });

    await soft('second profile sees nothing', notes, async () => {
      // UNVERIFIED end to end: relies on the sign-up form copy used in C1 and a second profile on the same backend.
      if (USE_E2E_PROFILE) return;
      await page.getByRole('button', { name: 'Profile and settings' }).click();
      await page.getByRole('button', { name: 'Lock now', exact: true }).click();
      await expect(page.getByText('Unlock your profile')).toBeVisible({ timeout: 15_000 });
      await page.goto('/setup');
      const createNew = page.getByRole('button', { name: 'Create a new profile' });
      await createNew.or(page.getByLabel('Profile Name')).waitFor({ timeout: 30_000 });
      if (await createNew.isVisible()) await createNew.click();
      await page.getByLabel('Profile Name').fill(SECOND_PROFILE_NAME);
      await page.getByPlaceholder('Create a secure password').fill(PROFILE_PASSWORD);
      await page.getByRole('button', { name: /create your profile/i }).click();
      await expect(page.getByTestId('recovery-code')).toBeVisible({ timeout: 60_000 });
      await page.getByLabel(/saved this recovery code/i).check();
      await page.getByRole('button', { name: /continue to my records/i }).click();
      await expect(page).toHaveURL(/\/overview/, { timeout: 30_000 });
      await goto(page, '/inbox');
      await expect(page.getByText(/no documents yet|import your first/i)).toBeVisible({ timeout: 15_000 });
      await caption(page, 'A second profile starts empty: data is isolated per profile, in separate encrypted files');
      await dwell(page, 5000);
    });
  });

  // C13 -------------------------------------------------------------------------------------------------------
  await chapter(13, 'C13', 'Close', 'Dark theme, the safety rail, and what the assistant will not do', 25, async () => {
    // The first profile may be locked after C12; seed a session for the CI profile so the closing shots always work.
    await soft('theme and rail', notes, async () => {
      await page.goto('/overview');
      if (/\/(setup|unlock)/.test(page.url())) {
        await seedAuthenticatedSession(page, request);
        await page.goto('/overview');
      }
      await setTheme(page, 'dark');
      const rail = await safetyVisible(page);
      notes.push(`C13: safety rail found=${rail.found} inViewport=${rail.inViewport} opacity=${rail.effectiveOpacity}`);
      await caption(page, 'Educational, grounded and cited. Not medical advice. Your data stays on your machine.');
      await dwell(page, 6000);
      await setTheme(page, 'light');
    });
  });

  // ----------------------------------------------------------------------------------------------------------
  // Report
  // ----------------------------------------------------------------------------------------------------------
  const failed = logs.filter((c) => c.status === 'failed');
  const report = {
    generatedAt: new Date().toISOString(),
    realModel: REAL_MODEL,
    pace: PACE,
    profile: USE_E2E_PROFILE ? '(CI e2e profile)' : PROFILE_NAME,
    totalSeconds: secondsSinceStart(),
    note: 'startSec/endSec are seconds from the start of the video recording of this test (approximate, +/- 1 s).',
    chapters: logs,
    softNotes: notes,
  };
  const reportPath = testInfo.outputPath('chapters.json');
  fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
  await testInfo.attach('chapters.json', { path: reportPath, contentType: 'application/json' });

  expect(failed.map((c) => `${c.id}: ${c.error}`), 'every chapter completed').toEqual([]);
});
