"""HC-DENY-MD-001..009: the cross-profile 403s of documents, medications and observations
write one denial.cross_profile audit row.

verify_document_access, verify_medication_access and verify_observation_access refuse a
row whose profile_id is not the caller's with 403. AD-DENIALS audited that shape for the
export downloads and the profile routes; these three helpers had no row (plan
2026-12-14-audit-denial-meds-docs). The branch is unreachable in the shipped product (a
vault only holds its owner's rows), so every case plants a row of "profile-b" in a real
aiosqlite vault and requests it as "profile-a".

Every test goes over HTTP through tests/support/routes.py::route_client, so the
dependency graph, the helper's await and the 403 body all run. The denial row is
read back from a real file master DB through a separate connection, so it must have
been committed.

What these tests would fail to notice (stated so nobody reads green as proof):
- A route that never reaches a helper (a new route that loads a row and skips the
  check) is not seen: HC-DENY-MD-007 only pins the 28 call sites that exist.
- The cap (20 per caller per 10 minutes) and the suppression row are the helper's and
  are tested in test_denial_audit.py, not here; route_denials_to gives every test a
  fresh counter.
- The vault-unavailable 403 and the PermissionError 403 in api/documents.py are not
  cross-profile and are not covered.
"""

from __future__ import annotations

import ast
import json
import logging
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, time
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import api.care_tasks as care_tasks_api
import api.documents as docs_api
import api.med_reconcile as med_reconcile_api
import api.medications as meds_api
import api.observations as obs_api
import api.pinboards as pinboards_api
from core.auth import get_profile_db_session
from core.profile_database import ProfileDatabaseBase
from models import Document, DoseTaken, Medication, MedicationSchedule, Observation
from models.document_category import DocumentEntity
from models.pinboard import Pinboard
from tests.support.master_db import (
    MasterDb,
    audit_rows,
    make_master_db,
    route_denials_to,
    seed_profile,
    use_master,
)
from tests.support.routes import route_client

CALLER = "profile-a"
OTHER = "profile-b"
AT = datetime(2026, 3, 1, 19, 45)
SOURCE_NAME = "secret_lab_2026.pdf"
DRUG_NAME = "SENTINELDRUG"
ANALYTE_RAW = "SentinelAnalyteRaw"

# One app that mounts the six routers the 28 helper call sites live in, under the
# prefixes api/__init__.py gives them.
ROUTER = APIRouter()
ROUTER.include_router(docs_api.router, prefix="/documents")
ROUTER.include_router(meds_api.router, prefix="/medications")
ROUTER.include_router(obs_api.router, prefix="/observations")
ROUTER.include_router(care_tasks_api.router, prefix="/care-tasks")
ROUTER.include_router(pinboards_api.router, prefix="/pinboards")
ROUTER.include_router(med_reconcile_api.router, prefix="/med-reconciliation")

DETAIL = {
    "medication": "Access denied to this medication",
    "document": "Access denied to this document",
    "observation": "Access denied to this observation",
}


@dataclass(frozen=True)
class World:
    # profile-b's rows (the targets)
    med: str
    sched: str
    dose: str
    doc: str
    entity: str
    obs: str
    # profile-a's own rows (controls and route prerequisites)
    own_med: str
    own_doc: str
    own_obs: str
    pinboard: str


@pytest.fixture
def master(tmp_path, monkeypatch) -> MasterDb:
    db = make_master_db(tmp_path)
    seed_profile(db, CALLER, "Own")
    seed_profile(db, OTHER, "Other")
    # The helpers call audit_denial with no db: it opens core.database.async_session_maker().
    # Point that at this master, and give the test its own denial counter.
    route_denials_to(monkeypatch, db)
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


def _uid() -> str:
    return str(uuid.uuid4())


def _add_doc(db: AsyncSession, owner: str) -> str:
    doc_id = _uid()
    db.add(Document(
        id=doc_id, profile_id=owner, path_hash="p" * 64, content_hash="c" * 64,
        doc_type="lab_report", status="parsed", source=SOURCE_NAME, imported_at=AT,
    ))
    return doc_id


