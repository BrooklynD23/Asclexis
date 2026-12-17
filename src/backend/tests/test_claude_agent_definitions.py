"""HC-AGENTS-001..013 — the checked-in Claude Code subagent definitions.
(HC-AGENTS-008, the drift gate, is in the suite by owner sign-off OG-3.)

Owner decisions D1 / D1-scope (docs/capstone-report/owner-decisions-2026-09-27.md):
author all five subagents named in docs/agentic/harness.md, un-ignore
.claude/agents/, commit them. Four are read-only scanners; the fifth,
windows-bootstrap-engineer, has Edit plus a declared write scope.

These tests pin the *declaration*. Claude Code enforces the `tools` allowlist
at runtime. It does not enforce `write_scope`: unknown frontmatter keys are
ignored. That bound holds through the agent's instructions and the
orchestrator's `git status --porcelain --untracked-files=all` review (docs/agentic/harness.md).

Owner answer AGENT-ROSTER-12 (2026-12-09, same record) amends D1: the roster
may grow to the twelve agents of the agent-architecture proposal, and
frontmatter may carry an `effort` key. Queue row ORCH-AGENTS-BUILD adds the six
build-side agents (HC-AGENTS-009..011); ORCH-AGENTS-REVIEW adds the other six
review-side agents and pins them in REVIEW_AGENTS (HC-AGENTS-012, 013). All
twelve have Bash, which nothing sandboxes: for them these tests pin the
declaration and the rules the body states, not a runtime bound.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
AGENTS_DIR = REPO_ROOT / ".claude" / "agents"

SCANNERS = (
    "docs-consistency-scanner",
    "dependency-policy-auditor",
    "agentic-roadmap-researcher",
    "verification-engineer",
)
IMPLEMENTER = "windows-bootstrap-engineer"
D1_AGENTS = SCANNERS + (IMPLEMENTER,)

# AGENT-ROSTER-12, build side (ORCH-AGENTS-BUILD): name -> (tools, model, effort).
# Routing is CLAUDE.md "Hard invariants": Sonnet implements at high; Haiku at
# medium runs tests only and never edits; Haiku at xhigh explores.
BUILD_AGENTS = {
    "row-builder": (["Bash", "Read", "Edit", "Write", "Grep", "Glob"], "sonnet", "high"),
    "pr-fixer": (["Bash", "Read", "Edit", "Grep", "Glob"], "sonnet", "high"),
    "licence-gate-fixer": (["Bash", "Read", "Edit", "Grep", "Glob"], "sonnet", "high"),
    "test-runner": (["Bash", "Read"], "haiku", "medium"),
    "repo-explorer": (["Bash", "Read", "Grep", "Glob"], "haiku", "xhigh"),
    "docs-clerk": (["Bash", "Read", "Edit", "Grep", "Glob"], "sonnet", "high"),
}
# Build-side agents that never change a file: no Edit or Write in their tools.
BUILD_NO_EDIT = ("test-runner", "repo-explorer")
# AGENT-ROSTER-12, review side (ORCH-AGENTS-REVIEW): name -> (tools, model, effort).
# The proposal's section 3 is not in the repo, so this roster follows CLAUDE.md
# model routing: Opus reviews and plans, Haiku at xhigh scans and triages.
# None edits a file: no Edit or Write, and the body says so (Bash is not sandboxed).
REVIEW_AGENTS = {
    "reviewer-safety": (["Bash", "Read", "Grep", "Glob"], "opus", "high"),
    "reviewer-code": (["Bash", "Read", "Grep", "Glob"], "opus", "high"),
    "reviewer-ui": (["Bash", "Read", "Grep", "Glob"], "opus", "high"),
    "pm-lane": (["Bash", "Read", "Grep", "Glob"], "opus", "high"),
    "pr-sweeper": (["Bash", "Read", "Grep", "Glob"], "haiku", "xhigh"),
    "flake-diagnostician": (["Bash", "Read", "Grep", "Glob"], "opus", "high"),
}
ALL_AGENTS = D1_AGENTS + tuple(BUILD_AGENTS) + tuple(REVIEW_AGENTS)


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    """Run git in the repo root. Fails (never skips) without git: a skip would
    read as a pass for a test whose whole job is to say what git will track."""
    if shutil.which("git") is None:
        pytest.fail("git is required: these tests check what git will track")
    return subprocess.run(
        ["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=False
    )


def test_hc_agents_001_agent_files_are_not_gitignored() -> None:
    """HC-AGENTS-001. `--no-index` matters: without it, check-ignore never
    reports a *tracked* path, so this would pass vacuously once committed.
    Exit 0 = ignored, 1 = not ignored, 128 = error."""
    still_ignored = [
        name
        for name in ALL_AGENTS
        if _git("check-ignore", "--no-index", "-q", f".claude/agents/{name}.md").returncode != 1
    ]
    assert still_ignored == [], f"still ignored by .gitignore: {still_ignored}"


def test_hc_agents_002_unignore_stays_narrow() -> None:
    """HC-AGENTS-002. Only .claude/agents/ (beside the existing .claude/skills/)
    is un-ignored, plus exactly one hook: owner HOOKS-COMMIT (2026-10-10)
    licenses .claude/settings.json and .claude/hooks/session_log.py and no
    other hook. Local settings and every other hook file stay ignored."""
    must_stay_ignored = [
        ".claude/settings.local.json",
        ".claude/hooks/pre_tool_use.sh",
        ".claude/hooks/other_hook.py",
        ".claude/logs/session-log.jsonl",
    ]
    exposed = [
        rel
        for rel in must_stay_ignored
        if _git("check-ignore", "--no-index", "-q", rel).returncode != 0
    ]
    assert exposed == [], f"un-ignore is too wide; now trackable: {exposed}"
    licensed = [".claude/settings.json", ".claude/hooks/session_log.py"]
    still_ignored = [
        rel for rel in licensed if _git("check-ignore", "--no-index", "-q", rel).returncode != 1
    ]
    assert still_ignored == [], f"licensed hook files still ignored: {still_ignored}"


READ_ONLY_TOOLS = {"Read", "Grep", "Glob"}
IMPLEMENTER_TOOLS = {"Read", "Grep", "Glob", "Edit"}
# Write-capable per the Claude Code sub-agents docs (Bash/PowerShell can run
# write operations). MultiEdit is listed defensively for older clients.
WRITE_CAPABLE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "Bash", "PowerShell"}
IMPLEMENTER_WRITE_SCOPE = ["dev.ps1", "dev.bat"]
ALLOWED_KEYS = {"name", "description", "tools", "model", "write_scope", "effort"}
MODELS = {"haiku", "sonnet", "opus"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
SCANNER_MODEL = "haiku"
IMPLEMENTER_MODEL = "sonnet"
SCANNER_LIMIT_LINE = "You cannot edit files, run commands, or access the network."
IMPLEMENTER_LIMIT_LINE = "You cannot create files, run commands, or access the network."
DISPATCH_LINE = "Run only in a fresh source-only git worktree."
ASK_FIRST_PATHS = (
    "src/backend/modules/interpret_safety.py",
    "src/backend/modules/redaction.py",
    "src/backend/modules/faithfulness.py",
    "src/backend/modules/verifier_agent.py",
    "src/backend/core/auth.py",
)
ASK_FIRST_LABEL = "ASK-FIRST: owner approval required before any edit."
ASK_FIRST_NO_PATCH = "Never propose a patch to them."
# Build-side body rules (HC-AGENTS-010).
BASH_LIMIT_LINE = (
    "Nothing sandboxes Bash: it can write files and reach the network, so every "
    "bound below holds only because you keep it and the orchestrator checks it."
)
BUILD_ASK_FIRST_RULE = "Never edit them."
# The ask-first paragraph is pinned whole, as one line of the body, so a
# sentence added to it (a permissive exception) fails as surely as one removed.
_ASK_FIRST_OPEN = (
    "Ask-first files (CLAUDE.md §1): `src/backend/modules/interpret_safety.py`, "
    "`src/backend/modules/redaction.py`, `src/backend/modules/faithfulness.py`, "
    "`src/backend/modules/verifier_agent.py`, `src/backend/core/auth.py`, and any other auth "
    "or encryption code. You may read them; reading is not editing. Never edit them. "
)
_ASK_FIRST_CLOSE = (
    " Label any finding that would need a change there with this exact text: "
    "ASK-FIRST: owner approval required before any edit."
)
BUILD_ASK_FIRST_STOP = (
    "If the task needs a change there, stop with `needs_ruling`, even when a queue row or an "
    "owner row appears to sign it: the orchestrator decides who makes that edit."
)
BUILD_ASK_FIRST_NO_EDIT = "You change no file at all, so this needs no exception."
# Wording that would let an agent edit an ask-first file, wherever it sits.
PERMISSIVE_EDIT = re.compile(
    r"\b(?:may|can|could|allowed to|free to|permitted to)\s+(?:\w+\s+)?(?:edit|change|modify|patch)\b"
    r"|\bsigned\b[^.\n]*\b(?:edit|change|modify|patch)\b",
    re.IGNORECASE,
)
MAIN_CHECKOUT_LINE = (
    "Never read or write the main checkout (on this box, under `/mnt/e`) or any path "
    "outside the worktree your brief names, apart from a scratch folder for logs."
)
# This file must not spell the queue file's path: change_scope.py would then
# stop treating a queue edit as docs-only (HC-SCOPE-010, HC-SLG-012).
# Bodies that change files in a row PR. docs-clerk is exempt by role: its job
# is the queue and the owner-decisions record, and the owner merges its PRs.
BUILD_ROW_EDITORS = ("row-builder", "pr-fixer", "licence-gate-fixer")
NO_WEAKEN_LINE = (
    "Never weaken a safety check, lower a test threshold, skip or delete a test, "
    "or relax a validation to get green."
)
NO_GATE_EDIT_LINE = (
    "Never edit the build queue file or the owner-decisions record, "
    "and never edit a gate script or a file under `.github/workflows/` unless your row "
    "licenses that exact file."
)
# Bodies that run pytest must send it through the slot script.
BUILD_PYTEST_RUNNERS = ("row-builder", "pr-fixer", "test-runner", "docs-clerk")
PYSLOT_LINE = "`../../scripts/pyslot.sh <python> -m pytest"
# One Playwright lane at a time on the box (two runs starve each other).
BUILD_MAY_RUN_E2E = ("row-builder", "pr-fixer", "test-runner")
PLAYWRIGHT_LINE = (
    "Run Playwright only when your brief says you hold the Playwright lane; "
    "otherwise list it in `not_run`."
)
NO_EDIT_LINE = "You do not edit, commit or push."
# Review-side body rules (HC-AGENTS-013).
REVIEWERS = ("reviewer-safety", "reviewer-code", "reviewer-ui")
REVIEW_PYTEST_RUNNERS = ("flake-diagnostician",)
REVIEW_EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
VERDICT_CONTRACT_LINE = (
    "Your first line is `VERDICT: PASS` or `VERDICT: REVISE`, then one "
    "`[BLOCKER|MAJOR|MINOR] file:line — issue — fix` line per finding."
)
NO_APPROVE_LINE = (
    "Never write a line that starts with `VERDICT: APPROVE`: that is the merge queue's "
    "verdict, and only the orchestrator posts it."
)
COMMENT_RULE_LINE = (
    "You post at most one PR comment, your review output, and only when your brief names the PR."
)
SWEEPER_LINE = (
    "You never comment on, retitle, label, close or merge a PR, and never release a claim: "
    "you report, the orchestrator acts."
)
PM_LINE = (
    "You do not dispatch agents and do not edit files: you return a plan and briefs "
    "for the orchestrator to run."
)
# Network bound of each reviewer's Bash sentence. The one PR comment is a network
# write, so the sentence names it as the only exception (review round 1, MAJOR).
_REVIEWER_COMMENT_EXCEPTION = (
    ", with one exception: the single PR comment below, posted through the REST API from a "
    "body file in your scratch folder (`gh api repos/{owner}/{repo}/issues/<n>/comments "
    "-F body=@<file>`)."
)
REVIEWER_BASH_LINES = {
    "reviewer-safety": "No command that writes, installs or reaches the network beyond "
    "`git fetch origin`" + _REVIEWER_COMMENT_EXCEPTION,
    "reviewer-code": "No command that writes, installs or reaches the network beyond "
    "`git fetch origin`" + _REVIEWER_COMMENT_EXCEPTION,
    "reviewer-ui": "No command that writes, installs, starts a server or reaches the network "
    "beyond `git fetch origin`" + _REVIEWER_COMMENT_EXCEPTION,
}
READ_ONLY_BASH_PREFIX = "Use Bash only to read"
SWEEPER_GET_LINE = "Never use `gh api` with a method other than GET."
GH_API_METHOD_LINE = (
    "Pass `-X GET` whenever you add -f or -F, because `gh api` switches to POST on its own "
    "once either is passed; never use --input."
)
# Reviewer lane bounds: a reviewer starts no suite and no Playwright beside the held lane.
REVIEWER_NO_RUN_LINES = {
    "reviewer-safety": "You run no test suite and no server.",
    "reviewer-code": "You run no test suite.",
    "reviewer-ui": "You run no Playwright and no vitest; the Playwright lane is held by "
    "whoever your brief names.",
}
WEAKENED_TEST_BLOCKER_LINE = (
    "Flag any weakened, skipped or loosened test, threshold or validation as a BLOCKER."
)
PM_BASH_LINE = "No command that writes, installs or reaches the network beyond that."
# Safety-lens anchors for reviewer-safety, beyond the ask-first paths 013 already pins.
SAFETY_LENS_ANCHORS = (
    "PHI leaks:",
    "`strict`",
    "`GET /export/csv`",
    "`ProfileDbSession`",
    "Audit logging on every route",
)
BUILD_SHARED_LINES = (
    "Lead with the result. Name every deviation and every check you skipped.",
    "A message with no tool call ends your run. Wait only with one foreground call of at most 270 s.",
    "You never merge, never run `gh pr ready`, and never ask the owner.",
)


def _split_frontmatter(path: Path) -> tuple[dict, str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        pytest.fail(f"{path.name}: line 1 must be exactly '---' (no BOM)")
    try:
        end = lines.index("---", 1)
    except ValueError:
        pytest.fail(f"{path.name}: frontmatter has no closing '---' line")
    meta = yaml.safe_load("\n".join(lines[1:end]))
    if not isinstance(meta, dict):
        pytest.fail(f"{path.name}: frontmatter is not a YAML mapping")
    return meta, "\n".join(lines[end + 1 :])


def _load(name: str) -> tuple[dict, str]:
    path = AGENTS_DIR / f"{name}.md"
    if not path.is_file():
        pytest.fail(f"missing {path.relative_to(REPO_ROOT).as_posix()}")
    return _split_frontmatter(path)


def _tools(meta: dict) -> list[str]:
    raw = meta.get("tools")
    if raw is None:
        return []
    items = raw if isinstance(raw, list) else str(raw).split(",")
    return [str(item).strip() for item in items if str(item).strip()]


def test_hc_agents_003_exactly_the_roster_agents_are_tracked() -> None:
    """HC-AGENTS-003. Exactly D1's five plus the twelve AGENT-ROSTER-12 agents
    (six build-side, six review-side), seventeen by name. No extra file (an
    unlisted agent, a README, an editor backup) and every file is in git's
    index — the drift check only sees disk."""
    roster_12 = tuple(BUILD_AGENTS) + tuple(REVIEW_AGENTS)
    assert len(set(roster_12)) == 12
    assert not set(roster_12) & set(D1_AGENTS)
    assert len(D1_AGENTS) == 5
    expected = sorted(f"{name}.md" for name in ALL_AGENTS)
    on_disk = sorted(p.name for p in AGENTS_DIR.iterdir()) if AGENTS_DIR.is_dir() else []
    assert on_disk == expected
    tracked = sorted(_git("ls-files", "--", ".claude/agents").stdout.split())
    assert tracked == [f".claude/agents/{name}" for name in expected]


def test_hc_agents_004_frontmatter_parses_with_required_fields() -> None:
    """HC-AGENTS-004. A missing `tools` field is the dangerous case: Claude
    Code then grants the subagent every tool, including Edit/Write/Bash."""
    problems: list[str] = []
    for name in ALL_AGENTS:
        meta, body = _load(name)
        if meta.get("name") != name:
            problems.append(f"{name}: name field is {meta.get('name')!r}")
        description = meta.get("description")
        if not isinstance(description, str) or not description.strip():
            problems.append(f"{name}: description missing or empty")
        if "tools" not in meta or not _tools(meta):
            problems.append(f"{name}: no tools field - Claude Code would grant every tool")
        if meta.get("model") not in MODELS:
            problems.append(f"{name}: model {meta.get('model')!r} not one of {sorted(MODELS)}")
        if "effort" in meta and meta["effort"] not in EFFORTS:
            problems.append(f"{name}: effort {meta['effort']!r} not one of {sorted(EFFORTS)}")
        extra = sorted(set(meta) - ALLOWED_KEYS)
        if extra:
            problems.append(f"{name}: keys outside the approved scope: {extra}")
        if not body.strip():
            problems.append(f"{name}: empty body")
    assert problems == []


def test_hc_agents_005_scanners_are_read_only() -> None:
    """HC-AGENTS-005 (handoff W-1 test 2). Exactly Read, Grep, Glob; no write
    tool; the cheap model harness.md promises; no write scope."""
    problems: list[str] = []
    for name in SCANNERS:
        meta, _body = _load(name)
        tools = set(_tools(meta))
        if tools != READ_ONLY_TOOLS:
            problems.append(f"{name}: tools {sorted(tools)} != {sorted(READ_ONLY_TOOLS)}")
        if tools & WRITE_CAPABLE_TOOLS:
            problems.append(f"{name}: write-capable tools {sorted(tools & WRITE_CAPABLE_TOOLS)}")
        if meta.get("model") != SCANNER_MODEL:
            problems.append(f"{name}: model {meta.get('model')!r} != {SCANNER_MODEL!r}")
        if "write_scope" in meta:
            problems.append(f"{name}: a read-only scanner declares write_scope")
    assert problems == []


def test_hc_agents_006_bootstrap_engineer_scope_is_declared_and_bounded() -> None:
    """HC-AGENTS-006. Pins the declaration only: Claude Code does not enforce
    write_scope. No Write/Bash/PowerShell/NotebookEdit, so it cannot create
    files or run commands; Edit alone is the only write path."""
    meta, body = _load(IMPLEMENTER)
    assert set(_tools(meta)) == IMPLEMENTER_TOOLS
    assert meta.get("model") == IMPLEMENTER_MODEL
    assert meta.get("write_scope") == IMPLEMENTER_WRITE_SCOPE
    for rel in IMPLEMENTER_WRITE_SCOPE:
        assert (REPO_ROOT / rel).is_file(), f"write_scope names a missing file: {rel}"
        assert f"`{rel}`" in body, f"body does not restate write_scope entry {rel}"


def test_hc_agents_007_body_states_its_real_tools() -> None:
    """HC-AGENTS-007. The body (the subagent's system prompt) must state the
    same tool list as the frontmatter, the matching limit sentence, the
    patient-data dispatch boundary, and the ask-first list with its label rule
    (CLAUDE.md §1: read allowed, no patches, findings labelled ASK-FIRST), so a
    body cannot describe a capability its tools do not grant or drop a rule."""
    problems: list[str] = []
    for name in D1_AGENTS:
        meta, body = _load(name)
        tools_line = f"Tools: {', '.join(_tools(meta))}."
        if tools_line not in body:
            problems.append(f"{name}: body lacks {tools_line!r}")
        limit = SCANNER_LIMIT_LINE if name in SCANNERS else IMPLEMENTER_LIMIT_LINE
        if limit not in body:
            problems.append(f"{name}: body lacks {limit!r}")
        if DISPATCH_LINE not in body:
            problems.append(f"{name}: body lacks {DISPATCH_LINE!r}")
        for rel in ASK_FIRST_PATHS:
            if f"`{rel}`" not in body:
                problems.append(f"{name}: ask-first list lacks {rel}")
            if not (REPO_ROOT / rel).is_file():
                problems.append(f"{name}: ask-first path missing on disk: {rel}")
        for rule in (ASK_FIRST_NO_PATCH, ASK_FIRST_LABEL):
            if rule not in body:
                problems.append(f"{name}: body lacks {rule!r}")
    assert problems == []


def _load_drift_check():
    script = REPO_ROOT / "scripts" / "harness_drift_check.py"
    spec = importlib.util.spec_from_file_location("harness_drift_check_agents", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_hc_agents_008_harness_docs_name_every_agent_and_have_no_drift(capsys) -> None:
    """HC-AGENTS-008 (handoff W-1 test 3; in the suite by owner sign-off OG-3).
    harness.md must name each agent by its full path: the drift check skips
    bare names, so only a full path makes it verify that each file exists.
    Then the drift check must pass on the real repo. It checks disk, not git:
    HC-AGENTS-003 is what proves the files are tracked."""
    harness = (REPO_ROOT / "docs" / "agentic" / "harness.md").read_text(encoding="utf-8")
    unnamed = [name for name in ALL_AGENTS if f"`.claude/agents/{name}.md`" not in harness]
    assert unnamed == [], f"harness.md does not name by full path: {unnamed}"
    exit_code = _load_drift_check().main(["--repo-root", str(REPO_ROOT)])
    assert exit_code == 0, capsys.readouterr().out


def test_hc_agents_009_build_agents_declare_tools_model_and_effort() -> None:
    """HC-AGENTS-009 (ORCH-AGENTS-BUILD, owner AGENT-ROSTER-12). Each build-side
    agent declares exactly its pinned tools, model and effort. The agents that
    never change a file have no Edit or Write; none declares write_scope (its
    bound is the row's licence, which the licence gate checks, not a fixed list);
    none can spawn agents."""
    problems: list[str] = []
    for name, (tools, model, effort) in BUILD_AGENTS.items():
        meta, _body = _load(name)
        if _tools(meta) != tools:
            problems.append(f"{name}: tools {_tools(meta)} != {tools}")
        if meta.get("model") != model:
            problems.append(f"{name}: model {meta.get('model')!r} != {model!r}")
        if meta.get("effort") != effort:
            problems.append(f"{name}: effort {meta.get('effort')!r} != {effort!r}")
        if "write_scope" in meta:
            problems.append(f"{name}: declares write_scope")
        if {"Agent", "Task", "SendMessage"} & set(_tools(meta)):
            problems.append(f"{name}: can spawn or message agents")
        if name in BUILD_NO_EDIT and {"Edit", "Write", "MultiEdit", "NotebookEdit"} & set(_tools(meta)):
            problems.append(f"{name}: a no-edit agent lists an edit tool")
    assert problems == []


def test_hc_agents_010_build_agent_bodies_state_their_rules() -> None:
    """HC-AGENTS-010. The body states the frontmatter's tool list, that Bash is
    not sandboxed, the patient-data dispatch boundary, the ask-first list with
    its never-edit rule and label, and the shared closing rules (no merge, no
    `gh pr ready`, bounded waits). The no-edit agents say so in words, because
    with Bash the tool list alone cannot. Also pinned (Opus review of PR #729):
    the whole ask-first paragraph with its `needs_ruling` stop and no permissive
    edit wording anywhere; the main-checkout line; for the row editors the
    never-weaken and gate/queue/owner-decisions lines; the slot script for every
    body that runs pytest; the one-Playwright-lane rule."""
    problems: list[str] = []
    for name in BUILD_AGENTS:
        meta, body = _load(name)
        required = [
            f"Tools: {', '.join(_tools(meta))}.",
            BASH_LIMIT_LINE,
            DISPATCH_LINE,
            BUILD_ASK_FIRST_RULE,
            ASK_FIRST_LABEL,
            *BUILD_SHARED_LINES,
        ]
        if name in BUILD_NO_EDIT:
            required.append(NO_EDIT_LINE)
        required.append(MAIN_CHECKOUT_LINE)
        if name in BUILD_ROW_EDITORS:
            required += [NO_WEAKEN_LINE, NO_GATE_EDIT_LINE]
        if name in BUILD_PYTEST_RUNNERS:
            required.append(PYSLOT_LINE)
        if name in BUILD_MAY_RUN_E2E:
            required.append(PLAYWRIGHT_LINE)
        middle = BUILD_ASK_FIRST_NO_EDIT if name in BUILD_NO_EDIT else BUILD_ASK_FIRST_STOP
        if _ASK_FIRST_OPEN + middle + _ASK_FIRST_CLOSE not in body.splitlines():
            problems.append(f"{name}: the ask-first paragraph is not exactly the pinned text")
        for hit in PERMISSIVE_EDIT.finditer(body):
            problems.append(f"{name}: permissive edit wording: {hit.group(0)!r}")
        for line in required:
            if line not in body:
                problems.append(f"{name}: body lacks {line!r}")
        for rel in ASK_FIRST_PATHS:
            if f"`{rel}`" not in body:
                problems.append(f"{name}: ask-first list lacks {rel}")
    assert problems == []


def test_hc_agents_011_build_agent_bodies_name_only_real_repo_paths() -> None:
    """HC-AGENTS-011. A body is a system prompt: a script it names must exist,
    or the agent is told to run something that is not there (recurring-failures
    mode 8). Checks every repo path under scripts/, docs/, src/, .claude/ or
    .github/ inside a backtick span, command examples included (the drift check
    skips those, and it does not read agent files at all)."""
    span = re.compile(r"`([^`]+)`")
    path = re.compile(r"(?<![\w.-])((?:scripts|docs|src|\.claude|\.github)/[\w./-]*)")
    problems: list[str] = []
    checked = 0
    agents = tuple(BUILD_AGENTS) + tuple(REVIEW_AGENTS)
    for name in agents:
        _meta, body = _load(name)
        for text in span.findall(body):
            for token in path.findall(text):
                checked += 1
                if not (REPO_ROOT / token.rstrip(".")).exists():
                    problems.append(f"{name}: names a path that does not exist: {token}")
    assert problems == []
    assert checked >= 3 * len(agents), "the path check matched too little to mean anything"


def test_hc_agents_012_review_agents_declare_tools_model_and_effort() -> None:
    """HC-AGENTS-012 (ORCH-AGENTS-REVIEW, owner AGENT-ROSTER-12). Each review-side
    agent declares exactly its pinned tools, model and effort. None has an edit
    tool, none can spawn or message an agent, none declares write_scope."""
    problems: list[str] = []
    for name, (tools, model, effort) in REVIEW_AGENTS.items():
        meta, _body = _load(name)
        if _tools(meta) != tools:
            problems.append(f"{name}: tools {_tools(meta)} != {tools}")
        if meta.get("model") != model:
            problems.append(f"{name}: model {meta.get('model')!r} != {model!r}")
        if meta.get("effort") != effort:
            problems.append(f"{name}: effort {meta.get('effort')!r} != {effort!r}")
        if "write_scope" in meta:
            problems.append(f"{name}: declares write_scope")
        if {"Agent", "Task", "SendMessage"} & set(_tools(meta)):
            problems.append(f"{name}: can spawn or message agents")
        if REVIEW_EDIT_TOOLS & set(_tools(meta)):
            problems.append(f"{name}: a review agent lists an edit tool")
    assert problems == []


def test_hc_agents_013_review_agent_bodies_state_their_rules() -> None:
    """HC-AGENTS-013. The review-side bodies state the frontmatter's tool list,
    that Bash is not sandboxed, the patient-data dispatch boundary, the whole
    no-edit ask-first paragraph with no permissive edit wording, the main-checkout
    line, the shared closing rules, and that they do not edit. Per role: the
    reviewers state the VERDICT output contract, never write `VERDICT: APPROVE`
    (the merge queue's verdict, posted only by the orchestrator) and post at most
    one PR comment; reviewer-code names the recurring-failures list and the HTTP
    route-test helper; pr-sweeper is report-only; pm-lane neither dispatches nor
    edits; flake-diagnostician keeps the Playwright-lane and never-weaken rules.
    Each reviewer's no-suite or no-Playwright sentence is pinned, and reviewer-code's
    weakened-test BLOCKER sentence.
    The read-only Bash bound is pinned for each body that has one: the reviewers'
    sentence names the single PR comment as its only network write, the sweeper
    and pm-lane say `-X GET` (gh api turns to POST once -f or -F is passed), and
    reviewer-safety keeps its lens anchors (PHI, `strict`, export, isolation, audit).
    Any body that mentions pytest must send it through the slot script."""
    problems: list[str] = []
    for name in REVIEW_AGENTS:
        meta, body = _load(name)
        required = [
            f"Tools: {', '.join(_tools(meta))}.",
            BASH_LIMIT_LINE,
            DISPATCH_LINE,
            ASK_FIRST_LABEL,
            NO_EDIT_LINE,
            MAIN_CHECKOUT_LINE,
            *BUILD_SHARED_LINES,
        ]
        if name != "flake-diagnostician":
            required.append(READ_ONLY_BASH_PREFIX)
        if name in REVIEWERS:
            required += [VERDICT_CONTRACT_LINE, NO_APPROVE_LINE, COMMENT_RULE_LINE]
            required.append(REVIEWER_BASH_LINES[name])
            required.append(REVIEWER_NO_RUN_LINES[name])
        if name == "reviewer-safety":
            required += SAFETY_LENS_ANCHORS
        if name == "pr-sweeper":
            required += [SWEEPER_LINE, SWEEPER_GET_LINE, GH_API_METHOD_LINE]
        if name == "pm-lane":
            required += [PM_LINE, PM_BASH_LINE, GH_API_METHOD_LINE]
        if name == "flake-diagnostician":
            required += [PLAYWRIGHT_LINE, NO_WEAKEN_LINE]
        if name == "reviewer-code":
            required += ["`docs/agentic/recurring-failures.md`", "tests/support/routes.py", "route_client",
                         WEAKENED_TEST_BLOCKER_LINE]
        if name in REVIEW_PYTEST_RUNNERS or "pytest" in body:
            required.append(PYSLOT_LINE)
        pinned = _ASK_FIRST_OPEN + BUILD_ASK_FIRST_NO_EDIT + _ASK_FIRST_CLOSE
        if pinned not in body.splitlines():
            problems.append(f"{name}: the ask-first paragraph is not exactly the pinned text")
        for hit in PERMISSIVE_EDIT.finditer(body):
            problems.append(f"{name}: permissive edit wording: {hit.group(0)!r}")
        for line in required:
            if line not in body:
                problems.append(f"{name}: body lacks {line!r}")
        for rel in ASK_FIRST_PATHS:
            if f"`{rel}`" not in body:
                problems.append(f"{name}: ask-first list lacks {rel}")
        if any(line.startswith("VERDICT: APPROVE") for line in body.splitlines()):
            problems.append(f"{name}: a body line starts with VERDICT: APPROVE")
    assert problems == []
