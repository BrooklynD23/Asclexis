// AGU-VERIFY-BUNDLE: write a small, committable evidence bundle from a verify run.
//
// A bundle is a folder with manifest.json plus the files a run produced. It is committed under the evidence
// folder (owner AGENTIC-UP-Q8). The repository is public, so nothing may land there unchecked: writeBundle
//   1. runs the patient-data gate itself (it never trusts a gate result from the caller);
//   2. checks the profile names against the synthetic allowlist;
//   3. stages the bundle in a temp folder and runs the SAME Python guard CI runs (src/backend/tests/
//      test_evidence_bundles.py --check) on it, and only then copies it to outDir. A refused bundle is deleted.
// The guard needs python3 (or HC_PYTHON) and nothing else: it imports the standard library and
// redaction.py by path. If python or that file is unavailable the writer REFUSES (fail closed).
//
// writeBundle also refuses (throws, writes nothing) when:
//   - a file type is not summary.json, backend.log or *.png (HAR files and traces carry full response bodies and
//     stay CI artifacts; the only log name is backend.log, and a log that parses as JSON or has an "entries",
//     "response" or "content" key is treated as a capture);
//   - a backend.log line is not a backend log line (a level word first, optionally after an ISO timestamp; no JSON,
//     no blank lines, no free text), or summary.json breaks its fixed schema or is over 16 KB;
//   - a file is over 300 KB, or the bundle is over 2 MB;
//   - a PNG is not a PNG or has any chunk besides IHDR, PLTE, IDAT, IEND and tRNS;
//   - a source file is a symlink, or a name is unsafe.
// The caps and types match the guard: change both together, and only ever make them stricter.
// No PNG compressor is installed (the frontend lockfile has no sharp, pngjs or similar), so this writer does
// not resize: screenshots are downscaled at capture time and an oversize PNG is rejected here.

import { createHash } from 'node:crypto';
import {
  cpSync, existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync,
} from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { basename, dirname, extname, join, normalize, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { phiGate } from './phi-gate.mjs';

export const FILE_CAP = 300 * 1024;
export const BUNDLE_CAP = 2 * 1024 * 1024;
export const LOG_TAIL = 64 * 1024; // logs keep their last 64 KB
const HERE = dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = resolve(HERE, '../../../..');
const GUARD = join(REPO_ROOT, 'src/backend/tests/test_evidence_bundles.py');
const ALLOWLIST = join(REPO_ROOT, 'src/backend/tests/fixtures/evidence/synthetic_allowlist.json');
const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const PNG_CHUNKS = new Set(['IHDR', 'PLTE', 'IDAT', 'IEND', 'tRNS']); // every other chunk can hold text or metadata
const LOG_NAME = 'backend.log';
const HAR_KEYS = /"(?:entries|response|content)"\s*:/;
const TRIM_MARKER = `[trimmed to the last ${LOG_TAIL / 1024} KB]`; // what trimLog puts first
// A backend log line: optional ISO timestamp, then a level word (uvicorn "INFO:     ", alembic "INFO  [name] ",
// logging.basicConfig "INFO:name:"; alembic cuts WARNING to WARNI). Same pattern as the guard.
const LOG_PREFIX =
  /^(?:\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d{1,6})?(?:Z|[+-]\d{2}:?\d{2})?[ \t]+)?(?:DEBUG|INFO|WARN(?:ING|I)?|ERROR|CRIT(?:ICAL|I)?)(?::|[ \t])/;
const JSON_PAIR = /"\s*:/;
export const SUMMARY_CAP = 16 * 1024;
const SUMMARY_KEYS = ['row_id', 'mode', 'git_sha', 'results', 'counts'];
const RESULT_KEYS = ['name', 'status', 'duration_ms'];
const COUNT_KEYS = ['passed', 'failed', 'skipped', 'total'];
const RESULT_STATUS = ['pass', 'fail', 'skipped'];
const RESULT_NAME = /^[A-Za-z0-9][A-Za-z0-9 _.:/()-]{0,119}$/;
const LONG_DIGITS = /\d{6,}/;
const REAL_TMPDIR = realpathSync(tmpdir()); // captured once at load, so a later TMPDIR change cannot move the hook's boundary

