// VERIFY-SHARED-RUNNER: the pre-flight checks and the scratch cleanup that `verify:flow` (flow.mjs) and `verify:ui`
// (ui.mjs) share, in one place. A third runner (verify:perf) calls these too instead of carrying a third copy.
//
// preflight runs, in this order and stopping at the first refusal:
//   (a) the patient-data gate on this repository (phiGate(gateRoot()));
//   (b) the refused environment (names and prefixes, case-insensitive, each with its own reason);
//   (c) every port refuses a connection (a server there would be reused by playwright.config.ts);
//   (d) the git commit can be read (git rev-parse HEAD) and looks like a sha.
// It returns {ok: true, sha} or {ok: false, text}; the caller prints `text` after its own "verify:<name>: " prefix and
// exits 2. The texts are the ones flow.mjs and ui.mjs printed before this module existed (verify-runner.test.ts pins
// them). The refusal lists, isPortInUse and gateRoot stay in flow.mjs (ui.mjs imports the lists from there) and are
// passed in, so this module imports nothing from flow.mjs or ui.mjs.
//
// withScratch is (e): the scratch folder (backend data folder and staged bundle files) is created fresh and is always
// removed, whether the run returns, returns a non-zero status, or throws.

import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { phiGate as defaultPhiGate } from './phi-gate.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = resolve(HERE, '../../../..'); // scripts/verify -> scripts -> frontend -> src -> repository root

const defaultReadGitSha = () => spawnSync('git', ['rev-parse', 'HEAD'], { cwd: REPO_ROOT, encoding: 'utf8' });

/**
 * @param {{gateRoot: () => string, env: Record<string, string | undefined>, ports: number[],
 *   isPortInUse: (port: number) => Promise<boolean> | boolean,
 *   refused: {names: string[], prefixes: string[], why: Record<string, string>},
 *   readGitSha?: () => {status: number | null, stdout?: string},
 *   phiGate?: (root: string) => {pass: boolean, hits: string[], error?: string | null}}} opts
 * @returns {Promise<{ok: true, sha: string} | {ok: false, text: string}>}
 */
export async function preflight({ gateRoot, env, ports, isPortInUse, refused, readGitSha = defaultReadGitSha, phiGate = defaultPhiGate }) {
  // (a) the patient-data gate, on this repository
  const gate = phiGate(gateRoot());
  if (!gate.pass) {
    return {
      ok: false,
      text:
        `refused, the patient-data gate did not pass (${[...gate.hits, gate.error].filter(Boolean).join(', ')}). ` +
        'Evidence may come from synthetic profiles only; run from a fresh source-only worktree.',
    };
  }
  // (b) inherited variables that could aim the run at real data or at someone else's servers
  const inherited = [];
  for (const key of Object.keys(env)) {
    if (env[key] === undefined) continue;
    const upper = key.toUpperCase();
    const prefix = refused.prefixes.find((p) => upper.startsWith(p));
    // printed as spelled, so the user can `unset` it; its own reason, never another variable's
    if (refused.names.includes(upper)) inherited.push([key, refused.why[upper]]);
    else if (prefix) inherited.push([key, refused.why[prefix]]);
  }
  if (inherited.length) {
    return {
      ok: false,
      text: `refused, set in the environment:\n${inherited.map(([name, why]) => `  ${name}: ${why}`).join('\n')}\nUnset them and run again.`,
    };
  }
  // (c) a server already listening would be reused by playwright.config.ts (reuseExistingServer)
  for (const port of ports) {
    if (await isPortInUse(port)) {
      return {
        ok: false,
        text: `refused, port ${port} is in use or could not be checked. Playwright would reuse a server there, which could hold real data. Stop it and run again.`,
      };
    }
  }
  // (d) the commit the bundle is for
  const git = readGitSha();
  const sha = (git.stdout ?? '').trim();
  if (git.status !== 0 || !/^[0-9a-f]{7,40}$/.test(sha)) return { ok: false, text: 'refused, could not read the git commit (git rev-parse HEAD).' };
  return { ok: true, sha };
}

/**
 * (e) Runs fn(scratch) on a fresh temp folder and removes it afterwards, on return and on throw.
 * @template T
 * @param {(scratch: string) => Promise<T> | T} fn
 * @returns {Promise<T>}
 */
export async function withScratch(fn) {
  const scratch = mkdtempSync(join(tmpdir(), 'evf-data-'));
  try {
    return await fn(scratch);
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}