def _add_obs(db: AsyncSession, owner: str, doc_id: str) -> str:
    obs_id = _uid()
    db.add(Observation(
        id=obs_id, profile_id=owner, doc_id=doc_id, analyte_canonical="hemoglobin",
        analyte_raw=ANALYTE_RAW, value=15.2, unit="g/dL", ref_low=12.0, ref_high=16.0,
        flag=None, is_abnormal=False, user_verified=False, version=1, collected_at=AT,
    ))
    return obs_id


def _add_med(db: AsyncSession, owner: str) -> str:
    med_id = _uid()
    db.add(Medication(
        id=med_id, profile_id=owner, name=DRUG_NAME, frequency="once_daily",
        dosage_amount=81.0, dosage_unit="mg", started_at=AT,
    ))
    return med_id


@pytest_asyncio.fixture
async def world(profile_db) -> World:
    med = _add_med(profile_db, OTHER)
    own_med = _add_med(profile_db, CALLER)
    doc = _add_doc(profile_db, OTHER)
    own_doc = _add_doc(profile_db, CALLER)
    await profile_db.flush()  # parents before children (foreign keys)
    sched, dose, entity = _uid(), _uid(), _uid()
    profile_db.add(MedicationSchedule(
        id=sched, medication_id=med, schedule_label="morning", target_time=time(8, 0),
    ))
    await profile_db.flush()
    profile_db.add(DoseTaken(
        id=dose, medication_id=med, schedule_id=sched, taken_at=AT, log_method="manual",
    ))
    profile_db.add(DocumentEntity(
        id=entity, doc_id=doc, category="clinical", entity_type="medication",
        entity_value=DRUG_NAME, confidence=0.9,
    ))
    obs = _add_obs(profile_db, OTHER, doc)
    own_obs = _add_obs(profile_db, CALLER, own_doc)
    pinboard = _uid()
    profile_db.add(Pinboard(id=pinboard, name="Mine"))
    await profile_db.commit()
    return World(
        med=med, sched=sched, dose=dose, doc=doc, entity=entity, obs=obs,
        own_med=own_med, own_doc=own_doc, own_obs=own_obs, pinboard=pinboard,
    )


def _request(profile_db, master, method, url, body=None, *, raise_server_exceptions=True):
    """One request as CALLER over HTTP; the route's own master is the real test master."""
    with route_client(
        ROUTER, "", profile_id=CALLER, raise_server_exceptions=raise_server_exceptions
    ) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        use_master(client, master)
        if body is None:
            return client.request(method, url)
        return client.request(method, url, json=body)


async def _snapshot(db: AsyncSession) -> dict[str, list[str]]:
    """Every row of every vault table, so "nothing was written" covers the whole vault."""
    out: dict[str, list[str]] = {}
    for table in ProfileDatabaseBase.metadata.sorted_tables:
        rows = (await db.execute(select(table))).all()
        out[table.name] = sorted(repr(tuple(row)) for row in rows)
    return out


def _assert_one_denial(master: MasterDb, entity_type: str, *planted: str) -> None:
    """The one assertion every case shares (plan section 5)."""
    rows = audit_rows(master)
    assert len(rows) == 1, [(r.event_type, r.action, r.entity_type) for r in rows]
    row = rows[0]
    assert row.event_type == "denial.cross_profile"
    assert row.action == "denial.cross_profile"
    assert row.profile_id == CALLER
    assert row.entity_type == entity_type
    assert row.entity_id is None
    assert row.details_json is None
    blob = json.dumps(
        {c.name: str(getattr(row, c.name)) for c in row.__table__.columns}
    )
    for secret in (OTHER, SOURCE_NAME, DRUG_NAME, ANALYTE_RAW, *planted):
        assert secret not in blob, f"{secret!r} leaked into the denial row"


def _assert_refused(response, entity_type: str, *planted: str) -> None:
    assert response.status_code == 403, response.text
    assert response.json() == {"detail": DETAIL[entity_type]}
    for secret in (OTHER, SOURCE_NAME, DRUG_NAME, ANALYTE_RAW, *planted):
        assert secret not in response.text


# ---------------------------------------------------------------- 001, 002, 008: one route each


