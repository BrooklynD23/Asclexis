"""HC-DENY-IN-001..005: the three inline cross-profile 403s of api/interpretations.py
write one denial.cross_profile audit row.

generate_interpretation, generate_grounded_interpretation and get_interpretation each
load the Observation from the caller's own vault and refuse one whose profile_id is not
the caller's with 403 "Access denied to this observation". AD-DENIALS audited that shape
for the export downloads, the profile routes and (AUDIT-DENIAL-MEDS-DOCS) the three
verify_*_access helpers; these three inline checks had no row (plan
2026-12-14-audit-denial-meds-docs, AUDIT-DENIAL-INTERP). The branch is unreachable in
the shipped product (a vault only holds its owner's rows), so every case plants an
Observation of "profile-b" in a real aiosqlite vault and requests it as "profile-a".

Every test goes over HTTP through tests/support/routes.py::route_client, so the
dependency graph, the helper's await and the 403 body all run. The denial row is read
back from a real file master DB through a separate connection, so it must have been
committed.

What these tests would fail to notice (stated so nobody reads green as proof):
- A fourth inline check added later (a new route that loads an Observation and compares
  profile_id) is not seen: HC-DENY-IN-005 pins the three that exist, by name.
- batch_generate_interpretations refuses a foreign row inside a 200 response. That is
  not a 403, so it is out of scope here and no test asserts on its audit rows.
- The cap (20 per caller per 10 minutes) and the suppression row are the helper's and
  are tested in test_denial_audit.py; route_denials_to gives every case a fresh counter.
- The routes' own audit rows (started, completed, refused) are not read here beyond
  "exactly one row in the master", so a wrong row that replaced the denial row with the
  same shape would pass.
- The model and the RAG getters are replaced by tripwires, so what a real model would do
  on a foreign row is not exercised: only that nothing reaches it.
"""

from __future__ import annotations

import ast
import json
import uuid
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import api.interpretations as interp_api
from core.auth import get_profile_db_session
from core.profile_database import ProfileDatabaseBase
from models import Document, LabInterpretation, Observation
from modules.model_selector import ModelSelector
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
ANALYTE_RAW = "SentinelAnalyteRaw"
CARD_TEXT = "Planted card text of the other profile."
DETAIL = "Access denied to this observation"

# (id, method, path suffix, query) of the three routes with an inline check.
ROUTES = [
    pytest.param("POST", "interpret", "", id="interpret"),
    pytest.param("POST", "interpret-grounded", "", id="interpret-grounded"),
    pytest.param("GET", "interpretation", "", id="GET"),
]
FORCE_ROUTES = [
    pytest.param("POST", "interpret", "?force_regenerate=true", id="interpret"),
    pytest.param("POST", "interpret-grounded", "?force_regenerate=true", id="interpret-grounded"),
]


def _uid() -> str:
    return str(uuid.uuid4())


class World:
    """profile-b's rows (the targets) and profile-a's own rows (controls)."""

    def __init__(self, doc: str, obs: str, card: str, own_doc: str, own_obs: str, own_card: str):
        self.doc, self.obs, self.card = doc, obs, card
        self.own_doc, self.own_obs, self.own_card = own_doc, own_obs, own_card


@pytest.fixture
def master(tmp_path, monkeypatch) -> MasterDb:
    db = make_master_db(tmp_path)
    seed_profile(db, CALLER, "Own")
    # audit_denial is called with no db: it opens core.database.async_session_maker().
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


@pytest.fixture
def tripwires(monkeypatch):
    """The interpret module, the model and the RAG getters raise if anything calls them."""
    trips = {
        "get_interpret_module": MagicMock(side_effect=AssertionError("interpret module called")),
        "get_rag_module": MagicMock(side_effect=AssertionError("rag module called")),
        "get_strict_rag_module": MagicMock(side_effect=AssertionError("strict rag called")),
    }
    for name, trip in trips.items():
        monkeypatch.setattr(interp_api, name, trip)
    for name in ("run_inference", "get_model_for_inference"):
        trip = MagicMock(side_effect=AssertionError(f"ModelSelector.{name} called"))
        trips[name] = trip
        monkeypatch.setattr(ModelSelector, name, trip)
    yield trips
    for name, trip in trips.items():
        assert trip.call_count == 0, f"{name} was called"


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
        flag=None, is_abnormal=False, user_verified=True, version=1, collected_at=AT,
    ))
    return obs_id