function pngProblem(data) {
  if (data.length < 8 || !data.subarray(0, 8).equals(PNG_SIGNATURE)) return 'is not a PNG (signature missing)';
  let pos = 8;
  while (pos + 8 <= data.length) {
    const length = data.readUInt32BE(pos);
    const kind = data.toString('latin1', pos + 4, pos + 8);
    if (!PNG_CHUNKS.has(kind)) {
      return `carries a ${kind} chunk (only IHDR, PLTE, IDAT, IEND and tRNS are allowed: other chunks can hold text or metadata)`;
    }
    pos += 12 + length;
    if (kind === 'IEND') return pos === data.length ? null : 'has bytes after the PNG end';
  }
  return 'is a truncated PNG (no IEND chunk)';
}

function logProblem(text) {
  let json = false;
  try {
    JSON.parse(text);
    json = true;
  } catch {
    /* plain log lines are not JSON */
  }
  return json || HAR_KEYS.test(text)
    ? 'looks like a request/response capture (it parses as JSON, or has an "entries", "response" or "content" key). ' +
        'A HAR carries full response bodies and stays a CI artifact; keep backend log lines only.'
    : null;
}

function logLineProblem(text) {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  if (lines[lines.length - 1] === '') lines.pop();
  for (let i = 0; i < lines.length; i++) {
    if (i === 0 && lines[i] === TRIM_MARKER) continue;
    if (!LOG_PREFIX.test(lines[i]) || JSON_PAIR.test(lines[i])) {
      return (
        `line ${i + 1} is not a backend log line (it must start with a level word such as INFO, optionally after an ` +
        'ISO timestamp, and hold no JSON). Blank lines, JSON, tracebacks and free text are refused because they can ' +
        'carry values the scan cannot name. Keep backend log lines only.'
      );
    }
  }
  return null;
}

/** Fixed schema for summary.json; returns the first problem or null. Mirrors the guard. */
function summaryProblem(data) {
  if (data.length > SUMMARY_CAP) return `is ${data.length} bytes, over the ${SUMMARY_CAP}-byte summary cap. Keep results and counts only.`;
  const text = data.toString('utf8');
  if (HAR_KEYS.test(text)) return 'looks like a request/response capture (it has an "entries", "response" or "content" key). A HAR stays a CI artifact.';
  const doc = JSON.parse(text); // throws on invalid JSON
  const schema = 'Fixed schema: row_id, mode, git_sha, results[{name,status,duration_ms}], counts.';
  if (doc === null || typeof doc !== 'object' || Array.isArray(doc)) return 'must be a JSON object.';
  for (const key of Object.keys(doc)) if (!SUMMARY_KEYS.includes(key)) return `has unknown top-level key '${key}'. ${schema}`;
  for (const key of SUMMARY_KEYS) if (!(key in doc)) return `is missing top-level key '${key}'. ${schema}`;
  if (!/^[A-Z0-9][A-Z0-9-]{0,63}$/.test(String(doc.row_id))) return 'row_id must be a row id such as AGU-VERIFY-BUNDLE.';
  if (!/^[a-z0-9][a-z0-9_-]{0,31}$/.test(String(doc.mode))) return 'mode must be a short lowercase word.';
  if (!/^[0-9a-f]{7,40}$/.test(String(doc.git_sha))) return 'git_sha must be 7 to 40 lowercase hex characters.';
  if (!Array.isArray(doc.results)) return 'results must be a list.';
  for (const [i, row] of doc.results.entries()) {
    if (row === null || typeof row !== 'object' || Array.isArray(row)) return `results[${i}] must be an object.`;
    for (const key of Object.keys(row)) if (!RESULT_KEYS.includes(key)) return `results[${i}] has unknown key '${key}'. Allowed: name, status, duration_ms.`;
    if (typeof row.name !== 'string' || !RESULT_NAME.test(row.name) || LONG_DIGITS.test(row.name)) {
      return `results[${i}].name must be 1 to 120 plain characters (letters, digits, space and _ . : / ( ) -) with no run of 6 or more digits (an id, SSN or phone number).`;
    }
    if (!RESULT_STATUS.includes(row.status)) return `results[${i}].status must be one of ${RESULT_STATUS.join(', ')}.`;
    if (typeof row.duration_ms !== 'number' || !(row.duration_ms >= 0)) return `results[${i}].duration_ms must be a non-negative number.`;
  }
  if (doc.counts === null || typeof doc.counts !== 'object' || Array.isArray(doc.counts)) return 'counts must be an object.';
  for (const [key, value] of Object.entries(doc.counts)) {
    if (!COUNT_KEYS.includes(key)) return `counts has unknown key '${key}'. Allowed: ${COUNT_KEYS.join(', ')}.`;
    if (!Number.isInteger(value) || value < 0) return `counts.${key} must be a non-negative integer.`;
  }
  return null;
}

