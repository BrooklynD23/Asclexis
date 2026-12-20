"""HC-RPO-001..006 -- RANGE-PRINT-ORDER: the two patient-facing print sites state a stored range low-to-high.

A row stored before #558 can hold its pair upside down (99.0 / 70.0). The knowledge fallback in
api/assistant.py (`_build_knowledge_fallback`, "Reference range: ...") and the legacy RAG context
in modules/rag.py (`RAGModule._get_observation_chunks`, "Reference    : ...") printed it raw, as
"99.0-70.0". Both now read it through modules.reference_range.ordered_range. Nothing stored changes,
and only the printed order moves: the unit suffix, the one-bound and text-only branches, and the
HIGH/LOW label are untouched.

001 and 003 are the RED tests (they fail on main's product code). 002, 004, 005 and 006 are
characterization tests: their expected strings were taken from main's real output and they pass
before and after the fix.

The sites are called directly with a real profile database (the way HC-RDM-021 and
test_rag_trend_units.py do), not through a route, so route_client is not used. Contract I-13: a
test that drives the legacy path only sees rows seeded with `user_verified=True` on a document whose
status is "verified".
"""

from __future__ import annotations

import uuid
from datetime import datetime

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool

from core.database import Base
from core.profile_database import ProfileDatabaseBase
from models import Document, Observation
from models.knowledge_base import BiomarkerKnowledge

PROFILE = "profile-a"
ANALYTE = "ldl_cholesterol"
COLLECTED = datetime(2026, 3, 1, 19, 45)
EN_DASH = "\u2013"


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


