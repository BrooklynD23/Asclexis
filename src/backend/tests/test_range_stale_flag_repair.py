"""RANGE-STALE-FLAG-REPAIR: POST /observations/repair-range-flags (option A, plan
docs/plans/2026-12-20-range-followups-plan.md, owner answers RSF-PLAN-Q, RSF-TRIGGER-Q,
RSF-UNPROVEN-Q, RSF-CARDS-Q).

Before #804 a Verify recalculated a row with no flag or a normal word by comparing the value with
the stored bounds raw. For 85 against a pair stored as 99/70 that wrote "L" and is_abnormal true.
Since #804 the pair is read as 70/99, but a plain Verify keeps a non-normal flag, so the row says
"disagrees" although nothing was printed. The route repairs exactly those rows, with an audit trail.

HC-RSF-001  the pure check over a grid (modules.reference_range.stale_range_flag_basis)
HC-RSF-002  a lab-printed flag in the snapshot is never touched
HC-RSF-003  {} is a dry run: counts and ids kept apart, nothing written, one audit row
HC-RSF-004  a repair rewrites flag and is_abnormal and nothing else
HC-RSF-005  audit order (started, commit, events, completed) and contents; no values
HC-RSF-006  a failed started write stops the repair
HC-RSF-007  idempotent
HC-RSF-008  per-profile scoping
HC-RSF-009  real auth: 401 without a session; another profile's session changes nothing
HC-RSF-010  formula match is repaired and recorded as such
HC-RSF-011  the readers agree afterwards
HC-RSF-012  the stale saved card and panel are deleted, and only the matching ones
HC-RSF-013  the old flag is recoverable from the stored row (rollback is exact)
HC-RSF-014  undo then Verify keeps the repaired flag
HC-RSF-015  NULL columns are neither matched nor errors
HC-RSF-016  formula match refused when the flag is not the old formula's
HC-RSF-017  formula match keeps every other guard
HC-RSF-018  card deletion is scoped to the repair and the profile

Every route test goes through HTTP (tests/support/routes.py::route_client) with real per-profile
databases and a real master DB for the audit rows.
"""

from __future__ import annotations

import itertools
import json
import sqlite3
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from fastapi import APIRouter
from sqlalchemy import literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

import api.interpretations as interp_api
import api.observations as obs_api
import models  # noqa: F401  (registers tables on Base.metadata)
from api.interpretations import router as interpretations_router
from api.observations import router as observations_router
from core import security as core_security
from core.auth import create_session_token
from core.database import Base
from core.profile_database import (
    ProfileDatabaseBase,
    ProfileDatabaseConnection,
    get_profile_db_manager,
)
from core.token_revocation import TokenRevocationList
from models import Document, LabInterpretation, Observation
from models.audit import AuditLog
from models.profile import Profile
from models.interpretation import PanelInterpretation
from modules.interpret import SENTENCE_FLAG_RANGE_DISAGREE, SENTENCE_WITHIN, InterpretModule
from modules.knowledge_loader import get_knowledge_loader
from modules.model_selector import ModelSelector
from modules.reference_range import NORMAL_FLAGS, observation_range_status
from tests.support.routes import route_client

PROFILE = "profile-a"
OTHER = "profile-b"
URL = "/observations/repair-range-flags"
REASON = "RANGE-STALE-FLAG-REPAIR"
OBS_AT = datetime(2026, 3, 1, 19, 45)
VERIFIED_AT = datetime(2026, 3, 2, 8, 0)
VALUE = 85.25  # inside the printed 70-99; unique enough to spot in an audit row
ANALYTE = "hemoglobin"

# What the first Verify stores. Only the "flag" key matters to the check.
SNAP_NULL = json.dumps({"value": VALUE, "ref_low": 99.0, "ref_high": 70.0, "flag": None,
                        "is_abnormal": False})
SNAP_NORMAL = json.dumps({"value": VALUE, "flag": "N", "is_abnormal": False})
SNAP_NO_KEY = json.dumps({"value": VALUE, "ref_low": 99.0, "ref_high": 70.0})


def _snap(flag):
    return json.dumps({"value": VALUE, "ref_low": 99.0, "ref_high": 70.0, "flag": flag})


ROOT = APIRouter()
ROOT.include_router(observations_router, prefix="/observations")
ROOT.include_router(interpretations_router, prefix="/interpretations")


# ── HC-RSF-001: the pure check over a grid ───────────────────────────────────

SNAPSHOTS = [
    None, "", "{not json", "null", "[1, 2]", '{"value": 85}', '{"flag": null}', '{"flag": "N"}',
    '{"flag": "NORMAL"}', '{"flag": " normal "}', '{"flag": "L"}', '{"flag": "H"}',
    '{"flag": "LOW"}', '{"flag": "A"}', '{"flag": 5}',
]
FLAGS = [None, "L", "H", "LOW", "l"]
ABNORMALS = [True, False, None]
PAIRS = [(99.0, 70.0), (70.0, 99.0), (99.0, None), (None, 70.0), (None, None), (5.0, 0.0)]
VALUES = [None, -5.0, 0.0, 3.0, 60.0, 70.0, 85.0, 99.0, 120.0]


