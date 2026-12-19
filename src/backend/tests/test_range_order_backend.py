"""RANGE-ORDER-BACKEND: a stored reference pair whose low is above its high is read low-to-high.

Owner RANGE-ORDER-BACKEND-Q1 "Order when read", Q2 "Yes, in this row", Q3 "Fix it in this row"
(2026-12-19). Plan: docs/plans/2026-12-18-build-later-rows-plan.md section C, option 1.

Rows stored before #558 can hold 99/70 (printed "99-70"). Main compared that pair raw, so a normal 85
read "below the range" and a plain Verify stored that as a low flag. Nothing stored is rewritten
here: every reader orders the pair when it reads it, and the one-bound Verify edit that would leave
the pair inverted is refused with the existing 400 text.

HC-ROB-001  the helper's truth table for 99/70, and ordered_range itself
HC-ROB-002  POST interpret for 85 prints "70.0-99.0" and the within sentence (002b: the model prompt)
HC-ROB-003  POST interpret for 50 and 300: the side and the severity, with the ordered text
HC-ROB-004  a plain Verify stores the flag read from the ordered pair; the stored bounds stay 99/70
HC-ROB-005  Verify all stores the same flag and is_abnormal as HC-ROB-004
HC-ROB-006  GET /observations/?abnormal_only=true follows the ordered pair
HC-ROB-007  the recommendation class reads the ordered pair
HC-ROB-008  a saved card that says "below" for 85 is rebuilt on read, once
HC-ROB-009  the trend point's flag_range_disagree is read from the ordered pair; its bounds stay stored
HC-ROB-010  pin: no read writes the stored pair, its text, its flag or is_abnormal
HC-ROB-011  the assistant's own-result block labels HIGH or LOW from the ordered pair
HC-ROB-012  Q2: a one-bound edit that would leave the pair inverted is 400, stores and audits nothing
HC-ROB-013  the agent's range sentences print the ordered pair (owner Q3)

Route tests go through HTTP (tests/support/routes.py::route_client) with real aiosqlite databases.
The legacy row is seeded directly (99/70, "99-70", no flag, is_abnormal true): no route can store it
with both bounds any more. The helper is reached through the module (not a module-level import), so
before the fix each test fails on its own id instead of the whole file failing to collect.
"""

from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool

import api.observations as obs_api
import models  # noqa: F401  (registers tables on Base.metadata)
from api.documents import router as documents_router
from api.interpretations import router as interpretations_router
from api.observations import router as observations_router
from core.auth import get_profile_db_session
from core.database import Base
from core.profile_database import ProfileDatabaseBase
from models import Chunk, Document, Embedding, LabInterpretation, Observation
from models.audit import AuditLog
from models.knowledge_base import BiomarkerKnowledge
from modules.interpret import (
    SENTENCE_ABOVE,
    SENTENCE_BELOW,
    SENTENCE_WITHIN,
    InterpretationContext,
    InterpretModule,
)
from modules.knowledge_loader import get_knowledge_loader
from modules.model_selector import ModelSelector
from scripts.seed_knowledge_base import BIOMARKER_DATA
from tests.support.routes import route_client

PROFILE_ID = "profile-a"  # route_client's default session profile_id
LEGACY_LOW, LEGACY_HIGH, LEGACY_TEXT = 99.0, 70.0, "99-70"  # stored upside down
COLLECTED = datetime(2026, 3, 1, 9, 0, 0)
VIEWED = datetime(2026, 3, 2, 8, 0, 0)

ORDERED_TEXT = "The reference range is 70.0-99.0 mg/dL."
INVERTED_TEXT = "99.0-70.0"
QUESTION_400 = "ref_low must not exceed ref_high"

ROOT = APIRouter()
ROOT.include_router(interpretations_router, prefix="/interpretations")
ROOT.include_router(observations_router, prefix="/observations")
ROOT.include_router(documents_router, prefix="/documents")


# -- scaffolding (patterns copied from test_value_range_compare.py, not imported) --------------


