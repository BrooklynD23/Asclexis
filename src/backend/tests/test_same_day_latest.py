"""SAME-DAY-LATEST: "latest result" means the same row everywhere, even when two share a collection time.

A report usually prints a date with no time, so two results from one day tie on collected_at. Without a
tie-break the list and the chart each picked a different "latest". The later-imported row wins.

HC-SDY-001  results list, trend, panel: one latest, whichever row the database stored first
HC-SDY-002  doctor summary trend: the last value is that same row
HC-SDY-003  agent query_observations, open question: that same row, first
HC-SDY-004  agent query_observations, named test: newest first, so the row limit cuts the OLDEST rows
HC-SDY-005  agent compute_trend: the last point is that same row
HC-SDY-006  interpretation history: "previous" is that same row
HC-SDY-007  panel history: of two reports from one day, the later-imported one comes first
HC-SDY-008  guard: no product query sorts results by date alone; it uses newest_first or oldest_first
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from api.export import _compute_trends, _fetch_observations
from api.observations import router
from core.profile_database import ProfileDatabaseBase
from models import Document, Observation
from modules.agent.tools.compute_trend import ComputeTrendInput, ComputeTrendTool
from modules.agent.tools.query_observations import QueryObservationsInput, QueryObservationsTool
from modules.interpret import InterpretationContext, InterpretModule
from tests.support.routes import route_client

PROFILE = str(uuid.uuid4())
DAY = datetime(2026, 4, 10)
IMPORTED = datetime(2026, 4, 11, 9, 0)
OLDER, NEWER = 92.0, 118.0  # imported first, imported second; both collected on DAY


@pytest_asyncio.fixture
async def maker(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'p.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def _add(maker, value, collected=DAY, imported=IMPORTED):
    """One checked glucose result, committed on its own so row order is insertion order."""
    async with maker() as db:
        # The older report gets the higher id, so ordering by document id picks the wrong one.
        doc = Document(id=("f" if value == OLDER else "0") + str(uuid.uuid4())[1:], profile_id=PROFILE, path_hash=uuid.uuid4().hex * 2,
                       content_hash=uuid.uuid4().hex * 2, doc_type="lab_report", status="verified",
                       imported_at=imported)
        obs = Observation(id=str(uuid.uuid4()), profile_id=PROFILE, doc_id=doc.id,
                          analyte_canonical="glucose", analyte_raw="Glucose", value=value, unit="mg/dL",
                          ref_low=70.0, ref_high=99.0, user_verified=True, collected_at=collected,
                          created_at=imported)
        db.add_all([doc, obs])
        await db.commit()
        return obs


@pytest_asyncio.fixture(params=["older-stored-first", "newer-stored-first"])
async def tied(request, maker):
    """Both storage orders: a query that leaves the tie to the database passes at most one of them."""
    await _add(maker, 80.0, DAY - timedelta(days=30), IMPORTED - timedelta(days=30))
    pair = [(OLDER, IMPORTED), (NEWER, IMPORTED + timedelta(hours=1))]
    for value, imported in pair if request.param == "older-stored-first" else reversed(pair):
        await _add(maker, value, imported=imported)
    return maker


def _ctx(maker):
    return SimpleNamespace(profile_id=PROFILE, run_id="r", step_index=0, db_session=maker,
                           filters=None, audit_db=None)


def test_hc_sdy_001_list_trend_and_panel_name_the_same_latest(tied):
    with route_client(router, "/observations", profile_id=PROFILE, profile_db=tied) as client:
        listed = client.get("/observations/")
        trend = client.get("/observations/trends/glucose")
        panel = client.get("/observations/panels/cmp")
    for response in (listed, trend, panel):
        assert response.status_code == 200, response.text
    assert [row["value"] for row in listed.json()] == [NEWER, OLDER, 80.0]
    assert [point["value"] for point in trend.json()["data_points"]] == [80.0, OLDER, NEWER]
    assert [row["value"] for row in panel.json()["observations"]] == [NEWER]


@pytest.mark.asyncio
async def test_hc_sdy_002_doctor_summary_trend_ends_on_the_same_latest(tied):
    async with tied() as db:
        rows = await _fetch_observations(db, PROFILE)
    assert [row["value"] for row in rows] == [NEWER, OLDER, 80.0]
    (trend,) = _compute_trends(rows)
    assert trend["delta_percent"] == pytest.approx((NEWER - 80.0) / 80.0 * 100)


@pytest.mark.asyncio
async def test_hc_sdy_003_agent_open_question_reads_the_same_latest(tied):
    out = await QueryObservationsTool().run(QueryObservationsInput(), _ctx(tied))
    assert [row.value for row in out.rows] == [NEWER]


@pytest.mark.asyncio
async def test_hc_sdy_004_agent_limit_cuts_the_oldest_rows_of_a_named_test(maker):
    for day in range(5):  # stored oldest first, as a history builds up
        await _add(maker, 90.0 + day, DAY + timedelta(days=day))
    out = await QueryObservationsTool().run(QueryObservationsInput(analyte="glucose", limit=3), _ctx(maker))
    assert [row.value for row in out.rows] == [94.0, 93.0, 92.0]


@pytest.mark.asyncio
async def test_hc_sdy_005_agent_trend_ends_on_the_same_latest(tied):
    out = await ComputeTrendTool().run(ComputeTrendInput(analyte="glucose"), _ctx(tied))
    assert [point.value for point in out.points] == [80.0, OLDER, NEWER]


@pytest.mark.asyncio
async def test_hc_sdy_006_previous_result_is_the_same_latest(tied):
    today = await _add(tied, 101.0, DAY + timedelta(days=30), IMPORTED + timedelta(days=30))
    context = InterpretationContext.__new__(InterpretationContext)
    async with tied() as db:
        await InterpretModule._read_history(InterpretModule.__new__(InterpretModule), today, db, context)
    assert context.historical_values[0][1] == NEWER


def test_hc_sdy_007_panel_history_puts_the_later_imported_report_first(tied):
    with route_client(router, "/observations", profile_id=PROFILE, profile_db=tied) as client:
        response = client.get("/observations/panels/cmp/snapshots")
    assert response.status_code == 200, response.text
    assert [snap["observations"][0]["value"] for snap in response.json()] == [NEWER, OLDER, 80.0]


def test_hc_sdy_008_no_product_query_sorts_results_by_date_alone():
    backend = Path(__file__).resolve().parent.parent
    bare = re.compile(r"\bObservation\.collected_at\.(?:asc|desc)\(\)")
    # The two lists that group one day by test name, then splice newest_first in after it.
    spliced = "Observation.collected_at.desc(), Observation.analyte_canonical, *Observation.newest_first()"
    found = [
        f"{path.relative_to(backend)}:{number}"
        for folder in ("api", "modules", "core")
        for path in sorted((backend / folder).rglob("*.py"))
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if bare.search(line) and spliced not in line
    ]
    assert not found, f"use Observation.newest_first() or oldest_first(): {found}"
