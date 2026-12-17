"""VERIFY-SINGLE-NOOP: a plain Verify on an already verified observation changes nothing.

Owner answer VERIFY-SINGLE-NOOP-Q "Yes, no-op (Recommended)" (2026-12-10), matching
VERIFY-NOOP for Verify all and Undo. A Verify that sends no edit (stale tab, double
submit, direct API call) on a verified row answers 200 with the row as stored: no
version bump, the original check date kept, no audit row, no document write. A Verify
that sends an edit, and a plain Verify on an unverified row, behave as before. Over HTTP.
"""

import json
import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import api.observations as obs_api
from core.auth import get_profile_db_session
from core.profile_database import ProfileDatabaseBase
from models import Document, Observation
from tests.support.master_db import (
    audit_rows,
    make_master_db,
    route_denials_to,
    seed_profile,
    use_master,
)
from tests.support.routes import route_client

PROFILE = "profile-a"
OTHER = "profile-b"
AT = datetime(2026, 3, 1, 19, 45)
VERIFIED_AT = datetime(2026, 3, 2, 8, 0)
ORIGINAL = '{"value": 18.0}'


@pytest.fixture
def master(tmp_path):
    db = make_master_db(tmp_path)
    seed_profile(db, PROFILE, "Own")
    seed_profile(db, OTHER, "Other")
    return db


@pytest_asyncio.fixture
async def profile_db():
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
    session = AsyncSession(engine, expire_on_commit=False)
    try:
        yield session
    finally:
        await session.close()
        await engine.dispose()


async def _seed(db: AsyncSession, *, verified: bool, owner: str = PROFILE) -> tuple[str, str]:
    """One hemoglobin row at version 3 that the user already edited once (18.0 -> 15.2)."""
    doc_id, obs_id = str(uuid.uuid4()), str(uuid.uuid4())
    db.add(Document(
        id=doc_id, profile_id=owner, path_hash="p" * 64, content_hash="c" * 64,
        doc_type="lab_report", status="verified" if verified else "parsed", imported_at=AT,
        verified_at=VERIFIED_AT if verified else None,
    ))
    db.add(Observation(
        id=obs_id, profile_id=owner, doc_id=doc_id, analyte_canonical="hemoglobin",
        analyte_raw="Hemoglobin", value=15.2, unit="g/dL", ref_low=12.0, ref_high=16.0,
        flag=None, is_abnormal=False, user_verified=verified,
        verified_at=VERIFIED_AT if verified else None, version=3,
        original_value_json=ORIGINAL, collected_at=AT,
    ))
    await db.commit()
    return doc_id, obs_id


def _verify(profile_db, master, obs_id, body):
    with route_client(obs_api.router, "/observations", profile_id=PROFILE) as client:
        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        use_master(client, master)
        return client.post(f"/observations/{obs_id}/verify", json=body)


async def _obs(db, obs_id) -> Observation:
    db.expire_all()
    return (await db.execute(select(Observation).where(Observation.id == obs_id))).scalar_one()


async def _doc(db, doc_id) -> Document:
    db.expire_all()
    return (await db.execute(select(Document).where(Document.id == doc_id))).scalar_one()


@pytest.mark.asyncio
@pytest.mark.parametrize("body", [{}, {"value": None, "notes": None}], ids=["empty", "nulls"])
async def test_hc_vsn_001_plain_verify_on_verified_row_changes_nothing(profile_db, master, body):
    doc_id, obs_id = await _seed(profile_db, verified=True)
    resp = _verify(profile_db, master, obs_id, body)
    assert resp.status_code == 200, resp.text
    assert resp.json()["id"] == obs_id
    assert resp.json()["user_verified"] is True
    assert resp.json()["value"] == 15.2

    obs = await _obs(profile_db, obs_id)
    assert obs.version == 3
    assert obs.user_verified is True and obs.verified_at == VERIFIED_AT
    assert obs.value == 15.2 and obs.original_value_json == ORIGINAL
    doc = await _doc(profile_db, doc_id)
    assert doc.status == "verified" and doc.verified_at == VERIFIED_AT
    assert audit_rows(master) == []


@pytest.mark.asyncio
async def test_hc_vsn_002_double_verify_bumps_and_audits_once(profile_db, master):
    _, obs_id = await _seed(profile_db, verified=False)
    first = _verify(profile_db, master, obs_id, {})
    assert first.status_code == 200, first.text
    obs = await _obs(profile_db, obs_id)
    # Positive control: the first Verify is a real change, so the repeat has something to repeat.
    assert obs.user_verified is True and obs.version == 4
    checked_at = obs.verified_at
    assert checked_at is not None
    assert [r.event_type for r in audit_rows(master)] == ["observation.verify"]

    again = _verify(profile_db, master, obs_id, {})
    assert again.status_code == 200, again.text
    assert again.json() == first.json()
    obs = await _obs(profile_db, obs_id)
    assert obs.version == 4
    assert obs.user_verified is True and obs.verified_at == checked_at
    assert len(audit_rows(master)) == 1


@pytest.mark.asyncio
async def test_hc_vsn_003_edit_on_verified_row_still_verifies_and_audits(profile_db, master):
    _, obs_id = await _seed(profile_db, verified=True)
    resp = _verify(profile_db, master, obs_id, {"value": 14.1})
    assert resp.status_code == 200, resp.text
    assert resp.json()["value"] == 14.1

    obs = await _obs(profile_db, obs_id)
    assert obs.value == 14.1 and obs.version == 4
    assert obs.user_verified is True
    assert obs.verified_at is not None and obs.verified_at != VERIFIED_AT
    assert obs.original_value_json == ORIGINAL
    rows = audit_rows(master)
    assert [r.event_type for r in rows] == ["observation.verify"]
    assert rows[0].entity_id == obs_id
    assert json.loads(rows[0].details_json) == {"changed_fields": ["value"]}


@pytest.mark.asyncio
async def test_hc_vsn_004_plain_verify_on_another_profiles_verified_row_is_refused(
    profile_db, master, monkeypatch
):
    """The no-op answers with the stored row, so it must sit behind the access check."""
    route_denials_to(monkeypatch, master)
    doc_id, foreign = await _seed(profile_db, verified=True, owner=OTHER)
    resp = _verify(profile_db, master, foreign, {})
    assert resp.status_code == 403, resp.text
    # Nothing of the row is in the answer: no id, value, analyte or unit.
    assert resp.json() == {"detail": "Access denied to this observation"}

    obs = await _obs(profile_db, foreign)
    assert obs.version == 3
    assert obs.user_verified is True and obs.verified_at == VERIFIED_AT
    assert (await _doc(profile_db, doc_id)).verified_at == VERIFIED_AT
    # Exactly one denial row, and no observation.verify row.
    rows = audit_rows(master)
    assert [(r.event_type, r.profile_id, r.entity_type, r.entity_id) for r in rows] == [
        ("denial.cross_profile", PROFILE, "observation", None)
    ]