@pytest_asyncio.fixture
async def master_db():
    """A master DB holding the LDL knowledge row the fallback block needs."""
    from modules.knowledge_loader import get_knowledge_loader
    from scripts.seed_knowledge_base import BIOMARKER_DATA

    engine = create_async_engine(
        "sqlite+aiosqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session = AsyncSession(engine, expire_on_commit=False)
    get_knowledge_loader().clear_cache()  # the process-wide cache would hide the master DB row
    try:
        data = next(d for d in BIOMARKER_DATA if d["analyte_canonical"] == ANALYTE)
        session.add(BiomarkerKnowledge(id=str(uuid.uuid4()), **data))
        await session.commit()
        yield session
    finally:
        get_knowledge_loader().clear_cache()
        await session.close()
        await engine.dispose()


async def _seed(profile_db, *, value=85.0, low=None, high=None, text=None, unit="mg/dL",
                is_abnormal=False) -> Observation:
    """One verified, unflagged LDL row on a verified document (contract I-13)."""
    doc_id = str(uuid.uuid4())
    profile_db.add(Document(id=doc_id, profile_id=PROFILE, path_hash="p" * 64, content_hash="c" * 64,
                            doc_type="lab_report", status="verified", imported_at=COLLECTED))
    obs = Observation(id=str(uuid.uuid4()), profile_id=PROFILE, doc_id=doc_id,
                      analyte_canonical=ANALYTE, analyte_raw="LDL", value=value, unit=unit,
                      ref_low=low, ref_high=high, ref_range_text=text, flag=None,
                      is_abnormal=is_abnormal, user_verified=True, version=1,
                      collected_at=COLLECTED)
    profile_db.add(obs)
    await profile_db.commit()
    return obs


async def _set(profile_db, obs, **fields) -> None:
    for name, val in fields.items():
        setattr(obs, name, val)
    await profile_db.commit()
    profile_db.expire_all()


async def _fallback_text(master_db, profile_db) -> str:
    from api.assistant import ChatRequest, _build_knowledge_fallback

    response = await _build_knowledge_fallback(
        ChatRequest(question="What is my LDL?"), PROFILE, master_db, profile_db
    )
    return response.full_response


def _fallback_lines(text: str) -> tuple[list[str], list[str]]:
    """The "Reference range:" lines and the "Your result" lines of the fallback block."""
    lines = text.splitlines()
    return ([ln for ln in lines if "Reference range:" in ln],
            [ln for ln in lines if "**Your result**" in ln])


# HC-RPO-001 / 002 / fallback half of 005 and 006 -------------------------------------------------


@pytest.mark.asyncio
async def test_hc_rpo_001_fallback_prints_an_inverted_pair_low_to_high(master_db, profile_db):
    await _seed(profile_db, value=85.0, low=99.0, high=70.0, unit=None)
    text = await _fallback_text(master_db, profile_db)
    assert f"Reference range: 70.0{EN_DASH}99.0" in text
    assert f"99.0{EN_DASH}70.0" not in text


@pytest.mark.asyncio
async def test_hc_rpo_002_fallback_ordered_pair_and_unit_are_byte_identical_to_main(master_db, profile_db):
    await _seed(profile_db, value=85.0, low=70.0, high=99.0, unit="mg/dL")
    ref_lines, _ = _fallback_lines(await _fallback_text(master_db, profile_db))
    assert ref_lines == [f"  Reference range: 70.0{EN_DASH}99.0 mg/dL"]


@pytest.mark.asyncio
async def test_hc_rpo_005_fallback_one_bound_and_text_only_are_identical_to_main(master_db, profile_db):
    obs = await _seed(profile_db, value=85.0, low=70.0, high=None)
    got = {}
    for name, fields in {
        "low_only": dict(ref_low=70.0, ref_high=None, ref_range_text=None),
        "high_only": dict(ref_low=None, ref_high=99.0, ref_range_text=None),
        "text_only": dict(ref_low=None, ref_high=None, ref_range_text="70-99 mg/dL (adult)"),
    }.items():
        await _set(profile_db, obs, **fields)
        got[name], _ = _fallback_lines(await _fallback_text(master_db, profile_db))
    assert got == {
        "low_only": [],
        "high_only": [],
        "text_only": ["  Reference range: 70-99 mg/dL (adult)"],
    }


@pytest.mark.asyncio
async def test_hc_rpo_006_fallback_label_on_an_inverted_pair_is_identical_to_main(master_db, profile_db):
    # One verified, abnormal, unflagged row: the only kind that reaches the label branch.
    obs = await _seed(profile_db, value=85.0, low=99.0, high=70.0, is_abnormal=True)
    got = {}
    for value in (60.0, 85.0, 120.0):
        await _set(profile_db, obs, value=value)
        _, result_lines = _fallback_lines(await _fallback_text(master_db, profile_db))
        [line] = result_lines
        got[value] = "HIGH" if "**[HIGH]**" in line else "LOW" if "**[LOW]**" in line else "none"
    assert got == {60.0: "LOW", 85.0: "none", 120.0: "HIGH"}


# HC-RPO-003 / 004 / RAG half of 005 and 006 ------------------------------------------------------


async def _rag_lines(profile_db) -> tuple[list[str], list[str]]:
    """The "Reference" and "Flag" lines of the RAG "YOUR RESULTS" chunk."""
    from modules.rag import RAGModule

    chunks = await RAGModule()._get_observation_chunks(
        query="What is my LDL?",
        profile_id=PROFILE,
        selected_analytes=[ANALYTE],
        from_date=None,
        to_date=None,
        profile_db=profile_db,
    )
    assert len(chunks) == 1
    lines = chunks[0].text.splitlines()
    return ([ln for ln in lines if ln.startswith("Reference")],
            [ln for ln in lines if ln.startswith("Flag")])


@pytest.mark.asyncio
async def test_hc_rpo_003_rag_chunk_prints_an_inverted_pair_low_to_high(profile_db):
    await _seed(profile_db, value=85.0, low=99.0, high=70.0, unit="mg/dL")
    from modules.rag import RAGModule

    [chunk] = await RAGModule()._get_observation_chunks(
        query="What is my LDL?", profile_id=PROFILE, selected_analytes=[ANALYTE],
        from_date=None, to_date=None, profile_db=profile_db,
    )
    assert f"70.0{EN_DASH}99.0 mg/dL" in chunk.text
    assert f"99.0{EN_DASH}70.0" not in chunk.text


@pytest.mark.asyncio
async def test_hc_rpo_004_rag_chunk_ordered_pair_is_byte_identical_to_main(profile_db):
    await _seed(profile_db, value=85.0, low=70.0, high=99.0, unit="mg/dL")
    ref_lines, _ = await _rag_lines(profile_db)
    assert ref_lines == [f"Reference    : 70.0{EN_DASH}99.0 mg/dL"]


@pytest.mark.asyncio
async def test_hc_rpo_005_rag_one_bound_and_text_only_are_identical_to_main(profile_db):
    obs = await _seed(profile_db, value=85.0, low=70.0, high=None)
    got = {}
    for name, fields in {
        "low_only": dict(ref_low=70.0, ref_high=None, ref_range_text=None),
        "high_only": dict(ref_low=None, ref_high=99.0, ref_range_text=None),
        "text_only": dict(ref_low=None, ref_high=None, ref_range_text="70-99 mg/dL (adult)"),
    }.items():
        await _set(profile_db, obs, **fields)
        got[name], _ = await _rag_lines(profile_db)
    assert got == {
        "low_only": [],
        "high_only": [],
        "text_only": ["Reference    : 70-99 mg/dL (adult)"],
    }


@pytest.mark.asyncio
async def test_hc_rpo_006_rag_flag_on_an_inverted_pair_is_identical_to_main(profile_db):
    obs = await _seed(profile_db, value=85.0, low=99.0, high=70.0)
    got = {}
    for value in (60.0, 85.0, 120.0):
        await _set(profile_db, obs, value=value)
        _, flag_lines = await _rag_lines(profile_db)
        got[value] = flag_lines
    assert got == {60.0: ["Flag         : LOW"], 85.0: [], 120.0: ["Flag         : HIGH"]}
