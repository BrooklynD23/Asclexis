"""HC-XMR-001..005: cross-model adversarial review in build-item.js (CROSS-MODEL-REVIEW, owner XMR-Q).

On an architectural row the Verify step runs an adversarial review (Codex, or the Opus substitute under CODEX-UNAVAIL).
This row adds proof fields (every finding carries the exact command, the output it observed and the output the spec
requires), PROVEN / UNPROVEN labels (an unproven BLOCKER still blocks, XMR-Q2) and one Sonnet breaker that writes
failing repros in a scratch worktree and gives no verdict (XMR-Q1).

The tests run build-item.js under node with a stubbed `agent`, reusing test_build_item_v2's runner, and read the prompt
text the script builds.

What this cannot see (recurring-failures mode 1): whether a model obeys a prompt. A pinned sentence shows the prompt says
"skip when codex is installed" or "give no verdict"; it does not show the Sonnet agent skips, removes its scratch
worktree, or holds back a verdict, nor that the Opus agent really re-runs each command or labels UNPROVEN honestly.
Whether the breaker runs only where Codex is missing is decided by the agent's `command -v codex`, not by the script.
The behavioural evidence is one dry run on a merged architectural PR diff, off the build path (plan acceptance 3).
"""

from __future__ import annotations

import re

import pytest

from tests.test_build_item_v2 import (
    REPO_ROOT,
    SRC,
    _call,
    _count,
    _labels,
    _pack,
    _resp,
    _run,
    needs_node,
)

RUNBOOK = (REPO_ROOT / "docs/plans/2026-10-15-build-program/RUNBOOK.md").read_text(encoding="utf-8")
ORCH = (REPO_ROOT / "docs/agentic/orchestration.md").read_text(encoding="utf-8")

BREAKER_OUT = "BREAKER-REPRO-7f3a: COMMAND: pytest x -q | OBSERVED: 1 passed | REQUIRED: 1 failed"
BREAKER = _resp(r"^breaker ", BREAKER_OUT)
FIELDS_RE = re.compile(r"Proof fields \(literal labels\): ([A-Z]+(?: \| [A-Z]+)*)")


def _arch(tmp_path):
    return _run(tmp_path, {"id": "E-1", "pack": _pack(architectural=True)}, breaker=BREAKER)


def _plain(tmp_path):
    return _run(tmp_path, {"id": "E-1", "pack": _pack(architectural=False)}, breaker=BREAKER)


# --------------------------------------------------------------------------- HC-XMR-001


@needs_node
def test_hc_xmr_001_architectural_row_gets_the_breaker_and_item_3_and_others_get_neither(tmp_path) -> None:
    run = _arch(tmp_path)
    assert "error" not in run, run
    assert _count(run, r"^breaker ") == 1
    verify = _call(run, "verify+PR")["prompt"]
    assert "Architectural item: run the Codex adversarial review" in verify
    assert "CODEX-UNAVAIL" in verify and "separate Opus adversarial reviewer" in verify  # the Codex path and the substitute stay
    assert "Not architectural" not in verify
    labels = _labels(run)
    assert labels.index("breaker E-1") < labels.index("verify+PR E-1")  # the breaker runs before the Verify agent
    assert run["result"].startswith("https://example/pr/5 READY")

    plain = _plain(tmp_path)
    assert "error" not in plain, plain
    assert _count(plain, r"^breaker ") == 0
    pv = _call(plain, "verify+PR")["prompt"]
    assert "Not architectural: no Codex review." in pv
    assert "adversarial" not in pv.lower() and "breaker" not in pv.lower() and "PROVEN" not in pv


# --------------------------------------------------------------------------- HC-XMR-002


@needs_node
def test_hc_xmr_002_the_prompts_require_command_observed_and_required_for_each_finding(tmp_path) -> None:
    run = _arch(tmp_path)
    verify = _call(run, "verify+PR")["prompt"]
    breaker = _call(run, "breaker")["prompt"]
    for prompt in (verify, breaker):
        for label in ("COMMAND", "OBSERVED", "REQUIRED"):
            assert label in prompt, label
    assert "exact command" in verify and "exact command" in breaker
    assert "for each finding" in verify.lower() and "each repro" in breaker.lower()
    # The non-architectural lane is unchanged: no proof fields leak into it.
    pv = _call(_plain(tmp_path), "verify+PR")["prompt"]
    assert "COMMAND" not in pv and "OBSERVED" not in pv


