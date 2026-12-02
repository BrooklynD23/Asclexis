/**
 * Playwright config for record-e2e.spec.ts (local only, lives outside src/).
 *
 * Reuses the repo's global setup and the same two web servers as src/frontend/playwright.config.ts, so the recording
 * runs against the same stack the CI specs use. Run it from src/frontend, where node_modules lives:
 *
 *   cd src/frontend
 *   npx playwright test --config ../../senior-report/demo/record-e2e.config.ts
 *
 * If Playwright cannot resolve "@playwright/test" from this folder, link the frontend's modules once (the link is
 * untracked):
 *
 *   ln -s ../../src/frontend/node_modules ../../senior-report/demo/node_modules
 *
 * Environment (all optional):
 *   HC_E2E_BASE_URL        app URL, default http://127.0.0.1:3000
 *   HC_E2E_BACKEND_PYTHON  Python with the backend requirements (used by e2e/support/start-backend.mjs)
 *   HC_E2E_CHROMIUM_PATH   browser binary when the pinned Chromium revision is not installed
 *   HC_E2E_REAL_MODEL=1    run the chapters that need the real local model (see record-e2e.spec.ts)
 *   HC_DEMO_PACE           multiplier for pauses, default 1 (0.2 for a quick dry run, 1 for the recording)
 *   HC_E2E_PROVIDED_SERVERS=1  you started the backend and frontend yourself; start nothing
 */

import path from 'path';
import { fileURLToPath } from 'url';
import { defineConfig, devices } from '@playwright/test';

const here = path.dirname(fileURLToPath(import.meta.url));
const frontendDir = path.resolve(here, '..', '..', 'src', 'frontend');
const e2eApiUrl = 'http://127.0.0.1:8000/api/v1';
const chromiumExecutablePath = process.env.HC_E2E_CHROMIUM_PATH;

const servers = process.env.HC_E2E_PROVIDED_SERVERS
  ? []
  : [
      {
        command: 'node e2e/support/start-backend.mjs',
        cwd: frontendDir,
        url: 'http://127.0.0.1:8000/health',
        reuseExistingServer: true,
        timeout: 120 * 1000,
      },
      {
        command: 'npm run dev -- --host 127.0.0.1 --port 3000',
        cwd: frontendDir,
        url: 'http://127.0.0.1:3000',
        env: { ...process.env, VITE_API_URL: e2eApiUrl } as Record<string, string>,
        reuseExistingServer: true,
        timeout: 120 * 1000,
      },
    ];

export default defineConfig({
  testDir: here,
  testMatch: ['record-e2e.spec.ts'],
  globalSetup: path.join(frontendDir, 'e2e', 'support', 'global-setup.ts'),
  outputDir: path.join(here, 'recordings'),
  fullyParallel: false,
  workers: 1,
  retries: 0,
  // One long test: 14 chapters plus model latency. A hung chapter fails on its own timeout first.
  timeout: 30 * 60 * 1000,
  reporter: [['list']],
  use: {
    baseURL: process.env.HC_E2E_BASE_URL || 'http://127.0.0.1:3000',
    extraHTTPHeaders: { Origin: 'http://127.0.0.1:3000' },
    trace: 'off',
    screenshot: 'off',
  },
  projects: [
    {
      name: 'record',
      use: {
        ...devices['Desktop Chrome'],
        ...(chromiumExecutablePath ? { launchOptions: { executablePath: chromiumExecutablePath } } : {}),
      },
    },
  ],
  webServer: servers,
});
