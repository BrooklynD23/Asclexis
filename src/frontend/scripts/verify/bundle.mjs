// AGU-VERIFY-BUNDLE: write a small, committable evidence bundle from a verify run.
//
// A bundle is a folder with manifest.json plus the files a run produced. It is committed under the evidence
// folder (owner AGENTIC-UP-Q8) and is guarded by src/backend/tests/test_evidence_bundles.py, which holds the
// same caps and file types as below: change both together, and only ever make them stricter.
//
// writeBundle REFUSES (throws, writes nothing) when:
//   - the patient-data gate did not pass (gateResult.pass !== true or it has hits);
//   - a file's type is not manifest/summary JSON, *.log or *.png (HAR files and traces carry full response
//     bodies, so they stay CI artifacts and never come here);
//   - a file is over 300 KB, or the bundle is over 2 MB;
//   - a PNG is not a plain PNG (wrong signature, text or EXIF chunk) or a name is unsafe.
// No PNG compressor is installed (the frontend lockfile has no sharp, pngjs or similar), so this writer does
// not resize: screenshots are downscaled at capture time and an oversize PNG is rejected here.

import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { basename, dirname, extname, join, normalize, resolve } from 'node:path';

export const FILE_CAP = 300 * 1024;
export const BUNDLE_CAP = 2 * 1024 * 1024;
export const LOG_TAIL = 64 * 1024; // logs keep their last 64 KB
const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const PNG_TEXT_CHUNKS = new Set(['tEXt', 'zTXt', 'iTXt', 'eXIf']);
const FIXED_JSON = new Set(['summary.json']); // manifest.json is written here, never copied in

function pngProblem(data) {
  if (data.length < 8 || !data.subarray(0, 8).equals(PNG_SIGNATURE)) return 'not a PNG (signature missing)';
  let pos = 8;
  while (pos + 8 <= data.length) {
    const length = data.readUInt32BE(pos);
    const kind = data.toString('latin1', pos + 4, pos + 8);
    if (PNG_TEXT_CHUNKS.has(kind)) return `PNG carries a ${kind} metadata chunk`;
    pos += 12 + length;
    if (kind === 'IEND') return pos === data.length ? null : 'bytes after the PNG end';
  }
  return 'PNG is truncated (no IEND chunk)';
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

/**
 * @param {{rowId: string, sha: string, mode: string, gateResult: {pass: boolean, hits: string[]},
 *   syntheticProfiles: string[], files: {src: string, as: string}[], outDir: string}} args
 * @returns {object} the manifest that was written
 */
export function writeBundle({ rowId, sha, mode, gateResult, syntheticProfiles, files, outDir }) {
  if (!gateResult || gateResult.pass !== true || (gateResult.hits ?? []).length > 0) {
    throw new Error(
      'bundle: refused, the patient-data gate did not pass. Evidence may come from synthetic profiles only; ' +
        'run from a fresh source-only worktree. Do not pass a hand-made gate result.'
    );
  }
  if (!Array.isArray(syntheticProfiles) || syntheticProfiles.length === 0) {
    throw new Error('bundle: refused, syntheticProfiles must name the synthetic profiles the run created.');
  }
  if (!/^[0-9a-f]{7,40}$/.test(sha)) throw new Error(`bundle: sha '${sha}' is not 7 to 40 lowercase hex characters.`);

  const prepared = [];
  const seen = new Set();
  for (const { src, as } of files) {
    safeName(as);
    if (seen.has(as)) throw new Error(`bundle: '${as}' is listed twice.`);
    seen.add(as);
    const ext = extname(as);
    if (!FIXED_JSON.has(as) && ext !== '.log' && ext !== '.png') {
      throw new Error(
        `bundle: '${as}' has a type that is not allowed in a committed bundle. Allowed: summary.json, *.log and ` +
          '*.png. HAR files and traces stay CI artifacts (they carry full response bodies).'
      );
    }
    let data = readFileSync(src);
    if (ext === '.log') data = trimLog(data);
    if (ext === '.png') {
      const problem = pngProblem(data);
      if (problem) throw new Error(`bundle: '${as}' ${problem}.`);
    }
    if (ext === '.json') JSON.parse(data.toString('utf8')); // throws on invalid JSON
    if (data.length > FILE_CAP) {
      throw new Error(
        `bundle: '${as}' is ${data.length} bytes, over the ${FILE_CAP}-byte per-file cap. Downscale or trim at ` +
          'capture time; do not raise the cap.'
      );
    }
    prepared.push({ as, data });
  }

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

  // Write to a sibling temp folder, then rename, so a failure never leaves a half bundle.
  const target = resolve(outDir);
  if (existsSync(target)) throw new Error(`bundle: ${outDir} already exists; write to a new folder.`);
  mkdirSync(dirname(target), { recursive: true });
  const staging = mkdtempSync(join(dirname(target), `.${basename(target)}-`));
  try {
    for (const { as, data } of prepared) {
      mkdirSync(dirname(join(staging, as)), { recursive: true });
      writeFileSync(join(staging, as), data);
    }
    writeFileSync(join(staging, 'manifest.json'), manifestText);
    renameSync(staging, target);
  } catch (err) {
    rmSync(staging, { recursive: true, force: true });
    throw err;
  }
  return manifest;
}
