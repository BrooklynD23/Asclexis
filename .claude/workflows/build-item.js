export const meta = {
  name: 'build-item',
  description: 'Run one build-program queue item: explore, Task 0 + claim, implement test-first (sonnet), haiku test run, review (max 3), verify + PR',
  whenToUse: 'L0 runs one queue item from docs/plans/2026-10-15-build-program/queue.md; args {id: "E-1", resume_pr?: 157, resume?: {worktree, head_sha, ruling}, fast?: true, pack?: {...}}. resume_pr resumes the item\'s own [blocked:claude] / [escalated:claude] draft instead of claiming anew. fast skips Explore (Task 0 reads the row; owner SPEEDUP-1-3 #3). pack is a ticket pack shaped like the Explore result (found, repo_root, kind, runtime, files, spec_paths, acceptance_commands, architectural, security_sensitive; optional ask_first, contracts, gates, est_h, notes): it replaces Explore and the row-reading half of Task 0, the refusals and the no-slot check run on it before any claim, and Task 0 runs on Haiku (xhigh) unless the pack is ask-first, safety or gated, which keeps the Opus Task 0: ask_first set, security_sensitive, architectural, a file on the safety list, a safety-ish kind (OWNER, HARNESS, RSI, safety, privacy, audit, security, ask-first), a Codex runtime, or any owner gate in gates (only none or a bare merge-only does not count as a gate) (ORCH-BUILD-ITEM-V2). resume (needs resume_pr) continues after an L0 ruling: worktree is the item\'s hc-<id> worktree, head_sha is the 7 to 40 hex HEAD L0 expects, ruling is L0\'s text (up to 2000 characters, put in the builder brief); Explore and the full Task 0 do not rerun, one short Opus check confirms the PR identity, the PR branch, a clean worktree and HEAD, and any mismatch stops through block() without resetting anything. Review lenses run in parallel; the Haiku test runner returns the git patch id of the diff, and a lens that already passed the same patch id is skipped and its verdict reused (a blank patch id never skips a lens). Start each item as its own top-level Workflow; queue rule 1 caps slot holders at 12.',
  phases: [
    { title: 'Explore', detail: 'haiku (xhigh) reads the queue row, lane doc, plan', model: 'haiku', effort: 'xhigh' },
    { title: 'Plan check', detail: 'opus runs Task 0 and claims the item on GitHub (a plain ticket pack runs it on haiku xhigh; ask-first, safety, gated and resume rows keep opus)', model: 'opus' },
    { title: 'Implement', detail: 'sonnet implements test-first in the claimed worktree', model: 'sonnet', effort: 'high' },
    { title: 'Test', detail: 'haiku (medium) runs the test suites and acceptance commands, never edits', model: 'haiku', effort: 'medium' },
    { title: 'Review', detail: 'opus review, at most 3 rounds', model: 'opus' },
    { title: 'Verify', detail: 'opus measured acceptance, PR body, release slot', model: 'opus' },
  ],
}

// Runbook: docs/plans/2026-10-15-build-program/RUNBOOK.md. This script only sequences it.
let STYLE = `Output style: follow ~/.claude/rules/common/subagent-output.md (i-have-adhd)
HOW TO WAIT: a message with no tool call ends your run at once and kills your background commands, so never send one while a command you need is queued or running. Start a long command with its output in a file ending in EXIT=$? , then wait with a foreground Bash call, timeout 270000: \`timeout 260 bash -c 'until grep -q "^EXIT=" <file>; do sleep 5; done'\`. Repeat that call until the line exists (exit 124 only means not yet). Monitor does not keep you alive on its own.`
const RUNBOOK = 'docs/plans/2026-10-15-build-program/RUNBOOK.md'
const QUEUE = 'docs/plans/2026-10-15-build-program/queue.md'
const MAX_ROUNDS = 3

const ID = args && typeof args.id === 'string' ? args.id.trim() : ''
// The id ends up in shell commands and branch names: accept queue-ID shape only.
if (!/^[A-Z][A-Za-z0-9]*(-[A-Za-z0-9]+)*$/.test(ID)) {
  throw new Error(`args.id must be a queue ID like "E-1", "E-1a" or "RAG-RUNTIME-500"; got ${JSON.stringify(args)}`)
}
// Defect #5 (handoff 2026-10-18): resume the item's own stopped draft PR instead of claiming again.
const RAW_RESUME = args ? args.resume_pr : undefined
if (RAW_RESUME != null && !((Number.isInteger(RAW_RESUME) && RAW_RESUME > 0) || (typeof RAW_RESUME === 'string' && /^[1-9]\d*$/.test(RAW_RESUME)))) {
  throw new Error(`args.resume_pr must be a positive PR number; got ${JSON.stringify(RAW_RESUME)}`)
}
const RESUME_PR = RAW_RESUME == null ? 0 : Number(RAW_RESUME)
// ORCH-BUILD-ITEM-V2: resume after an L0 ruling. Continue at the builder, after one short Opus check of the PR, the worktree and HEAD.
const RAW_RESUME_CTX = args ? args.resume : undefined
if (RAW_RESUME_CTX != null) {
  const why = resumeError(RAW_RESUME_CTX, RESUME_PR, ID)
  if (why) throw new Error(`args.resume ${why}`)
}
const RESUME = RAW_RESUME_CTX == null ? null : { worktree: RAW_RESUME_CTX.worktree, head_sha: RAW_RESUME_CTX.head_sha, ruling: RAW_RESUME_CTX.ruling.slice(0, 2000) }
// HARNESS-SPEEDUP (owner SPEEDUP-1-3 #3): fast lane. L0 opts in per run; it skips Explore only (Task 0 reads the row).
const RAW_FAST = args ? args.fast : undefined
if (RAW_FAST != null && typeof RAW_FAST !== 'boolean') {
  throw new Error(`args.fast must be true or false; got ${JSON.stringify(RAW_FAST)}`)
}
// ORCH-BUILD-ITEM-V2: a ticket pack replaces Explore and the row-reading half of Task 0. It wins over fast (nothing is left to read).
const RAW_PACK = args ? args.pack : undefined
if (RAW_PACK != null) {
  const why = packError(RAW_PACK)
  if (why) throw new Error(`args.pack ${why}; got ${JSON.stringify(RAW_PACK).slice(0, 300)}`)
}
const PACK = RAW_PACK == null ? null : RAW_PACK
const FAST = RAW_FAST === true && !PACK
// fast and resume (without a pack) have no Explore stage: the spec is the row that the Task 0 / resume-check agent reads (plan.row).
const SPEC_FROM_PLAN = (FAST || RESUME !== null) && !PACK

// HARNESS-SPEEDUP pure helpers. Each is self-contained (no outer constants) so a scratch node fixture can
// extract it with sed -n '/^function NAME/,/^}/p'.

// scripts/change_scope.py prints exactly four key=true|false lines. Anything else is null (fail closed).
function parseScope(text) {
  if (typeof text !== 'string') return null
  const lines = text.trim().split(/\r?\n/)
  if (lines.length !== 4) return null
  const out = {}
  for (const line of lines) {
    const m = /^(docs_only|backend|frontend|mods)=(true|false)$/.exec(line)
    if (!m || m[1] in out) return null
    out[m[1]] = m[2] === 'true'
  }
  return out
}

// The full backend suite runs unless change_scope succeeded and said backend=false.
function fullSuite(scope) {
  return !(scope && scope.exit_code === 0 && (parseScope(scope.output) || {}).backend === false)
}

// WF-FOCUSED-LOCAL (owner option M): step 3 of the Haiku test prompt. backend=false keeps SKIPPED-SCOPE; anything else (backend=true,
// or scope failed/malformed) runs the focused set locally and leaves the full suite to CI Backend Tests, which Verify must see SUCCESS.
function fullSuiteStep(full, s) {
  if (!full) {
    return `Full backend suite: SKIPPED-SCOPE (change_scope: backend=false; ${s && s.docs_only ? 'docs_only=true: no tracked file under src/, scripts/, .github/, .claude/mods/ names these paths; CI skips Backend Tests by design (SPEEDUP-1-3)' : 'CI Backend Tests runs the full suite on this PR'}). Do not run it; list it as SKIPPED-SCOPE with that reason. It does not count against all_passed.`
  }
  return `Full backend suite: FULL-SUITE-CI (reason: CI Backend Tests runs the full suite on this PR (WF-FOCUSED-LOCAL)). Do not run tests/ in full here. Run the focused set instead, through the same pyslot prefix: every backend test file the diff adds or changes (\`git diff --name-only --no-renames origin/main...HEAD | grep -E '^src/backend/tests/.*[.]py$'\`, paths relative to src/backend), plus the plan acceptance commands (step 4), plus the collection (step 2: tests/ --collect-only -q | tail -1; the collected count is still required). ${s ? '' : 'The scope was unparseable (fail closed): the focused set still runs and the item is not done until CI Backend Tests on the PR head is green. '}List the full suite as FULL-SUITE-CI with that reason; it does not count against all_passed.`
}

