"""INTERPRET-PREV-VERIFIED: an interpretation card compares a result only with an
earlier result of the same analyte that the patient has verified (owner-decisions D4;
owner answer 2026-12-14 "only quote verified earlier values").

HC-IPV-001: an unverified earlier value is not quoted, and not in the stored context.
HC-IPV-002: control, a verified earlier value is quoted (the test can see the sentence).
HC-IPV-003: unverified rows newer than a verified one do not crowd it out (the filter
  runs in SQL before LIMIT 5, not in Python after it).
HC-IPV-004: the batch route and the stored card read back by GET.
HC-IPV-005: control, an unverified CURRENT row keeps its own handling (strict mode off).

All over HTTP: the existing fakes in test_interpret_history_units.py ignore the WHERE
clause and cannot see this condition.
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
PREV_SENTENCE = "This has decreased from your previous result of 250 mg/dL."


def _obs(value, collected_at, verified) -> Observation:
    return Observation(
        id=str(uuid.uuid4()), profile_id=PROFILE_ID, doc_id=str(uuid.uuid4()),
        analyte_canonical="ldl_cholesterol", analyte_raw="LDL Cholesterol",
        value=float(value), unit="mg/dL", ref_low=None, ref_high=None, ref_range_text=None,
        flag=None, is_abnormal=False, collected_at=collected_at, user_verified=verified,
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


# ── HC-IPV-001 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipv_001_unverified_earlier_value_is_not_quoted(dbs):
    profile_db, master_db = dbs
    current = _obs(120, datetime(2026, 3, 1, 9, 0, 0), True)
    earlier = _obs(250, datetime(2026, 1, 1, 9, 0, 0), False)
    await _seed(profile_db, current, earlier)

    resp = await _post_interpret(profile_db, master_db, current.id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert "250" not in body["interpretation_text"], body["interpretation_text"]
    assert "previous result" not in body["interpretation_text"], body["interpretation_text"]
    assert body["context"] == NO_HISTORY, body["context"]


# ── HC-IPV-002 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipv_002_verified_earlier_value_is_quoted(dbs):
    profile_db, master_db = dbs
    current = _obs(120, datetime(2026, 3, 1, 9, 0, 0), True)
    earlier = _obs(250, datetime(2026, 1, 1, 9, 0, 0), True)
    await _seed(profile_db, current, earlier)

    resp = await _post_interpret(profile_db, master_db, current.id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert PREV_SENTENCE in body["interpretation_text"], body["interpretation_text"]
    assert body["context"]["prev_value"] == 250.0, body["context"]
    assert body["context"]["prev_date"] == "2026-01-01T09:00:00", body["context"]


# ── HC-IPV-003 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipv_003_unverified_newer_rows_do_not_crowd_out_the_verified_one(dbs):
    profile_db, master_db = dbs
    current = _obs(120, datetime(2026, 3, 1, 9, 0, 0), True)
    verified = _obs(250, datetime(2025, 1, 1, 9, 0, 0), True)
    unverified = [
        _obs(900 + i, datetime(2026, 1, day, 9, 0, 0), False)
        for i, day in enumerate((6, 11, 16, 21, 26), start=1)
    ]
    await _seed(profile_db, current, verified, *unverified)

    resp = await _post_interpret(profile_db, master_db, current.id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    text = body["interpretation_text"]
    assert "previous result of 250 mg/dL" in text, text
    blob = text + json.dumps(body["context"])
    for v in range(901, 906):
        assert str(v) not in blob, (v, blob)
    assert body["context"]["historical_count"] == 1, body["context"]
    assert body["context"]["prev_date"] == "2025-01-01T09:00:00", body["context"]


# ── HC-IPV-004 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipv_004_batch_route_and_stored_card(dbs):
    profile_db, master_db = dbs
    current = _obs(120, datetime(2026, 3, 1, 9, 0, 0), True)
    earlier = _obs(250, datetime(2026, 1, 1, 9, 0, 0), False)
    await _seed(profile_db, current, earlier)

    cm, client = _client(profile_db, master_db)
    try:
        batch = client.post("/interpretations/batch", json={"observation_ids": [current.id]})
        assert batch.status_code == 200, batch.text
        assert batch.json()["successful"] == [current.id], batch.json()

        got = client.get(f"/interpretations/observations/{current.id}/interpretation")
    finally:
        cm.__exit__(None, None, None)
    assert got.status_code == 200, got.text
    body = got.json()
    assert "250" not in body["interpretation_text"], body["interpretation_text"]
    assert "previous result" not in body["interpretation_text"], body["interpretation_text"]
    assert body["context"] == NO_HISTORY, body["context"]


# ── HC-IPV-005 ───────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_hc_ipv_005_unverified_current_row_still_compares_with_verified_earlier(dbs):
    profile_db, master_db = dbs
    current = _obs(120, datetime(2026, 3, 1, 9, 0, 0), False)  # strict mode is off by default
    earlier = _obs(250, datetime(2026, 1, 1, 9, 0, 0), True)
    await _seed(profile_db, current, earlier)

    resp = await _post_interpret(profile_db, master_db, current.id)
    assert resp.status_code == 201, resp.text
    text = resp.json()["interpretation_text"]
    assert "decreased from your previous result of 250 mg/dL" in text, text
