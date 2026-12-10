"""VERIFY-ALL-AUDIT: Verify all records each recalculated flag in its audit entry.

POST /documents/{id}/verify recalculates flag/is_abnormal like a plain single Verify
(VERIFY-ALL-RECALC), but its `document.verify` audit row only said how many rows were
checked. When the recalculation changes a row, the entry now also lists the ids of the
changed rows and the names of the changed fields (`observation_ids`, `changed_fields`,
both already allowlisted in core/audit.py). Ids and field names only (AUDIT-PHI-001).
A request that changes nothing keeps the old shape, exactly `{"verified_count": n}`.
Every test goes through HTTP (route_client) and reads the stored audit row.
"""
import json
import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import api.documents as docs_api
from core.auth import get_profile_db_session
from core.profile_database import ProfileDatabaseBase
from models import Document, Observation
from tests.support.master_db import audit_rows, make_master_db, seed_profile, use_master
from tests.support.routes import route_client

PROFILE = "profile-a"
EARLIER = datetime(2026, 3, 1, 19, 45)
SOURCE_NAME = "secret_lab_vaa.pdf"
ANALYTE = "Zorbazine"
UNIT = "zz/qq"

# (flag, is_abnormal, value, ref_low, ref_high)
UNFLAGGED_300 = (None, False, 300.0, 70.0, 100.0)  # recalculates to H, abnormal
UNFLAGGED_50 = (None, False, 50.0, 70.0, 100.0)    # recalculates to L, abnormal
UNFLAGGED_80 = (None, False, 80.0, 70.0, 100.0)    # in range, unchanged
KEPT_H_80 = ("H", True, 80.0, 70.0, 100.0)         # printed flag is kept, unchanged
ABNORMAL_ONLY = (None, True, 80.0, 70.0, 100.0)    # only is_abnormal flips to False
NULL_ABNORMAL_80 = (None, None, 80.0, 70.0, 100.0)  # NULL is_abnormal, in range


@pytest.fixture
def master(tmp_path):
    db = make_master_db(tmp_path)
    seed_profile(db, PROFILE, "Own")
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


async def _seed_doc(db):
    doc_id = str(uuid.uuid4())
    db.add(Document(id=doc_id, profile_id=PROFILE, path_hash="p" * 64, content_hash="c" * 64,
                    doc_type="lab_report", status="parsed", imported_at=EARLIER,
                    source=SOURCE_NAME))
    await db.commit()
    return doc_id


async def _seed_obs(db, doc_id, case, *, verified=False):
    flag, is_abnormal, value, low, high = case
    obs_id = str(uuid.uuid4())
    db.add(Observation(id=obs_id, profile_id=PROFILE, doc_id=doc_id, analyte_canonical="glucose",
                       analyte_raw=ANALYTE, value=value, unit=UNIT, ref_low=low, ref_high=high,
                       flag=flag, is_abnormal=is_abnormal, user_verified=verified,
                       verified_at=EARLIER if verified else None, version=1,
                       collected_at=EARLIER))
    await db.commit()
    return obs_id


def _verify_all(profile_db, master, doc_id):
    with route_client(docs_api.router, "/documents", profile_id=PROFILE) as client:
        async def _p():
            return profile_db
        client.app.dependency_overrides[get_profile_db_session] = _p
        use_master(client, master)
        return client.post(f"/documents/{doc_id}/verify")


def _only_audit_details(master):
    rows = audit_rows(master)
    assert [r.event_type for r in rows] == ["document.verify"]
    return json.loads(rows[0].details_json), rows[0]


@pytest.mark.asyncio
async def test_hc_vaa_001_changed_rows_are_listed_with_changed_field_names(profile_db, master):
    doc_id = await _seed_doc(profile_db)
    id300 = await _seed_obs(profile_db, doc_id, UNFLAGGED_300)
    id50 = await _seed_obs(profile_db, doc_id, UNFLAGGED_50)
    await _seed_obs(profile_db, doc_id, UNFLAGGED_80)
    resp = _verify_all(profile_db, master, doc_id)
    assert resp.status_code == 200 and resp.json()["verified_count"] == 3
    details, _row = _only_audit_details(master)
    assert details == {
        "verified_count": 3,
        "observation_ids": sorted([id300, id50]),
        "changed_fields": ["flag", "is_abnormal"],
    }


@pytest.mark.asyncio
async def test_hc_vaa_002_no_change_keeps_the_count_only_shape(profile_db, master):
    doc_id = await _seed_doc(profile_db)
    await _seed_obs(profile_db, doc_id, UNFLAGGED_80)
    await _seed_obs(profile_db, doc_id, KEPT_H_80)
    resp = _verify_all(profile_db, master, doc_id)
    assert resp.status_code == 200 and resp.json()["verified_count"] == 2
    details, _row = _only_audit_details(master)
    assert details == {"verified_count": 2}