async def _engine_session(base):
    engine = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    async with engine.begin() as conn:
        await conn.run_sync(base.metadata.create_all)
    return AsyncSession(engine, expire_on_commit=False), engine


@asynccontextmanager
async def _dbs_ctx():
    profile_db, p_engine = await _engine_session(ProfileDatabaseBase)
    master_db, m_engine = await _engine_session(Base)
    get_knowledge_loader().clear_cache()  # the process-wide cache would hide master DB rows
    try:
        yield profile_db, master_db
    finally:
        get_knowledge_loader().clear_cache()
        await profile_db.close()
        await master_db.close()
        await p_engine.dispose()
        await m_engine.dispose()


@pytest_asyncio.fixture
async def dbs(monkeypatch):
    """Both databases, and a model that raises if anything touches it (a read never calls it)."""
    infer = AsyncMock(side_effect=AssertionError("the model was called"))
    select_model = AsyncMock(side_effect=AssertionError("the model was selected"))
    monkeypatch.setattr(ModelSelector, "run_inference", infer)
    monkeypatch.setattr(ModelSelector, "get_model_for_inference", select_model)
    async with _dbs_ctx() as pair:
        yield pair
    assert infer.await_count == 0 and select_model.await_count == 0


def _http(profile_db, master_db, method, url, **kwargs):
    with route_client(ROOT, "", profile_id=PROFILE_ID, master_db=master_db) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        return client.request(method, url, **kwargs)


async def _seed_doc(profile_db, *, status="parsed") -> str:
    doc_id = str(uuid.uuid4())
    profile_db.add(Document(
        id=doc_id, profile_id=PROFILE_ID, path_hash=doc_id, content_hash=doc_id,
        doc_type="lab_report", status=status, imported_at=COLLECTED,
    ))
    await profile_db.commit()
    return doc_id


async def _seed_legacy(profile_db, value, *, verified=False, flag=None, is_abnormal=True,
                       doc_id=None, analyte="glucose", raw=None, low=LEGACY_LOW,
                       high=LEGACY_HIGH, text=LEGACY_TEXT, unit="mg/dL") -> str:
    """The row #558's predecessor stored: 99/70, printed "99-70", no flag, is_abnormal true."""
    doc_id = doc_id or await _seed_doc(profile_db, status="verified" if verified else "parsed")
    obs = Observation(
        id=str(uuid.uuid4()), profile_id=PROFILE_ID, doc_id=doc_id,
        analyte_canonical=analyte, analyte_raw=raw or analyte.title(), value=float(value),
        unit=unit, ref_low=low, ref_high=high, ref_range_text=text, flag=flag,
        is_abnormal=is_abnormal, collected_at=COLLECTED, user_verified=verified,
        verified_at=COLLECTED if verified else None,
    )
    profile_db.add(obs)
    await profile_db.commit()
    return obs.id


async def _row(profile_db, obs_id) -> Observation:
    profile_db.expire_all()
    return (await profile_db.execute(select(Observation).where(Observation.id == obs_id))).scalar_one()


def _stored(obs: Observation) -> tuple:
    return (obs.ref_low, obs.ref_high, obs.ref_range_text, obs.flag, obs.is_abnormal)


async def _audit(master_db) -> list[AuditLog]:
    master_db.expire_all()
    return list((await master_db.execute(
        select(AuditLog).order_by(AuditLog.timestamp, AuditLog.id))).scalars().all())


def _interpret(profile_db, master_db, obs_id):
    return _http(profile_db, master_db, "POST", f"/interpretations/observations/{obs_id}/interpret")


# -- HC-ROB-001: the helper ----------------------------------------------------------------


@pytest.mark.parametrize(
    "value,want",
    [(50.0, "below"), (70.0, "within"), (85.0, "within"), (99.0, "within"), (300.0, "above")],
)
def test_hc_rob_001_inverted_pair_reads_low_to_high(value, want):
    assert obs_api.observation_range_status(None, value, LEGACY_LOW, LEGACY_HIGH) == want


