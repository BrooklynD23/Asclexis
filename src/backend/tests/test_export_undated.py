"""EXPORT-UNDATED-CRASH: a result with no collection date never breaks an export.

The two sorts compared None with a datetime, so one undated result beside a dated one of the same
test was a TypeError and the whole export a 500.

HC-EUD-001  doctor summary: 200, the undated result is listed last as "Unknown date"
HC-EUD-002  CSV: 200, every result is there, the undated one with a blank date
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime

import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from api.export import router
from core.profile_database import ProfileDatabaseBase
from models import Document, Observation
from tests.support.routes import route_client

PROFILE = str(uuid.uuid4())
WHEN = datetime(2026, 4, 10)


@pytest_asyncio.fixture
async def vault(tmp_path):
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'p.db'}")
    async with engine.begin() as conn:
        await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as db:
        db.add(Document(id="d", profile_id=PROFILE, path_hash="a" * 64, content_hash="b" * 64,
                        doc_type="lab_report", status="verified", imported_at=WHEN))
        for value, when in ((120.0, WHEN), (130.0, None), (140.0, WHEN.replace(month=3))):
            db.add(Observation(id=str(uuid.uuid4()), profile_id=PROFILE, doc_id="d",
                               analyte_canonical="glucose", analyte_raw="Glucose", value=value,
                               unit="mg/dL", ref_low=70.0, ref_high=99.0, flag="H", is_abnormal=True,
                               user_verified=True, collected_at=when))
        await db.commit()
    yield maker
    await engine.dispose()


def test_hc_eud_001_doctor_summary_lists_the_undated_result_last(vault):
    with route_client(router, "/export", profile_id=PROFILE, profile_db=vault,
                      raise_server_exceptions=False) as client:
        response = client.post("/export/doctor-summary", json={"format": "text"})
        assert response.status_code == 200, response.text
        download = client.get(f"/export/doctor-summary/{response.json()['summary_id']}/download")
    assert download.status_code == 200, download.text
    text = download.text
    lines = [line for line in text.splitlines() if line.strip().startswith("• glucose") and "(ref:" in line]
    assert [line.split()[2] for line in lines] == ["120.0", "140.0", "130.0"], text
    assert lines[-1].endswith("Unknown date")


def test_hc_eud_002_csv_keeps_the_undated_result_with_a_blank_date(vault):
    with route_client(router, "/export", profile_id=PROFILE, profile_db=vault,
                      raise_server_exceptions=False) as client:
        response = client.get("/export/csv")
    assert response.status_code == 200, response.text
    rows = list(csv.reader(io.StringIO(response.text)))[1:]
    assert sorted((row[0], float(row[2])) for row in rows) == [
        ("", 130.0), ("2026-03-10", 140.0), ("2026-04-10", 120.0)]