@pytest.mark.asyncio
async def test_hc_vaa_003_is_abnormal_only_change_lists_just_that_field(profile_db, master):
    doc_id = await _seed_doc(profile_db)
    obs_id = await _seed_obs(profile_db, doc_id, ABNORMAL_ONLY)
    resp = _verify_all(profile_db, master, doc_id)
    assert resp.status_code == 200 and resp.json()["verified_count"] == 1
    details, _row = _only_audit_details(master)
    assert details == {
        "verified_count": 1,
        "observation_ids": [obs_id],
        "changed_fields": ["is_abnormal"],
    }


@pytest.mark.asyncio
async def test_hc_vaa_004_already_verified_row_is_not_listed(profile_db, master):
    doc_id = await _seed_doc(profile_db)
    # Stored state would recalculate to H, but the patient already checked it: skipped.
    done = await _seed_obs(profile_db, doc_id, UNFLAGGED_300, verified=True)
    todo = await _seed_obs(profile_db, doc_id, UNFLAGGED_50)
    resp = _verify_all(profile_db, master, doc_id)
    assert resp.status_code == 200 and resp.json()["verified_count"] == 1
    details, _row = _only_audit_details(master)
    assert details["observation_ids"] == [todo]
    assert done not in details["observation_ids"]
    assert details["verified_count"] == 1


@pytest.mark.asyncio
async def test_hc_vaa_005_audit_row_holds_no_value_unit_flag_name_or_filename(profile_db, master):
    doc_id = await _seed_doc(profile_db)
    await _seed_obs(profile_db, doc_id, UNFLAGGED_300)
    await _seed_obs(profile_db, doc_id, UNFLAGGED_50)
    resp = _verify_all(profile_db, master, doc_id)
    assert resp.status_code == 200, resp.text
    details, row = _only_audit_details(master)
    assert set(details) == {"verified_count", "observation_ids", "changed_fields"}
    blob = " ".join(str(getattr(row, c.name)) for c in row.__table__.columns)
    for secret in (SOURCE_NAME, "secret_lab", ANALYTE, ANALYTE.lower(), UNIT, "glucose"):
        assert secret not in blob
    raw = row.details_json
    for token in ('"H"', '"L"', "70.0", "100.0"):
        assert token not in raw
    # A bare "300" cannot be scanned in the raw string: random hex ids can contain it.
    forbidden_numbers = (300, 300.0, 70.0, 100.0)

    def _walk(node):
        if isinstance(node, dict):
            for key, val in node.items():
                yield from _walk(key)
                yield from _walk(val)
        elif isinstance(node, (list, tuple)):
            for val in node:
                yield from _walk(val)
        else:
            yield node

    for leaf in _walk(details):
        if isinstance(leaf, str):
            assert leaf not in ("H", "L")
        elif not isinstance(leaf, bool):
            assert leaf not in forbidden_numbers


@pytest.mark.asyncio
async def test_hc_vaa_006_more_than_fifty_changed_rows_collapse_to_a_count(profile_db, master):
    doc_id = await _seed_doc(profile_db)
    for _ in range(51):
        await _seed_obs(profile_db, doc_id, UNFLAGGED_300)
    resp = _verify_all(profile_db, master, doc_id)
    assert resp.status_code == 200 and resp.json()["verified_count"] == 51
    details, _row = _only_audit_details(master)
    # core/audit.py keeps no id list over 50 entries; the field names survive.
    assert details == {
        "verified_count": 51,
        "observation_ids_count": 51,
        "changed_fields": ["flag", "is_abnormal"],
    }


@pytest.mark.asyncio
async def test_hc_vaa_007_null_is_abnormal_that_becomes_false_is_not_recorded(profile_db, master):
    # Pins the route's deliberate bool() normalization: NULL and False both mean not abnormal
    # (single Verify compares raw values, a known difference recorded in the PR).
    doc_id = await _seed_doc(profile_db)
    obs_id = await _seed_obs(profile_db, doc_id, NULL_ABNORMAL_80)
    resp = _verify_all(profile_db, master, doc_id)
    assert resp.status_code == 200 and resp.json()["verified_count"] == 1
    details, _row = _only_audit_details(master)
    assert details == {"verified_count": 1}
    stored = (await profile_db.execute(
        select(Observation).where(Observation.id == obs_id))).scalar_one()
    assert stored.is_abnormal is False