def test_hc_rob_001_printed_words_are_read_against_the_ordered_pair():
    status = obs_api.observation_range_status
    assert status("H", 85.0, LEGACY_LOW, LEGACY_HIGH) == "disagrees"
    assert status("N", 85.0, LEGACY_LOW, LEGACY_HIGH) == "within"
    assert status("L", 50.0, LEGACY_LOW, LEGACY_HIGH) == "below"
    assert status("H", 300.0, LEGACY_LOW, LEGACY_HIGH) == "above"


@pytest.mark.parametrize(
    "pair,want",
    [
        ((99.0, 70.0), (70.0, 99.0)),
        ((70.0, 99.0), (70.0, 99.0)),
        ((5.0, 5.0), (5.0, 5.0)),
        ((None, 70.0), (None, 70.0)),
        ((99.0, None), (99.0, None)),
        ((None, None), (None, None)),
        ((0.0, 5.0), (0.0, 5.0)),
        ((5.0, 0.0), (0.0, 5.0)),
    ],
)
def test_hc_rob_001_ordered_range_returns_the_pair_low_to_high(pair, want):
    assert obs_api.ordered_range(*pair) == want


@pytest.mark.parametrize(
    "value,lo,hi,want",
    [
        (50.0, 70.0, 99.0, "below"), (85.0, 70.0, 99.0, "within"), (300.0, 70.0, 99.0, "above"),
        (50.0, None, 99.0, "within"), (300.0, None, 99.0, "above"),
        (50.0, 70.0, None, "below"), (300.0, 70.0, None, "within"),
        (70.0, 70.0, 70.0, "within"), (71.0, 70.0, 70.0, "above"), (69.0, 70.0, 70.0, "below"),
        (-1.0, 0.0, None, "below"),
    ],
)
def test_hc_rob_001_pin_ordered_one_sided_and_equal_pairs_are_unchanged(value, lo, hi, want):
    assert obs_api.observation_range_status(None, value, lo, hi) == want


# -- HC-ROB-002 and 003: the card and the severity over HTTP ---------------------------------