// WF-FOCUSED-LOCAL: the Verify gate. CI Backend Tests on the PR head replaces the local full suite when backend=true (or scope unparseable).
function ciBackendRule(pr) {
  return `CI BACKEND GATE (WF-FOCUSED-LOCAL; applies when the scope printed backend=true, failed, or was malformed; not when it printed backend=false). After the push in step 4, the PR's "Backend Tests" check on the CURRENT head must be SUCCESS. Get the head: \`git rev-parse HEAD\` must equal \`gh pr view ${pr} --json headRefOid -q .headRefOid\`. Then poll \`gh pr checks ${pr} --json name,state\` in a bounded loop (sleep 60 between polls, give up after 90 minutes; one Bash call may run at most about 9 minutes, so run the poll as a foreground loop inside each call (e.g. \`timeout 540 bash -c 'until <check>; do sleep 60; done'\`) and repeat the call up to 10 times; never end your turn with a text-only "waiting" message, which ends the run; \`gh run view <id> --json conclusion,headSha\` on the run for that head is an equivalent source) until the "Backend Tests" state is no longer PENDING/QUEUED/IN_PROGRESS. Only SUCCESS passes. PENDING, QUEUED, IN_PROGRESS, SKIPPED, a missing check, a check on an older SHA, or a timeout are never treated as passed. If it is FAILURE (or anything not SUCCESS after the wait), return FAILED: keep draft, comment the failing check output on the PR, retitle "[blocked:claude] <ID> <keep the current slug>" (RUNBOOK §8). Paste the poll command and its final output.`
}

// Fast-lane eligibility (Design section 3). `safety` tells the caller to keep the security lens.
function fastLane(row) {
  const SAFETY_RE = /(redaction|interpret_safety|faithfulness|verifier_agent|auth|encrypt|security|export|external_runner|audit|logging|session_log|migrations\/|^\.github\/|^scripts\/|^\.claude\/|owner-decisions|(^|\/)(CLAUDE|AGENT)\.md$)/i
  const KIND_RE = /OWNER|HARNESS|RSI|safety|privacy|audit|security|ask-first/i
  if (!row || typeof row !== 'object') return { ok: false, why: 'no row', safety: true }
  const files = (Array.isArray(row.files) ? row.files : [])
    .map((f) => String(f).replace(/`/g, '').trim())
    .filter((f) => f !== '' && !/^slots?\b/i.test(f))
    .map((f) => f.replace(/^be\//, 'src/backend/').replace(/^fe\//, 'src/frontend/src/'))
  const safety = files.some((f) => SAFETY_RE.test(f))
  if (!/^\s*\d+(\.\d+)?\s*$/.test(String(row.est_h == null ? '' : row.est_h)) || Number(row.est_h) > 0.5) {
    return { ok: false, why: `est h "${row.est_h}" is not a plain number of 0.5 or less`, safety }
  }
  if (files.length < 1 || files.length > 2) return { ok: false, why: `${files.length} files (need 1 or 2)`, safety }
  if (!/^(—|-|none)?$/i.test(String(row.ask_first == null ? '' : row.ask_first).trim())) return { ok: false, why: 'ask-first is set', safety }
  if (row.architectural !== false) return { ok: false, why: 'architectural', safety }
  if (row.security_sensitive !== false) return { ok: false, why: 'security-sensitive', safety }
  if (KIND_RE.test(String(row.kind || ''))) return { ok: false, why: `kind "${row.kind}"`, safety }
  if (safety) return { ok: false, why: 'a file matches the safety list', safety }
  return { ok: true, why: 'eligible', safety }
}

// ORCH-BUILD-ITEM-V2 pure helpers (self-contained, same rule as above; test_build_item_v2.py extracts them by name).

// RUNBOOK §3 worktree shape: absolute, no "..", last segment hc-<id> or hc-<id>-<suffix>.
function worktreeOk(wt, id) {
  const s = typeof wt === 'string' ? wt : ''
  const prefix = `hc-${String(id).toLowerCase()}`
  const base = s.replace(/\/+$/, '').split('/').pop()
  return /^\/[A-Za-z0-9_\/. -]+$/.test(s) && !s.includes('..') && (base === prefix || base.startsWith(prefix + '-'))
}

// '' when args.pack has the EXPLORE_SCHEMA row shape, else why not. found=false is a refusal (refusalOf), not a shape error.
function packError(pack) {
  if (!pack || typeof pack !== 'object' || Array.isArray(pack)) return 'must be an object shaped like the Explore result (found, repo_root, kind, runtime, files, spec_paths, acceptance_commands, architectural, security_sensitive)'
  const isStr = (v) => typeof v === 'string'
  const strList = (v) => Array.isArray(v) && v.every(isStr)
  if (typeof pack.found !== 'boolean') return 'found must be true or false'
  if (!isStr(pack.repo_root) || !/^\/[A-Za-z0-9_\/. -]+$/.test(pack.repo_root) || pack.repo_root.includes('..')) return 'repo_root must be an absolute path'
  for (const k of ['kind', 'runtime']) if (!isStr(pack[k])) return `${k} must be a string`
  for (const k of ['files', 'spec_paths', 'acceptance_commands']) if (!strList(pack[k])) return `${k} must be an array of strings`
  if (pack.contracts != null && !strList(pack.contracts)) return 'contracts must be an array of strings'
  for (const k of ['architectural', 'security_sensitive']) if (typeof pack[k] !== 'boolean') return `${k} must be true or false`
  for (const k of ['depends_on', 'gates', 'ask_first', 'est_h', 'notes']) if (pack[k] != null && !isStr(pack[k])) return `${k} must be a string`
  return ''
}

// True when the pack is ask-first, safety or gated, so Task 0 stays on Opus. Anything unclear fails closed to Opus.
// The kind pattern is fastLane's KIND_RE (a safety-ish kind keeps Opus even when the files look harmless); a Codex runtime and any owner gate (anything but none / a bare merge-only) keep Opus too, because Task 0 check 3 must never infer an approval.
function packNeedsOpus(pack) {
  if (!pack || typeof pack !== 'object') return true
  if (!/^(—|-|none)?$/i.test(String(pack.ask_first == null ? '' : pack.ask_first).trim())) return true
  // merge-only counts only when bare (plus an optional plain parenthetical): a cell that carries an owner answer, a bold gate name, a quote or approval wording names a gate.
  const gates = String(pack.gates == null ? '' : pack.gates).trim()
  const bareMergeOnly = /^merge-only(\s*\([^()"'\u201c\u201d*]*\))?$/i.test(gates) && !/owner|answer|approv/i.test(gates)
  if (!/^(—|-|none)?$/i.test(gates) && !bareMergeOnly) return true
  if (/OWNER|HARNESS|RSI|safety|privacy|audit|security|ask-first/i.test(String(pack.kind || '')) || /codex/i.test(String(pack.runtime || ''))) return true
  return pack.security_sensitive !== false || pack.architectural !== false || fastLane(pack).safety
}

// '' when args.resume is {worktree, head_sha, ruling} for this item and args.resume_pr is set, else why not.
function resumeError(resume, resumePr, id) {
  if (!resume || typeof resume !== 'object' || Array.isArray(resume)) return 'must be an object {worktree, head_sha, ruling}'
  if (!resumePr) return 'needs args.resume_pr (the PR number of the item\'s own stopped draft)'
  if (!worktreeOk(resume.worktree, id)) return `worktree must be an absolute path ending in hc-${String(id).toLowerCase()} (or hc-${String(id).toLowerCase()}-<suffix>); got ${JSON.stringify(resume.worktree)}`
  if (typeof resume.head_sha !== 'string' || !/^[0-9a-f]{7,40}$/.test(resume.head_sha)) return `head_sha must be 7 to 40 lower-case hex characters; got ${JSON.stringify(resume.head_sha)}`
  if (typeof resume.ruling !== 'string' || resume.ruling.trim() === '') return 'ruling must be a non-empty string'
  return ''
}

// '' when the resume check found PR, worktree, branch, cleanliness and HEAD exactly as args.resume says, else the first mismatch. Fails closed.
function resumeMismatch(chk, resume, resumePr) {
  if (!chk || typeof chk !== 'object') return 'the resume check returned nothing'
  if (chk.pr_number !== resumePr) return `the check returned PR #${chk.pr_number}, expected #${resumePr}`
  const trim = (p) => String(p == null ? '' : p).replace(/\/+$/, '')
  if (trim(chk.worktree) !== trim(resume.worktree)) return `the check reported worktree ${JSON.stringify(chk.worktree)}, args.resume.worktree is ${JSON.stringify(resume.worktree)}`
  if (chk.on_branch !== true) return `worktree ${resume.worktree} is not on the PR branch (on_branch=${JSON.stringify(chk.on_branch)}); nothing was reset`
  if (chk.clean !== true) return `worktree ${resume.worktree} is not clean (clean=${JSON.stringify(chk.clean)}); nothing was reset`
  const head = typeof chk.head_sha === 'string' ? chk.head_sha.trim() : ''
  if (!/^[0-9a-f]{40,64}$/.test(head)) return `the check did not return a full git rev-parse HEAD (got ${JSON.stringify(chk.head_sha)})`
  if (!head.startsWith(resume.head_sha)) return `git rev-parse HEAD is ${head}, args.resume.head_sha is ${resume.head_sha}; nothing was reset`
  return ''
}

// A patch id as `git patch-id --verbatim` prints it (lower-case hex), or '' for anything else, so a blank or odd value never matches.
function cleanPatchId(x) {
  const s = typeof x === 'string' ? x.trim() : ''
  return /^[0-9a-f]{40,64}$/.test(s) ? s : ''
}

// The earlier review of a lens ({patch_id, review}) when it can be reused for patchId: same non-blank patch id and a PASS. Else null (fail closed).
// A REVISE is never reused: the implementer may have answered the finding without changing the patch, and the reviewer must see that answer.
function reusableVerdict(prior, patchId) {
  const now = cleanPatchId(patchId)
  if (!now || !prior || cleanPatchId(prior.patch_id) !== now) return null
  const r = prior.review
  return r && r.verdict === 'PASS' ? r : null
}

const EXPLORE_SCHEMA = {
  type: 'object',
  properties: {
    found: { type: 'boolean' },
    repo_root: { type: 'string' },
    kind: { type: 'string' },
    runtime: { type: 'string' },
    depends_on: { type: 'string' },
    gates: { type: 'string' },
    ask_first: { type: 'string' },
    est_h: { type: 'string', description: 'the row\'s est h cell, verbatim' },
    files: { type: 'array', items: { type: 'string' } },
    spec_paths: { type: 'array', items: { type: 'string' } },
    acceptance_commands: { type: 'array', items: { type: 'string' } },
    contracts: { type: 'array', items: { type: 'string' } },
    architectural: { type: 'boolean' },
    security_sensitive: { type: 'boolean' },
    notes: { type: 'string' },
  },
  required: ['found', 'repo_root', 'kind', 'runtime', 'files', 'spec_paths', 'acceptance_commands', 'architectural', 'security_sensitive'],
}

const PLANCHECK_SCHEMA = {
  type: 'object',
  properties: {
    go: { type: 'boolean' },
    stop_reasons: { type: 'array', items: { type: 'string' } },
    worktree: { type: 'string' },
    branch: { type: 'string' },
    pr_number: { type: 'integer' },
    resume_verified: { type: 'boolean', description: 'resume only: true once PR identity checks passed and this run retitled it' },
    start_count: { type: 'string' },
    skipped_tasks: { type: 'array', items: { type: 'string' } },
    gates_quoted: { type: 'array', items: { type: 'string' } },
    brief: { type: 'string' },
    row: { type: 'object', description: 'fast lane only: the queue row, read by Task 0 in place of the Explore stage', properties: EXPLORE_SCHEMA.properties, required: EXPLORE_SCHEMA.required },
  },
  required: ['go', 'stop_reasons', 'gates_quoted', 'skipped_tasks'],
}

const IMPL_SCHEMA = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['done', 'stopped', 'measure'] },
    stop_reason: { type: 'string' },
    measure_commands: { type: 'array', items: { type: 'string' } },
    commits: { type: 'array', items: { type: 'string' } },
    files_changed: { type: 'array', items: { type: 'string' } },
    red_green_output: { type: 'string' },
    report: { type: 'string' },
  },
  required: ['status', 'files_changed', 'commits', 'red_green_output', 'report'],
}

