"""INTERPRET-STALE-CARDS: a saved template card that quotes an earlier result is rebuilt
on read when that earlier result is no longer what the history query gives today
(owner decision B-Q2, "rebuild stale cards"). The earlier result was un-verified with
Undo, edited, or the card was made before INTERPRET-PREV-VERIFIED / INTERPRET-PREV-EARLIER.

HC-ISC-001  Undo of the earlier result: GET rebuilds the card with no comparison
HC-ISC-002  an edit of the earlier result: GET rebuilds the card with the new value
HC-ISC-003  a legacy card quoting an unverified result is rebuilt
HC-ISC-004  Undo of the newest earlier result: the card now quotes the next one
            (004b: same value, other date, is still a different earlier result)
HC-ISC-005  audit rows of the rebuilding GET: started, completed, view; no PHI
HC-ISC-006  no rewrite loop: the second read of a rebuilt card writes nothing
HC-ISC-007  pin: a card that quotes nothing is not rebuilt when a comparison becomes possible
HC-ISC-008  pin: a card in agreement is served as stored, no write
HC-ISC-009  pin: a model-written card with a stale stored context is served as stored
HC-ISC-010  a legacy card whose "previous" is a LATER result is rebuilt
HC-ISC-011  every rebuilding route writes the started and completed pair and replaces the card
HC-ISC-012  pins: strict mode refuses first; unreadable stored context is served as stored;
            a withheld rebuild keeps the old row and serves none of its text

All over HTTP (the real Undo and Verify routes run in the same app), with a real master DB
for the audit rows, and a model that raises if anything touches it.
"""

from __future__ import annotations

import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from fastapi import APIRouter
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool

import api.interpretations as interp_api
import models  # noqa: F401  (registers tables on Base.metadata)
from api.interpretations import router as interpretations_router
from api.observations import router as observations_router
from core.auth import get_profile_db_session
from core.database import Base
from core.profile_database import ProfileDatabaseBase
from models import Document, LabInterpretation, Observation, UserModelSettings
from models.audit import AuditLog
from modules.agent.guardrails.templates import ESCALATE_TEMPLATE
from modules.interpret import InterpretModule
from modules.knowledge_loader import get_knowledge_loader
from modules.model_selector import ModelSelector
from tests.support.routes import route_client

PROFILE_ID = "profile-a"  # route_client's default session profile_id
NO_HISTORY = {"trend": "unknown", "historical_count": 0, "comparison_unit": "mg/dL"}
FALSE_DOSING = "Your LDL is 190 mg/dL [KB:ldl]. You should take 20 mg atorvastatin daily."
TEMPLATE_ID = InterpretModule.MODEL_ID_TEMPLATE
TEMPLATE_TIER = InterpretModule.MODEL_TIER_TEMPLATE

JAN = datetime(2026, 1, 1, 9, 0, 0)
DEC = datetime(2025, 12, 1, 9, 0, 0)
MAR = datetime(2026, 3, 1, 9, 0, 0)
LO, HI = 70.0, 100.0

ROOT = APIRouter()
ROOT.include_router(interpretations_router, prefix="/interpretations")
ROOT.include_router(observations_router, prefix="/observations")


# ── scaffolding (patterns copied from test_value_range_compare.py, not imported) ──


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
async def rdbs(monkeypatch):
    """Both databases, and a model that raises if anything touches it (a read never calls it)."""
    infer = AsyncMock(side_effect=AssertionError("the model was called on a read"))
    select_model = AsyncMock(side_effect=AssertionError("the model was selected on a read"))
    monkeypatch.setattr(ModelSelector, "run_inference", infer)
    monkeypatch.setattr(ModelSelector, "get_model_for_inference", select_model)
    async with _dbs_ctx() as pair:
        yield pair
    assert infer.await_count == 0 and select_model.await_count == 0