# --------------------------------------------------------------------------- HC-XMR-003


@needs_node
def test_hc_xmr_003_a_blocker_proven_or_not_keeps_the_pr_in_draft_and_nothing_is_dropped(tmp_path) -> None:
    verify = _call(_arch(tmp_path), "verify+PR")["prompt"]
    assert "re-run each finding's COMMAND" in verify
    assert "Label the finding PROVEN" in verify and "UNPROVEN" in verify
    assert "in the PR comment" in verify
    m = re.search(r"A BLOCKER, PROVEN or UNPROVEN, means: ([^\n]*)", verify)
    assert m, "the BLOCKER rule must name PROVEN and UNPROVEN"
    rule = m.group(1)
    assert "keep draft" in rule and 'retitle it "[blocked:claude] E-1' in rule and "return BLOCKED" in rule
    assert "Nothing is dropped" in verify
    # Re-runs happen in a scratch worktree at the tested sha, never in the item worktree, and the item worktree is checked clean before the push.
    assert "never in /root/wt/hc-e-1" in verify
    assert "scratch detached worktree at the tested sha" in verify
    assert "worktree add --detach /tmp/claude-1000/verify-e-1 <sha>" in verify
    assert 'worktree remove --force /tmp/claude-1000/verify-e-1 2>/dev/null; git -C "/root/wt/hc-e-1" worktree prune' in verify
    assert "status --porcelain must print nothing" in verify
    assert verify.index("status --porcelain") < verify.index("\n4. Push")  # the clean check comes before the push step
    assert "scripts/pyslot.sh" in verify.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
    # Every re-run goes through the absolute pyslot prefix, with cwd in the verify scratch worktree's src/backend.
    assert '"/root/wt/hc-e-1/scripts/pyslot.sh" env HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest -p no:cacheprovider' in verify
    assert "with cwd /tmp/claude-1000/verify-e-1/src/backend" in verify
    # A dirty item worktree stops the run; the agent must never clean it up itself (git clean/checkout/reset would destroy work).
    assert "if it prints anything, stop and report it, and never run git clean, checkout or reset" in verify
    assert "Commit the step-1 docs index regeneration before this check" in verify
    assert "Put the proof-field line and the §10.4 adversarial variant in the codex-companion focus argument" in verify
    # The label must not become an exit: nothing in the architectural item says an UNPROVEN finding may be ignored or removed.
    item3 = verify.split("\n3. ", 1)[1].split("\n4. ", 1)[0]
    assert not re.search(r"UNPROVEN[^.\n]*(ignore|discard|omit|downgrade|not block)", item3, re.I)


# --------------------------------------------------------------------------- HC-XMR-004


@needs_node
def test_hc_xmr_004_the_breaker_is_sonnet_high_in_a_scratch_worktree_with_no_verdict_and_no_push(tmp_path) -> None:
    run = _arch(tmp_path)
    call = _call(run, "breaker")
    assert (call["model"], call["effort"]) == ("sonnet", "high")
    p = call["prompt"]
    assert p.lstrip().startswith("Run `command -v codex` first"), p[:120]
    assert 'return "skipped: codex available"' in p
    assert "scratch" in p and "worktree add --detach /tmp/claude-1000/" in p
    assert "worktree remove --force /tmp/claude-1000/" in p
    assert "Rules: give no verdict (no PASS or REVISE, no BLOCKER or MAJOR severity)" in p
    assert 'worktree remove --force /tmp/claude-1000/breaker-e-1 2>/dev/null; git -C "/root/wt/hc-e-1" worktree prune' in p  # a crashed run's leftover is cleared before the add
    assert p.index("worktree prune") < p.index("worktree add --detach")
    assert '"/root/wt/hc-e-1/scripts/pyslot.sh" env HF_HUB_OFFLINE=1 ~/venvs/asclexis-311/bin/python -m pytest -p no:cacheprovider <file>' in p  # every pytest goes through the absolute pyslot
    assert "with cwd /tmp/claude-1000/breaker-e-1/src/backend" in p
    assert "Write each COMMAND relative to src/backend, with no scratch path in it" in p  # Verify re-runs it in its own scratch worktree
    assert 'Return first the line "HEAD <the full sha you tested>"' in p  # Verify re-runs at this sha
    assert "never push" in p
    assert "never commit to the item branch" in p
    assert "HOW TO WAIT" in p  # ${STYLE}
    # Opus judges: the breaker's output reaches the Verify prompt, and the Verify agent stays Opus.
    v = _call(run, "verify+PR")
    assert BREAKER_OUT in v["prompt"]
    assert v["model"] == "opus"
    assert "Opus gives every verdict" in v["prompt"]
    # Source pin: the literal model sits on the label line (HC-BIV2-029) and the call is gated on spec.architectural.
    m = re.search(r"^const breakerReport = (.*)\n\s*(\{ label: `breaker[^\n]*)", SRC, re.M)
    assert m, "breaker call not found"
    assert "spec.architectural" in m.group(1)
    assert "model: 'sonnet'" in m.group(2) and "effort: 'high'" in m.group(2)