def _oracle(snapshot, flag, is_abnormal, value, low, high):
    """The plan's checks 1-5, written out independently of the module under test."""
    if value is None or low is None or high is None or not low > high:
        return None
    if flag not in ("L", "H") or is_abnormal is not True:
        return None
    if flag != ("L" if value < low else "H" if value > high else None):
        return None
    if not high <= value <= low:  # inside the pair read low-to-high
        return None
    try:
        parsed = json.loads(snapshot) if snapshot is not None else None
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    if "flag" not in parsed:
        return "formula_match"
    word = parsed["flag"]
    if word is None or (isinstance(word, str) and word.strip().upper() in NORMAL_FLAGS):
        return "proven"
    return None


def _check():
    from modules.reference_range import stale_range_flag_basis
    return stale_range_flag_basis


def test_hc_rsf_001_the_pure_check_answers_only_in_the_documented_cells():
    check = _check()
    answers = {"proven": 0, "formula_match": 0, None: 0}
    for snap, flag, abn, (low, high), value in itertools.product(
        SNAPSHOTS, FLAGS, ABNORMALS, PAIRS, VALUES
    ):
        got = check(snap, flag, abn, value, low, high)
        want = _oracle(snap, flag, abn, value, low, high)
        assert got == want, (snap, flag, abn, value, low, high, got, want)
        answers[got] += 1
    assert answers["proven"] > 0 and answers["formula_match"] > 0  # the grid reaches both cells
    # The cells the plan names, hard-coded so the oracle is not the only judge.
    assert check(SNAP_NULL, "L", True, 85.0, 99.0, 70.0) == "proven"
    assert check(SNAP_NULL, "H", True, 99.0, 99.0, 70.0) == "proven"  # equal to the stored low
    assert check(SNAP_NULL, "H", True, 85.0, 99.0, 70.0) is None  # old formula says L
    assert check(SNAP_NO_KEY, "L", True, 85.0, 99.0, 70.0) == "formula_match"
    assert check('{"flag": "H"}', "L", True, 85.0, 99.0, 70.0) is None  # a printed flag
    assert check(SNAP_NULL, "L", True, 60.0, 99.0, 70.0) is None  # below the true low
    assert check(SNAP_NULL, "L", True, 85.0, 70.0, 99.0) is None  # ordered pair
    assert check(SNAP_NULL, "H", True, 3.0, 5.0, 0.0) is None  # 0.0 is a real bound: 3 is above 0
    assert check(None, "L", True, 85.0, 99.0, 70.0) is None


# ── scaffolding ──────────────────────────────────────────────────────────────