class _WriteSpy:
    """Counts commits and non-empty flushes on one session (a read must make neither)."""

    def __init__(self, session):
        self._sync = session.sync_session
        self.commits = 0
        self.flushes = 0
        event.listen(self._sync, "after_commit", self._on_commit)
        event.listen(self._sync, "before_flush", self._on_flush)

    def _on_commit(self, _session):
        self.commits += 1

    def _on_flush(self, session, _ctx, _instances):
        if session.new or session.dirty or session.deleted:
            self.flushes += 1

    @property
    def writes(self) -> tuple[int, int]:
        return self.commits, self.flushes

    def close(self):
        event.remove(self._sync, "after_commit", self._on_commit)
        event.remove(self._sync, "before_flush", self._on_flush)


def _stub_rag():
    """A RAG module that answers without a model (the grounded route calls it after the card)."""
    verification = SimpleNamespace(
        verification_enabled=False, total_claims=0, verified_claims=0, failed_claims=0,
        faithfulness_score=0.0, authority_score=0.0, verification_summary="",
        claims_with_issues=[],
    )
    answer = SimpleNamespace(
        segments=[], verification=verification, prohibited_advice=False, is_valid=True,
        insufficient_context=False, insufficient_reasons=[], validation_errors=[],
    )
    return SimpleNamespace(query=AsyncMock(return_value=answer))


def _http(profile_db, master_db, method, url, *, soft=False, **kwargs):
    """One real request through the interpretations and observations routers together."""
    with patch.object(interp_api, "get_rag_module", return_value=_stub_rag()), route_client(
        ROOT, "", profile_id=PROFILE_ID, master_db=master_db, raise_server_exceptions=not soft,
    ) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        return client.request(method, url, **kwargs)


def _card_url(obs_id: str, method: str) -> str:
    base = f"/interpretations/observations/{obs_id}"
    return f"{base}/interpretation" if method == "GET" else f"{base}/interpret"


def _ok(method: str) -> int:
    return 200 if method == "GET" else 201


READS = [pytest.param("GET", id="GET"), pytest.param("POST", id="POST")]


def _read(profile_db, master_db, obs_id: str, method: str, **kw):
    return _http(profile_db, master_db, method, _card_url(obs_id, method), **kw)


async def _seed_obs(profile_db, value, when, *, verified=True, analyte="ldl_cholesterol",
                    with_range=False) -> str:
    """An observation and the Document row the real Undo route looks for."""
    doc_id = str(uuid.uuid4())
    profile_db.add(Document(
        id=doc_id, profile_id=PROFILE_ID, path_hash=doc_id, content_hash=doc_id, doc_type="pdf",
        status="verified" if verified else "parsed", imported_at=when,
    ))
    obs = Observation(
        id=str(uuid.uuid4()), profile_id=PROFILE_ID, doc_id=doc_id,
        analyte_canonical=analyte, analyte_raw=analyte, value=float(value), unit="mg/dL",
        ref_low=LO if with_range else None, ref_high=HI if with_range else None,
        ref_range_text=None, flag=None, is_abnormal=False, collected_at=when,
        user_verified=verified,
    )
    profile_db.add(obs)
    await profile_db.commit()
    return obs.id


def _undo(profile_db, master_db, obs_id: str) -> None:
    resp = _http(profile_db, master_db, "POST", f"/observations/{obs_id}/unverify")
    assert resp.status_code == 200, resp.text


def _verify(profile_db, master_db, obs_id: str, **edit) -> None:
    resp = _http(profile_db, master_db, "POST", f"/observations/{obs_id}/verify", json=edit)
    assert resp.status_code == 200, resp.text


async def _build_card(profile_db, master_db, obs_id: str, *, quotes: str | None = None) -> dict:
    """The card the module writes today, through the real POST. `quotes` is a precondition:
    the card says it quotes that earlier value (None: it must quote nothing)."""
    resp = _read(profile_db, master_db, obs_id, "POST")
    assert resp.status_code == 201, resp.text
    body = resp.json()
    if quotes is None:
        assert "previous result" not in body["interpretation_text"], body["interpretation_text"]
        assert "prev_value" not in body["context"], body["context"]
    else:
        assert f"previous result of {quotes} mg/dL" in body["interpretation_text"], body
        assert body["context"]["prev_value"] == float(quotes), body["context"]
    return body


