// AGU-VERIFY-PERF: `npm run verify:perf [-- --repeat <N>]`.
//
// Runs the mocked G3 timing specs N times (default 5) against a production build served by `vite preview`, then
// summarises the miss rate with scripts/gate_miss_rate.py, the script the nightly (.github/workflows/nightly-gates.yml,
// "Gate miss rate") already uses. It mirrors that workflow's mocked leg: same Playwright selection (--project chromium
// --retries=0 --workers=1 --repeat-each=N --grep '\bG3\b' --grep-invert 'UI-PG-AUTH gate G on'), same build env
// (VITE_API_URL), same child env (HC_E2E_BASE_URL, HC_E2E_PROVIDED_SERVERS, PLAYWRIGHT_ASSISTANT_CATEGORY_PROOF, CI), same
// preview address (127.0.0.1:4173). The six ui-auth G3 specs need the real backend and are not run here, as in the nightly.
// No bound is changed anywhere: a timing miss is a result to read, not something this command smooths over.
//
// Deviations from the nightly, on purpose: the build is `vite build --outDir <scratch>` (not `npm run build`: no `tsc`
// type check, which cannot change a timing, and no `dist/` or tsbuildinfo written into the repository tree); the reporter is
// `line,json` so a long run shows progress; test output goes to a temp folder (--output).
//
// It writes NO evidence bundle: no --row, no --commit, no bundle.mjs. Output is the miss-rate markdown on stdout, and the
// JSON report and the markdown in the temp artifacts folder this command prints (a CI artifact, kept).
//
// Refusals and cleanup are the shared ones in runner.mjs: preflight (patient-data gate, refused environment, busy ports,
// readable commit) and withScratch (the build folder is always removed). The preview port 4173 is checked on top of the
// ports flow and ui check, never instead of them. The preview is always stopped, process group included.
//
// Exit code: 2 = refused or bad usage (nothing ran). 3 = no summary was produced (build, preview or Playwright could not
// run, the report is missing or holds no test that actually ran (skipped tests do not count), or the miss-rate script wrote
// nothing). Otherwise the specs' own exit code (0 = every G3 test passed; 1 = at least one failed, for a timing miss or for
// another failure, which gate_miss_rate.py also counts as a miss; read the report in the artifacts folder).
// gate_miss_rate.py exits 0 even for a missing report, so this checks.
// ^C or a kill (SIGINT, SIGTERM) removes the scratch folder, stops the build or Playwright child and the preview, and exits
// 130 or 143. SIGKILL cannot be caught: it leaves the scratch folder behind.

import { spawn, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath } from 'node:url';
import { DEFAULT_PORTS, preflight, withScratch } from './runner.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HERE, '../..');
const REPO_ROOT = resolve(FRONTEND, '../..');
const VITE_BIN = join(FRONTEND, 'node_modules', 'vite', 'bin', 'vite.js');
const PLAYWRIGHT_CLI = join(FRONTEND, 'node_modules', '@playwright', 'test', 'cli.js');
const MISS_RATE_SCRIPT = join(REPO_ROOT, 'scripts', 'gate_miss_rate.py');

export const PREVIEW_PORT = 4173;
const PREVIEW_URL = `http://127.0.0.1:${PREVIEW_PORT}/`;
// Stricter than flow and ui, never fewer: a server on the preview port would answer the specs in place of this build.
export const PERF_PORTS = [...DEFAULT_PORTS, PREVIEW_PORT];
export const DEFAULT_REPEAT = 5;
export const MAX_REPEAT = 50;
const BUILD_API_URL = 'http://127.0.0.1:8000/api/v1'; // the nightly's VITE_API_URL
const USAGE = `usage: npm run verify:perf [-- --repeat <N>]   (N is a whole number from 1 to ${MAX_REPEAT}, default ${DEFAULT_REPEAT})`;