const TEST_SCHEMA = {
  type: 'object',
  properties: {
    all_passed: { type: 'boolean' },
    collected_line: { type: 'string' },
    patch_id: { type: 'string', description: 'first field of `git diff origin/main...HEAD | git patch-id --verbatim` (whitespace-sensitive: the other modes give two diffs that differ only in indentation the same id); empty when it could not be computed' },
    runs: { type: 'array', items: { type: 'object', properties: {
      command: { type: 'string' }, exit_code: { type: 'integer' }, output_tail: { type: 'string' },
    }, required: ['command', 'exit_code', 'output_tail'] } },
    failures: { type: 'array', items: { type: 'string' } },
  },
  required: ['all_passed', 'runs', 'failures'],
}

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['PASS', 'REVISE'] },
    findings: { type: 'array', items: { type: 'string' } },
  },
  required: ['verdict', 'findings'],
}

// ---------------------------------------------------------------------------
// Steps 2-7 of reading a queue row: the Explore stage (Haiku) runs them; under fast, Task 0 (Opus) runs them instead.
const ROW_READ = `2. Read its row with \`cd <repo_root> && python3 scripts/queue_cli.py get ${ID} --ref origin/main --json\` (the literal command, with <repo_root> the absolute repo path: your cwd resets between calls); it reads origin/main, never the working-tree copy (a stale checkout misses new rows; handoff 2026-10-20 §4). found=false ONLY when stderr says "no such row". Any other non-zero exit (usage error, "cannot read ref", "ambiguous", a missing script) is not not-found: report its stderr verbatim. An id can appear twice (done early, READY later): the command returns the single row that is not done, and the JSON \`duplicates\` list (file:line, status) names the others; read the row's cells, never a duplicate's. If it says "ambiguous" there is no single open row: report every hit it lists.
3. From the row, copy kind, runtime, depends_on, owner gates, ask-first, est_h (the est h cell, verbatim), and the full file list (expand be/ = src/backend/, fe/ = src/frontend/src/). Map cells by that table's own header row (most read \`| id | lane | kind | depends_on | owner gates | ask-first | files | est h | runtime | status |\`; the owner-work table has fewer columns): runtime is the verbatim text of the runtime cell (e.g. "claude (+ Codex security review)"), never a tech stack you infer from the plan.
4. Read the lane-doc section for ${ID} (docs/plans/2026-10-15-build-program/lane-*.md) and the plan file it names. spec_paths = those paths with section anchors or line ranges.
5. acceptance_commands = the plan's measured acceptance commands, verbatim.
6. contracts = the I-n rows in contracts.md §a where ${ID} is provider or consumer.
7. architectural = true if docs/agentic/orchestration.md §5 lists the item's phase or the row says "+ Codex". security_sensitive = true if the files touch redaction, auth, encryption, export, logging or the external runner.`

phase('Explore')
// pack: the pack is the spec. fast: Explore is skipped; spec comes from Task 0 (plan.row) after the claim, and the refusals below are re-applied then.
let spec = PACK ? PACK : SPEC_FROM_PLAN ? null : await agent(
  `Read-only. Find build-program queue item ${ID}.
1. Run \`git rev-parse --show-toplevel\` from your cwd; that is repo_root. Run \`git -C <repo_root> fetch origin\`.
${ROW_READ}
Do not edit anything.
${STYLE}`,
  { label: `explore ${ID}`, phase: 'Explore', model: 'haiku', effort: 'xhigh', schema: EXPLORE_SCHEMA },
)
// Why a row must not be built here ('' = fine). Applied to the Explore result, or under fast to Task 0's plan.row.
const refusalOf = (sp) => {
  if (!sp || !sp.found) return `not found in ${QUEUE}`
  if (!Array.isArray(sp.files) || !Array.isArray(sp.spec_paths) || !Array.isArray(sp.acceptance_commands)) return 'the queue row came back without files, spec_paths or acceptance_commands'
  const runtime = (sp.runtime || '').toLowerCase()
  const kind = (sp.kind || '').toUpperCase()
  // Only a literal "(model machine)" runtime is owner work (B-4, B-7, B-9); a row that names model-machine *tasks* is built here with those tasks skipped.
  if (/\(model machine\)/.test(runtime) || (runtime.includes('model machine') && !runtime.startsWith('claude')) || kind.startsWith('OWNER')) {
    return `${sp.kind} / ${sp.runtime} is owner or model-machine work (${RUNBOOK} §9 rule 8)`
  }
  if (!(runtime.startsWith('claude') || runtime.startsWith('any'))) {
    return `runtime is "${sp.runtime}"; Claude Code takes only claude/any rows unless L0 edits the queue row (${RUNBOOK} §1 rule 1)`
  }
  return ''
}
const isNoSlot = (sp) => { const k = (sp.kind || '').toUpperCase(); return k.startsWith('DOCS') || k.includes('NO SLOT') }
if (!SPEC_FROM_PLAN) {
  const refusal = refusalOf(spec)
  if (refusal) return `STOPPED ${ID}: ${refusal}`
}
// Explore never ran for a pack, so keep the security lens whenever the safety list says so (same as the fast lane).
if (PACK && fastLane(PACK).safety) spec = { ...spec, security_sensitive: true }
// Task 0 stays on Opus for every row that is not a plain pack; a plain pack's checks and claim are non-coding work (CLAUDE.md model routing).
const TASK0_OPUS = !PACK || packNeedsOpus(PACK)
// null only under fast, before Task 0 has read the row: the prompt then says "if NOSLOT" and Task 0 decides.
let noSlot = spec ? isNoSlot(spec) : null
const byNoSlot = (yes, no) => (noSlot === null ? `(if the row's kind starts with DOCS or contains NO SLOT: ${yes || 'nothing'}; otherwise: ${no || 'nothing'})` : (noSlot ? yes : no))
const specText = spec ? JSON.stringify(spec, null, 2) : ''
const L0_NOTE = args && typeof args.l0_note === 'string' ? args.l0_note.slice(0, 2000) : ''
// After Task 0 every agent sees the note too (Verify needs environment rulings such as a Codex substitute).
const STYLE_TASK0 = STYLE
if (L0_NOTE) STYLE = `${STYLE}\nL0 note (binding; verify the evidence it points to): ${L0_NOTE}`