async def _cards_of(profile_db, obs_id: str) -> list[LabInterpretation]:
    profile_db.expire_all()
    return list((await profile_db.execute(
        select(LabInterpretation).where(LabInterpretation.observation_id == obs_id)
    )).scalars().all())


async def _snapshot(profile_db, obs_id: str) -> tuple:
    (card,) = await _cards_of(profile_db, obs_id)
    return (card.id, card.interpretation_text, card.context_json, card.regeneration_count,
            card.updated_at, card.model_id, card.model_tier)


async def _seed_card(profile_db, obs_id: str, text: str, context: str | None, *,
                     model_id=TEMPLATE_ID, model_tier=TEMPLATE_TIER) -> str:
    card = LabInterpretation(
        id=str(uuid.uuid4()), profile_id=PROFILE_ID, observation_id=obs_id,
        interpretation_text=text, severity_level="normal", advice_text=None,
        citations_json="[]", context_json=context, model_id=model_id, model_tier=model_tier,
        confidence_score=0.85, requires_physician_review=False, safety_validation_json=None,
        regeneration_count=0, viewed_at=datetime(2026, 3, 2, 8, 0, 0),
    )
    profile_db.add(card)
    await profile_db.commit()
    return card.id


def _ctx(prev_value, prev_date, trend="decreasing", **extra) -> str:
    return json.dumps({
        "trend": trend, "historical_count": 1, "comparison_unit": "mg/dL",
        "prev_value": float(prev_value), "prev_date": prev_date.isoformat(), **extra,
    })


async def _audit_rows(master_db) -> list[AuditLog]:
    master_db.expire_all()
    return list((await master_db.execute(
        select(AuditLog).order_by(AuditLog.timestamp, AuditLog.id))).scalars().all())


def _status(row: AuditLog):
    return (json.loads(row.details_json) if row.details_json else {}).get("status")


async def _audit_since(master_db, mark: int) -> list[tuple[str, str | None]]:
    """(event_type, intent) of every audit row written after the first `mark` rows."""
    return [(r.event_type, _status(r)) for r in (await _audit_rows(master_db))[mark:]]


async def _mark(master_db) -> int:
    return len(await _audit_rows(master_db))


STARTED_COMPLETED_VIEW = [
    ("interpretation.generate", "started"), ("interpretation.generate", "completed"),
    ("interpretation.view", None),
]
VIEW_ONLY = [("interpretation.view", None)]
# the one plain row each kind of read writes when it rebuilds nothing
PLAIN_ROW = {"GET": ("interpretation.view", None), "POST": ("interpretation.generate", None)}


def _text_blob(body: dict) -> str:
    return body["interpretation_text"] + (body.get("advice_text") or "") + json.dumps(body["context"])


async def _stored_blob(profile_db, obs_id: str) -> str:
    (card,) = await _cards_of(profile_db, obs_id)
    return (card.interpretation_text or "") + (card.advice_text or "") + (card.context_json or "")


# ── HC-ISC-001: Undo of the earlier result ───────────────────────────────────