/** @returns {{ok: true, repeat: number} | {ok: false, error: string}} */
export function parsePerfArgs(argv) {
  let repeat = null;
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i] !== '--repeat') return { ok: false, error: `unexpected argument '${argv[i]}'` };
    if (repeat !== null) return { ok: false, error: '--repeat given twice' };
    const value = argv[i + 1];
    if (value === undefined || !/^[1-9]\d*$/.test(value) || Number(value) > MAX_REPEAT) {
      return { ok: false, error: `--repeat needs a whole number from 1 to ${MAX_REPEAT}` };
    }
    repeat = Number(value);
    i += 1;
  }
  return { ok: true, repeat: repeat ?? DEFAULT_REPEAT };
}

// Output goes to the terminal directly (no pipe), so a child that leaves a grandchild behind cannot keep this process waiting.
// On POSIX the child leads its own process group, so a signal handler can end it and its browsers together.
const liveChildren = new Set();
const killChild = (child, signal) => {
  try {
    if (process.platform !== 'win32') process.kill(-child.pid, signal);
    else child.kill(signal);
  } catch {
    // already gone
  }
};
function runNode(script, args, { env, cwd }) {
  return new Promise((done, fail) => {
    const child = spawn(process.execPath, [script, ...args], { cwd, env, detached: process.platform !== 'win32', stdio: ['ignore', 'inherit', 'inherit'] });
    liveChildren.add(child);
    child.on('error', (err) => {
      liveChildren.delete(child);
      fail(err);
    });
    child.on('close', (status) => {
      liveChildren.delete(child);
      done({ status: status ?? 1 });
    });
  });
}
const defaultRunBuild = ({ args, env, cwd }) => runNode(VITE_BIN, args, { env, cwd });
const defaultRunPlaywright = ({ args, env, cwd }) => runNode(PLAYWRIGHT_CLI, ['test', ...args], { env, cwd });

/**
 * Starts `vite preview` (or `command` + `args`, a test hook) in its own process group and resolves once `url` answers.
 * stop() ends the whole group, so nothing keeps listening on the port. A preview that exits or never answers is stopped
 * and rejects. Exit and SIGINT/SIGTERM of this process stop it too (the group is detached, so ^C would not reach it).
 */
async function previewServer({ outDir, env = process.env, cwd = FRONTEND, command = process.execPath, args, url = PREVIEW_URL, timeoutMs = 60000 }) {
  const argv = args ?? [VITE_BIN, 'preview', '--host', '127.0.0.1', '--port', String(PREVIEW_PORT), '--strictPort', '--outDir', outDir];
  const posix = process.platform !== 'win32';
  const child = spawn(command, argv, { cwd, env, detached: posix, stdio: ['ignore', 'ignore', 'inherit'] });
  let exited = false;
  let exitText = '';
  const exitedOnce = new Promise((done) => {
    child.once('exit', (code, signal) => {
      exited = true;
      exitText = signal ? `signal ${signal}` : `code ${code}`;
      done();
    });
    child.once('error', (err) => {
      exited = true;
      exitText = err.message;
      done();
    });
  });
  const killGroup = (signal) => killChild(child, signal);
  const onExit = () => killGroup('SIGKILL');
  const onSignal = (signal) => () => {
    killGroup('SIGKILL');
    process.exit(signal === 'SIGINT' ? 130 : 143);
  };
  const onInt = onSignal('SIGINT');
  const onTerm = onSignal('SIGTERM');
  process.on('exit', onExit);
  process.on('SIGINT', onInt);
  process.on('SIGTERM', onTerm);
  let stopped = false;
  const stop = async () => {
    if (stopped) return;
    stopped = true;
    process.off('exit', onExit);
    process.off('SIGINT', onInt);
    process.off('SIGTERM', onTerm);
    killGroup('SIGTERM');
    await Promise.race([exitedOnce, sleep(3000)]);
    killGroup('SIGKILL'); // whatever ignored SIGTERM, grandchildren included
    await Promise.race([exitedOnce, sleep(2000)]);
  };
  try {
    const deadline = Date.now() + timeoutMs;
    for (;;) {
      if (exited) throw new Error(`vite preview exited before it answered (${exitText})`);
      try {
        const res = await fetch(url, { signal: AbortSignal.timeout(1000) });
        if (res.ok && !exited) break;
      } catch {
        // not up yet
      }
      if (Date.now() > deadline) throw new Error(`vite preview never answered on ${url} within ${Math.round(timeoutMs / 1000)} s`);
      await sleep(100);
    }
  } catch (err) {
    await stop();
    throw err;
  }
  return { stop, kill: () => killGroup('SIGKILL') };
}