class Vault:
    """Per-profile databases (one file each) and one master DB, all real."""

    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.engines = []
        self.master = None
        self.paths = {}

    async def profile(self, name: str = PROFILE) -> async_sessionmaker:
        path = self.tmp_path / f"{name}.db"
        engine = create_async_engine(
            f"sqlite+aiosqlite:///{path}", connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        async with engine.begin() as conn:
            await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
        self.engines.append(engine)
        self.paths[name] = path
        sm = async_sessionmaker(engine, expire_on_commit=False)
        async with sm() as db:
            db.add(Document(
                id=f"doc-{name}", profile_id=name, path_hash="p" * 64, content_hash="c" * 64,
                doc_type="lab_report", status="verified", imported_at=OBS_AT,
            ))
            await db.commit()
        return sm


@asynccontextmanager
async def _vault_ctx(tmp_path):
    vault = Vault(tmp_path)
    m_engine = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    async with m_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    vault.master = AsyncSession(m_engine, expire_on_commit=False)
    get_knowledge_loader().clear_cache()
    try:
        yield vault
    finally:
        get_knowledge_loader().clear_cache()
        await vault.master.close()
        await m_engine.dispose()
        for engine in vault.engines:
            await engine.dispose()


@pytest_asyncio.fixture
async def vault(tmp_path, monkeypatch):
    """The databases, and a model that raises if anything touches it (no route here calls one)."""
    infer = AsyncMock(side_effect=AssertionError("the model was called"))
    select_model = AsyncMock(side_effect=AssertionError("the model was selected"))
    monkeypatch.setattr(ModelSelector, "run_inference", infer)
    monkeypatch.setattr(ModelSelector, "get_model_for_inference", select_model)
    async with _vault_ctx(tmp_path) as v:
        yield v
    assert infer.await_count == 0 and select_model.await_count == 0


def _stub_rag():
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


def _call(vault, sm, method, url, *, session=PROFILE, soft=False, real_auth=False, **kwargs):
    """One real request through the observations and interpretations routers together."""
    with patch.object(interp_api, "get_rag_module", return_value=_stub_rag()), route_client(
        ROOT, "", profile_id=session, master_db=vault.master, profile_db=sm,
        raise_server_exceptions=not soft, real_auth=real_auth,
    ) as client:
        return client.request(method, url, **kwargs)


def _repair(vault, sm, body=None, **kw):
    return _call(vault, sm, "POST", URL, json={"dry_run": False} if body is None else body, **kw)


async def _seed(sm, *, flag, is_abnormal=True, value=VALUE, low=99.0, high=70.0,
                snapshot=SNAP_NULL, profile=PROFILE, analyte=ANALYTE, version=3,
                doc=None, collected=OBS_AT, obs_id=None) -> str:
    obs_id = obs_id or str(uuid.uuid4())
    async with sm() as db:
        db.add(Observation(
            id=obs_id, profile_id=profile, doc_id=doc or f"doc-{PROFILE}",
            analyte_canonical=analyte, analyte_raw=analyte.title(), value=value, unit="g/dL",
            ref_low=low, ref_high=high, flag=flag, is_abnormal=is_abnormal, user_verified=True,
            verified_at=VERIFIED_AT, version=version, original_value_json=snapshot,
            collected_at=collected,
        ))
        await db.commit()
    return obs_id


def _cols(obs: Observation) -> dict:
    return {c.name: getattr(obs, c.name) for c in Observation.__table__.columns}


async def _all_rows(sm) -> dict[str, dict]:
    async with sm() as db:
        rows = (await db.execute(select(Observation))).scalars().all()
        return {r.id: _cols(r) for r in rows}


async def _row(sm, obs_id) -> dict:
    return (await _all_rows(sm))[obs_id]


async def _cards(sm) -> dict[str, tuple]:
    async with sm() as db:
        rows = (await db.execute(select(LabInterpretation))).scalars().all()
        return {r.observation_id: (r.id, r.interpretation_text, r.updated_at) for r in rows}


async def _panels(sm) -> dict[str, str]:
    async with sm() as db:
        rows = (await db.execute(select(PanelInterpretation))).scalars().all()
        return {r.id: r.observation_ids_json for r in rows}


async def _audit(vault) -> list[AuditLog]:
    vault.master.expire_all()
    rows = await vault.master.execute(select(AuditLog).order_by(literal_column("rowid")))
    return list(rows.scalars().all())


def _details(row: AuditLog) -> dict:
    return json.loads(row.details_json) if row.details_json else {}


async def _events(vault) -> list[AuditLog]:
    return [r for r in await _audit(vault) if r.event_type == "observation.range_flag_repair"]


async def _seed_card(sm, obs_id, text="saved text", profile=PROFILE) -> str:
    card_id = str(uuid.uuid4())
    async with sm() as db:
        db.add(LabInterpretation(
            id=card_id, profile_id=profile, observation_id=obs_id, interpretation_text=text,
            severity_level="normal", advice_text=None, citations_json="[]", context_json=None,
            model_id=InterpretModule.MODEL_ID_TEMPLATE, model_tier=InterpretModule.MODEL_TIER_TEMPLATE,
            confidence_score=0.85, requires_physician_review=False, regeneration_count=0,
        ))
        await db.commit()
    return card_id


async def _seed_panel(sm, ids_json: str, profile=PROFILE, name="cbc") -> str:
    panel_id = str(uuid.uuid4())
    async with sm() as db:
        db.add(PanelInterpretation(
            id=panel_id, profile_id=profile, panel_name=name, collected_at=OBS_AT,
            observation_ids_json=ids_json, summary_text="saved summary", overall_status="normal",
            citations_json="[]", model_id=InterpretModule.MODEL_ID_TEMPLATE, confidence_score=0.8,
        ))
        await db.commit()
    return panel_id


# ── HC-RSF-002: a lab-printed flag is never touched ──────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_002_a_flag_the_snapshot_shows_the_lab_printed_is_never_touched(vault):
    sm = await vault.profile()
    ids = {}
    for printed in ("L", "H", "LOW", "HH", "A"):
        ids[printed] = await _seed(sm, flag="L", snapshot=_snap(printed))
    before = await _all_rows(sm)

    resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["proven_count"] == 0 and body["formula_match_count"] == 0, body
    assert body["proven_ids"] == [] and body["formula_match_ids"] == []
    assert await _all_rows(sm) == before  # every column of every row
    assert await _events(vault) == []


# ── HC-RSF-003: {} is a dry run ──────────────────────────────────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("body", [{}, {"dry_run": True}, None], ids=["empty", "explicit", "no-body"])
async def test_hc_rsf_003_an_empty_body_is_a_dry_run_that_reports_both_counts(vault, body):
    sm = await vault.profile()
    proven = await _seed(sm, flag="L", snapshot=SNAP_NULL)
    match = await _seed(sm, flag="L", snapshot=SNAP_NO_KEY)
    await _seed(sm, flag="L", snapshot=_snap("L"))  # printed: counted nowhere
    card = await _seed_card(sm, proven)
    panel = await _seed_panel(sm, json.dumps([proven]))
    before = await _all_rows(sm)

    kwargs = {} if body is None else {"json": body}
    resp = _call(vault, sm, "POST", URL, **kwargs)
    assert resp.status_code == 200, resp.text
    out = resp.json()
    assert out["dry_run"] is True
    assert out["proven_count"] == 1 and out["formula_match_count"] == 1, out
    assert out["proven_ids"] == [proven] and out["formula_match_ids"] == [match], out
    assert await _all_rows(sm) == before  # column for column
    assert (await _cards(sm))[proven][0] == card and panel in await _panels(sm)

    (row,) = await _audit(vault)  # one audit row, no observation events
    assert row.event_type == "profile.range_flag_repair"
    assert _details(row) == {
        "reason": REASON, "trigger": "dry_run", "observation_count": 1, "match_count": 1,
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("flag", ["false", "no", "off", "0", 0, "n", None],
                         ids=["str-false", "str-no", "str-off", "str-0", "int-0", "str-n", "null"])
async def test_hc_rsf_003b_a_dry_run_that_is_not_a_real_boolean_is_422_and_changes_nothing(vault, flag):
    """`dry_run` is strict: pydantic's lax bool would read "false", "no", "off", "0", 0 or "n"
    as False and start a repair. Would not notice: a client that sends the right JSON false
    (HC-RSF-004 owns that)."""
    sm = await vault.profile()
    await _seed(sm, flag="L", snapshot=SNAP_NULL)
    before = await _all_rows(sm)
    resp = _call(vault, sm, "POST", URL, soft=True, json={"dry_run": flag})
    assert resp.status_code == 422, resp.text
    assert await _all_rows(sm) == before and await _audit(vault) == []


# ── HC-RSF-004: a repair rewrites flag and is_abnormal, nothing else ─────────


@pytest.mark.asyncio
async def test_hc_rsf_004_a_repair_changes_only_the_flag_and_is_abnormal(vault):
    sm = await vault.profile()
    obs_id = await _seed(sm, flag="L", snapshot=SNAP_NULL, version=3)
    other = await _seed(sm, flag=None, is_abnormal=False, value=80.0, low=70.0, high=99.0,
                        snapshot=None)
    before = await _all_rows(sm)

    resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text
    assert resp.json()["proven_ids"] == [obs_id] and resp.json()["dry_run"] is False

    after = await _all_rows(sm)
    assert after[obs_id]["flag"] is None and after[obs_id]["is_abnormal"] is False
    changed = {k for k in before[obs_id] if before[obs_id][k] != after[obs_id][k]}
    assert changed <= {"flag", "is_abnormal", "updated_at"}, changed
    for kept in ("value", "ref_low", "ref_high", "original_value_json", "user_verified",
                 "verified_at", "version"):
        assert after[obs_id][kept] == before[obs_id][kept], kept
    assert after[other] == before[other]


# ── HC-RSF-005: audit order and contents ─────────────────────────────────────


def _flags_on_disk(path) -> dict:
    con = sqlite3.connect(path)
    try:
        return dict(
            (i, (f, a)) for i, f, a in con.execute("select id, flag, is_abnormal from observations")
        )
    finally:
        con.close()


@pytest.mark.asyncio
async def test_hc_rsf_005_started_is_committed_before_the_write_and_nothing_leaks(vault):
    sm = await vault.profile()
    proven = await _seed(sm, flag="L", snapshot=SNAP_NULL)
    match = await _seed(sm, flag="L", snapshot=SNAP_NO_KEY)
    card = await _seed_card(sm, proven)
    panel = await _seed_panel(sm, json.dumps([match]))
    path = vault.paths[PROFILE]
    seen: list[tuple] = []

    real_intent, real_event = obs_api.audit_intent, obs_api.log_observation_event

    async def spy_intent(db, status, log_fn, **kw):
        seen.append(("intent", status, _flags_on_disk(path), len(await _audit(vault)),
                     len(await _events(vault))))
        return await real_intent(db, status, log_fn, **kw)

    async def spy_event(*args, **kw):
        seen.append(("event", None, _flags_on_disk(path), len(await _audit(vault)), 0))
        return await real_event(*args, **kw)

    with patch.object(obs_api, "audit_intent", spy_intent), \
            patch.object(obs_api, "log_observation_event", spy_event):
        resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text

    kinds = [(k, s) for k, s, *_ in seen]
    assert kinds == [("intent", "started"), ("event", None), ("event", None),
                     ("intent", "completed")], kinds
    unrepaired = {proven: ("L", True), match: ("L", True)}
    repaired = {proven: (None, False), match: (None, False)}
    assert seen[0][2] == unrepaired and seen[0][3] == 0  # nothing written, nothing audited yet
    assert seen[1][2] == repaired and seen[2][2] == repaired  # profile committed before events
    assert seen[3][2] == repaired and seen[3][4] == 2  # both events exist before "completed"
    assert (await _cards(sm)) == {} and (await _panels(sm)) == {}
    assert card and panel

    rows = await _audit(vault)
    assert [r.event_type for r in rows] == [
        "profile.range_flag_repair", "observation.range_flag_repair",
        "observation.range_flag_repair", "profile.range_flag_repair",
    ]
    started, ev_a, ev_b, completed = (_details(r) for r in rows)
    assert started == {
        "status": "started", "reason": REASON, "trigger": "repair",
        "observation_ids": [proven, match], "observation_count": 1, "match_count": 1,
    }
    assert completed == {
        "status": "completed", "reason": REASON, "trigger": "repair",
        "observation_count": 1, "match_count": 1, "item_count": 2,
    }
    by_id = {r.entity_id: _details(r) for r in rows[1:3]}
    for obs_id, basis in ((proven, "proven"), (match, "formula_match")):
        assert by_id[obs_id] == {
            "changed_fields": ["flag", "is_abnormal"], "reason": REASON, "decision": basis,
        }, by_id[obs_id]
    blob = " ".join(r.details_json or "" for r in rows) + " ".join(r.action or "" for r in rows)
    assert "_scrubbed" not in blob
    for secret in (str(VALUE), ANALYTE, "Hemoglobin", "99.0", "70.0", "g/dL"):
        assert secret not in blob, secret
    assert ev_a and ev_b


# ── HC-RSF-006: a failed started write stops the repair ──────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_006_a_failed_started_audit_write_changes_nothing(vault):
    sm = await vault.profile()
    obs_id = await _seed(sm, flag="L", snapshot=SNAP_NULL)
    await _seed_card(sm, obs_id)
    await _seed_panel(sm, json.dumps([obs_id]))
    rows_before, cards_before, panels_before = await _all_rows(sm), await _cards(sm), await _panels(sm)
    real_intent = obs_api.audit_intent

    async def failing(db, status, log_fn, **kw):
        if status == "started":
            raise RuntimeError("audit store unavailable")
        return await real_intent(db, status, log_fn, **kw)

    with patch.object(obs_api, "audit_intent", failing):
        resp = _repair(vault, sm, soft=True)
    assert resp.status_code == 500, resp.text
    assert await _all_rows(sm) == rows_before
    assert await _cards(sm) == cards_before and await _panels(sm) == panels_before
    assert await _events(vault) == []


# ── HC-RSF-007: idempotent ───────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_007_a_second_repair_changes_and_audits_nothing_per_row(vault):
    sm = await vault.profile()
    await _seed(sm, flag="L", snapshot=SNAP_NULL)
    await _seed(sm, flag="L", snapshot=SNAP_NO_KEY)
    assert _repair(vault, sm).status_code == 200
    after_first, events_first = await _all_rows(sm), len(await _events(vault))
    assert events_first == 2

    resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text
    assert resp.json()["proven_count"] == 0 and resp.json()["formula_match_count"] == 0
    assert await _all_rows(sm) == after_first  # not even updated_at moved
    assert len(await _events(vault)) == events_first


# ── HC-RSF-008: per-profile scoping ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_008_a_session_for_a_changes_only_a(vault):
    sm_a, sm_b = await vault.profile(PROFILE), await vault.profile(OTHER)
    a_row = await _seed(sm_a, flag="L", snapshot=SNAP_NULL)
    # a row stored under another profile id inside A's own database is not A's
    stranger = await _seed(sm_a, flag="L", snapshot=SNAP_NULL, profile=OTHER)
    b_row = await _seed(sm_b, flag="L", snapshot=SNAP_NULL, profile=OTHER, doc=f"doc-{OTHER}")
    stranger_before, b_before = (await _row(sm_a, stranger)), await _all_rows(sm_b)

    resp = _repair(vault, sm_a)
    assert resp.status_code == 200, resp.text
    assert resp.json()["proven_ids"] == [a_row]
    assert (await _row(sm_a, a_row))["flag"] is None
    assert await _row(sm_a, stranger) == stranger_before
    assert await _all_rows(sm_b) == b_before and b_before[b_row]["flag"] == "L"


# ── HC-RSF-009: real auth ────────────────────────────────────────────────────


@pytest.mark.asyncio
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer not-a-jwt"}],
                         ids=["no-token", "malformed-token"])
@pytest.mark.parametrize("body", [{}, {"dry_run": False}], ids=["dry", "repair"])
async def test_hc_rsf_009_no_session_is_401_and_nothing_changes(vault, headers, body):
    sm = await vault.profile()
    await _seed(sm, flag="L", snapshot=SNAP_NULL)
    before = await _all_rows(sm)
    resp = _call(vault, sm, "POST", URL, real_auth=True, json=body, headers=headers)
    assert resp.status_code == 401, resp.text
    assert await _all_rows(sm) == before and await _audit(vault) == []


@pytest.mark.asyncio
async def test_hc_rsf_009b_another_profiles_session_cannot_reach_as_rows(vault):
    """Would not notice: ProfileDbSession routing a session to its own vault. `route_client`
    always hands the route A's database, so this proves only the route's profile_id filter;
    HC-RSF-009c owns the routing."""
    sm = await vault.profile(PROFILE)
    await _seed(sm, flag="L", snapshot=SNAP_NULL)  # profile-a's row
    before = await _all_rows(sm)
    for body in ({}, {"dry_run": False}):
        resp = _call(vault, sm, "POST", URL, session=OTHER, json=body)
        assert resp.status_code == 200, resp.text
        assert resp.json()["proven_count"] == 0 and resp.json()["formula_match_count"] == 0
    assert await _all_rows(sm) == before


def _open_vault(monkeypatch, profile_id: str, sm: async_sessionmaker) -> None:
    """Make `sm` the profile's open vault in the real manager, as login does."""
    connection = ProfileDatabaseConnection(
        profile_id=profile_id, engine=sm.kw["bind"], session_maker=sm, _encryption_key=b"0" * 32,
    )
    monkeypatch.setitem(get_profile_db_manager()._connections, profile_id, connection)


@pytest.mark.asyncio
async def test_hc_rsf_009c_a_real_session_for_b_is_routed_to_bs_vault_and_leaves_a_alone(
    vault, monkeypatch
):
    """The real bearer check and the REAL `get_profile_db_session`: no profile-DB override.
    Both vaults are open connections in the real manager and the token is minted by the real
    `create_session_token` for B. The repair must change B's row in B's file and nothing in A's.
    Would not notice: a SQLCipher key (the suite runs unencrypted), or a token for a profile
    whose vault is not open (that is a 401 from the manager, not exercised here)."""
    monkeypatch.setattr(core_security, "_jwt_secret_cache", "test-secret-" + "x" * 32)
    monkeypatch.setattr(core_security, "_jwt_revocation_list",
                        TokenRevocationList(vault.tmp_path / "revocations" / ".jwt_revoked.json"))
    sm_a, sm_b = await vault.profile(PROFILE), await vault.profile(OTHER)
    for who in (PROFILE, OTHER):
        vault.master.add(Profile(id=who, display_name=who, encryption_key_id="k" * 36,
                                 created_at=OBS_AT, updated_at=OBS_AT))
    await vault.master.commit()
    for who, sm in ((PROFILE, sm_a), (OTHER, sm_b)):
        _open_vault(monkeypatch, who, sm)
    a_row = await _seed(sm_a, flag="L", snapshot=SNAP_NULL)
    b_row = await _seed(sm_b, flag="L", snapshot=SNAP_NULL, profile=OTHER, doc=f"doc-{OTHER}")
    a_before = await _all_rows(sm_a)
    token_b = create_session_token(SimpleNamespace(id=OTHER, display_name=OTHER)).access_token
    headers = {"Authorization": f"Bearer {token_b}"}

    dry = _call(vault, None, "POST", URL, real_auth=True, headers=headers, json={})
    assert dry.status_code == 200, dry.text
    assert dry.json()["proven_ids"] == [b_row]  # B's vault was read, not A's
    assert await _all_rows(sm_a) == a_before

    resp = _call(vault, None, "POST", URL, real_auth=True, headers=headers, json={"dry_run": False})
    assert resp.status_code == 200, resp.text
    assert resp.json()["proven_ids"] == [b_row]
    assert await _all_rows(sm_a) == a_before and a_before[a_row]["flag"] == "L"
    b_after = await _row(sm_b, b_row)
    assert b_after["flag"] is None and b_after["is_abnormal"] is False


# ── HC-RSF-010 / 016 / 017: the formula-match path ───────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_010_a_formula_match_is_repaired_and_recorded_as_one(vault):
    sm = await vault.profile()
    obs_id = await _seed(sm, flag="L", snapshot=SNAP_NO_KEY)
    resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text
    out = resp.json()
    assert out["formula_match_count"] == 1 and out["formula_match_ids"] == [obs_id], out
    assert out["proven_count"] == 0 and out["proven_ids"] == [], out
    row = await _row(sm, obs_id)
    assert row["flag"] is None and row["is_abnormal"] is False
    (event,) = await _events(vault)
    assert event.entity_id == obs_id and _details(event)["decision"] == "formula_match"


@pytest.mark.asyncio
async def test_hc_rsf_016_a_formula_match_is_refused_when_the_flag_is_not_the_old_formulas(vault):
    sm = await vault.profile()
    # 85.25 against 99/70: the old formula says "L"; 99 (the stored low): it says "H"
    for flag in ("H", "LOW", "HH", "A", "l"):
        await _seed(sm, flag=flag, snapshot=SNAP_NO_KEY)
    await _seed(sm, flag="L", snapshot=SNAP_NO_KEY, value=99.0)
    await _seed(sm, flag="H", snapshot=SNAP_NO_KEY, value=99.0, is_abnormal=True, low=99.0, high=70.0)
    before = await _all_rows(sm)
    resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text
    out = resp.json()
    # the one row that is a real match: value 99 with flag "H"
    assert out["proven_count"] == 0 and out["formula_match_count"] == 1, out
    after = await _all_rows(sm)
    refused = [i for i in before if i not in out["formula_match_ids"]]
    assert len(refused) == 6 and all(after[i] == before[i] for i in refused)


@pytest.mark.asyncio
async def test_hc_rsf_017_a_formula_match_keeps_every_other_guard(vault):
    sm = await vault.profile()
    await _seed(sm, flag="L", snapshot=SNAP_NO_KEY, low=70.0, high=99.0)  # ordered pair
    await _seed(sm, flag="H", snapshot=SNAP_NO_KEY, value=120.0)  # outside the pair
    await _seed(sm, flag="L", snapshot=SNAP_NO_KEY, value=60.0)  # below the true low
    await _seed(sm, flag="L", snapshot=SNAP_NO_KEY, is_abnormal=False)
    await _seed(sm, flag="L", snapshot=SNAP_NO_KEY, is_abnormal=None)
    await _seed(sm, flag="L", snapshot=SNAP_NO_KEY, value=None)
    await _seed(sm, flag="L", snapshot=SNAP_NO_KEY, low=99.0, high=None)  # one bound
    before = await _all_rows(sm)
    resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text
    assert resp.json()["proven_count"] == 0 and resp.json()["formula_match_count"] == 0
    assert await _all_rows(sm) == before


# ── HC-RSF-011: the readers agree afterwards ─────────────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_011_every_reader_agrees_after_the_repair(vault):
    sm = await vault.profile()
    obs_id = await _seed(sm, flag="L", snapshot=SNAP_NULL)

    def read():
        one = _call(vault, sm, "GET", f"/observations/{obs_id}").json()
        trend = _call(vault, sm, "GET", f"/observations/trends/{ANALYTE}").json()
        return one, trend["data_points"][0]

    one, point = read()  # before: the bug, so the assertions below can fail
    assert one["flag"] == "L" and point["flag_range_disagree"] is True
    assert observation_range_status("L", one["value"], one["ref_low"], one["ref_high"]) == "disagrees"

    assert _repair(vault, sm).status_code == 200
    one, point = read()
    assert one["flag"] is None and one["is_abnormal"] is False
    assert observation_range_status(
        one["flag"], one["value"], one["ref_low"], one["ref_high"]
    ) == "within"
    assert point["flag"] is None and point["is_abnormal"] is False
    assert point["flag_range_disagree"] is False
    listed = _call(vault, sm, "GET", "/observations/?abnormal_only=true").json()
    assert [r["id"] for r in listed] == []


# ── HC-RSF-012: the stale saved card and panel ───────────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_012_the_saved_card_and_panel_are_deleted_and_rebuilt_on_view(vault):
    sm = await vault.profile()
    obs_id = await _seed(sm, flag="L", snapshot=SNAP_NULL)
    fine = await _seed(sm, flag=None, is_abnormal=False, value=80.0, low=70.0, high=99.0,
                       snapshot=None, analyte="ferritin")
    # the cards the module itself writes today
    for target in (obs_id, fine):
        made = _call(vault, sm, "POST", f"/interpretations/observations/{target}/interpret")
        assert made.status_code == 201, made.text

    # BEFORE the repair: the stale card exists and is served
    before = _call(vault, sm, "GET", f"/interpretations/observations/{obs_id}/interpretation")
    assert before.status_code == 200, before.text
    assert SENTENCE_FLAG_RANGE_DISAGREE in before.json()["interpretation_text"]

    hit = await _seed_panel(sm, json.dumps([obs_id, fine]))
    only_fine = await _seed_panel(sm, json.dumps([fine]), name="lipid")
    substring = await _seed_panel(sm, json.dumps([obs_id + "-x"]), name="cmp")  # not a member
    garbage = await _seed_panel(sm, "not json at all", name="thyroid")
    fine_card = (await _cards(sm))[fine]

    resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text
    assert obs_id not in await _cards(sm)
    panels = await _panels(sm)
    assert hit not in panels
    assert {only_fine, substring, garbage} <= set(panels)
    assert (await _cards(sm))[fine] == fine_card  # another row's card is untouched

    gone = _call(vault, sm, "GET", f"/interpretations/observations/{obs_id}/interpretation")
    assert gone.status_code == 404
    rebuilt = _call(vault, sm, "POST", f"/interpretations/observations/{obs_id}/interpret")
    assert rebuilt.status_code == 201, rebuilt.text
    text = rebuilt.json()["interpretation_text"]
    assert SENTENCE_WITHIN in text and SENTENCE_FLAG_RANGE_DISAGREE not in text, text


# ── HC-RSF-013: the rollback is exact ────────────────────────────────────────


def _raw_formula(value, low, high):
    """The old recalculation: compare with the stored bounds as they are."""
    if low is not None and value < low:
        return "L", True
    if high is not None and value > high:
        return "H", True
    return None, False


@pytest.mark.asyncio
async def test_hc_rsf_013_the_old_flag_is_recoverable_from_the_stored_row(vault):
    sm = await vault.profile()
    seeded: dict[str, tuple] = {}
    snapshots = [SNAP_NULL, SNAP_NORMAL, SNAP_NO_KEY, '{"flag": " normal "}']
    for snap, (flag, value) in itertools.product(
        snapshots, [("L", 85.25), ("L", 70.0), ("H", 99.0), ("L", 98.9), ("H", 85.25)]
    ):
        seeded[await _seed(sm, flag=flag, value=value, snapshot=snap)] = (flag, True)
    resp = _repair(vault, sm)
    assert resp.status_code == 200, resp.text
    repaired = set(resp.json()["proven_ids"]) | set(resp.json()["formula_match_ids"])
    assert repaired, "the grid repaired nothing"
    rows = await _all_rows(sm)
    for obs_id in repaired:
        row = rows[obs_id]
        assert _raw_formula(row["value"], row["ref_low"], row["ref_high"]) == seeded[obs_id], row
    for obs_id in set(seeded) - repaired:  # every refusal kept its flag
        assert (rows[obs_id]["flag"], rows[obs_id]["is_abnormal"]) == seeded[obs_id]


# ── HC-RSF-014: undo then Verify keeps the repair ────────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_014_undo_then_verify_keeps_the_repaired_flag(vault):
    sm = await vault.profile()
    obs_id = await _seed(sm, flag="L", snapshot=SNAP_NULL)
    assert _repair(vault, sm).status_code == 200
    assert _call(vault, sm, "POST", f"/observations/{obs_id}/unverify").status_code == 200
    assert _call(vault, sm, "POST", f"/observations/{obs_id}/verify", json={}).status_code == 200
    row = await _row(sm, obs_id)
    assert row["flag"] is None and row["is_abnormal"] is False and row["user_verified"] is True


# ── HC-RSF-015: NULL columns ─────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_015_null_columns_are_neither_matched_nor_errors(vault):
    sm = await vault.profile()
    good = await _seed(sm, flag="L", snapshot=SNAP_NULL)
    await _seed(sm, flag=None, snapshot=SNAP_NULL)
    await _seed(sm, flag="L", is_abnormal=None, snapshot=SNAP_NULL)
    await _seed(sm, flag="L", value=None, snapshot=SNAP_NULL)
    await _seed(sm, flag="L", snapshot=None)
    await _seed(sm, flag="L", low=None, snapshot=SNAP_NULL)
    await _seed(sm, flag="L", high=None, snapshot=SNAP_NULL)
    before = await _all_rows(sm)
    for body in ({}, {"dry_run": False}):
        resp = _call(vault, sm, "POST", URL, json=body)
        assert resp.status_code == 200, resp.text
        assert resp.json()["proven_ids"] == [good] and resp.json()["formula_match_count"] == 0
    after = await _all_rows(sm)
    assert {i: r for i, r in after.items() if i != good} == {i: r for i, r in before.items() if i != good}
    assert after[good]["flag"] is None


# ── HC-RSF-018: card deletion is scoped ──────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_rsf_018_card_deletion_stays_inside_the_repair_and_the_profile(vault):
    sm_a, sm_b = await vault.profile(PROFILE), await vault.profile(OTHER)
    shared = str(uuid.uuid4())  # the same observation id in both vaults
    a_row = await _seed(sm_a, flag="L", snapshot=SNAP_NULL, obs_id=shared)
    await _seed(sm_b, flag="L", snapshot=SNAP_NULL, profile=OTHER, doc=f"doc-{OTHER}", obs_id=shared)
    printed = await _seed(sm_a, flag="L", snapshot=_snap("L"))  # not repaired: its card stays
    for sm, who in ((sm_a, PROFILE), (sm_b, OTHER)):
        await _seed_card(sm, shared, profile=who)
        await _seed_panel(sm, json.dumps([shared]), profile=who)
    await _seed_card(sm_a, printed)
    # rows another profile id owns, stored inside A's database, point at A's repaired id too
    await _seed_card(sm_a, str(uuid.uuid4()), profile=OTHER)
    foreign_panel = await _seed_panel(sm_a, json.dumps([a_row]), profile=OTHER, name="lipid")
    a_cards, a_panels = await _cards(sm_a), await _panels(sm_a)
    b_cards, b_panels, b_rows = await _cards(sm_b), await _panels(sm_b), await _all_rows(sm_b)

    dry = _call(vault, sm_a, "POST", URL, json={})
    assert dry.status_code == 200 and dry.json()["proven_ids"] == [a_row]
    assert await _cards(sm_a) == a_cards and await _panels(sm_a) == a_panels  # a dry run deletes none

    assert _repair(vault, sm_a).status_code == 200
    cards = await _cards(sm_a)
    assert shared not in cards and printed in cards and len(cards) == len(a_cards) - 1
    panels = await _panels(sm_a)
    assert foreign_panel in panels and len(panels) == len(a_panels) - 1
    assert await _cards(sm_b) == b_cards and await _panels(sm_b) == b_panels
    assert await _all_rows(sm_b) == b_rows