// The RESUME identity checks (a)-(e) and the worktree rule, shared by Task 0 (resume_pr) and the short resume check (args.resume).
const resumeIdentity = () => `RESUME, do not claim anew. PR #${RESUME_PR} must be this item's own stopped draft. Identity checks (any failure: go=false, resume_verified=false, change nothing): head branch matches ^[a-z]+/${ID.toLowerCase()}- (for G-C5, never g-c5-plan-); not merged; title starts with "[blocked:claude]", or "[escalated:claude]" with an "L0 ruling:" comment posted after the escalation comment, or it starts "[claim:claude" and the newest comment after the stop or escalation comment has a first line starting "L0 ruling: preflight retitle" (L0 retitled it because auto mode denied the retitle inside the subagent; then SKIP step (d) and its retitle, keep (a), (c) and (e), and still set resume_verified=true), or it is CLOSED with a "[claim:claude" / "[blocked:claude" title, or "[escalated:claude" plus an "L0 ruling:" comment after the escalation (L0 closed it, branch kept). Then: (a) RUNBOOK §3 lock check: no OTHER open PR matches the prefix, else go=false. (b) If CLOSED: retitle it "[blocked:claude] ${ID} <slug>" first, then gh pr reopen. (c) ${byNoSlot('No-slot row: skip the slot check.', 'RUNBOOK §3 slot check (11 or less); if it fails leave it "[blocked:claude]" (re-close it if you reopened it) and go=false.')} (d) Retitle to "[claim:claude${byNoSlot(':noslot', '')}] ${ID} <keep the current slug>" and set resume_verified=true, pr_number=${RESUME_PR}. (e) Race re-check per RUNBOOK §3 step 4: ${byNoSlot('lock only', 'if the slot count is now above 12 and this PR is the highest-numbered [claim:] PR, retitle it back to "[blocked:claude] …" and go=false')}.`
const resumeWorktree = () => `Worktree = ~/wt/hc-${ID.toLowerCase()}: reuse it only if it is on that branch and clean; if the path exists dirty or on another branch, go=false and never remove, reset or clean anything; if absent, git fetch origin and git worktree add "$WT" -B "$BR" origin/"$BR". Read the stop comment ("blocked: tell L0" / "escalation: owner") and every comment after it; a comment whose first line starts with "L0 ruling:" is binding. git log origin/main..HEAD shows what is already built.`
const RESUME_SCHEMA = {
  type: 'object',
  properties: {
    ...PLANCHECK_SCHEMA.properties,
    on_branch: { type: 'boolean', description: 'the worktree is on the PR head branch' },
    clean: { type: 'boolean', description: 'git status --porcelain printed nothing' },
    head_sha: { type: 'string', description: 'the full output of git rev-parse HEAD in the worktree' },
  },
  required: ['go', 'stop_reasons'],
}
// ORCH-BUILD-ITEM-V2: the one short Opus check before the builder when L0 resumes after a ruling. The script judges its facts (resumeMismatch).
const resumePrompt = () => `You are L1 (Opus) running the short resume check for build-program item ${ID} (ORCH-BUILD-ITEM-V2). L0 ruled on the item's stopped draft PR #${RESUME_PR} and passed args.resume; Explore and the full Task 0 do not run again. Follow ${RUNBOOK} §3 for the claim rules; repo_root = the output of \`git rev-parse --show-toplevel\` from your cwd. Do not edit product code.
${L0_NOTE ? `L0 note (binding; verify the evidence it points to): ${L0_NOTE}\n` : ''}${PACK ? '' : `0. Run \`git -C <repo_root> fetch origin\`, then read the row for ${ID}:
${ROW_READ}
   Return it as \`row\` (found, repo_root, kind, runtime, depends_on, gates, ask_first, est_h, files, spec_paths, acceptance_commands, contracts, architectural, security_sensitive). BEFORE you retitle or change anything, refuse: if no row has id ${ID}, or its runtime is a literal "(model machine)" (or mentions "model machine" without starting with "claude"), or its kind starts with OWNER, or its runtime does not start with "claude" or "any": go=false, say which in stop_reasons, change nothing.
`}1. ${resumeIdentity()}
2. Worktree and HEAD. The caller's worktree is ${RESUME.worktree} and the head it expects is ${RESUME.head_sha}. Only report facts here: a mismatch is not go=false, the script decides. Return worktree = ${RESUME.worktree} exactly as given, branch = the PR head branch (\`gh pr view ${RESUME_PR} --json headRefName\`), on_branch = true only if \`git -C "${RESUME.worktree}" branch --show-current\` prints that branch, clean = true only if \`git -C "${RESUME.worktree}" status --porcelain\` prints nothing, head_sha = the full output of \`git -C "${RESUME.worktree}" rev-parse HEAD\`. If the path is missing or is not a worktree: on_branch=false, clean=false, head_sha="". In that worktree never remove, reset or clean anything, and never checkout, pull, merge or rebase.
3. brief = a short L2 implementer brief for the work that is left: read the stop comment ("blocked: tell L0" / "escalation: owner") and every comment after it, and \`git log origin/main..HEAD\` for what is already built; list the plan tasks still to do (minus tasks already committed), the exact file list, ask-first files with the signed gate naming each allowed edit (or "none — do not edit"), contracts to honour, the RED-first rule and the commit plan. Do not paste the L0 ruling; the script appends it.
Return go, stop_reasons, worktree, branch, pr_number, resume_verified, on_branch, clean, head_sha, brief, gates_quoted, skipped_tasks${PACK ? '' : ', row'}.
${STYLE_TASK0}`

// ---------------------------------------------------------------------------
phase('Plan check')
const task0Prompt = () => `You are ${TASK0_OPUS ? 'L1 (Opus)' : 'the Task 0 checker (Haiku)'} for build-program item ${ID}. Follow ${RUNBOOK} exactly; ${FAST ? 'repo_root = the output of `git rev-parse --show-toplevel` from your cwd' : `repo_root = ${spec.repo_root}`}.
${L0_NOTE ? `L0 note (binding; verify the evidence it points to): ${L0_NOTE}\n` : ''}${FAST ? `FAST LANE (L0 passed fast=true): no Explore stage ran. You read the queue row yourself, step 0 below.

0. Run \`git -C <repo_root> fetch origin\`, then read the row for ${ID}:
${ROW_READ}
   Return it as \`row\` (found, repo_root, kind, runtime, depends_on, gates, ask_first, est_h, files, spec_paths, acceptance_commands, contracts, architectural, security_sensitive). BEFORE you claim or change anything, apply these refusals; if one applies: go=false, say which in stop_reasons, claim nothing, retitle nothing. (i) no row has id ${ID}; (ii) runtime is a literal "(model machine)", or mentions "model machine" without starting with "claude", or kind starts with OWNER (owner or model-machine work, ${RUNBOOK} §9 rule 8); (iii) runtime does not start with "claude" or "any" (case-insensitive). noSlot below means: kind (uppercased) starts with DOCS or contains NO SLOT.
` : PACK ? `Item spec (a ticket pack from L0; its queue row is already in it: take it as given, no queue lookup):
${specText}
` : `Item spec (from a Haiku explorer; verify it, it is a lead not a finding):
${specText}
`}
1. ${PACK ? "Read the spec paths yourself and check the pack's file list and gates against them." : `Read the spec paths yourself and check ${FAST ? "your row's" : "the explorer's"} file list and gates against the queue row.`}
${RESUME_PR ? `2. ${resumeIdentity()} ${resumeWorktree()}` : `2. Claim the item per RUNBOOK §3 with RT=claude${byNoSlot(' and NOSLOT=":noslot"', '')}. Pick TYPE and a short SLUG. Run the lock check and the slot check first. If either fails, do not claim: go=false.`}
3. Embedding bundle (gitignored, handoff 2026-10-20 §4): if "$WT/src/backend/models/embeddings/all-MiniLM-L6-v2" is absent, run \`mkdir -p "$WT/src/backend/models/embeddings" && cp -r ~/asclexis-models/embeddings/all-MiniLM-L6-v2 "$WT/src/backend/models/embeddings/"\`, or \`python scripts/download_models.py embedding\` from "$WT/src/backend". If neither works, continue: the 5 CLAUDE.md §4 baseline tests then fail as environmental, not as a Task 0 check. Then run RUNBOOK §4 Task 0 checks 1-7 in the ${RESUME_PR ? 'worktree' : 'new worktree'}. Quote each owner-decisions line you rely on, verbatim. Never infer an approval. A gate that is only "merge only" does not stop work; tasks the row marks blocked go to skipped_tasks.
4. If a check fails: post the command and output as a comment on your draft PR, keep it draft, go=false.
5. brief = an L2 implementer brief: worktree, branch, plan path + task list to execute (minus skipped tasks${RESUME_PR ? ', minus tasks already committed on the branch, plus the stop reason and any L0 ruling' : ''}), exact file list, ask-first files with the signed gate naming each allowed edit (or "none — do not edit"), contracts to honour, RED-first rule, commit plan.
Do not edit product code yourself.
${STYLE_TASK0}`
// Two literal calls so each names its model on its label line (scripts/harness_drift_check.py).
const plan = RESUME
  ? await agent(resumePrompt(), { label: `resume-check ${ID}`, phase: 'Plan check', model: 'opus', effort: 'medium', schema: RESUME_SCHEMA })
  : TASK0_OPUS
    ? await agent(task0Prompt(), { label: `task0+claim ${ID}`, phase: 'Plan check', model: 'opus', effort: 'high', schema: PLANCHECK_SCHEMA })
    : await agent(task0Prompt(), { label: `task0+claim ${ID}`, phase: 'Plan check', model: 'haiku', effort: 'xhigh', schema: PLANCHECK_SCHEMA })