/** gate_miss_rate.py always exits 0 (recording policy), so the caller checks that the markdown exists. */
function missRate({ report, out }) {
  const run = spawnSync(process.env.HC_PYTHON || 'python3', [MISS_RATE_SCRIPT, report, '--out', out], {
    cwd: REPO_ROOT,
    stdio: ['ignore', 'inherit', 'inherit'],
  });
  return { status: run.status ?? 1, error: run.error?.message };
}
export { missRate as runMissRate, previewServer as startPreview, runNode };

// Tests that really ran, over every nesting level of a Playwright JSON report. Playwright writes one result with status
// 'skipped' for a skipped test, so a result alone is not a run: the last attempt must not be 'skipped' (gate_miss_rate.py's
// NOT_RUN rule, which looks at results[-1] too).
function countRan(suites) {
  let n = 0;
  for (const suite of suites ?? []) {
    for (const spec of suite.specs ?? []) {
      for (const test of spec.tests ?? []) {
        const last = (test.results ?? []).at(-1);
        if (last && last.status !== 'skipped') n += 1;
      }
    }
    n += countRan(suite.suites);
  }
  return n;
}

/**
 * @param {{argv: string[], env?: Record<string, string | undefined>,
 *   runBuild?: (call: {args: string[], env: Record<string, string>, cwd: string}) => Promise<{status: number}> | {status: number},
 *   startPreview?: (call: {outDir: string, env: Record<string, string>, cwd: string}) => Promise<{stop: () => Promise<void> | void}>,
 *   runPlaywright?: (call: {args: string[], env: Record<string, string>, cwd: string}) => Promise<{status: number}> | {status: number},
 *   runMissRate?: (call: {report: string, out: string}) => Promise<{status: number, error?: string}> | {status: number, error?: string},
 *   ports?: number[], stdout?: {write: Function}, stderr?: {write: Function}}} opts
 * @returns {Promise<number>} the process exit code
 */
