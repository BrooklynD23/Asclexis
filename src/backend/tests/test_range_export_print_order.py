"""RANGE-EXPORT-PRINT-ORDER: a range stored upside down is printed low-to-high to a clinician.

HC-RXP-001  doctor summary, stored 99.0/70.0 -> "(ref: 70.0-99.0)"
HC-RXP-002  visit-prep packet, the same -> "(ref 70.0-99.0)"
HC-RXP-003  ordered pair, 0.0/0.0, one bound, text only, nothing: unchanged in both texts
HC-RXP-004  the CSV and JSON exports keep the pair as stored (owner decision D3)
"""

import csv
import io
import json
import uuid
from datetime import datetime

import pytest

from modules.export import ExportModule

COLLECTED = datetime(2026, 3, 1, 9, 0, 0)


def _obs(**kw) -> dict:
    base = {
        "id": str(uuid.uuid4()),
        "analyte_canonical": "glucose",
        "value": 120.0,
        "unit": "mg/dL",
        "ref_low": None,
        "ref_high": None,
        "ref_range_text": None,
        "flag": "H",
        "is_abnormal": True,
        "user_verified": True,
        "collected_at": COLLECTED,
    }
    base.update(kw)
    return base


async def _summary_text(obs: dict) -> str:
    summary = await ExportModule().generate_doctor_summary(
        profile_id=str(uuid.uuid4()), observations=[obs], trends=[]
    )
    return next(s for s in summary.sections if s.title == "Values Outside Reference Range").content


def _packet_text(obs: dict) -> str:
    packet = ExportModule().compose_visit_prep_packet(
        profile_id=str(uuid.uuid4()), observations=[obs]
    )
    section = next(s for s in packet["sections"] if "Lab Results" in s["title"])
    return section["content"]


@pytest.mark.asyncio
async def test_hc_rxp_001_summary_prints_an_inverted_pair_low_to_high():
    text = await _summary_text(_obs(ref_low=99.0, ref_high=70.0))
    assert "(ref: 70.0-99.0)" in text
    assert "99.0-70.0" not in text


def test_hc_rxp_002_packet_prints_an_inverted_pair_low_to_high():
    text = _packet_text(_obs(ref_low=99.0, ref_high=70.0))
    assert "(ref 70.0-99.0)" in text
    assert "99.0-70.0" not in text


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kw,want",
    [
        (dict(ref_low=70.0, ref_high=99.0), "70.0-99.0"),
        (dict(ref_low=0.0, ref_high=0.0), "0.0-0.0"),
        (dict(ref_high=99.0), "up to 99.0"),
        (dict(ref_low=70.0), "70.0 and above"),
        (dict(ref_range_text="<100"), "<100"),
        (dict(), "not printed"),
    ],
    ids=["ordered", "zero-zero", "high-only", "low-only", "text-only", "nothing"],
)
async def test_hc_rxp_003_every_other_range_is_printed_as_before(kw, want):
    assert f"(ref: {want}) " in await _summary_text(_obs(**kw))
    assert f"(ref {want}) " in _packet_text(_obs(**kw))


@pytest.mark.asyncio
async def test_hc_rxp_004_data_exports_keep_the_pair_as_stored():
    obs = _obs(ref_low=99.0, ref_high=70.0)
    # Print both texts from this dict first: an in-place swap would reach the exports.
    await _summary_text(obs)
    _packet_text(obs)

    (row,) = csv.DictReader(io.StringIO(ExportModule().export_csv([obs])))
    assert (row["Reference Low"], row["Reference High"]) == ("99.0", "70.0")
    (item,) = json.loads(ExportModule().export_json([obs]))
    assert (item["ref_low"], item["ref_high"]) == (99.0, 70.0)