def _add_card(db: AsyncSession, owner: str, obs_id: str) -> str:
    card_id = _uid()
    db.add(LabInterpretation(
        id=card_id, profile_id=owner, observation_id=obs_id, interpretation_text=CARD_TEXT,
        severity_level="normal", advice_text=None, citations_json="[]", context_json=None,
        model_id="template-v1", model_tier="template", confidence_score=0.85,
        requires_physician_review=False, safety_validation_json=None,
        regeneration_count=0, viewed_at=None,
    ))
    return card_id


@pytest_asyncio.fixture
async def world(profile_db) -> World:
    doc = _add_doc(profile_db, OTHER)
    own_doc = _add_doc(profile_db, CALLER)
    await profile_db.flush()  # parents before children (foreign keys)
    obs = _add_obs(profile_db, OTHER, doc)
    own_obs = _add_obs(profile_db, CALLER, own_doc)
    await profile_db.flush()
    card = _add_card(profile_db, OTHER, obs)
    own_card = _add_card(profile_db, CALLER, own_obs)
    await profile_db.commit()
    return World(doc, obs, card, own_doc, own_obs, own_card)


def _request(profile_db, master, method, url, *, raise_server_exceptions=True):
    """One request as CALLER over HTTP; the route's own master is the real test master."""
    with route_client(
        interp_api.router, "/interpretations", profile_id=CALLER,
        raise_server_exceptions=raise_server_exceptions,
    ) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        use_master(client, master)
        return client.request(method, url)


def _url(obs_id: str, suffix: str, query: str = "") -> str:
    return f"/interpretations/observations/{obs_id}/{suffix}{query}"


async def _snapshot(db: AsyncSession) -> dict[str, list[str]]:
    """Every row of every vault table, so "nothing was written" covers the whole vault."""
    db.expire_all()
    out: dict[str, list[str]] = {}
    for table in ProfileDatabaseBase.metadata.sorted_tables:
        rows = (await db.execute(select(table))).all()
        out[table.name] = sorted(repr(tuple(row)) for row in rows)
    return out


async def _card_state(db: AsyncSession, card_id: str) -> tuple:
    db.expire_all()
    card = (
        await db.execute(select(LabInterpretation).where(LabInterpretation.id == card_id))
    ).scalar_one()
    return (card.id, card.interpretation_text, card.regeneration_count, card.viewed_at)


def _assert_one_denial(master: MasterDb, *planted: str) -> None:
    """The one assertion every denial case shares (plan section 5)."""
    rows = audit_rows(master)
    assert len(rows) == 1, [(r.event_type, r.action, r.entity_type) for r in rows]
    row = rows[0]
    assert row.event_type == "denial.cross_profile"
    assert row.action == "denial.cross_profile"
    assert row.profile_id == CALLER
    assert row.entity_type == "observation"
    assert row.entity_id is None
    assert row.details_json is None
    blob = json.dumps(
        {c.name: str(getattr(row, c.name)) for c in row.__table__.columns}
    )
    for secret in (OTHER, SOURCE_NAME, ANALYTE_RAW, "hemoglobin", *planted):
        assert secret not in blob, f"{secret!r} leaked into the denial row"


def _assert_refused(response, *planted: str) -> None:
    assert response.status_code == 403, response.text
    assert response.json() == {"detail": DETAIL}
    for secret in (OTHER, SOURCE_NAME, ANALYTE_RAW, *planted):
        assert secret not in response.text


# ---------------------------------------------------------------- 001: one row per route


@pytest.mark.asyncio
@pytest.mark.parametrize(("method", "suffix", "query"), ROUTES)
async def test_hc_deny_in_001_other_profiles_observation_writes_one_denial_row(
    profile_db, master, world, tripwires, method, suffix, query
):
    before = await _snapshot(profile_db)
    card_before = await _card_state(profile_db, world.card)
    assert card_before[3] is None  # viewed_at: a GET must not stamp it

    response = _request(profile_db, master, method, _url(world.obs, suffix, query))

    _assert_refused(response, world.obs)
    _assert_one_denial(master, world.obs)
    assert await _card_state(profile_db, world.card) == card_before
    assert await _snapshot(profile_db) == before


# ---------------------------------------------------------------- 002: force_regenerate


@pytest.mark.asyncio
@pytest.mark.parametrize(("method", "suffix", "query"), FORCE_ROUTES)
async def test_hc_deny_in_002_force_regenerate_is_refused_before_any_started_row(
    profile_db, master, world, tripwires, method, suffix, query
):
    before = await _snapshot(profile_db)
    card_before = await _card_state(profile_db, world.card)

    response = _request(profile_db, master, method, _url(world.obs, suffix, query))

    _assert_refused(response, world.obs)
    # One row, and it is the denial: no generate or grounded "started" row ran ahead of the check.
    _assert_one_denial(master, world.obs)
    assert await _card_state(profile_db, world.card) == card_before
    assert await _snapshot(profile_db) == before