/** Keep the last LOG_TAIL bytes of a log, cut at a line start, with a one-line marker when trimmed. */
export function trimLog(buffer) {
  if (buffer.length <= LOG_TAIL) return buffer;
  let tail = buffer.subarray(buffer.length - LOG_TAIL);
  const newline = tail.indexOf(0x0a);
  if (newline !== -1) tail = tail.subarray(newline + 1);
  return Buffer.concat([Buffer.from(`[trimmed to the last ${LOG_TAIL / 1024} KB]\n`), tail]);
}

function safeName(as) {
  const clean = normalize(as).split('\\').join('/');
  if (as.includes('\\') || clean.startsWith('/') || clean.split('/').includes('..') || clean !== as) {
    throw new Error(`bundle: unsafe file name '${as}'. Use a plain relative path such as screenshots/inbox.png.`);
  }
  if (as === 'manifest.json') throw new Error('bundle: manifest.json is written by writeBundle; do not pass it in.');
  return as;
}

function allowedTypes(as) {
  return as === 'summary.json' || as === LOG_NAME || extname(as) === '.png';
}

// Test hook, never an argument: the patient-data gate walks this repository. A test run (VITEST set) may point it
// at a temp tree through HC_EVB_TEST_GATE_ROOT, and only inside a vitest worker (VITEST_WORKER_ID is set too) and
// at a folder strictly inside the OS temp folder as it was when this module loaded.
function gateRoot() {
  const hook = process.env.HC_EVB_TEST_GATE_ROOT;
  if (!hook || !process.env.VITEST || !process.env.VITEST_WORKER_ID) return REPO_ROOT;
  try {
    const real = realpathSync(resolve(hook));
    return real.startsWith(REAL_TMPDIR + sep) ? real : REPO_ROOT;
  } catch {
    return REPO_ROOT;
  }
}

function runGuard(stagedBundle) {
  const python = process.env.HC_PYTHON || 'python3';
  const run = spawnSync(python, [GUARD, '--check', stagedBundle], {
    cwd: join(REPO_ROOT, 'src/backend'),
    encoding: 'utf8',
    timeout: 120_000,
    env: { ...process.env, PYTHONDONTWRITEBYTECODE: '1' },
  });
  if (run.error || run.status === null || run.status === 2) {
    const why = run.error ? run.error.message : (run.stderr || '').trim() || `exit ${run.status}`;
    throw new Error(
      `bundle: the evidence guard could not run, so the bundle is refused (fail closed): ${why}. ` +
        'Set HC_PYTHON to a python3 that can import the backend modules. Do not bypass the guard.'
    );
  }
  if (run.status !== 0) {
    throw new Error(`bundle: the evidence guard refused the bundle:\n${(run.stdout || '').trim()}`);
  }
}

/**
 * @param {{rowId: string, sha: string, mode: string, syntheticProfiles: string[],
 *   files: {src: string, as: string}[], outDir: string}} args
 *   There is no gate-result argument and no root argument: the gate is always run here, on this repository.
 * @returns {object} the manifest that was written
 */