export async function runPerf({
  argv,
  env = process.env,
  runBuild = defaultRunBuild,
  startPreview = previewServer,
  runPlaywright = defaultRunPlaywright,
  runMissRate = missRate,
  ports = PERF_PORTS,
  stdout = process.stdout,
  stderr = process.stderr,
}) {
  const say = (text) => stdout.write(`${text}\n`);
  const refuse = (text, usage = false) => {
    stderr.write(`verify:perf: ${text}\n${usage ? `${USAGE}\n` : ''}`);
    return 2;
  };

  const parsed = parsePerfArgs(argv);
  if (!parsed.ok) return refuse(parsed.error, true);

  const check = await preflight({ env, ports });
  if (!check.ok) return refuse(check.text);

  // The build folder is scratch, removed whatever happens. The report and the markdown are the CI artifact, kept.
  return withScratch(async (scratch) => {
    // A signal skips withScratch's finally (process.exit), so this handler does what the finally and the preview stop would:
    // end the build or Playwright child, end the preview's process group, remove the scratch. The artifacts folder is kept.
    let preview;
    const onSignal = (signal) => () => {
      for (const child of liveChildren) killChild(child, 'SIGKILL');
      preview?.kill?.();
      rmSync(scratch, { recursive: true, force: true });
      process.exit(signal === 'SIGINT' ? 130 : 143);
    };
    const onInt = onSignal('SIGINT');
    const onTerm = onSignal('SIGTERM');
    process.on('SIGINT', onInt);
    process.on('SIGTERM', onTerm);
    try {
      const artifacts = mkdtempSync(join(tmpdir(), 'evf-perf-'));
      const dist = join(scratch, 'dist');
      const reportFile = join(artifacts, 'gate-report.json');
      const summaryFile = join(artifacts, 'gate-miss-rate.md');
      const fail = (text) => {
        stderr.write(`verify:perf: ${text}\n`);
        say(`artifacts: ${artifacts}`);
        return 3;
      };

      try {
        const build = await runBuild({
          args: ['build', '--outDir', dist, '--emptyOutDir'],
          env: { ...env, VITE_API_URL: BUILD_API_URL },
          cwd: FRONTEND,
        });
        if (build.status !== 0) return fail(`the production build failed (exit ${build.status}); nothing ran.`);
      } catch (err) {
        return fail(`could not run the production build (${err.message}); nothing ran.`);
      }

      try {
        preview = await startPreview({ outDir: dist, env: { ...env }, cwd: FRONTEND });
      } catch (err) {
        return fail(`could not start vite preview (${err.message}); the specs did not run.`);
      }

      const childEnv = {
        ...env,
        HC_E2E_BASE_URL: `http://127.0.0.1:${PREVIEW_PORT}`,
        HC_E2E_PROVIDED_SERVERS: '1',
        PLAYWRIGHT_ASSISTANT_CATEGORY_PROOF: '1',
        CI: 'true',
        PLAYWRIGHT_JSON_OUTPUT_NAME: reportFile,
      };
      const args = [
        '--project=chromium',
        '--retries=0', // a retried miss would exit 0 and hide the miss
        '--workers=1',
        `--repeat-each=${parsed.repeat}`,
        '--grep',
        '\\bG3\\b',
        '--grep-invert',
        'UI-PG-AUTH gate G on',
        '--reporter=line,json',
        '--output',
        join(artifacts, 'test-results'),
      ];
      let run;
      let runError;
      try {
        run = await runPlaywright({ args, env: childEnv, cwd: FRONTEND });
      } catch (err) {
        runError = err;
      }
      try {
        await preview.stop(); // before anything else reads results: no :4173 left behind on any path
      } catch (err) {
        return fail(`could not stop vite preview (${err.message}); check what still listens: ss -ltnp | grep :${PREVIEW_PORT}`);
      }
      if (runError) return fail(`could not run Playwright (${runError.message}); no summary.`);

      let ran = 0;
      try {
        ran = countRan(JSON.parse(readFileSync(reportFile, 'utf8'))?.suites);
      } catch (err) {
        return fail(`no usable Playwright results (${err.message}); no summary.`);
      }
      if (ran === 0) return fail('Playwright reported no tests with results (skipped tests do not count); no summary.');

      let summary = '';
      try {
        const result = await runMissRate({ report: reportFile, out: summaryFile });
        if (result.status !== 0) return fail(`the miss-rate script failed (exit ${result.status}${result.error ? `, ${result.error}` : ''}); no summary.`);
        summary = readFileSync(summaryFile, 'utf8');
      } catch (err) {
        return fail(`no miss-rate summary was produced (${err.message}).`);
      }
      if (summary.trim() === '') return fail('no miss-rate summary was produced (the script wrote nothing).');

      say(summary.trimEnd());
      say(`playwright exit code: ${run.status} (${parsed.repeat} repeat${parsed.repeat === 1 ? '' : 's'}; 0 = all passed, 1 = at least one G3 test failed: a timing miss or another failure, read the report in the artifacts folder)`);
      say(`artifacts: ${artifacts}`);
      return run.status;
    } finally {
      process.off('SIGINT', onInt);
      process.off('SIGTERM', onTerm);
    }
  });
}
