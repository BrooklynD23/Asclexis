"""ORCH-WAIT-270: the HOW TO WAIT rule must stay inside the 5-minute prompt cache.

A 580 s wait outlasted the cache TTL, so every wait re-wrote the whole context.
Waits are now at most 270 s. The check reads the STYLE prompt text that
.claude/workflows/*.js append to agent prompts.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WORKFLOWS_DIR = Path(__file__).resolve().parents[3] / ".claude" / "workflows"
WORKFLOW_FILES = sorted(WORKFLOWS_DIR.glob("*.js"))

MAX_WAIT_SECONDS = 270
MAX_WAIT_MS = 270_000

# `let|const STYLE = <template literal or quoted string>` (escaped quotes allowed).
STYLE_RE = re.compile(
    r"^(?:let|const)\s+STYLE\s*=\s*(`(?:\\.|[^`\\])*`|'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\")",
    re.MULTILINE,
)
# `timeout 580`, `timeout: 590000`, `timeout 590000`.
TIMEOUT_RE = re.compile(r"\btimeout\b\s*:?\s*(\d+)")


def _style_text(path: Path) -> str:
    match = STYLE_RE.search(path.read_text(encoding="utf-8"))
    return match.group(1) if match else ""


def test_hc_wait_001_workflow_files_found() -> None:
    names = {p.name for p in WORKFLOW_FILES}
    assert "build-item.js" in names


@pytest.mark.parametrize("path", WORKFLOW_FILES, ids=lambda p: p.name)
def test_hc_wait_002_style_text_has_no_wait_above_270_seconds(path: Path) -> None:
    style = _style_text(path)
    too_long = []
    for raw in TIMEOUT_RE.findall(style):
        value = int(raw)
        limit = MAX_WAIT_MS if value >= 1000 else MAX_WAIT_SECONDS
        if value > limit:
            too_long.append(raw)
    assert not too_long, f"{path.name} STYLE has waits above 270 s: {too_long}"


def test_hc_wait_003_build_item_style_has_a_style_block() -> None:
    assert _style_text(WORKFLOWS_DIR / "build-item.js"), "STYLE block not found"


def test_hc_wait_004_build_item_style_states_the_270_second_wait() -> None:
    style = _style_text(WORKFLOWS_DIR / "build-item.js")
    assert "timeout 260" in style
    assert "270000" in style
    assert "exit 124 only means not yet" in style