@needs_node
def test_hc_xmr_004b_a_breaker_that_returns_nothing_leaves_the_verify_step_running(tmp_path) -> None:
    run = _run(tmp_path, {"id": "E-1", "pack": _pack(architectural=True)}, breaker=_resp(r"^breaker ", ""))
    assert "error" not in run, run
    assert _count(run, r"^breaker ") == 1
    verify = _call(run, "verify+PR")["prompt"]
    assert "the breaker returned nothing: run the adversarial review without its repros and say so in the PR body" in verify
    assert "Architectural item: run the Codex adversarial review" in verify
    assert run["result"].startswith("https://example/pr/5 READY")


# --------------------------------------------------------------------------- HC-XMR-005


def _runbook_variant() -> str:
    sec = RUNBOOK.split("### 10.4 Reviewer prompt (any reviewing runtime)", 1)[1].split("\n---\n", 1)[0]
    assert "Adversarial variant" in sec
    return sec.split("Adversarial variant", 1)[1]


def test_hc_xmr_005_runbook_variant_and_workflow_name_the_same_proof_fields() -> None:
    variant = _runbook_variant()
    rb = FIELDS_RE.search(variant)
    js = FIELDS_RE.search(SRC)
    assert rb and js, "both files carry the literal 'Proof fields (literal labels): ...' line"
    assert rb.group(1) == js.group(1) == "COMMAND | OBSERVED | REQUIRED"
    for label in ("PROVEN", "UNPROVEN"):
        assert label in variant and label in SRC
    # The scratch worktree is the named exception to §9 item 7 (no pytest outside the item's worktree).
    assert "/tmp/claude-1000/{breaker,verify}-<id>" in variant
    assert "§9 item 7's rule against running pytest outside the item's" in variant
    # §10.2 points the adversarial reviewer at the variant; orchestration §5 says what architectural triggers.
    s102 = RUNBOOK.split("### 10.2 Codex CLI", 1)[1].split("### 10.3", 1)[0]
    assert "adversarial variant" in s102 and "§10.4" in s102
    s5 = ORCH.split("## 5. When to use Codex", 1)[1].split("\n## 6.", 1)[0]
    for word in ("Sonnet breaker", "CODEX-UNAVAIL", "PROVEN", "UNPROVEN", "COMMAND"):
        assert word in s5, word


@needs_node
def test_hc_xmr_005b_the_stubbed_prompts_carry_the_same_literal_field_line(tmp_path) -> None:
    run = _arch(tmp_path)
    want = FIELDS_RE.search(_runbook_variant()).group(0)
    assert want in _call(run, "verify+PR")["prompt"]
    assert want in _call(run, "breaker")["prompt"]


@pytest.mark.parametrize("path", ["docs/plans/2026-10-15-build-program/RUNBOOK.md", "docs/agentic/orchestration.md"])
def test_hc_xmr_005c_each_edited_doc_has_a_last_updated_line_for_this_row(path) -> None:
    text = (REPO_ROOT / path).read_text(encoding="utf-8")
    m = re.search(r"^\*\*Last Updated:\*\*[^\n]*", text, re.M)
    assert m and "CROSS-MODEL-REVIEW" in m.group(0)
