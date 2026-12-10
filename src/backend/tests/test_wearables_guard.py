"""WEAR-02 guards: audit vocabulary and the static import guard (HC-WRB-212..216).

Every wearable audit write passes through the allowlist scrubber, and no existing
read path imports the wearable tables (they stay out of observations, RAG,
timeline and the exports until a later plan opts one in on purpose).
"""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.audit import (  # noqa: E402
    ALLOWED_ACTIONS,
    _scrub_action,
    _scrub_details,
    log_wearable_event,
)

BACKEND = Path(__file__).parent.parent

WEARABLE_ACTIONS = (
    "Imported wearable data",
    "Reviewed wearable data",
    "Deleted wearable import",
    "Viewed wearable metrics",
)
IMPORT_ID = "6f1c2d3e-4b5a-4c6d-8e7f-0a1b2c3d4e5f"
RESERVED = {
    "import_id": IMPORT_ID,
    "vendor": "apple",
    "rows_written": 3,
    "records_read": 9,
    "records_skipped": 1,
    "days_covered": 2,
    "metrics_reviewed": 3,
    "metrics_included": 1,
}


def test_hc_wrb_212_reserved_keys_survive_and_metric_does_not():
    assert _scrub_details(dict(RESERVED)) == RESERVED

    with_metric = _scrub_details({**RESERVED, "metric": "step_count"})

    assert "metric" not in with_metric
    assert with_metric == {**RESERVED, "_scrubbed": 1}


def test_hc_wrb_213_phi_shaped_keys_and_values_are_dropped_and_actions_are_kept():
    scrubbed = _scrub_details(
        {
            **RESERVED,
            "vendor": "Jane's Apple Watch",
            "filename": "export.zip",
            "source_name": "Jane's Apple Watch",
            "value": 61.5,
            "local_date": "2026-07-01",
        }
    )

    counts = {k: v for k, v in RESERVED.items() if k not in ("vendor",)}
    assert scrubbed == {**counts, "_scrubbed": 5}, scrubbed
    for action in WEARABLE_ACTIONS:
        assert action in ALLOWED_ACTIONS
        assert _scrub_action(action, "wearable.x") == action


class _FakeDb:
    def __init__(self) -> None:
        self.added: list[object] = []

    def add(self, obj: object) -> None:
        self.added.append(obj)


@pytest.mark.asyncio
async def test_hc_wrb_216_log_wearable_event_keeps_only_reserved_keys():
    poisoned = {
        **RESERVED,
        "filename": "export_JaneDoe.zip",
        "source_name": "Jane's Apple Watch",
        "metric": "resting_heart_rate",
        "value": 71,
        "local_date": "2026-07-01",
    }

    row = await log_wearable_event(_FakeDb(), "import", "p1", poisoned)

    assert row.action == "Imported wearable data"
    assert row.event_type == "wearable.import"
    assert row.profile_id == "p1"
    details = json.loads(row.details_json)
    assert details == {**RESERVED, "_scrubbed": 5}
    assert "Jane" not in row.details_json


@pytest.mark.asyncio
async def test_hc_wrb_216_every_wearable_event_maps_to_a_registered_action():
    expected = {
        "import": "Imported wearable data",
        "review": "Reviewed wearable data",
        "delete": "Deleted wearable import",
        "view": "Viewed wearable metrics",
    }
    for event, action in expected.items():
        row = await log_wearable_event(_FakeDb(), event, "p1", None)
        assert row.action == action
        assert row.action in ALLOWED_ACTIONS


# ---------------------------------------------------------------------------
# HC-WRB-214 / 215: static import guard
# ---------------------------------------------------------------------------

WATCH_LIST = ("api/observations.py", "modules/rag.py", "modules/timeline.py", "api/export.py")
ALLOWED = {path: set() for path in WATCH_LIST}
_MODEL_NAMES = {"WearableImport", "WearableDailyMetric", "WearableMetricReview"}


def find_wearable_imports(source: str) -> set[str]:
    """Names through which `source` can reach the wearable models.

    Source text only: it cannot see a view or raw SQL that joins the tables.
    """
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names if a.name.split(".")[-1] == "wearable"}
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module.split(".")[-1] == "wearable":
                found.add(module)
            for alias in node.names:
                if alias.name in _MODEL_NAMES or alias.name == "wearable":
                    found.add(alias.name)
                elif alias.name == "*" and module.split(".")[0] in ("models", ""):
                    found.add("*")
        elif isinstance(node, ast.Attribute) and node.attr in _MODEL_NAMES:
            found.add(node.attr)  # `import models` then `models.WearableImport`
    return found


@pytest.mark.parametrize("path", WATCH_LIST)
def test_hc_wrb_214_watched_files_import_nothing_wearable(path):
    source = (BACKEND / path).read_text(encoding="utf-8")

    assert find_wearable_imports(source) == ALLOWED[path], path


@pytest.mark.parametrize(
    "source",
    [
        "import models.wearable",
        "from models.wearable import WearableImport",
        "from models import WearableImport",
        "from models import WearableDailyMetric",
        "from models import WearableMetricReview as R",
        "from . import wearable",
        "from models import wearable",
        "from models import *",
        "import models\nx = models.WearableImport",
    ],
)
def test_hc_wrb_214_the_checker_can_fail(source):
    assert find_wearable_imports(source), source


@pytest.mark.parametrize(
    "source", ["from models import Observation", "import models\nmodels.Document", "from os import *"]
)
def test_hc_wrb_214_the_checker_ignores_unrelated_imports(source):
    assert find_wearable_imports(source) == set()


def test_hc_wrb_215_the_watch_list_is_exact_and_every_file_exists():
    assert set(ALLOWED) == set(WATCH_LIST)
    assert WATCH_LIST == (
        "api/observations.py",
        "modules/rag.py",
        "modules/timeline.py",
        "api/export.py",
    )
    for path in WATCH_LIST:
        assert (BACKEND / path).is_file(), f"{path} was renamed or removed; update the guard"