# ---------------------------------------------------------------- 003: positive control


@pytest.mark.asyncio
async def test_hc_deny_in_003_own_observation_passes_the_check_and_writes_no_denial_row(
    profile_db, master, world, tripwires
):
    own_bare = _add_obs(profile_db, CALLER, world.own_doc)  # CALLER's, no saved card
    await profile_db.commit()

    response = _request(profile_db, master, "GET", _url(own_bare, "interpretation"))

    assert response.status_code == 404, response.text
    assert response.json() == {"detail": "No interpretation found for this observation"}
    assert audit_rows(master) == []


# ---------------------------------------------------------------- 004: best effort


@pytest.mark.asyncio
@pytest.mark.parametrize(("method", "suffix", "query"), ROUTES)
async def test_hc_deny_in_004_a_failing_denial_write_never_replaces_the_403(
    profile_db, master, world, tripwires, tmp_path, monkeypatch, method, suffix, query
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

    response = _request(
        profile_db, master, method, _url(world.obs, suffix, query),
        raise_server_exceptions=True,
    )

    _assert_refused(response, world.obs)
    # The real master got nothing: the row went to the broken store and failed there.
    assert audit_rows(master) == []


# ---------------------------------------------------------------- 005: static guard

SOURCE = Path(__file__).resolve().parent.parent / "api" / "interpretations.py"
CHECKED_ROUTES = {"generate_interpretation", "generate_grounded_interpretation", "get_interpretation"}


def _is_profile_check(test: ast.expr) -> bool:
    """`observation.profile_id != session.profile_id`"""
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1):
        return False
    if not isinstance(test.ops[0], ast.NotEq):
        return False
    left, right = test.left, test.comparators[0]
    return (
        ast.dump(left) == ast.dump(ast.parse("observation.profile_id", mode="eval").body)
        and ast.dump(right) == ast.dump(ast.parse("session.profile_id", mode="eval").body)
    )


def _is_denied_raise(node: ast.stmt) -> bool:
    if not (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)):
        return False
    if not (isinstance(node.exc.func, ast.Name) and node.exc.func.id == "HTTPException"):
        return False
    return any(
        kw.arg == "detail" and isinstance(kw.value, ast.Constant) and kw.value.value == DETAIL
        for kw in node.exc.keywords
    )


def _is_the_denial_await(node: ast.stmt) -> bool:
    """`await audit_denial(session.profile_id, "observation")`: two positional args, no db."""
    if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Await)):
        return False
    call = node.value.value
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)):
        return False
    if call.func.id != "audit_denial" or call.keywords or len(call.args) != 2:
        return False
    first, second = call.args
    return ast.dump(first) == ast.dump(
        ast.parse("session.profile_id", mode="eval").body
    ) and isinstance(second, ast.Constant) and second.value == "observation"


def _audit_denial_calls(tree: ast.AST) -> list[ast.Call]:
    return [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and (
            (isinstance(n.func, ast.Name) and n.func.id == "audit_denial")
            or (isinstance(n.func, ast.Attribute) and n.func.attr == "audit_denial")
        )
    ]


def test_hc_deny_in_005_each_inline_profile_check_audits_before_it_raises():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    imported = [
        n for n in tree.body
        if isinstance(n, ast.ImportFrom) and n.module == "core.denial_audit"
        and [a.name for a in n.names] == ["audit_denial"]
    ]
    assert len(imported) == 1

    found: list[str] = []  # enclosing function of every denied raise
    for func in ast.walk(tree):
        if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for node in ast.walk(func):
            if not isinstance(node, ast.If):
                continue
            denied = [s for s in node.body if _is_denied_raise(s)]
            if not denied:
                continue
            assert node.body[-1] is denied[0] and len(denied) == 1, func.name
            assert _is_profile_check(node.test), (func.name, ast.dump(node.test))
            assert len(node.body) >= 2 and _is_the_denial_await(node.body[-2]), func.name
            found.append(func.name)
    assert sorted(found) == sorted(CHECKED_ROUTES), found

    # Every refusal with this detail is one of those three: no other raise carries it.
    raises = [n for n in ast.walk(tree) if _is_denied_raise(n)]
    assert len(raises) == 3

    assert len(_audit_denial_calls(tree)) == 3
    batch = next(
        n for n in ast.walk(tree)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
        and n.name == "batch_generate_interpretations"
    )
    assert _audit_denial_calls(batch) == []