@pytest.mark.asyncio
async def test_hc_deny_md_001_get_other_profiles_medication_writes_one_denial_row(
    profile_db, master, world
):
    response = _request(profile_db, master, "GET", f"/medications/{world.med}")
    _assert_refused(response, "medication", world.med)
    _assert_one_denial(master, "medication", world.med)


@pytest.mark.asyncio
async def test_hc_deny_md_002_get_other_profiles_document_writes_one_denial_row(
    profile_db, master, world
):
    response = _request(profile_db, master, "GET", f"/documents/{world.doc}")
    _assert_refused(response, "document", world.doc)
    _assert_one_denial(master, "document", world.doc)


@pytest.mark.asyncio
async def test_hc_deny_md_008_get_other_profiles_observation_writes_one_denial_row(
    profile_db, master, world
):
    response = _request(profile_db, master, "GET", f"/observations/{world.obs}")
    _assert_refused(response, "observation", world.obs)
    _assert_one_denial(master, "observation", world.obs)


# ---------------------------------------------------------------- 003: all 12 medication routes

# (id, method, url builder, body). The bodies come from each route's request model.
MED_ROUTES = [
    ("get", "GET", lambda w: f"/medications/{w.med}", None),
    ("patch", "PATCH", lambda w: f"/medications/{w.med}", {"name": "Renamed"}),
    ("delete", "DELETE", lambda w: f"/medications/{w.med}", None),
    ("correlations", "GET", lambda w: f"/medications/{w.med}/correlations", None),
    (
        "create-schedule", "POST", lambda w: f"/medications/{w.med}/schedules",
        {"schedule_label": "evening", "target_time": "20:00"},
    ),
    ("list-schedules", "GET", lambda w: f"/medications/{w.med}/schedules", None),
    (
        "patch-schedule", "PATCH", lambda w: f"/medications/{w.med}/schedules/{w.sched}",
        {"is_active": False},
    ),
    ("delete-schedule", "DELETE", lambda w: f"/medications/{w.med}/schedules/{w.sched}", None),
    (
        "log-dose", "POST", lambda w: f"/medications/{w.med}/doses",
        {"taken_at": "2026-03-04T08:00:00Z", "log_method": "manual"},
    ),
    ("list-doses", "GET", lambda w: f"/medications/{w.med}/doses", None),
    ("stats", "GET", lambda w: f"/medications/{w.med}/stats", None),
    ("learn-patterns", "POST", lambda w: f"/medications/{w.med}/learn-patterns", None),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url", "body"),
    [pytest.param(m, u, b, id=name) for name, m, u, b in MED_ROUTES],
)
async def test_hc_deny_md_003_every_medication_route_audits_its_403(
    profile_db, master, world, method, url, body
):
    before = await _snapshot(profile_db)
    assert before["medications"] and before["medication_schedules"] and before["doses_taken"]

    response = _request(profile_db, master, method, url(world), body)

    _assert_refused(response, "medication", world.med)
    _assert_one_denial(master, "medication", world.med, world.sched, world.dose)
    assert await _snapshot(profile_db) == before


# ---------------------------------------------------------------- 004: all 14 document routes

DOC_ROUTES = [
    ("get", "GET", lambda w: f"/documents/{w.doc}", None),
    ("delete", "DELETE", lambda w: f"/documents/{w.doc}", None),
    ("reprocess", "POST", lambda w: f"/documents/{w.doc}/reprocess", None),
    ("verify", "POST", lambda w: f"/documents/{w.doc}/verify", None),
    ("category", "GET", lambda w: f"/documents/{w.doc}/category", None),
    ("entities", "GET", lambda w: f"/documents/{w.doc}/entities", None),
    (
        "entity-verification", "PATCH",
        lambda w: f"/documents/{w.doc}/entities/{w.entity}/verification", {"verified": True},
    ),
    ("highlights", "GET", lambda w: f"/documents/{w.doc}/highlights", None),
    ("pages", "GET", lambda w: f"/documents/{w.doc}/pages", None),
    ("page-image", "GET", lambda w: f"/documents/{w.doc}/pages/1/image", None),
    ("care-task-candidates", "GET", lambda w: f"/care-tasks/candidates?doc_id={w.doc}", None),
    (
        "care-task-accept", "POST", lambda w: "/care-tasks/accept",
        {"source_document_id": None, "source_entity_id": None},  # ids filled in below
    ),
    (
        "pinboard-item", "POST", lambda w: f"/pinboards/{w.pinboard}/items",
        {"item_type": "document", "item_id": None},  # id filled in below
    ),
    ("med-reconciliation", "GET", lambda w: f"/med-reconciliation/?doc_id={w.doc}", None),
]