if (RESUME_PR && plan && plan.go && plan.pr_number !== RESUME_PR) {
  throw new Error(`${ID}: resume of PR #${RESUME_PR} returned PR #${plan.pr_number}; refusing to continue`)
}
if (RESUME_PR && plan && plan.go && plan.resume_verified !== true) {
  // Same PR but identity never confirmed: stop and report to L0; never retitle a PR whose identity was not checked.
  plan.go = false
  plan.stop_reasons = [...(plan.stop_reasons || []), `resume of PR #${RESUME_PR}: Task 0 returned go without resume_verified`]
}
// On resume, only a PR this run verified and retitled may be retitled back to blocked.
const ownsPr = plan && plan.pr_number && (!RESUME_PR || (plan.resume_verified && plan.pr_number === RESUME_PR))
if (!plan || !plan.go) {
  const why = `Task 0: ${(plan && plan.stop_reasons || ['plan-check agent returned nothing']).join('; ')}`
  if (ownsPr) {
    await agent(
      `Build-program item ${ID} failed Task 0 after claiming draft PR #${plan.pr_number}. Change nothing else: gh pr edit ${plan.pr_number} --title "[blocked:claude] ${ID} <keep the current slug>" (keep it draft). ${STYLE}`,
      { label: `block ${ID}`, phase: 'Plan check', model: 'opus', effort: 'low' },
    )
  }
  return `STOPPED ${ID} at ${why}${ownsPr ? ` (PR #${plan.pr_number}, retitled [blocked:claude])` : ''}`
}
log(`${ID}: claimed PR #${plan.pr_number} on ${plan.branch}`)
// plan.worktree and plan.branch go into shell commands below (one unquoted use predates this check):
// accept only the RUNBOOK §3 shapes, and on a mismatch release the slot before stopping.
const wtOk = worktreeOk(plan.worktree, ID)
const brOk = new RegExp(`^[a-z]+/${ID.toLowerCase().replace(/[^a-z0-9-]/g, '')}-[A-Za-z0-9._-]+$`).test(plan.branch || '')
if (!wtOk || !brOk) {
  await agent(
    `Build-program item ${ID}: Task 0 returned an unexpected worktree or branch shape after claiming draft PR #${plan.pr_number}. Change nothing else: gh pr edit ${plan.pr_number} --title "[blocked:claude] ${ID} <keep the current slug>" (keep it draft). ${STYLE}`,
    { label: `block ${ID}`, phase: 'Plan check', model: 'opus', effort: 'low' },
  )
  return `STOPPED ${ID}: unexpected worktree ${JSON.stringify(plan.worktree)} or branch ${JSON.stringify(plan.branch)} (PR #${plan.pr_number}, retitled [blocked:claude])`
}

const where = `worktree ${plan.worktree}, branch ${plan.branch}, draft PR #${plan.pr_number}`

// Any stop after the claim retitles the PR to [blocked:claude] so it stops holding a code slot (RUNBOOK §3 Release, §8).
// A retitle that auto mode refuses cannot be retried from here: surface the agent's `retitle: L0 → <title>` line to L0.
const retitleAsk = (out) => { const m = typeof out === 'string' ? /^.*retitle: L0 → .*$/m.exec(out) : null; return m ? `\n${m[0].trim()}` : '' }
const block = async (why) => {
  const out = await agent(
    `Build-program item ${ID} stopped: ${where}. Change nothing else.
1. gh pr edit ${plan.pr_number} --title "[blocked:claude] ${ID} <keep the current slug>" (keep it draft). If gh pr edit (and the gh api fallback, if you try it) is refused by the permission system, do not retry another way: write the line "retitle: L0 → <the exact title you would have set>" in your result, and L0 retitles from the main session.
2. gh pr comment ${plan.pr_number} --body-file <tmpfile under /tmp/claude-1000> with heading "blocked: tell L0" and this reason verbatim:
${why}
${STYLE}`,
    { label: `block ${ID}`, phase: 'Review', model: 'opus', effort: 'low' },
  )
  return `STOPPED ${ID} (PR #${plan.pr_number}, retitled [blocked:claude]): ${why}${retitleAsk(out)}`
}

// ORCH-BUILD-ITEM-V2 resume: the short check must have found the worktree where L0 said it was (path, PR branch, clean, HEAD). Any mismatch stops
// through block(); nothing is reset. Then the builder's brief is the check's brief plus the ruling, verbatim.
if (RESUME) {
  const why = resumeMismatch(plan, RESUME, RESUME_PR)
  if (why) return await block(`resume check: ${why}`)
  plan.brief = `${plan.brief || 'The resume check wrote no brief: read the PR stop comment, every comment after it and git log origin/main..HEAD, then continue the plan.'}\n\nRESUME after an L0 ruling (ORCH-BUILD-ITEM-V2): the worktree is clean on the PR branch at HEAD ${plan.head_sha}. Do not redo committed work.\nL0 ruling (binding; verify the evidence it points to): ${RESUME.ruling}`
}

// Fast lane or resume without a pack: the agent read the row. Re-apply the refusals here (a refusal after the claim blocks the PR), then check eligibility.
if (SPEC_FROM_PLAN) {
  const refusal = refusalOf(plan.row)
  if (refusal) return await block(refusal)
  spec = plan.row
  noSlot = isNoSlot(spec)
  const lane = fastLane(spec)
  if (FAST) log(`${ID}: fast lane: ${lane.ok ? 'eligible' : `not eligible (${lane.why})`}`)
  // Explore never ran, so keep the security lens whenever the agent or the safety list says so.
  if (lane.safety) spec = { ...spec, security_sensitive: true }
}

// ---------------------------------------------------------------------------
const implementOnce = (findings, round, measured, prior) => agent(
  `You are the L2 implementer (Sonnet) for build-program item ${ID}: ${where}. Work only in that worktree.
Brief from L1:
${plan.brief}

${findings
    ? `Review round ${round}/${MAX_ROUNDS} returned REVISE. Findings:\n${findings.join('\n')}\nVerify each against the code before changing anything (receiving-code-review). Fix BLOCKER and MAJOR; push back with evidence on a finding that is wrong.`
    : 'Execute the brief test-first: write each new test, run it and capture RED output, then implement to GREEN.'}
${measured ? `CONTINUATION: you already worked on this and stopped to ask for measurements. Do not redo committed work; check git log origin/main..HEAD and continue from your last step.\nYour previous report:\n${prior.report}\nCommits so far: ${(prior.commits || []).join(', ') || 'none'}\nMeasurement output (Haiku runner, verbatim, oldest first):\n${measured}\n` : ''}Measurement steps: if the plan needs a full-suite run, a coverage run or another long measurement, do not run it. Return status=measure with measure_commands = pytest ARGUMENTS only, run from src/backend (e.g. "tests/ -q" or "tests/ --cov=modules --cov-report=term -q"; allowed: tests/ paths, -q -x -v --collect-only --tb= --durations= --cov=<pkg> --cov-report=term[-missing] -k/-m=<word>); anything else is rejected. A Haiku runner runs them and you are called again with the output.
Rules: never add an \`Asclexis-Correction:\` trailer to a commit (that trailer marks an L0 fix made after you report; AGENTIC-EVAL-SCORECARD); edit only the brief's files; stage explicit paths (never git add -A); commit as the plan lists; never edit an ask-first file unless the brief names its signed gate; never weaken a test, threshold or validation. You write the tests; you run ONLY the focused test files you touch (for RED/GREEN), always as ""$(git rev-parse --show-toplevel)/scripts/pyslot.sh" env HF_HUB_OFFLINE=1 <venv python> -m pytest <file>". A Haiku runner runs the full suite and acceptance; do not run it yourself. Push to ${plan.branch} when done. Review rounds, the Codex (or substitute) adversarial review, the PR body and after-the-change re-runs of the plan's acceptance commands are later workflow stages, not yours: once the brief's code and test tasks are committed, return status=done even if the brief lists those steps (#215 stop, 2026-10-20). A plan task that needs a baseline or before/after run of a non-pytest command (e.g. save both eval-gate outputs and diff them) is yours: if you cannot run it, return status=stopped, never done. List each vitest test you wrote as NOT RUN unless you ran it. If something blocks you, status=stopped with the reason; do not work around it.
${STYLE}`,
  { label: `implement ${ID}${round ? ` r${round}` : ''}${measured ? ' +measured' : ''}`, phase: 'Implement', model: 'sonnet', effort: 'high', schema: IMPL_SCHEMA },
)

// Defect #2 (handoff 2026-10-18): the implementer may not run the full suite, so plan measurement
// steps go to a Haiku runner and the output goes back to the implementer (at most MAX_ROUNDS times).
// Commands are built here, not by the model: pytest args only, each token from a fixed allowlist,
// run from the worktree's src/backend under pyslot, coverage data kept out of the tree.
const ARG_OK = [
  /^tests\/[A-Za-z0-9_\/.\-]*(::[A-Za-z0-9_\[\]\-]+)*$/,
  /^-(q|qq|x|v|rA)$/, /^--collect-only$/, /^--tb=(short|line|no|long)$/, /^--durations=\d{1,3}$/,
  /^--cov=[A-Za-z0-9_.]+$/, /^--cov-report=term(-missing)?$/, /^-[km]=?[A-Za-z0-9_]+$/,
]
const buildMeasureCmds = (asked) => (asked || []).map((c) => {
  const a = String(c).trim()
  const ok = !/[\r\n\t]/.test(a) && !a.includes('..') && a.split(/ +/).every((t) => ARG_OK.some((re) => re.test(t)))
  return ok
    ? { ok: true, cmd: `cd "${plan.worktree}/src/backend" && "${plan.worktree}/scripts/pyslot.sh" env HF_HUB_OFFLINE=1 COVERAGE_FILE=/tmp/claude-1000/cov-${ID.toLowerCase()} ~/venvs/asclexis-311/bin/python -m pytest -p no:cacheprovider ${a}` }
    : { ok: false, cmd: a }
})
const measure = (cmds, n) => agent(
  `Measurement runner ${n}/${MAX_ROUNDS} for build-program item ${ID}: ${where}. Read-only: never edit, create, commit or push any file. Run each command below exactly as written, nothing else:
${cmds.map((c) => `- ${c}`).join('\n')}
WAIT FOR EVERY COMMAND. A pytest or Playwright command can queue behind machine-wide slots for over an hour (a quiet-box run may hold them), so a long command runs in the background with its output in a file ending in EXIT=$? , and you keep checking until that line exists. Never return while a command you started is still running or still queued, never report exit_code -1, and never list a command as NOT RUN or not finished because slots are busy. If a command has not finished after 3 hours, stop waiting and put it in failures prefixed \"RUNNER-TIMEOUT:\". Return each command, its exit code and the last 30 lines of output verbatim.
${STYLE}`,
  { label: `measure ${ID} ${n}`, phase: 'Test', model: 'haiku', effort: 'medium', schema: TEST_SCHEMA },
)
const implement = async (findings, round) => {
  let r = await implementOnce(findings, round, null, null)
  const outputs = []
  for (let n = 1; r && r.status === 'measure' && n <= MAX_ROUNDS; n++) {
    const built = buildMeasureCmds(r.measure_commands)
    const rejected = built.filter((b) => !b.ok).map((b) => `REJECTED (not allow-listed pytest args): ${b.cmd}`)
    const ok = built.filter((b) => b.ok).map((b) => b.cmd)
    const m = ok.length ? await measure(ok, n) : null
    outputs.push(...rejected, m ? m.runs.map((x) => `$ ${x.command}\n(exit ${x.exit_code})\n${x.output_tail}`).join('\n\n') : (ok.length ? 'measurement runner returned nothing' : 'no runnable command'))
    r = await implementOnce(findings, round, outputs.join('\n\n'), r)
  }
  return r && r.status === 'measure' ? { ...r, status: 'stopped', stop_reason: `still asking for measurements after ${MAX_ROUNDS} runs` } : r
}

const vitestFiles = (files) => (files || []).filter((f) => /^src\/frontend\/.*\.test\.tsx?$/.test(f))

// HARNESS-SPEEDUP (owner SPEEDUP-1-3 #1): the full backend suite runs only when scripts/change_scope.py says the diff reaches the
// backend. A Haiku (medium) step runs the script; JS decides (parseScope/fullSuite fail closed). CI Backend Tests still runs the full suite
// on every PR that is not docs-only.
const SCOPE_SCHEMA = {
  type: 'object',
  properties: { exit_code: { type: 'integer' }, output: { type: 'string' } },
  required: ['exit_code', 'output'],
}
const scopeCmd = () => `git -C "${plan.worktree}" diff --name-only --no-renames origin/main...HEAD | python3 "${plan.worktree}/scripts/change_scope.py"`
const scopeOf = (round) => agent(
  `Scope runner for build-program item ${ID}, round ${round}: ${where}. Read-only: never edit, create, commit or push any file. Run exactly this one command, nothing else, and return its exit code and its complete output verbatim (output = stdout):
${scopeCmd()}
${STYLE}`,
  { label: `scope ${ID} r${round}`, phase: 'Test', model: 'haiku', effort: 'medium', schema: SCOPE_SCHEMA },
)
let lastScope = null

// Haiku runs tests only: it never writes or edits tests or code.
const runTests = async (round) => {
  const scope = await scopeOf(round)
  lastScope = scope
  const s = scope && scope.exit_code === 0 ? parseScope(scope.output) : null
  const full = fullSuite(scope)
  const frontend = !s || s.frontend
  const mods = !s || s.mods
  return agent(
  `Test runner for build-program item ${ID}, round ${round}: ${where}. Read-only: never edit, create, commit or push any file.
Run from ${plan.worktree}, every pytest through the ABSOLUTE pyslot path shown in step 1 (3 machine-wide pytest slots); a relative scripts/pyslot.sh does not exist under src/backend. Paste the exact command you ran:
1. Focused: the test files in this list, if any: ${JSON.stringify((impl && impl.files_changed || []).filter((f) => /tests?\//.test(f)))}; vitest (paths relative to src/frontend): ${JSON.stringify(vitestFiles(impl && impl.files_changed).map((f) => f.slice('src/frontend/'.length)))}.
   "$(git rev-parse --show-toplevel)/scripts/pyslot.sh" env HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest <files> -p no:cacheprovider -q   (cwd src/backend)
2. Collection: same prefix with tests/ --collect-only -q; copy the final line into collected_line.
3. ${fullSuiteStep(full, s)}
4. These plan acceptance commands, skipping any that build, install or edit (npm build, pip install, writes) AND any that belong to these tasks, which were deliberately not built this run (gated): ${(plan.skipped_tasks || []).join(', ') || 'none'}. List each skipped command with the reason SKIPPED-GATED; it does not count against all_passed: ${spec.acceptance_commands.join(' ;; ') || 'none listed'}.
5. python3 scripts/docs_lint.py (cwd worktree root).
${mods ? '6. Mods changed: from the worktree root run `claude plugin validate .claude/mods/asclexis-rsi` and `claude plugin test .claude/mods/asclexis-rsi`.\n' : ''}Patch id (ORCH-BUILD-ITEM-V2; the review stage skips a lens it already judged for the same patch): from the worktree root run \`git diff origin/main...HEAD | git patch-id --verbatim\` (exactly this mode and no other: the others ignore whitespace, so a Python indentation change would look identical) and return the first field of its output (40 hex characters) as patch_id. If it prints nothing or fails, return patch_id as an empty string; never guess or reuse an earlier one.
Scope (scripts/change_scope.py, run by the scope runner for this round): exit ${scope ? scope.exit_code : 'none'}; ${s ? JSON.stringify(s) : 'unparseable, so every suite runs'}.
Run every plan \`git diff [opts] origin/main -- <paths>\` check (including --stat and piped forms) as \`{ git diff [opts] origin/main...HEAD -- <paths>; git diff [opts] HEAD -- <paths>; }\`, any pipe after the braces, and keep that check's own pass rule: the two-dot form also shows changes merged to main after the branch point (#215 false PROTECTED-FILE stop, handoff 2026-10-20 §4).
${frontend
    ? 'Frontend vitest stalls under WSL on /mnt/c: there, record it as skipped with that reason, never retry. On any other path, run \`timeout 600 npx vitest run <the vitest files listed in step 1>\` from src/frontend, then \`timeout 600 npx tsc --noEmit\` from src/frontend, each under a 600 s cap. If a command hits the cap (exit 124), record it as SKIPPED-STALL with the elapsed time, never retry.'
    : 'Frontend: SKIPPED-SCOPE (change_scope: frontend=false); run no vitest and no tsc.'}
Without the fetched embedding bundle exactly these 5 tests fail as environmental (CLAUDE.md §4): \`test_embedding_bundle.py::test_hc_emb_002_fetched_model_loads_offline\` and, in \`test_rag_pipeline.py\`, \`test_api_rag_index_002\`, \`test_api_rag_index_002b\`, \`test_api_rag_index_002c\`, \`test_search_vectors_async_calculates_similarity\`. Only if \`src/backend/models/embeddings/all-MiniLM-L6-v2\` is absent in the worktree (check with ls and paste it), list each in failures prefixed "ENV:" and do not count them against all_passed; with the bundle present they count. Any other failure counts. Run python scripts that import backend code (e.g. legacy_eval_gate.py) with ~/venvs/asclexis-311/bin/python, not system python3.
WAIT FOR EVERY COMMAND. A pytest or Playwright command can queue behind machine-wide slots for over an hour (a quiet-box run may hold them), so a long command runs in the background with its output in a file ending in EXIT=$? , and you keep checking until that line exists. Never return while a command you started is still running or still queued, never report exit_code -1, and never list a command as NOT RUN or not finished because slots are busy. If a command has not finished after 3 hours, stop waiting and put it in failures prefixed \"RUNNER-TIMEOUT:\". Return each command, its exit code and the last 30 lines of output verbatim. failures = one line per failing test id or command.
${STYLE}`,
  { label: `test ${ID} r${round}`, phase: 'Test', model: 'haiku', effort: 'medium', schema: TEST_SCHEMA },
  )
}

phase('Implement')
let impl = await implement(null, 0)
if (!impl || impl.status !== 'done') {
  return await block(`implement: ${impl ? impl.stop_reason || impl.report : 'implementer returned nothing'}`)
}
phase('Test')
let tests = await runTests(0)
for (let fix = 1; tests && !tests.all_passed && fix <= MAX_ROUNDS; fix++) {
  log(`${ID}: tests failing (${tests.failures.length}); back to implementer, fix ${fix}/${MAX_ROUNDS}`)
  impl = await implement(tests.failures.map((f) => `[BLOCKER] test failure — ${f}`), fix)
  if (!impl || impl.status !== 'done') return await block(`fixing tests: ${impl ? impl.stop_reason || impl.report : 'implementer returned nothing'}`)
  tests = await runTests(fix)
}
if (!tests || !tests.all_passed) {
  return await block(`tests still failing after ${MAX_ROUNDS} fixes:\n${tests ? tests.failures.join('\n') : 'test runner returned nothing'}`)
}
const scopeEvidence = () => `$ ${scopeCmd()}\n(exit ${lastScope ? lastScope.exit_code : 'none'})\n${lastScope ? lastScope.output : 'scope runner returned nothing, so the full suite ran'}`
const testEvidence = () => scopeEvidence() + '\n\n' + tests.runs.map((r) => `$ ${r.command}\n(exit ${r.exit_code})\n${r.output_tail}`).join('\n\n')

// ---------------------------------------------------------------------------
const reviewPrompt = (round, lens) => `Review build-program item ${ID}, round ${round}/${MAX_ROUNDS}: ${where}. Read-only: never edit, commit or push.
Lens: ${lens}.
Spec: ${spec.spec_paths.join(', ')}; queue row in ${QUEUE}; contracts ${(spec.contracts || []).join(', ') || 'none'}.
Allowed files: ${spec.files.join(', ')}.
Implementer report:
${impl.report}
Test run (Haiku, verbatim):
${testEvidence()}
Diff: git -C "${plan.worktree}" diff origin/main...HEAD.
Check in order: (1) spec compliance and file list, (2) quality, (3) every mode in docs/agentic/recurring-failures.md: route tests via route_client, say what each new test would fail to notice. Flag any ask-first edit without a signed gate naming it, and any weakened test or threshold.
The PR title and body are written in the Verify stage AFTER review: never raise findings about them; list what the body must say under a "for the PR body" heading in your comment instead.
Return verdict PASS or REVISE and findings as "[BLOCKER|MAJOR|MINOR] file:line — issue — fix". Then post them as a PR comment headed "review round ${round}/${MAX_ROUNDS} (claude, opus ${lens})" with: gh pr comment ${plan.pr_number} --body-file <tmpfile under /tmp/claude-1000>.
${STYLE}`

phase('Review')
let passed = false
let lastFindings = []
// target: where the record goes ('the PR body' in Verify, 'the escalation comment' in the escalation, which changes nothing else).
const reuseLine = (target) => (reuseNotes.length ? `\nReview lens verdicts reused (ORCH-BUILD-ITEM-V2, same patch id, no new review comment): put a "Review lens verdicts reused" line in ${target} listing: ${reuseNotes.join('; ')}.` : '')
const lensVerdicts = {} // lens agentType -> { patch_id, review, round } from the latest run of that lens
const reuseNotes = [] // one line per reused PASS, for the PR body (a reviewer that did not run leaves no comment)
for (let round = 1; round <= MAX_ROUNDS; round++) {
  const lenses = [{ lens: 'spec + quality + recurring failures', agentType: 'code-reviewer' }]
  if (spec.security_sensitive) lenses.push({ lens: 'security: PHI leaks, redaction, auth, audit logging', agentType: 'security-reviewer' })
  // ORCH-BUILD-ITEM-V2: a lens that already PASSED this patch id (from the test runner, same head) is skipped and its verdict reused.
  const patchId = cleanPatchId(tests && tests.patch_id)
  const reused = lenses.map((l) => reusableVerdict(lensVerdicts[l.agentType], patchId))
  const todo = lenses.filter((l, i) => !reused[i])
  if (todo.length < lenses.length) log(`${ID}: round ${round} reuses ${lenses.length - todo.length} lens verdict(s) for patch ${patchId}`)
  lenses.forEach((l, i) => { if (reused[i]) reuseNotes.push(`${l.agentType}: PASS from round ${lensVerdicts[l.agentType].round} reused in round ${round}, patch id ${patchId}`) })
  const ran = (await parallel(todo.map((l) => () => agent(reviewPrompt(round, l.lens), {
    label: `review ${ID} r${round} ${l.agentType}`, phase: 'Review', model: 'opus', effort: 'high', agentType: 'general-purpose', schema: REVIEW_SCHEMA, // code-reviewer / security-reviewer types are not installed in every session (D-4 #138 stop, 2026-10-17); the lens text carries the role
  })))).filter(Boolean)
  if (ran.length !== todo.length) {
    return await block(`review round ${round}: a reviewer returned nothing; re-run review, do not treat as PASS`)
  }
  todo.forEach((l, i) => { lensVerdicts[l.agentType] = { patch_id: patchId, review: ran[i], round } })
  const reviews = [...reused.filter(Boolean), ...ran]
  lastFindings = reviews.flatMap((r) => r.findings)
  if (reviews.every((r) => r.verdict === 'PASS')) { passed = true; break }
  log(`${ID}: round ${round} REVISE, ${lastFindings.length} findings`)
  if (round === MAX_ROUNDS) break
  impl = await implement(lastFindings, round)
  if (!impl || impl.status !== 'done') {
    return await block(`fixing round ${round}: ${impl ? impl.stop_reason || impl.report : 'implementer returned nothing'}`)
  }
  tests = await runTests(round)
  if (!tests || !tests.all_passed) {
    return await block(`tests failing after review fix ${round}:\n${tests ? tests.failures.join('\n') : 'test runner returned nothing'}`)
  }
}

if (!passed) {
  const esc = await agent(
    `Escalate build-program item ${ID} per ${RUNBOOK} §8: ${where}.
1. gh pr edit ${plan.pr_number} --title "[escalated:claude] ${ID} <keep the current slug>" (keep it draft). If gh pr edit (and the gh api fallback, if you try it) is refused by the permission system, do not retry another way: write the line "retitle: L0 → <the exact title you would have set>" in your result, and L0 retitles from the main session.
2. gh pr comment ${plan.pr_number} with heading "escalation: owner", listing these open findings verbatim:
${lastFindings.join('\n')}${reuseLine('the same escalation comment')}
Change nothing else.
${STYLE}`,
    { label: `escalate ${ID}`, phase: 'Review', model: 'opus', effort: 'low' },
  )
  return `ESCALATED ${ID} after ${MAX_ROUNDS} REVISE rounds (PR #${plan.pr_number}). Open findings:\n${lastFindings.join('\n')}${retitleAsk(esc)}`
}

// ---------------------------------------------------------------------------
phase('Verify')
// CROSS-MODEL-REVIEW (owner XMR-Q): proof fields on every second-review finding, PROVEN / UNPROVEN labels, and one Sonnet breaker.
// The field line is the literal text RUNBOOK §10.4 (the variant section) carries too; HC-XMR-005 pins that they match.
const PROOF_FIELDS = 'Proof fields (literal labels): COMMAND | OBSERVED | REQUIRED'
const proofRule = `${PROOF_FIELDS}. COMMAND is the exact command, OBSERVED the output it printed, REQUIRED the output the spec requires.`
const xmrPytest = `"${plan.worktree}/scripts/pyslot.sh" env HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest -p no:cacheprovider`
const xmrScratch = (who) => `/tmp/claude-1000/${who}-${ID.toLowerCase()}`
const xmrFresh = (path, sha) => `git -C "${plan.worktree}" worktree remove --force ${path} 2>/dev/null; git -C "${plan.worktree}" worktree prune; git -C "${plan.worktree}" worktree add --detach ${path} ${sha}`
// XMR-Q1: where Codex is unavailable (CODEX-UNAVAIL) a Sonnet breaker writes failing repros in a scratch worktree and gives no verdict; Opus judges them in Verify.
const breakerPrompt = () => `Run \`command -v codex\` first. If it finds codex, return "skipped: codex available" and do nothing else.
Otherwise you are the breaker (Sonnet) for build-program item ${ID}: ${where}. Try to break the diff: git -C "${plan.worktree}" diff origin/main...HEAD. Spec: ${spec.spec_paths.join(', ')}; queue row in ${QUEUE}.
1. Make a scratch detached worktree of the item HEAD, clearing any leftover from a crashed run first: ${xmrFresh(xmrScratch('breaker'), '"$(git -C "' + plan.worktree + '" rev-parse HEAD)"')}. Work only there; note the sha with git -C ${xmrScratch('breaker')} rev-parse HEAD.
2. Write failing repro tests or scripts for what the diff gets wrong, against the spec and the recurring failure modes in docs/agentic/recurring-failures.md. A repro that passes proves nothing: drop it. Run every pytest through scripts/pyslot.sh (RUNBOOK §10), with cwd ${xmrScratch('breaker')}/src/backend: ${xmrPytest} <file>. Write each COMMAND relative to src/backend, with no scratch path in it, because Verify re-runs it in its own scratch worktree.
3. When done, remove the scratch worktree: git -C "${plan.worktree}" worktree remove --force ${xmrScratch('breaker')}.
Rules: give no verdict (no PASS or REVISE, no BLOCKER or MAJOR severity); Opus judges. Never edit ${plan.worktree}, never commit to the item branch ${plan.branch}, never push.
Return first the line "HEAD <the full sha you tested>", then one entry per repro, each with COMMAND, OBSERVED and REQUIRED (${proofRule}). Include each repro file's content inline, because the scratch worktree is removed: its COMMAND must run once that file is put in a clean checkout of the item HEAD. Return "no repro" if you found none.
${STYLE}`
const breakerReport = spec.architectural ? await agent(breakerPrompt(),
  { label: `breaker ${ID}`, phase: 'Verify', model: 'sonnet', effort: 'high' }) : null
const breakerBlock = spec.architectural
  ? `\nSonnet breaker output (XMR-Q1; a lead, not a finding; it gives no verdict and Opus gives every verdict):\n${breakerReport || 'the breaker returned nothing: run the adversarial review without its repros and say so in the PR body'}\n`
  : ''
const item3 = spec.architectural
  ? `Architectural item: run the Codex adversarial review (§10.2 codex-companion adversarial-review) from the worktree, or the substitute an owner row names when Codex is unavailable (CODEX-UNAVAIL: a separate Opus adversarial reviewer given the same §10.2 adversarial-review prompt, the adversarial variant in §10.4, not one written on the spot; spawn it with the Agent tool, pass it the breaker output below, and disclose it in the PR body). Put the proof-field line and the §10.4 adversarial variant in the codex-companion focus argument (or in the substitute's prompt). ${proofRule} The adversarial reviewer must give all three for each finding. Then re-run each finding's COMMAND yourself, never in ${plan.worktree}: in a scratch detached worktree at the tested sha (the breaker's first line "HEAD <sha>", or git rev-parse HEAD for a Codex or substitute finding; say in the PR comment if step 1 moved HEAD since). Make it with: ${xmrFresh(xmrScratch('verify'), '<sha>')}. Write the breaker's inline repro files into that scratch worktree, run each COMMAND from there (every pytest through ${xmrPytest} with cwd ${xmrScratch('verify')}/src/backend), then remove it (git worktree remove --force). Before the push in step 4, git -C "${plan.worktree}" status --porcelain must print nothing: if it prints anything, stop and report it, and never run git clean, checkout or reset. Commit the step-1 docs index regeneration before this check. Label the finding PROVEN (it printed the OBSERVED output and not the REQUIRED output) or UNPROVEN (anything else, including no command) in the PR comment. Nothing is dropped: an UNPROVEN finding stays in the comment. A BLOCKER, PROVEN or UNPROVEN, means: keep draft, comment it, retitle it "[blocked:claude] ${ID} <keep the current slug>", return BLOCKED.${breakerBlock}`
  : 'Not architectural: no Codex review.'
return await agent(
  `You are L1 (Opus) closing build-program item ${ID}: ${where}. Follow ${RUNBOOK} §6 and §7 exactly.
1. Merge origin/main into the worktree only if the PR has a real code conflict or code dependency (contracts.md §d step 4). Never edit the count slots or the docs/reviews/README.md table. Regenerate docs/INDEX.md and docs/_link_graph.json before the final push (python3 scripts/generate_docs_index.py && python3 scripts/docs_lint.py --link-graph; SLOT-RULE-2a) and resolve any index conflict by regenerating; on any other conflict stop and report.
2. The Haiku runner's final test output is below; judge it (a report is a lead, not a finding: re-run any single command whose output looks wrong, under the flock). Re-run the scope command yourself and paste it with its output: \`${scopeCmd()}\`. If it prints backend=true, fails, or does not print exactly the four lines docs_only, backend, frontend, mods, the Haiku evidence must hold the focused run (the diff's test files plus the acceptance commands, pytest pass summary) marked FULL-SUITE-CI, and the CI Backend Tests gate below must pass after the push; if the focused run is missing, return FAILED, keep draft and retitle it "[blocked:claude] ${ID} <keep the current slug>" (${RUNBOOK} §8). Run the §6 steps that are not test runs (greps, scope checks, docs lint) yourself and keep every command with its output; run plan \`git diff origin/main -- <paths>\` scope checks three-dot plus \`git diff HEAD\`, as the test runner does.\nHaiku test output:\n${testEvidence()}\nImplementer report:\n${impl && impl.report}\n   Paste the measured collected line and its delta into the PR body; list each test the report marks NOT RUN under a "Not run" heading in the PR body, each with its reason; never write the count slots (SLOT-RULE-2). If anything fails, stop: keep draft, comment the output on the PR, retitle it "[blocked:claude] ${ID} <keep the current slug>" (${RUNBOOK} §8), and return FAILED.
3. ${item3}
4. Push. Write the PR body with every §6 table section (gates quoted: ${(plan.gates_quoted || []).join(' | ') || 'none'}; skipped tasks: ${(plan.skipped_tasks || []).join(', ') || 'none'}; start count: ${plan.start_count || 'see Task 0'}; implementer claude sonnet; reviewer claude opus, final verdict PASS). Put a line \`Evidence head: <sha>\` on its own line, where <sha> is the output of \`git rev-parse HEAD\` in the worktree at the final push, so the pasted test counts can be checked against CI for that head (AGENTIC-EVAL-EVIDENCE); if you push again, re-stamp it. Use gh pr edit ${plan.pr_number} --body-file.${reuseLine('the PR body')}
4a. Correction trailer (AGENTIC-EVAL-SCORECARD, owner 2026-11-12): any fix commit YOU make after the implementer reported must end its message with one line \`Asclexis-Correction: <class>\` (one short token, e.g. path-assumption, stale-generated-index, duplicate-inflight-request), above the Co-Authored-By line. Commits the implementer made never carry it.
4b. ${ciBackendRule(plan.pr_number)}
5. Retitle to "<type>(<scope>): <summary> (${ID})" to release the slot. If gh pr edit (and the gh api fallback, if you try it) is refused by the permission system, do not retry another way: write the line "retitle: L0 → <the exact title you would have set>" in your result, and L0 retitles from the main session. Say the same for any other retitle above that is refused. Run gh pr ready ${plan.pr_number} only if the CI Backend Tests gate (4b) passed or did not apply, no merge-only gate is unanswered and the item is not a parked draft (contracts.md §b rule 2). Re-read the row's owner gates against owner-decisions yourself first; an empty gates list from Task 0 is not evidence that none apply.
6. If gh pr edit fails with the "Projects (classic) is being deprecated" GraphQL error, use gh api -X PATCH repos/{owner}/{repo}/pulls/${plan.pr_number} -f title=... -F body=@<file> instead.
7. Stop. Never merge, never push to main.
Return: first line PR URL + READY | DRAFT (why) | FAILED | BLOCKED; ${spec.architectural ? 'then the line "Findings: PROVEN <n>, UNPROVEN <n>"; then ' : 'then '}the final count line and the full test command output tail.
${STYLE}`,
  { label: `verify+PR ${ID}`, phase: 'Verify', model: 'opus', effort: 'high' },
)
