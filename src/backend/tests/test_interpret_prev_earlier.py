"""INTERPRET-PREV-EARLIER: an interpretation card's "previous result" is the newest
verified result collected BEFORE the card's own result (owner-decisions B-Q3,
"previous = earlier only"). Never a newer one, never one with the same timestamp,
and a current row with no date reads no history.

HC-IPE-001: a newer verified result and an undated one are not "previous".
HC-IPE-002: control, the earlier verified result is quoted (the test can see the sentence).
HC-IPE-003: the middle of three results compares with the earlier one, not the newer one.
HC-IPE-004: five newer rows do not crowd out the earlier one (the date condition runs in
  SQL before LIMIT 5, not in Python after it).
HC-IPE-005: a current row with no date reads no history.
HC-IPE-006: two results with the same timestamp do not quote each other.
HC-IPE-007: the batch route and the stored card read back by GET.

All over HTTP: the fakes in test_interpret_history_units.py ignore the WHERE clause and
cannot see this condition.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool

import models  # noqa: F401  (registers tables on Base.metadata)
from api.interpretations import router as interpretations_router
from core.auth import get_profile_db_session
from core.database import Base
from core.profile_database import ProfileDatabaseBase
from models import Observation
from modules.knowledge_loader import get_knowledge_loader
from tests.support.routes import route_client

PROFILE_ID = "profile-a"  # route_client's default session profile_id
NO_HISTORY = {"trend": "unknown", "historical_count": 0, "comparison_unit": "mg/dL"}


def _obs(value, collected_at) -> Observation:
    return Observation(
        id=str(uuid.uuid4()), profile_id=PROFILE_ID, doc_id=str(uuid.uuid4()),
        analyte_canonical="ldl_cholesterol", analyte_raw="LDL Cholesterol",
        value=float(value), unit="mg/dL", ref_low=None, ref_high=None, ref_range_text=None,
        flag=None, is_abnormal=False, collected_at=collected_at, user_verified=True,
    )


@pytest_asyncio.fixture
async def dbs():
    # Engine setup copied from tests/test_no_range_wording.py (not imported across modules).
    async def _engine_session(base):
        engine = create_async_engine(
            "sqlite+aiosqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        async with engine.begin() as conn:
            await conn.run_sync(base.metadata.create_all)
        return AsyncSession(engine, expire_on_commit=False), engine

    profile_db, p_engine = await _engine_session(ProfileDatabaseBase)
    master_db, m_engine = await _engine_session(Base)
    loader = get_knowledge_loader()
    loader.clear_cache()  # the process-wide cache would hide the master DB rows
    try:
        yield profile_db, master_db
    finally:
        loader.clear_cache()
        await profile_db.close()
        await master_db.close()
        await p_engine.dispose()
        await m_engine.dispose()


async def _seed(profile_db, *rows) -> None:
    profile_db.add_all(rows)
    await profile_db.commit()


def _client(profile_db, master_db):
    cm = route_client(
        interpretations_router, "/interpretations", profile_id=PROFILE_ID, master_db=master_db
    )

    async def _override_profile_db():
        return profile_db

    client = cm.__enter__()
    client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
    return cm, client


async def _post_interpret(profile_db, master_db, obs_id):
    cm, client = _client(profile_db, master_db)
    try:
        return client.post(f"/interpretations/observations/{obs_id}/interpret")
    finally:
        cm.__exit__(None, None, None)


# ── HC-IPE-001 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipe_001_newer_and_undated_rows_are_not_previous(dbs):
    profile_db, master_db = dbs
    january = _obs(100, datetime(2026, 1, 1, 9, 0, 0))
    march = _obs(120, datetime(2026, 3, 1, 9, 0, 0))
    undated = _obs(777, None)
    await _seed(profile_db, january, march, undated)

    resp = await _post_interpret(profile_db, master_db, january.id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    text = body["interpretation_text"]
    assert "previous result" not in text, text
    assert "120" not in text, text
    assert "777" not in text, text
    assert body["context"] == NO_HISTORY, body["context"]


# ── HC-IPE-002 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipe_002_earlier_verified_row_is_quoted(dbs):
    profile_db, master_db = dbs
    january = _obs(100, datetime(2026, 1, 1, 9, 0, 0))
    march = _obs(120, datetime(2026, 3, 1, 9, 0, 0))
    await _seed(profile_db, january, march)

    resp = await _post_interpret(profile_db, master_db, march.id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert "This has increased from your previous result of 100 mg/dL." in (
        body["interpretation_text"]
    ), body["interpretation_text"]
    assert body["context"]["prev_value"] == 100.0, body["context"]
    assert body["context"]["prev_date"] == "2026-01-01T09:00:00", body["context"]


# ── HC-IPE-003 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipe_003_middle_result_compares_with_the_earlier_one(dbs):
    profile_db, master_db = dbs
    january = _obs(100, datetime(2026, 1, 1, 9, 0, 0))
    february = _obs(110, datetime(2026, 2, 1, 9, 0, 0))
    march = _obs(120, datetime(2026, 3, 1, 9, 0, 0))
    await _seed(profile_db, january, february, march)

    resp = await _post_interpret(profile_db, master_db, february.id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    text = body["interpretation_text"]
    assert "previous result of 100 mg/dL" in text, text
    assert "120" not in text, text
    assert body["context"]["prev_value"] == 100.0, body["context"]
    assert body["context"]["historical_count"] == 1, body["context"]


# ── HC-IPE-004 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipe_004_newer_rows_do_not_crowd_out_the_earlier_one(dbs):
    profile_db, master_db = dbs
    older = _obs(100, datetime(2025, 1, 1, 9, 0, 0))
    current = _obs(110, datetime(2025, 2, 1, 9, 0, 0))
    newer = [
        _obs(900 + i, datetime(2025, 3, day, 9, 0, 0))
        for i, day in enumerate((6, 11, 16, 21, 26), start=1)
    ]
    await _seed(profile_db, older, current, *newer)

    resp = await _post_interpret(profile_db, master_db, current.id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    text = body["interpretation_text"]
    assert "previous result of 100 mg/dL" in text, text
    blob = text + json.dumps(body["context"])
    for v in range(901, 906):
        assert str(v) not in blob, (v, blob)
    assert body["context"]["historical_count"] == 1, body["context"]
    assert body["context"]["prev_date"] == "2025-01-01T09:00:00", body["context"]


# ── HC-IPE-005 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipe_005_undated_current_row_reads_no_history(dbs):
    profile_db, master_db = dbs
    current = _obs(100, None)
    dated = _obs(120, datetime(2026, 3, 1, 9, 0, 0))
    await _seed(profile_db, current, dated)

    resp = await _post_interpret(profile_db, master_db, current.id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    text = body["interpretation_text"]
    assert "previous result" not in text, text
    assert "120" not in text, text
    assert body["context"] == NO_HISTORY, body["context"]


# ── HC-IPE-006 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipe_006_same_timestamp_rows_do_not_quote_each_other(dbs):
    profile_db, master_db = dbs
    stamp = datetime(2026, 2, 1, 9, 0, 0)
    first = _obs(120, stamp)
    second = _obs(130, stamp)
    await _seed(profile_db, first, second)

    for row, other in ((first, "130"), (second, "120")):
        resp = await _post_interpret(profile_db, master_db, row.id)
        assert resp.status_code == 201, resp.text
        body = resp.json()
        text = body["interpretation_text"]
        assert "previous result" not in text, text
        assert other not in text, text
        assert body["context"] == NO_HISTORY, body["context"]


# ── HC-IPE-007 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipe_007_batch_route_and_stored_card(dbs):
    profile_db, master_db = dbs
    january = _obs(100, datetime(2026, 1, 1, 9, 0, 0))
    march = _obs(120, datetime(2026, 3, 1, 9, 0, 0))
    await _seed(profile_db, january, march)

    cm, client = _client(profile_db, master_db)
    try:
        batch = client.post("/interpretations/batch", json={"observation_ids": [january.id]})
        assert batch.status_code == 200, batch.text
        assert batch.json()["successful"] == [january.id], batch.json()

        got = client.get(f"/interpretations/observations/{january.id}/interpretation")
    finally:
        cm.__exit__(None, None, None)
    assert got.status_code == 200, got.text
    body = got.json()
    assert "previous result" not in body["interpretation_text"], body["interpretation_text"]
    assert "120" not in body["interpretation_text"], body["interpretation_text"]
    assert body["context"] == NO_HISTORY, body["context"]