def _doc_body(name: str, body, world: World):
    if name == "care-task-accept":
        return {"source_document_id": world.doc, "source_entity_id": world.entity}
    if name == "pinboard-item":
        return {"item_type": "document", "item_id": world.doc}
    return body


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "method", "url", "body"),
    [pytest.param(n, m, u, b, id=n) for n, m, u, b in DOC_ROUTES],
)
async def test_hc_deny_md_004_every_document_route_audits_its_403(
    profile_db, master, world, name, method, url, body
):
    before = await _snapshot(profile_db)
    assert before["documents"] and before["document_entity"] and before["pinboard"]

    response = _request(profile_db, master, method, url(world), _doc_body(name, body, world))

    _assert_refused(response, "document", world.doc, world.entity)
    _assert_one_denial(master, "document", world.doc, world.entity)
    # No care task, pin, verification or delete reached the vault.
    assert await _snapshot(profile_db) == before


# ---------------------------------------------------------------- 005, 006: controls


@pytest.mark.asyncio
async def test_hc_deny_md_005_own_rows_are_served_and_write_no_denial_row(
    profile_db, master, world
):
    """Positive control: the 403s above come from the profile check, not from a broken setup."""
    for url in (
        f"/medications/{world.own_med}",
        f"/documents/{world.own_doc}",
        f"/observations/{world.own_obs}",
    ):
        response = _request(profile_db, master, "GET", url)
        assert response.status_code == 200, (url, response.text)
    assert [r for r in audit_rows(master) if r.event_type == "denial.cross_profile"] == []


@pytest.mark.asyncio
async def test_hc_deny_md_006_a_failing_denial_write_never_replaces_the_403(
    profile_db, master, world, tmp_path, monkeypatch
):
    """Best effort: the audit store has no audit_logs table, so the write fails."""
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'no_audit_table.db'}", poolclass=NullPool
    )
    broken = MasterDb(
        path=tmp_path / "no_audit_table.db",
        maker=async_sessionmaker(engine, expire_on_commit=False),
    )
    route_denials_to(monkeypatch, broken)

    for kind, url, planted in (
        ("medication", f"/medications/{world.med}", world.med),
        ("document", f"/documents/{world.doc}", world.doc),
        ("observation", f"/observations/{world.obs}", world.obs),
    ):
        response = _request(profile_db, master, "GET", url, raise_server_exceptions=True)
        _assert_refused(response, kind, planted)
    # The real master got nothing: the row went to the broken store and failed there.
    assert audit_rows(master) == []


# ---------------------------------------------------------------- 007: static guard

HELPERS = {"verify_document_access", "verify_medication_access", "verify_observation_access"}
API_DIR = Path(__file__).resolve().parent.parent / "api"


def _called_name(func: ast.expr) -> str | None:
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def _scan_api():
    defs: dict[str, bool] = {}  # helper name -> is async
    calls: list[tuple[str, bool]] = []  # (file, directly awaited)
    other_refs: list[str] = []  # a reference that is not a call (a callback)
    for path in sorted(API_DIR.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        awaited = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Await)}
        call_funcs = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in HELPERS:
                defs[node.name] = isinstance(node, ast.AsyncFunctionDef)
            elif isinstance(node, ast.Call) and _called_name(node.func) in HELPERS:
                calls.append((path.name, id(node) in awaited))
            elif isinstance(node, (ast.Name, ast.Attribute)):
                name = node.id if isinstance(node, ast.Name) else node.attr
                if name in HELPERS and id(node) not in call_funcs:
                    other_refs.append(f"{path.name}:{node.lineno}")
    return defs, calls, other_refs


