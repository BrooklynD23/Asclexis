// AGU-VERIFY-BUNDLE: the patient-data gate, ported from the harness subagent rule (the phi_gate shell function in
// the agentic harness page, "Where they run"). A worktree that holds patient data is never a place to run an
// agent or a verify run, because evidence bundles must come from synthetic profiles only.
//
//   node scripts/verify/phi-gate.mjs [root]      (default: the repository root)
//
// FAILS (exit 1, one hit per line) when anything under root, outside .git and the synthetic SQLCipher
// fixtures, is: a `data` folder at the root, a `src/backend/data` folder, or any file or folder named
// *.db, *.db-wal, *.db-shm or .env. It also fails if the walk itself fails (an unreadable folder), like
// `find` failing in the shell version. Symlinks are listed if they match a name but never followed.
//
// Parity is deliberate (owner-set): the patterns match the shell gate exactly. Data kept OUTSIDE the worktree
// (a data path from the environment, a database under another name) is not this gate's job: the verify CLI sets
// the backend data folder to a fresh temp folder and refuses an inherited data-path variable.
//
// Fix for a failure: start from a fresh source-only worktree (`git worktree add --detach <dir> HEAD`). Do not
// delete the hits from a checkout that held real data and carry on, and do not add an exception here.

import { readdirSync } from 'node:fs';
import { join, relative, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

// Only .git is skipped (plus the fixtures below): node_modules is walked, exactly as the shell gate in the harness does.
const PRUNED = new Set(['.git']);
// Synthetic fixtures the gate leaves alone (posix, relative to root).
const FIXTURE_PREFIXES = ['src/backend/tests/fixtures/sqlcipher'];
const DATA_DIRS = new Set(['data', 'src/backend/data']);
const DB_NAME = /(\.db|\.db-wal|\.db-shm)$/;

/** @returns {{pass: boolean, hits: string[], error?: string}} hits are posix paths relative to root. */
export function phiGate(root) {
  const base = resolve(root);
  const hits = [];
  let error;

  const walk = (dir) => {
    let entries;
    try {
      entries = readdirSync(dir, { withFileTypes: true });
    } catch (err) {
      error = `could not read ${relative(base, dir) || '.'}: ${err.message}`;
      return;
    }
    for (const entry of entries) {
      const full = join(dir, entry.name);
      const rel = relative(base, full).split(sep).join('/');
      if (PRUNED.has(entry.name) && entry.isDirectory()) continue;
      if (FIXTURE_PREFIXES.includes(rel)) continue;
      if (DATA_DIRS.has(rel) || DB_NAME.test(entry.name) || entry.name === '.env') hits.push(rel);
      if (entry.isDirectory()) walk(full); // withFileTypes: a symlink reports isSymbolicLink, not isDirectory
    }
  };

  walk(base);
  hits.sort();
  return error ? { pass: false, hits, error } : { pass: hits.length === 0, hits };
}

function main(argv) {
  const root = argv[0] ?? resolve(fileURLToPath(import.meta.url), '../../../../..');
  const result = phiGate(root);
  if (result.pass) {
    console.log(`phi-gate: pass (${root})`);
    return 0;
  }
  for (const hit of result.hits) console.log(hit);
  if (result.error) console.error(`phi-gate: ${result.error}`);
  console.error(
    'phi-gate: FAIL. This checkout holds a data folder, a database file or a .env, so it may hold patient data. ' +
      'Verify runs and evidence bundles must start from a fresh source-only worktree: ' +
      '`git worktree add --detach <dir> HEAD`. Do not delete the hits and carry on, and do not add an exception.'
  );
  return 1;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) process.exit(main(process.argv.slice(2)));