@pytest.mark.asyncio
async def test_hc_rob_002_card_for_85_prints_the_ordered_range_and_reads_within(dbs):
    profile_db, master_db = dbs
    obs_id = await _seed_legacy(profile_db, 85, verified=True)
    resp = _interpret(profile_db, master_db, obs_id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert ORDERED_TEXT in body["interpretation_text"], body["interpretation_text"]
    assert SENTENCE_WITHIN in body["interpretation_text"], body["interpretation_text"]
    assert INVERTED_TEXT not in body["interpretation_text"]
    assert body["severity_level"] == "normal", body["severity_level"]


def test_hc_rob_002b_llm_prompt_bounds_are_ordered():
    module = InterpretModule(
        knowledge_loader=SimpleNamespace(get_biomarker_knowledge=AsyncMock(return_value=None)),
        safety_guard=SimpleNamespace(),
        recommendation_engine=SimpleNamespace(generate_recommendations=AsyncMock(return_value=None)),
        model_selector=SimpleNamespace(),
    )
    obs = Observation(
        id=str(uuid.uuid4()), profile_id=PROFILE_ID, doc_id=str(uuid.uuid4()),
        analyte_canonical="glucose", analyte_raw="Glucose", value=85.0, unit="mg/dL",
        ref_low=LEGACY_LOW, ref_high=LEGACY_HIGH, ref_range_text=LEGACY_TEXT, flag=None,
        is_abnormal=True, collected_at=COLLECTED,
    )
    prompt = module._build_llm_prompt(InterpretationContext(observation=obs, biomarker_info=None))
    line = next(entry for entry in prompt.splitlines() if entry.startswith("- Reference Range:"))
    assert line == "- Reference Range: 70.0 - 99.0", line


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value,sentence,severity",
    [(50.0, SENTENCE_BELOW, "abnormal_low"), (300.0, SENTENCE_ABOVE, "abnormal_high")],
)
async def test_hc_rob_003_card_for_50_and_300_names_the_side_with_the_ordered_range(
    dbs, value, sentence, severity
):
    profile_db, master_db = dbs
    obs_id = await _seed_legacy(profile_db, value, verified=True)
    resp = _interpret(profile_db, master_db, obs_id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert ORDERED_TEXT in body["interpretation_text"], body["interpretation_text"]
    assert sentence in body["interpretation_text"], body["interpretation_text"]
    assert INVERTED_TEXT not in body["interpretation_text"]
    assert body["severity_level"] == severity, body["severity_level"]


# -- HC-ROB-004 and 005: the two Verify recalculations ---------------------------------------

VERIFY_CASES = [
    pytest.param(85.0, None, False, id="85-within"),
    pytest.param(50.0, "L", True, id="50-below"),
    pytest.param(300.0, "H", True, id="300-above"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("value,flag,abnormal", VERIFY_CASES)
async def test_hc_rob_004_plain_verify_stores_the_flag_read_from_the_ordered_pair(
    dbs, value, flag, abnormal
):
    profile_db, master_db = dbs
    obs_id = await _seed_legacy(profile_db, value)
    resp = _http(profile_db, master_db, "POST", f"/observations/{obs_id}/verify", json={})
    assert resp.status_code == 200, resp.text
    row = await _row(profile_db, obs_id)
    assert (row.flag, row.is_abnormal, row.user_verified) == (flag, abnormal, True)
    # nothing stored is rewritten: the bounds and the printed text stay as they were
    assert (row.ref_low, row.ref_high, row.ref_range_text) == (LEGACY_LOW, LEGACY_HIGH, LEGACY_TEXT)
    (audit,) = [r for r in await _audit(master_db) if r.event_type == "observation.verify"]
    changed = json.loads(audit.details_json)["changed_fields"]
    assert "ref_low" not in changed and "ref_high" not in changed, changed
    assert ("is_abnormal" in changed) == (not abnormal), changed
    assert ("flag" in changed) == (flag is not None), changed


@pytest.mark.asyncio
@pytest.mark.parametrize("value,flag,abnormal", VERIFY_CASES)
async def test_hc_rob_005_verify_all_stores_the_same_flag_as_a_plain_verify(
    dbs, value, flag, abnormal
):
    profile_db, master_db = dbs
    doc_id = await _seed_doc(profile_db)
    obs_id = await _seed_legacy(profile_db, value, doc_id=doc_id)
    resp = _http(profile_db, master_db, "POST", f"/documents/{doc_id}/verify")
    assert resp.status_code == 200, resp.text
    row = await _row(profile_db, obs_id)
    assert (row.flag, row.is_abnormal, row.user_verified) == (flag, abnormal, True)
    assert (row.ref_low, row.ref_high, row.ref_range_text) == (LEGACY_LOW, LEGACY_HIGH, LEGACY_TEXT)


# -- HC-ROB-006: abnormal_only ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_hc_rob_006_abnormal_only_lists_the_300_row_and_not_the_85_row(dbs):
    profile_db, master_db = dbs
    await _seed_legacy(profile_db, 85, raw="in-range-85", verified=True)
    await _seed_legacy(profile_db, 300, raw="above-300", verified=True)
    await _seed_legacy(profile_db, 50, raw="below-50", verified=True)
    resp = _http(profile_db, master_db, "GET", "/observations/", params={"abnormal_only": "true"})
    assert resp.status_code == 200, resp.text
    assert sorted(o["analyte_raw"] for o in resp.json()) == ["above-300", "below-50"]


# -- HC-ROB-007: the recommendation class ----------------------------------------------------


@pytest.mark.parametrize(
    "value,want",
    [(85.0, "normal"), (50.0, "low"), (300.0, "high"), (70.0, "borderline_low"),
     (99.0, "borderline_high")],
)
def test_hc_rob_007_recommendation_class_reads_the_ordered_pair(value, want):
    from modules.recommend import RecommendationEngine

    engine = RecommendationEngine(knowledge_loader=SimpleNamespace())
    assert engine._classify_condition(value, LEGACY_LOW, LEGACY_HIGH) == want


# -- HC-ROB-008: a saved card is rebuilt on read ---------------------------------------------


async def _add_card(profile_db, obs_id, text) -> str:
    card = LabInterpretation(
        id=str(uuid.uuid4()), profile_id=PROFILE_ID, observation_id=obs_id,
        interpretation_text=text, severity_level="normal", advice_text=None,
        citations_json="[]", context_json=None, model_id="template-v1", model_tier="template",
        confidence_score=0.85, requires_physician_review=False, safety_validation_json=None,
        regeneration_count=0, viewed_at=VIEWED,
    )
    profile_db.add(card)
    await profile_db.commit()
    return card.id


async def _cards(profile_db, obs_id) -> list[LabInterpretation]:
    profile_db.expire_all()
    return list((await profile_db.execute(
        select(LabInterpretation).where(LabInterpretation.observation_id == obs_id)
    )).scalars().all())


@pytest.mark.asyncio
async def test_hc_rob_008_a_saved_card_that_says_below_for_85_is_rebuilt_once(dbs):
    profile_db, master_db = dbs
    obs_id = await _seed_legacy(profile_db, 85, verified=True)
    old_text = f"Your Glucose is 85.0 mg/dL. The reference range is 99.0-70.0 mg/dL. {SENTENCE_BELOW}"
    old_id = await _add_card(profile_db, obs_id, old_text)

    resp = _http(profile_db, master_db, "GET", f"/interpretations/observations/{obs_id}/interpretation")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert SENTENCE_WITHIN in body["interpretation_text"], body["interpretation_text"]
    assert SENTENCE_BELOW not in body["interpretation_text"]
    assert ORDERED_TEXT in body["interpretation_text"]
    assert body["id"] != old_id
    pairs = [(r.event_type, (json.loads(r.details_json) if r.details_json else {}).get("status"))
             for r in await _audit(master_db)]
    assert pairs == [("interpretation.generate", "started"), ("interpretation.generate", "completed"),
                     ("interpretation.view", None)], pairs

    again = _http(profile_db, master_db, "GET", f"/interpretations/observations/{obs_id}/interpretation")
    assert again.status_code == 200, again.text
    assert again.json()["id"] == body["id"]
    (card,) = await _cards(profile_db, obs_id)
    assert card.id == body["id"] and card.regeneration_count == 1
    assert [r.details_json and json.loads(r.details_json).get("status")
            for r in await _audit(master_db) if r.event_type == "interpretation.generate"] == [
        "started", "completed"], "the second read rebuilt again"


# -- HC-ROB-009: the trend point -------------------------------------------------------------


@pytest.mark.asyncio
async def test_hc_rob_009_trend_point_flag_disagree_follows_the_ordered_pair_bounds_stay_stored(dbs):
    profile_db, master_db = dbs
    await _seed_legacy(profile_db, 85, flag="N", is_abnormal=False, verified=True)
    resp = _http(profile_db, master_db, "GET", "/observations/trends/glucose")
    assert resp.status_code == 200, resp.text
    (point,) = resp.json()["data_points"]
    assert point["flag_range_disagree"] is False, point
    # contract I-13: the point passes the stored pair through untouched
    assert (point["ref_low"], point["ref_high"]) == (LEGACY_LOW, LEGACY_HIGH), point


# -- HC-ROB-010: pin, no read writes the stored pair ------------------------------------------


@pytest.mark.asyncio
async def test_hc_rob_010_pin_no_read_writes_the_stored_row(dbs):
    profile_db, master_db = dbs
    obs_id = await _seed_legacy(profile_db, 85, verified=True)
    before = _stored(await _row(profile_db, obs_id))
    assert before == (LEGACY_LOW, LEGACY_HIGH, LEGACY_TEXT, None, True)
    version = (await _row(profile_db, obs_id)).version

    reads = [
        ("POST", f"/interpretations/observations/{obs_id}/interpret", None),
        ("GET", f"/interpretations/observations/{obs_id}/interpretation", None),
        ("GET", "/observations/", None),
        ("GET", "/observations/", {"abnormal_only": "true"}),
        ("GET", f"/observations/{obs_id}", None),
        ("GET", "/observations/trends/glucose", None),
    ]
    for method, url, params in reads:
        resp = _http(profile_db, master_db, method, url, params=params)
        assert resp.status_code in (200, 201), (url, resp.text)
        row = await _row(profile_db, obs_id)
        assert _stored(row) == before, url
        assert row.version == version, url


# -- HC-ROB-011: the assistant's own-result block --------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("value,mark", [(85.0, None), (300.0, "**[HIGH]**"), (50.0, "**[LOW]**")])
async def test_hc_rob_011_assistant_own_result_label_reads_the_ordered_pair(dbs, monkeypatch, value, mark):
    import struct

    import api.assistant as assistant_api
    from api.assistant import router as assistant_router
    from core.config import settings

    profile_db, master_db = dbs
    data = next(d for d in BIOMARKER_DATA if d["analyte_canonical"] == "ldl_cholesterol")
    master_db.add(BiomarkerKnowledge(id=str(uuid.uuid4()), **data))
    await master_db.commit()
    # A pre-W-8 vault (one hash-only chunk) and no embedding model: legacy chat falls back to the
    # knowledge-base answer, which is where the own-result block is built
    # (the setup of test_embedding_fail_closed_paths.py::test_hc_emb_005b).
    doc_id = await _seed_doc(profile_db, status="verified")
    blob = struct.pack("384f", *([1.0] + [0.0] * 383))
    profile_db.add_all([
        Chunk(id="chunk-1", doc_id=doc_id, chunk_index=0, text="LDL"),
        Embedding(chunk_id="chunk-1", model_name="hash-fallback", vector_blob=blob, dimensions=384),
    ])
    await profile_db.commit()
    await _seed_legacy(profile_db, value, verified=True, analyte="ldl_cholesterol", raw="LDL",
                       doc_id=doc_id)
    monkeypatch.setattr(settings, "embedding_model_path", "/nonexistent/absent-model")
    monkeypatch.setattr(assistant_api, "is_agent_enabled", lambda _settings: False)
    monkeypatch.setattr(assistant_api, "_rag_module", None)
    monkeypatch.setattr("core.external_runner.get_runner_for_request", AsyncMock(
        side_effect=AssertionError("the model was asked")))

    with route_client(assistant_router, "/assistant", profile_id=PROFILE_ID,
                      master_db=master_db) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        resp = client.post("/assistant/chat",
                           json={"question": "What is my LDL?", "include_references": False})
    assert resp.status_code == 200, resp.text
    text = resp.json()["full_response"]
    result_line = next((ln for ln in text.splitlines() if "**Your result**" in ln), None)
    assert result_line is not None, text
    if mark is None:
        assert "[HIGH]" not in result_line and "[LOW]" not in result_line, result_line
    else:
        assert mark in result_line, result_line
        assert ("[HIGH]" in result_line) != ("[LOW]" in result_line), result_line


# -- HC-ROB-012: Q2, a one-bound edit that would leave the pair inverted ------------------------


async def _seed_ordered(profile_db, *, verified=False) -> str:
    return await _seed_legacy(profile_db, 85, verified=verified, is_abnormal=False,
                              low=70.0, high=99.0, text="70-99")


@pytest.mark.asyncio
@pytest.mark.parametrize("verified", [False, True], ids=["unverified", "verified"])
@pytest.mark.parametrize("edit", [{"ref_low": 120.0}, {"ref_high": 60.0}], ids=["low-120", "high-60"])
async def test_hc_rob_012_a_one_bound_edit_that_inverts_the_pair_is_400_and_stores_nothing(
    dbs, edit, verified
):
    profile_db, master_db = dbs
    obs_id = await _seed_ordered(profile_db, verified=verified)
    before = await _row(profile_db, obs_id)
    snapshot = (_stored(before), before.version, before.user_verified, before.verified_at,
                before.original_value_json)
    resp = _http(profile_db, master_db, "POST", f"/observations/{obs_id}/verify", json=edit)
    assert resp.status_code == 400, resp.text
    assert resp.json()["detail"] == QUESTION_400
    after = await _row(profile_db, obs_id)
    assert (_stored(after), after.version, after.user_verified, after.verified_at,
            after.original_value_json) == snapshot
    assert await _audit(master_db) == [], "a refused edit wrote an audit row"


@pytest.mark.asyncio
async def test_hc_rob_012_pin_a_plain_verify_of_a_legacy_inverted_row_is_200(dbs):
    profile_db, master_db = dbs
    obs_id = await _seed_legacy(profile_db, 85)
    resp = _http(profile_db, master_db, "POST", f"/observations/{obs_id}/verify", json={})
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_hc_rob_012_pin_a_one_bound_edit_that_orders_the_pair_is_200(dbs):
    profile_db, master_db = dbs
    obs_id = await _seed_legacy(profile_db, 65)  # stored 99/70; 60 makes it 60/70
    resp = _http(profile_db, master_db, "POST", f"/observations/{obs_id}/verify",
                 json={"ref_low": 60.0})
    assert resp.status_code == 200, resp.text
    row = await _row(profile_db, obs_id)
    assert (row.ref_low, row.ref_high) == (60.0, 70.0)
    assert (row.flag, row.is_abnormal) == (None, False)


@pytest.mark.asyncio
async def test_hc_rob_012_pin_equal_bounds_and_an_unset_other_bound_are_200(dbs):
    profile_db, master_db = dbs
    equal = await _seed_ordered(profile_db)  # 70/99
    resp = _http(profile_db, master_db, "POST", f"/observations/{equal}/verify",
                 json={"ref_low": 99.0})
    assert resp.status_code == 200, resp.text
    one_sided = await _seed_legacy(profile_db, 85, low=None, high=99.0, text="<99")
    resp = _http(profile_db, master_db, "POST", f"/observations/{one_sided}/verify",
                 json={"ref_high": 60.0})
    assert resp.status_code == 200, resp.text  # no stored low to invert against
    row = await _row(profile_db, one_sided)
    assert (row.ref_low, row.ref_high) == (None, 60.0)


# -- HC-ROB-013: the agent's range sentences (owner RANGE-ORDER-BACKEND-Q3) ----------------------


def _agent_row(low, high, value=85.0):
    return {
        "analyte": "glucose", "unit": "mg/dL", "value": value, "collected_at": COLLECTED,
        "ref_low": low, "ref_high": high, "flag": None, "has_range_text": True,
        "range_question": True,
    }


@pytest.mark.parametrize(
    "value,sentence",
    [(85.0, SENTENCE_WITHIN), (50.0, SENTENCE_BELOW), (300.0, SENTENCE_ABOVE)],
)
def test_hc_rob_013_agent_range_sentence_prints_a_stored_inverted_pair_low_to_high(value, sentence):
    from modules.agent.nodes.draft import _range_sentences

    out = _range_sentences(_agent_row(LEGACY_LOW, LEGACY_HIGH, value), " mg/dL")
    assert "70.0-99.0" in out, out
    assert INVERTED_TEXT not in out, out
    assert sentence in out, out
    # the same words as an ordered pair prints
    assert out == _range_sentences(_agent_row(LEGACY_HIGH, LEGACY_LOW, value), " mg/dL")


def test_hc_rob_013_agent_observation_sentence_prints_the_ordered_pair():
    from modules.agent.nodes.draft import _observation_sentence

    out = _observation_sentence(_agent_row(LEGACY_LOW, LEGACY_HIGH))
    assert "The reference range is 70.0-99.0 mg/dL." in out, out
    assert INVERTED_TEXT not in out and SENTENCE_WITHIN in out, out


def test_hc_rob_013_pin_an_ordered_stored_pair_and_a_one_sided_range_print_unchanged():
    from modules.agent.nodes.draft import _range_sentences

    ordered = _range_sentences(_agent_row(70.0, 99.0), " mg/dL")
    assert ordered == f"The reference range is 70.0-99.0 mg/dL. {SENTENCE_WITHIN}", ordered
    one_sided = _range_sentences(_agent_row(None, 99.0), " mg/dL")
    assert "reference range is" not in one_sided and SENTENCE_WITHIN in one_sided, one_sided