def test_hc_deny_md_007_helpers_are_async_and_every_call_is_awaited():
    defs, calls, other_refs = _scan_api()
    assert defs == {name: True for name in HELPERS}, defs
    assert [site for site, awaited in calls if not awaited] == []
    assert other_refs == []
    # Pinned: a new call site must be counted in deliberately.
    assert len(calls) == 28
    assert Counter(site for site, _ in calls) == {
        "documents.py": 10,
        "medications.py": 12,
        "observations.py": 3,
        "care_tasks.py": 1,
        "pinboards.py": 1,
        "med_reconcile.py": 1,
    }


# ---------------------------------------------------------------- 009: the 3 observation routes

OBS_ROUTES = [
    ("get", "GET", lambda w: f"/observations/{w.obs}", None),
    ("verify", "POST", lambda w: f"/observations/{w.obs}/verify", {}),
    ("unverify", "POST", lambda w: f"/observations/{w.obs}/unverify", None),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url", "body"),
    [pytest.param(m, u, b, id=name) for name, m, u, b in OBS_ROUTES],
)
async def test_hc_deny_md_009_every_observation_route_audits_its_403(
    profile_db, master, world, method, url, body
):
    before = await _snapshot(profile_db)
    other = (
        await profile_db.execute(select(Observation).where(Observation.id == world.obs))
    ).scalar_one()
    assert (other.version, other.user_verified, other.verified_at, other.original_value_json) == (
        1, False, None, None,
    )

    response = _request(profile_db, master, method, url(world), body)

    _assert_refused(response, "observation", world.obs)
    _assert_one_denial(master, "observation", world.obs)
    # The whole vault is unchanged: the observation's version and verification state,
    # and its parent document's status and verified_at, as HC-VSN-004 and HC-UNV-004 assert.
    assert await _snapshot(profile_db) == before


# ---------------------------------------------------------------- 101..108: access-denied log lines
# DENIAL-LOG-IDS: verify_document_access and verify_observation_access log one fixed
# WARNING and no target id (no document or observation id, no owner profile id).
#
# What these would fail to notice: an id leaked through a logger other than the module's
# own (the "no id" check reads every captured record, but the count pins read only the
# module logger); an id spelled in a form other than the planted string (a truncated or
# upper-cased uuid); a line logged at INFO or DEBUG (caplog captures at WARNING only).

DOCS_LOGGER = docs_api.logger.name
OBS_LOGGER = obs_api.logger.name
_STANDARD_RECORD_KEYS = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {
    "message",
    "asctime",
}


def _record_text(record: logging.LogRecord) -> str:
    """Everything a record carries: message, args, exc info and any extra field."""
    extras = {k: v for k, v in record.__dict__.items() if k not in _STANDARD_RECORD_KEYS}
    return " ".join(
        [
            record.getMessage(),
            str(record.msg),
            repr(record.args),
            str(record.exc_text),
            repr(record.exc_info),
            repr(extras),
        ]
    )


def _assert_ids_not_logged(caplog, *planted: str) -> None:
    """No captured record, from any logger, carries a planted id or the other profile."""
    for record in caplog.records:
        text = _record_text(record)
        for secret in (OTHER, *planted):
            assert secret not in text, (record.name, record.levelname, secret, text)


def _denial_warnings(caplog, logger_name: str) -> list[logging.LogRecord]:
    return [
        r for r in caplog.records if r.name == logger_name and r.levelno == logging.WARNING
    ]


@pytest.mark.asyncio
async def test_hc_deny_md_101_document_denial_log_carries_no_target_id(
    profile_db, master, world, caplog
):
    with caplog.at_level(logging.WARNING, logger=DOCS_LOGGER):
        response = _request(profile_db, master, "GET", f"/documents/{world.doc}")
    _assert_refused(response, "document", world.doc)
    _assert_ids_not_logged(caplog, world.doc)


@pytest.mark.asyncio
async def test_hc_deny_md_102_document_denial_logs_exactly_one_warning(
    profile_db, master, world, caplog
):
    """Pin: 101 cannot pass because the logger was not captured or the line was deleted."""
    with caplog.at_level(logging.WARNING, logger=DOCS_LOGGER):
        response = _request(profile_db, master, "GET", f"/documents/{world.doc}")
    assert response.status_code == 403, response.text
    assert DOCS_LOGGER == "api.documents"
    assert len(_denial_warnings(caplog, DOCS_LOGGER)) == 1, [
        (r.name, r.levelname, r.getMessage()) for r in caplog.records
    ]