export function writeBundle({ rowId, sha, mode, syntheticProfiles, files, outDir }) {
  const gate = phiGate(gateRoot());
  if (!gate.pass) {
    throw new Error(
      `bundle: refused, the patient-data gate did not pass (${[...gate.hits, gate.error].filter(Boolean).join(', ')}). ` +
        'Evidence may come from synthetic profiles only; run from a fresh source-only worktree.'
    );
  }
  if (!Array.isArray(syntheticProfiles) || syntheticProfiles.length === 0) {
    throw new Error('bundle: refused, syntheticProfiles must name the synthetic profiles the run created.');
  }
  const synthetic = JSON.parse(readFileSync(ALLOWLIST, 'utf8')).values.filter((v) => v.kind === 'profile_name').map((v) => v.value);
  for (const name of syntheticProfiles) {
    if (!synthetic.includes(name)) {
      throw new Error(
        `bundle: refused, profile '${name}' is not a synthetic profile (not a profile_name entry in the synthetic allowlist).`
      );
    }
  }
  if (!/^[0-9a-f]{7,40}$/.test(sha)) throw new Error(`bundle: sha '${sha}' is not 7 to 40 lowercase hex characters.`);

  if (!Array.isArray(files) || files.length === 0) {
    throw new Error('bundle: refused, no files: a bundle needs at least a summary.json (and usually backend.log and screenshots).');
  }
  const prepared = [];
  const seen = new Set();
  for (const { src, as } of files) {
    safeName(as);
    if (seen.has(as)) throw new Error(`bundle: '${as}' is listed twice.`);
    seen.add(as);
    if (!allowedTypes(as)) {
      throw new Error(
        `bundle: '${as}' is not allowed in a committed bundle. Allowed: summary.json, backend.log (the only log ` +
          'name) and *.png. HAR files and traces stay CI artifacts (they carry full response bodies).'
      );
    }
    if (lstatSync(src).isSymbolicLink()) throw new Error(`bundle: source '${src}' is a symlink; pass the real file.`);
    let data = readFileSync(src);
    if (as === LOG_NAME) {
      data = trimLog(data);
      const problem = logProblem(data.toString('utf8'));
      if (problem) throw new Error(`bundle: '${as}' ${problem}`);
      const lineProblem = logLineProblem(data.toString('utf8'));
      if (lineProblem) throw new Error(`bundle: '${as}' ${lineProblem}`);
    }
    if (extname(as) === '.png') {
      const problem = pngProblem(data);
      if (problem) throw new Error(`bundle: '${as}' ${problem}.`);
    }
    if (as === 'summary.json') {
      const problem = summaryProblem(data);
      if (problem) throw new Error(`bundle: '${as}' ${problem}`);
    }
    if (data.length > FILE_CAP) {
      throw new Error(
        `bundle: '${as}' is ${data.length} bytes, over the ${FILE_CAP}-byte per-file cap. Downscale or trim at ` +
          'capture time; do not raise the cap.'
      );
    }
    prepared.push({ as, data });
  }

  if (!seen.has('summary.json')) throw new Error('bundle: refused, summary.json is required in every bundle.');

  const manifest = {
    row_id: rowId,
    git_sha: sha,
    mode,
    phi_gate: { pass: true, hits: [] },
    synthetic_profiles: [...syntheticProfiles],
    files: prepared
      .map(({ as, data }) => ({ path: as, size: data.length, sha256: createHash('sha256').update(data).digest('hex') }))
      .sort((a, b) => (a.path < b.path ? -1 : 1)),
  };
  const manifestText = JSON.stringify(manifest, null, 2) + '\n';
  const total = prepared.reduce((sum, f) => sum + f.data.length, 0) + Buffer.byteLength(manifestText);
  if (total > BUNDLE_CAP) {
    throw new Error(
      `bundle: ${total} bytes is over the ${BUNDLE_CAP}-byte bundle cap. Keep fewer or smaller screenshots; ` +
        'do not raise the cap.'
    );
  }

  const target = resolve(outDir);
  if (existsSync(target)) throw new Error(`bundle: ${outDir} already exists; write to a new folder.`);

  // Stage in the OS temp folder (never inside the evidence folder, so a crash cannot leave an unchecked bundle
  // there), run the guard on the staged copy, and copy it to outDir only if the guard passes.
  const stage = mkdtempSync(join(tmpdir(), 'evb-stage-'));
  try {
    const staged = join(stage, basename(target));
    for (const { as, data } of prepared) {
      mkdirSync(dirname(join(staged, as)), { recursive: true });
      writeFileSync(join(staged, as), data);
    }
    writeFileSync(join(staged, 'manifest.json'), manifestText);
    runGuard(staged);
    mkdirSync(dirname(target), { recursive: true });
    try {
      cpSync(staged, target, { recursive: true });
    } catch (err) {
      rmSync(target, { recursive: true, force: true });
      throw err;
    }
  } finally {
    rmSync(stage, { recursive: true, force: true });
  }
  return manifest;
}