@pytest.mark.asyncio
async def test_hc_isc_001_undo_of_the_earlier_result_rebuilds_the_card_with_no_comparison(rdbs):
    profile_db, master_db = rdbs
    earlier = await _seed_obs(profile_db, 250, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    first = await _build_card(profile_db, master_db, current, quotes="250")

    _undo(profile_db, master_db, earlier)
    resp = _read(profile_db, master_db, current, "GET")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "250" not in _text_blob(body), body
    assert "previous result" not in body["interpretation_text"], body["interpretation_text"]
    assert body["context"] == NO_HISTORY, body["context"]
    assert body["id"] != first["id"]
    assert "250" not in await _stored_blob(profile_db, current)
    (row,) = await _cards_of(profile_db, current)
    assert row.id == body["id"] and row.previous_interpretation_id == first["id"]


# ── HC-ISC-002: an edit of the earlier result ────────────────────────────────


@pytest.mark.asyncio
async def test_hc_isc_002_an_edit_of_the_earlier_result_rebuilds_the_card_with_the_new_value(rdbs):
    profile_db, master_db = rdbs
    earlier = await _seed_obs(profile_db, 250, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    first = await _build_card(profile_db, master_db, current, quotes="250")

    _verify(profile_db, master_db, earlier, value=200.0)
    resp = _read(profile_db, master_db, current, "GET")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "previous result of 200 mg/dL" in body["interpretation_text"], body
    assert body["context"]["prev_value"] == 200.0, body["context"]
    assert "250" not in _text_blob(body), body
    assert "250" not in await _stored_blob(profile_db, current)
    assert body["id"] != first["id"]


# ── HC-ISC-003: a legacy card quoting an unverified result ───────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("method", READS)
async def test_hc_isc_003_a_legacy_card_quoting_an_unverified_result_is_rebuilt(rdbs, method):
    profile_db, master_db = rdbs
    await _seed_obs(profile_db, 250, JAN, verified=False)  # made before INTERPRET-PREV-VERIFIED
    current = await _seed_obs(profile_db, 120, MAR)
    old_id = await _seed_card(
        profile_db, current,
        "Your LDL cholesterol is 120 mg/dL. This has decreased from your previous result of "
        "250 mg/dL.",
        _ctx(250, JAN, change=-130.0, change_percent=-52.0),
    )
    resp = _read(profile_db, master_db, current, method)
    assert resp.status_code == _ok(method), resp.text
    body = resp.json()
    assert body["id"] != old_id
    assert "250" not in _text_blob(body), body
    assert body["context"] == NO_HISTORY, body["context"]
    assert "250" not in await _stored_blob(profile_db, current)


# ── HC-ISC-004: Undo of the newest earlier result ────────────────────────────


@pytest.mark.asyncio
async def test_hc_isc_004_undo_of_the_newest_earlier_result_quotes_the_next_one(rdbs):
    profile_db, master_db = rdbs
    older = await _seed_obs(profile_db, 180, DEC)
    january = await _seed_obs(profile_db, 250, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    first = await _build_card(profile_db, master_db, current, quotes="250")

    _undo(profile_db, master_db, january)
    resp = _read(profile_db, master_db, current, "GET")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "previous result of 180 mg/dL" in body["interpretation_text"], body
    assert body["context"]["prev_value"] == 180.0
    assert body["context"]["prev_date"] == DEC.isoformat()
    assert "250" not in _text_blob(body), body
    assert body["id"] != first["id"]
    assert older  # the older row is the one now quoted


@pytest.mark.asyncio
async def test_hc_isc_004b_the_same_value_on_another_date_is_a_different_earlier_result(rdbs):
    # Guards a check that compares the value only: both earlier results read 250.
    profile_db, master_db = rdbs
    await _seed_obs(profile_db, 250, DEC)
    january = await _seed_obs(profile_db, 250, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    first = await _build_card(profile_db, master_db, current, quotes="250")
    assert first["context"]["prev_date"] == JAN.isoformat(), first["context"]

    _undo(profile_db, master_db, january)
    resp = _read(profile_db, master_db, current, "GET")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["context"]["prev_value"] == 250.0
    assert body["context"]["prev_date"] == DEC.isoformat(), body["context"]
    assert body["id"] != first["id"]


# ── HC-ISC-005: the audit rows of the rebuilding GET ─────────────────────────


@pytest.mark.asyncio
async def test_hc_isc_005_a_rebuilding_get_writes_started_completed_then_view(rdbs):
    profile_db, master_db = rdbs
    earlier = await _seed_obs(profile_db, 250, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    await _build_card(profile_db, master_db, current, quotes="250")
    _undo(profile_db, master_db, earlier)

    mark = await _mark(master_db)
    resp = _read(profile_db, master_db, current, "GET")
    assert resp.status_code == 200, resp.text
    assert await _audit_since(master_db, mark) == STARTED_COMPLETED_VIEW
    rows = (await _audit_rows(master_db))[mark:]
    assert (rows[0].entity_type, rows[0].entity_id) == ("observation", current)
    blob = " ".join(
        str(getattr(r, c.name)) for r in rows for c in r.__table__.columns if c.name != "timestamp"
    )
    for leaked in ("250.0", "120.0", "mg/dL", "ldl", "LDL", "previous result", "decreased", "Your "):
        assert leaked not in blob, leaked


# ── HC-ISC-006: no rewrite loop ──────────────────────────────────────────────

LOOP_CASES = [
    pytest.param(250.0, "decreasing", id="decreasing"),
    pytest.param(100.0, "increasing", id="increasing"),
    pytest.param(119.0, "stable", id="stable"),
    pytest.param(None, "unknown", id="no-history"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("older_value,trend", LOOP_CASES)
async def test_hc_isc_006_a_rebuilt_card_is_not_stale_on_the_next_read(rdbs, older_value, trend):
    profile_db, master_db = rdbs
    if older_value is not None:
        await _seed_obs(profile_db, older_value, DEC)
    january = await _seed_obs(profile_db, 90, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    first = await _build_card(profile_db, master_db, current, quotes="90")
    _undo(profile_db, master_db, january)

    rebuilt = _read(profile_db, master_db, current, "GET")
    assert rebuilt.status_code == 200, rebuilt.text
    assert rebuilt.json()["id"] != first["id"]
    assert rebuilt.json()["context"]["trend"] == trend, rebuilt.json()["context"]
    new_id = rebuilt.json()["id"]

    spy = _WriteSpy(profile_db)
    mark = await _mark(master_db)
    methods = ("GET", "POST", "GET", "POST")
    for method in methods:
        resp = _read(profile_db, master_db, current, method)
        assert resp.status_code == _ok(method), resp.text
        assert resp.json()["id"] == new_id, (method, resp.json()["id"])
    assert spy.writes == (0, 0), "a second read wrote"
    spy.close()
    assert await _audit_since(master_db, mark) == [PLAIN_ROW[m] for m in methods], (
        "a second read audited a rebuild")


# ── HC-ISC-007: a card that quotes nothing stays as stored ───────────────────


@pytest.mark.asyncio
async def test_hc_isc_007_pin_a_card_with_no_comparison_is_not_rebuilt_when_one_becomes_possible(rdbs):
    profile_db, master_db = rdbs
    earlier = await _seed_obs(profile_db, 250, JAN, verified=False)
    current = await _seed_obs(profile_db, 120, MAR)
    first = await _build_card(profile_db, master_db, current, quotes=None)

    _verify(profile_db, master_db, earlier)  # a comparison is now possible
    mark = await _mark(master_db)
    resp = _read(profile_db, master_db, current, "GET")
    assert resp.status_code == 200, resp.text
    assert resp.json()["id"] == first["id"]
    assert await _audit_since(master_db, mark) == VIEW_ONLY


# ── HC-ISC-008: a card in agreement ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_isc_008_pin_a_card_in_agreement_is_served_as_stored(rdbs):
    profile_db, master_db = rdbs
    await _seed_obs(profile_db, 250, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    first = await _build_card(profile_db, master_db, current, quotes="250")
    assert _read(profile_db, master_db, current, "GET").status_code == 200  # marks it viewed

    before = await _snapshot(profile_db, current)
    spy = _WriteSpy(profile_db)
    mark = await _mark(master_db)
    for method in ("GET", "POST"):
        resp = _read(profile_db, master_db, current, method)
        assert resp.status_code == _ok(method), resp.text
        assert resp.json()["id"] == first["id"]
    assert spy.writes == (0, 0), "a read of a card in agreement wrote"
    spy.close()
    assert await _snapshot(profile_db, current) == before
    assert await _audit_since(master_db, mark) == [PLAIN_ROW["GET"], PLAIN_ROW["POST"]]


# ── HC-ISC-009: a model-written card is never judged ─────────────────────────

NOT_OURS = [
    pytest.param("llama-3-8b", "standard", id="other-model-other-tier"),
    pytest.param("llama-3-8b", TEMPLATE_TIER, id="other-model-template-tier"),
    pytest.param(TEMPLATE_ID, "standard", id="template-id-other-tier"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("method", READS)
@pytest.mark.parametrize("model_id,model_tier", NOT_OURS)
async def test_hc_isc_009_pin_a_model_written_card_with_a_stale_context_is_served_as_stored(
    rdbs, method, model_id, model_tier
):
    profile_db, master_db = rdbs
    await _seed_obs(profile_db, 250, JAN, verified=False)
    current = await _seed_obs(profile_db, 120, MAR)
    text = "The model says: down from 250 mg/dL, as an educational note."
    card_id = await _seed_card(
        profile_db, current, text, _ctx(250, JAN), model_id=model_id, model_tier=model_tier)
    before = await _snapshot(profile_db, current)
    spy = _WriteSpy(profile_db)
    mark = await _mark(master_db)
    resp = _read(profile_db, master_db, current, method)
    assert resp.status_code == _ok(method), resp.text
    assert resp.json()["id"] == card_id and resp.json()["interpretation_text"] == text
    assert spy.writes[1] == 0, "a flush happened on a model-written card"
    spy.close()
    assert (await _snapshot(profile_db, current))[:4] == before[:4]
    statuses = [s for _, s in await _audit_since(master_db, mark)]
    assert "started" not in statuses and "completed" not in statuses, statuses
    # the rdbs fixture asserts the model was never called


# ── HC-ISC-010: a legacy card whose "previous" is a later result ─────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("method", READS)
async def test_hc_isc_010_a_legacy_card_that_calls_a_later_result_previous_is_rebuilt(rdbs, method):
    profile_db, master_db = rdbs
    january = await _seed_obs(profile_db, 100, JAN)
    await _seed_obs(profile_db, 120, MAR)  # verified, but LATER than the card's own result
    old_id = await _seed_card(
        profile_db, january,
        "Your LDL cholesterol is 100 mg/dL. This has decreased from your previous result of "
        "120 mg/dL.",
        _ctx(120, MAR, change=-20.0, change_percent=-16.7),
    )
    resp = _read(profile_db, master_db, january, method)
    assert resp.status_code == _ok(method), resp.text
    body = resp.json()
    assert body["id"] != old_id
    assert "120" not in _text_blob(body), body
    assert "previous result" not in body["interpretation_text"]
    assert body["context"] == NO_HISTORY, body["context"]
    assert "120" not in await _stored_blob(profile_db, january)


# ── HC-ISC-011: every rebuilding route ───────────────────────────────────────

PANEL_URL = "/interpretations/panels/cmp/interpret"
ROUTES = [pytest.param(r, id=r) for r in ("POST", "grounded", "batch", "panel")]
ROUTE_EVENT = {"POST": "interpretation.generate", "grounded": "interpretation.grounded",
               "batch": "interpretation.batch_generate", "panel": "interpretation.panel_generate"}
ROUTE_OK = {"POST": 201, "grounded": 201, "batch": 200, "panel": 201}


def _fire(route: str, profile_db, master_db, obs_id: str):
    base = f"/interpretations/observations/{obs_id}"
    method, url, kwargs = {
        "POST": ("POST", f"{base}/interpret", {}),
        "grounded": ("POST", f"{base}/interpret-grounded", {}),
        "batch": ("POST", "/interpretations/batch", {"json": {"observation_ids": [obs_id]}}),
        "panel": ("POST", PANEL_URL, {"params": {"collected_at": MAR.isoformat()}}),
    }[route]
    return _http(profile_db, master_db, method, url, **kwargs)


@pytest.mark.asyncio
@pytest.mark.parametrize("route", ROUTES)
async def test_hc_isc_011_every_rebuilding_route_replaces_the_card_and_writes_the_pair(rdbs, route):
    profile_db, master_db = rdbs
    earlier = await _seed_obs(profile_db, 250, JAN, analyte="glucose", with_range=True)
    current = await _seed_obs(profile_db, 120, MAR, analyte="glucose", with_range=True)
    first = await _build_card(profile_db, master_db, current, quotes="250")
    _undo(profile_db, master_db, earlier)

    mark = await _mark(master_db)
    resp = _fire(route, profile_db, master_db, current)
    assert resp.status_code == ROUTE_OK[route], resp.text
    (row,) = await _cards_of(profile_db, current)
    assert row.id != first["id"], "the stale card was served"
    assert row.previous_interpretation_id == first["id"]
    assert "250" not in await _stored_blob(profile_db, current)
    assert "previous result" not in row.interpretation_text
    event_type = ROUTE_EVENT[route]
    assert await _audit_since(master_db, mark) == [(event_type, "started"), (event_type, "completed")]
    if route == "panel":
        started, completed = (await _audit_rows(master_db))[mark:]
        for audit_row in (started, completed):
            assert json.loads(audit_row.details_json)["observation_ids"] == [current]


# ── HC-ISC-012: pins ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("method", READS)
async def test_hc_isc_012_strict_mode_refuses_an_unverified_row_before_any_rebuild(rdbs, method):
    profile_db, master_db = rdbs
    profile_db.add(UserModelSettings(id=str(uuid.uuid4()), profile_id=PROFILE_ID, strict_safety_mode=True))
    await profile_db.commit()
    await _seed_obs(profile_db, 250, JAN, verified=False)
    current = await _seed_obs(profile_db, 120, MAR, verified=False)
    await _seed_card(profile_db, current, "This has decreased from your previous result of 250 mg/dL.",
                     _ctx(250, JAN))
    before = await _snapshot(profile_db, current)
    spy = _WriteSpy(profile_db)
    resp = _read(profile_db, master_db, current, method)
    assert resp.status_code == 409, resp.text
    assert resp.json()["detail"]["code"] == "observation_unverified"
    assert spy.writes == (0, 0)
    spy.close()
    assert await _snapshot(profile_db, current) == before
    assert [e for e, _ in await _audit_since(master_db, 0)] == ["interpretation.unverified_refused"]


UNREADABLE = [
    pytest.param("{not json", id="invalid-json"),
    pytest.param("null", id="json-null"),
    pytest.param('{"prev_value": null}', id="null-prev-value"),
    pytest.param('{"prev_value": "abc", "prev_date": null}', id="non-numeric-prev-value"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("method", READS)
@pytest.mark.parametrize("stored", UNREADABLE)
async def test_hc_isc_012_a_card_whose_stored_context_cannot_be_read_is_served_as_stored(
    rdbs, method, stored
):
    profile_db, master_db = rdbs
    await _seed_obs(profile_db, 250, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    card_id = await _seed_card(profile_db, current, "Your LDL cholesterol is 120 mg/dL.", stored)
    spy = _WriteSpy(profile_db)
    mark = await _mark(master_db)
    resp = _read(profile_db, master_db, current, method)
    assert resp.status_code == _ok(method), resp.text
    assert resp.json()["id"] == card_id
    assert spy.writes[1] == 0
    spy.close()
    statuses = [s for _, s in await _audit_since(master_db, mark)]
    assert "started" not in statuses and "completed" not in statuses, statuses


@pytest.mark.asyncio
@pytest.mark.parametrize("method", READS)
async def test_hc_isc_012_a_withheld_rebuild_keeps_the_old_row_and_serves_none_of_its_text(rdbs, method):
    profile_db, master_db = rdbs
    earlier = await _seed_obs(profile_db, 250, JAN)
    current = await _seed_obs(profile_db, 120, MAR)
    first = await _build_card(profile_db, master_db, current, quotes="250")
    old_text = first["interpretation_text"]
    _undo(profile_db, master_db, earlier)

    before = await _snapshot(profile_db, current)
    mark = await _mark(master_db)
    with patch.object(InterpretModule, "_generate_interpretation",
                      AsyncMock(return_value=(FALSE_DOSING, None))):
        resp = _read(profile_db, master_db, current, method)
    assert resp.status_code == 500, resp.text
    assert resp.json()["detail"] == ESCALATE_TEMPLATE
    assert "250" not in resp.text and "previous result" not in resp.text
    assert old_text not in resp.text
    assert await _snapshot(profile_db, current) == before
    # the rebuild is irreversible, so it opens with a started row; the withheld row closes it
    assert await _audit_since(master_db, mark) == [
        ("interpretation.generate", "started"), ("interpretation.withheld", "completed")]