DOC_LOG_ROUTES = [r for r in DOC_ROUTES if r[0] in ("get", "delete", "reprocess")]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url", "body"),
    [pytest.param(m, u, b, id=name) for name, m, u, b in DOC_LOG_ROUTES],
)
async def test_hc_deny_md_103_document_routes_log_no_target_id(
    profile_db, master, world, caplog, method, url, body
):
    before = await _snapshot(profile_db)
    with caplog.at_level(logging.WARNING, logger=DOCS_LOGGER):
        response = _request(profile_db, master, method, url(world), body)
    _assert_refused(response, "document", world.doc)
    _assert_one_denial(master, "document", world.doc)
    assert len(_denial_warnings(caplog, DOCS_LOGGER)) == 1
    _assert_ids_not_logged(caplog, world.doc)
    assert await _snapshot(profile_db) == before


@pytest.mark.asyncio
async def test_hc_deny_md_104_own_document_logs_no_access_denied_warning(
    profile_db, master, world, caplog
):
    """Positive control: the warning above comes from the profile check, not from every GET."""
    with caplog.at_level(logging.WARNING, logger=DOCS_LOGGER):
        response = _request(profile_db, master, "GET", f"/documents/{world.own_doc}")
    assert response.status_code == 200, response.text
    assert [r for r in caplog.records if "access denied" in r.getMessage().lower()] == []


@pytest.mark.asyncio
async def test_hc_deny_md_105_observation_denial_log_carries_no_target_id(
    profile_db, master, world, caplog
):
    with caplog.at_level(logging.WARNING, logger=OBS_LOGGER):
        response = _request(profile_db, master, "GET", f"/observations/{world.obs}")
    assert response.status_code == 403, response.text
    assert response.json() == {"detail": "Access denied to this observation"}
    _assert_one_denial(master, "observation", world.obs)
    _assert_ids_not_logged(caplog, world.obs)


@pytest.mark.asyncio
async def test_hc_deny_md_106_observation_denial_logs_exactly_one_warning(
    profile_db, master, world, caplog
):
    """Pin: 105 cannot pass because the logger was not captured or the line was deleted."""
    with caplog.at_level(logging.WARNING, logger=OBS_LOGGER):
        response = _request(profile_db, master, "GET", f"/observations/{world.obs}")
    assert response.status_code == 403, response.text
    assert OBS_LOGGER == "api.observations"
    assert len(_denial_warnings(caplog, OBS_LOGGER)) == 1, [
        (r.name, r.levelname, r.getMessage()) for r in caplog.records
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("method", "url", "body"),
    [pytest.param(m, u, b, id=name) for name, m, u, b in OBS_ROUTES],
)
async def test_hc_deny_md_107_observation_routes_log_no_target_id(
    profile_db, master, world, caplog, method, url, body
):
    before = await _snapshot(profile_db)
    with caplog.at_level(logging.WARNING, logger=OBS_LOGGER):
        response = _request(profile_db, master, method, url(world), body)
    _assert_refused(response, "observation", world.obs)
    # Exactly one row, and it is the denial: no observation.verify / observation.unverify row.
    _assert_one_denial(master, "observation", world.obs)
    assert len(_denial_warnings(caplog, OBS_LOGGER)) == 1
    _assert_ids_not_logged(caplog, world.obs)
    other = (
        await profile_db.execute(select(Observation).where(Observation.id == world.obs))
    ).scalar_one()
    assert (other.version, other.user_verified, other.verified_at) == (1, False, None)
    assert await _snapshot(profile_db) == before


@pytest.mark.asyncio
async def test_hc_deny_md_108_own_observation_logs_no_warning_and_no_denial_row(
    profile_db, master, world, caplog
):
    """Positive control for 105..107."""
    with caplog.at_level(logging.WARNING, logger=OBS_LOGGER):
        response = _request(profile_db, master, "GET", f"/observations/{world.own_obs}")
    assert response.status_code == 200, response.text
    assert [r for r in caplog.records if "access denied" in r.getMessage().lower()] == []
    assert [r for r in audit_rows(master) if r.event_type == "denial.cross_profile"] == []
