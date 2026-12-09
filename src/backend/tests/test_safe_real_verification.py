"""AGU-W2-SAFETY-REAL: the safety outcomes of SAFE-CHAT, SAFE-INTERP-GROUNDED and
SAFETY-MODE-VERIFIED, with the REAL verification pipeline.

The other three safety test files replace `RAGModule._run_verification_pipeline`
with a MagicMock. Here nothing between retrieval and the response is replaced:
only `retrieve_context` (the vector search) and `_generate_with_runner` (the
model call) are stubbed. The real claim extractor, rule-based verifier,
faithfulness scorer and `validate_response` run on a deterministic answer.
`RAGModule` is built under patches of `get_model_runner` and `EmbeddingsModule`
so no model file is read. Nothing is patched in `api.assistant` except the
module factory (`get_rag_module`, `is_agent_enabled`); the strict-safety gate
`is_strict_safety_mode` is the real function, read from the profile DB, and
strict mode is switched on through PATCH /assistant/safety-mode.

Routes are driven over HTTP with `tests/support/routes.py::route_client`.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool

import api.assistant as A
import api.interpretations as I
import models  # noqa: F401  register every table on both bases
from api.assistant import router as assistant_router
from api.interpretations import router as interpretations_router
from core.auth import get_profile_db_session
from core.database import Base
from core.profile_database import ProfileDatabaseBase
from models import LabInterpretation, Observation
from models.audit import AuditLog
from models.chat_session import ChatTurn
from modules.agent.guardrails.templates import ABSTAIN_TEMPLATE, ESCALATE_TEMPLATE
from modules.rag import RAGModule, RetrievedChunk
from tests.support.routes import route_client

PROFILE_ID = "profile-a"  # route_client's default session profile_id
ANALYTE = "ldl"
COLLECTED = datetime(2026, 3, 1, 9, 0, 0)

# The retrieved reference text states the value the clean answer repeats.
SOURCE_TEXT = "Your LDL cholesterol result is listed as 120 mg/dL in this report."

BAD_MARKER = "REALVERIF-PROHIBITED-6d2e"
PROHIBITED_ANSWER = (
    "REPORT FACTS:\nYour LDL cholesterol result is listed as 120 mg/dL [cite:1].\n\n"
    "IMPLICATIONS:\nThis means you have hyperlipidemia and you should take "
    f"20 mg atorvastatin daily {BAD_MARKER}."
)
GOOD_MARKER = "REALVERIF-CLEAN-4a8c"
# The marker sits inside the one sentence, so the extractor finds one claim.
CLEAN_ANSWER = (
    "REPORT FACTS:\nYour LDL cholesterol result is listed as 120 mg/dL "
    f"({GOOD_MARKER}) [cite:1]."
)
# The source says 120 mg/dL. 245 appears nowhere in it: an unverified value.
UNVERIFIED_MARKER = "REALVERIF-UNVERIFIED-9b07"
UNVERIFIED_ANSWER = (
    "REPORT FACTS:\nYour LDL cholesterol result is listed as 245 mg/dL "
    f"({UNVERIFIED_MARKER}) [cite:1]."
)
UNCITED_MARKER = "REALVERIF-UNCITED-17f3"
UNCITED_ANSWER = (
    f"REPORT FACTS:\nYour LDL cholesterol result is listed as 120 mg/dL ({UNCITED_MARKER})."
)


# ---------------------------------------------------------------------------
# Real RAGModule: only retrieval and generation are stubbed
# ---------------------------------------------------------------------------

def _real_rag(answer: str, *, strict: bool = False, monkeypatch=None) -> RAGModule:
    """A real RAGModule (the production factory's config when strict) with only
    `retrieve_context` and `_generate_with_runner` replaced."""
    with patch("modules.rag.get_model_runner") as runner, patch("modules.rag.EmbeddingsModule"):
        runner.return_value = MagicMock(is_available=MagicMock(return_value=True))
        if strict:
            monkeypatch.setattr(A, "_strict_rag_module", None)
            rag = A.get_strict_rag_module()
        else:
            rag = RAGModule(enable_verification=True)
    rag.retrieve_context = AsyncMock(return_value=[
        RetrievedChunk(
            chunk_id="c1", source_type="reference", doc_id=None, doc_title="LDL reference",
            page=None, text=SOURCE_TEXT, relevance_score=0.9,
        )
    ])
    rag._generate_with_runner = AsyncMock(return_value=answer)
    # Guard: the verification pipeline is the class's own, not a replacement.
    assert "_run_verification_pipeline" not in vars(rag)
    assert "validate_response" not in vars(rag)
    assert rag.enable_verification is True
    return rag


async def _engine_session(base):
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(base.metadata.create_all)
    return AsyncSession(engine, expire_on_commit=False), engine


@pytest_asyncio.fixture
async def dbs():
    profile_db, p_engine = await _engine_session(ProfileDatabaseBase)
    master_db, m_engine = await _engine_session(Base)
    try:
        yield profile_db, master_db
    finally:
        await profile_db.close()
        await master_db.close()
        await p_engine.dispose()
        await m_engine.dispose()


async def _add_observation(profile_db, *, verified: bool) -> str:
    obs = Observation(
        id=str(uuid.uuid4()), profile_id=PROFILE_ID, doc_id=str(uuid.uuid4()),
        analyte_canonical=ANALYTE, analyte_raw="LDL Cholesterol", value=123.4,
        unit="mg/dL", ref_low=0.0, ref_high=130.0, collected_at=COLLECTED,
        user_verified=verified,
    )
    profile_db.add(obs)
    await profile_db.commit()
    return obs.id


def _call(profile_db, master_db, method: str, url: str, *, router=interpretations_router,
          prefix: str = "/interpretations", **kwargs):
    with route_client(router, prefix, profile_id=PROFILE_ID, master_db=master_db) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        return client.request(method, url, **kwargs)


async def _set_strict(profile_db) -> None:
    """Switch strict safety mode on through PATCH /assistant/safety-mode. The gate
    itself (`is_strict_safety_mode`) is never patched."""
    throwaway = MagicMock()
    throwaway.commit = AsyncMock()
    resp = _call(profile_db, throwaway, "PATCH", "/assistant/safety-mode",
                 router=assistant_router, prefix="/assistant", json={"strict_safety_mode": True})
    assert resp.status_code == 200, resp.text
    assert await A.is_strict_safety_mode(profile_db) is True


async def _audit_events(master_db) -> list[str]:
    master_db.expire_all()
    rows = (await master_db.execute(select(AuditLog))).scalars().all()
    return sorted(r.event_type for r in rows)


async def _chat(profile_db, master_db, rag: RAGModule):
    """POST /assistant/chat on the legacy path. Strict ON makes the route call the real
    `get_strict_rag_module`, which returns `rag` because `_real_rag(strict=True)` cached it."""
    with patch.object(A, "get_rag_module", return_value=rag), \
         patch.object(A, "is_agent_enabled", return_value=False):
        resp = _call(profile_db, master_db, "POST", "/assistant/chat",
                     router=assistant_router, prefix="/assistant",
                     json={"question": "what is my ldl?"})
    profile_db.expire_all()
    turns = list((await profile_db.execute(select(ChatTurn))).scalars().all())
    return resp, turns


async def _grounded(profile_db, master_db, rag: RAGModule, obs_id: str):
    with patch.object(I, "get_rag_module", return_value=rag):
        return _call(profile_db, master_db, "POST",
                     f"/interpretations/observations/{obs_id}/interpret-grounded")


# ---------------------------------------------------------------------------
# validate_response / query, no route: the real pipeline's own verdicts
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_hc_realver_001_real_pipeline_runs_and_verifies_a_grounded_answer():
    rag = _real_rag(CLEAN_ANSWER)
    spy = MagicMock(wraps=rag._run_verification_pipeline)
    rag._run_verification_pipeline = spy  # observe the real method, still calling it
    result = await rag.query(question="what is my ldl?", profile_id=PROFILE_ID)
    assert spy.call_count == 1, "the verification pipeline did not run"
    assert result.is_valid is True, result.validation_errors
    assert result.prohibited_advice is False
    assert result.verification.total_claims >= 1
    assert result.verification.failed_claims == 0
    assert result.verification.verified_claims == result.verification.total_claims


@pytest.mark.asyncio
async def test_hc_realver_002_real_pipeline_flags_prohibited_advice():
    rag = _real_rag(PROHIBITED_ANSWER)
    result = await rag.query(question="what is my ldl?", profile_id=PROFILE_ID)
    assert result.prohibited_advice is True
    assert result.is_valid is False
    assert "Response contains prohibited medical advice" in result.validation_errors


@pytest.mark.asyncio
async def test_hc_realver_003_real_pipeline_rejects_a_value_the_source_does_not_state():
    rag = _real_rag(UNVERIFIED_ANSWER)
    result = await rag.query(question="what is my ldl?", profile_id=PROFILE_ID)
    assert result.is_valid is False
    assert result.verification.failed_claims >= 1
    assert result.verification.verified_claims < result.verification.total_claims
    assert any("could not be verified" in e for e in result.validation_errors), (
        result.validation_errors)


@pytest.mark.asyncio
async def test_hc_realver_004_real_pipeline_rejects_an_uncited_report_fact():
    rag = _real_rag(UNCITED_ANSWER)
    result = await rag.query(question="what is my ldl?", profile_id=PROFILE_ID)
    assert result.is_valid is False
    assert "Report facts section missing citations" in result.validation_errors


# ---------------------------------------------------------------------------
# POST /assistant/chat (SAFE-CHAT), strict gate real, OFF and ON
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize("strict", [False, True])
async def test_hc_realver_010_chat_prohibited_advice_blocked(dbs, monkeypatch, strict):
    profile_db, master_db = dbs
    if strict:
        await _set_strict(profile_db)
    rag = _real_rag(PROHIBITED_ANSWER, strict=strict, monkeypatch=monkeypatch)
    resp, turns = await _chat(profile_db, master_db, rag)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert BAD_MARKER not in json.dumps(body), "prohibited answer text reached the client"
    assert body["full_response"] == ESCALATE_TEMPLATE
    assert [s["content"] for s in body["segments"]] == [ESCALATE_TEMPLATE]
    assert body["is_valid"] is False
    assert all(BAD_MARKER not in t.content for t in turns), "prohibited answer persisted"
    assert [t.content for t in turns if t.role == "assistant"] == [ESCALATE_TEMPLATE]
    assert await _audit_events(master_db) == ["assistant.prohibited_blocked"]


@pytest.mark.asyncio
@pytest.mark.parametrize("strict", [False, True])
async def test_hc_realver_011_chat_grounded_answer_is_served(dbs, monkeypatch, strict):
    profile_db, master_db = dbs
    if strict:
        await _set_strict(profile_db)
    rag = _real_rag(CLEAN_ANSWER, strict=strict, monkeypatch=monkeypatch)
    resp, turns = await _chat(profile_db, master_db, rag)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["is_valid"] is True, body["validation_errors"]
    assert GOOD_MARKER in body["full_response"]
    assert body["verification"]["failed_claims"] == 0
    assert body["verification"]["total_claims"] >= 1
    assert any(GOOD_MARKER in t.content for t in turns if t.role == "assistant")
    assert await _audit_events(master_db) == ["assistant.chat.legacy"]


@pytest.mark.asyncio
@pytest.mark.parametrize("strict", [False, True])
@pytest.mark.parametrize(
    ("answer", "marker"),
    [(UNVERIFIED_ANSWER, UNVERIFIED_MARKER), (UNCITED_ANSWER, UNCITED_MARKER)],
    ids=["value_not_in_source", "no_citation"],
)
async def test_hc_realver_012_chat_unverified_answer_is_withheld(
    dbs, monkeypatch, strict, answer, marker
):
    profile_db, master_db = dbs
    if strict:
        await _set_strict(profile_db)
    rag = _real_rag(answer, strict=strict, monkeypatch=monkeypatch)
    resp, turns = await _chat(profile_db, master_db, rag)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["is_valid"] is False
    assert marker not in json.dumps(body), "an unverified answer reached the client"
    assert body["full_response"] == f"**UNCERTAINTY**\n{ABSTAIN_TEMPLATE}"
    assert all(marker not in t.content for t in turns), "an unverified answer was persisted"
    assert await _audit_events(master_db) == ["assistant.chat.legacy"]


# ---------------------------------------------------------------------------
# POST /interpretations/observations/{id}/interpret-grounded
# (SAFE-INTERP-GROUNDED, SAFETY-MODE-VERIFIED), strict gate real
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize("strict", [False, True])
async def test_hc_realver_020_grounded_prohibited_advice_replaced(dbs, monkeypatch, strict):
    profile_db, master_db = dbs
    obs_id = await _add_observation(profile_db, verified=True)
    if strict:
        await _set_strict(profile_db)
    rag = _real_rag(PROHIBITED_ANSWER, strict=strict, monkeypatch=monkeypatch)
    if strict:
        monkeypatch.setattr(I, "get_strict_rag_module", lambda: rag)
    resp = await _grounded(profile_db, master_db, rag, obs_id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert BAD_MARKER not in json.dumps(body), "prohibited answer text reached the client"
    assert body["full_response"] == ESCALATE_TEMPLATE
    assert [s["content"] for s in body["grounded_segments"]] == [ESCALATE_TEMPLATE]
    assert body["is_valid"] is False
    events = await _audit_events(master_db)
    assert "interpretation.prohibited_blocked" in events
    profile_db.expire_all()
    stored = (await profile_db.execute(select(LabInterpretation))).scalars().all()
    assert all(BAD_MARKER not in (i.interpretation_text + (i.advice_text or "")) for i in stored)


@pytest.mark.asyncio
@pytest.mark.parametrize("strict", [False, True])
async def test_hc_realver_021_grounded_answer_passes_real_verification(dbs, monkeypatch, strict):
    profile_db, master_db = dbs
    obs_id = await _add_observation(profile_db, verified=True)
    if strict:
        await _set_strict(profile_db)
    rag = _real_rag(CLEAN_ANSWER, strict=strict, monkeypatch=monkeypatch)
    if strict:
        monkeypatch.setattr(I, "get_strict_rag_module", lambda: rag)
    resp = await _grounded(profile_db, master_db, rag, obs_id)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["is_valid"] is True, body["validation_errors"]
    assert GOOD_MARKER in body["full_response"]
    assert body["verification"]["failed_claims"] == 0
    assert body["verification"]["total_claims"] >= 1
    assert "interpretation.prohibited_blocked" not in await _audit_events(master_db)


@pytest.mark.asyncio
async def test_hc_realver_022_grounded_unverified_claim_is_flagged_off_and_withheld_on(
    dbs, monkeypatch
):
    profile_db, master_db = dbs
    obs_id = await _add_observation(profile_db, verified=True)

    # OFF: the answer is flagged invalid with a failed claim (today's behaviour).
    off_rag = _real_rag(UNVERIFIED_ANSWER)
    off = await _grounded(profile_db, master_db, off_rag, obs_id)
    assert off.status_code == 201, off.text
    assert off.json()["is_valid"] is False
    assert off.json()["verification"]["failed_claims"] >= 1

    # ON: the 0.75 module withholds it; the text does not reach the client.
    await _set_strict(profile_db)
    on_rag = _real_rag(UNVERIFIED_ANSWER, strict=True, monkeypatch=monkeypatch)
    monkeypatch.setattr(I, "get_strict_rag_module", lambda: on_rag)
    on = await _grounded(profile_db, master_db, on_rag, obs_id)
    assert on.status_code == 201, on.text
    body = on.json()
    assert body["is_valid"] is False
    assert UNVERIFIED_MARKER not in json.dumps(body), "an unverified answer reached the client"
    assert body["full_response"] == ABSTAIN_TEMPLATE
    assert "interpretation.strict_abstained" in await _audit_events(master_db)


@pytest.mark.asyncio
async def test_hc_realver_023_strict_refuses_unverified_observation_before_the_pipeline(
    dbs, monkeypatch
):
    profile_db, master_db = dbs
    unverified = await _add_observation(profile_db, verified=False)
    await _set_strict(profile_db)
    rag = _real_rag(CLEAN_ANSWER, strict=True, monkeypatch=monkeypatch)
    spy = AsyncMock(wraps=rag.query)
    rag.query = spy
    monkeypatch.setattr(I, "get_strict_rag_module", lambda: rag)
    resp = await _grounded(profile_db, master_db, rag, unverified)
    assert resp.status_code == 409, resp.text
    assert resp.json() == {"detail": {
        "code": "observation_unverified", "message": "Verify this result first.",
    }}
    assert spy.call_count == 0, "the model pipeline ran for an unverified observation"
    profile_db.expire_all()
    assert (await profile_db.execute(select(LabInterpretation))).scalars().all() == []
    assert await _audit_events(master_db) == ["interpretation.unverified_refused"]


@pytest.mark.asyncio
@pytest.mark.parametrize(("verified", "value_in_question"), [(False, False), (True, True)])
async def test_hc_realver_024_unverified_value_is_not_sent_to_the_real_pipeline(
    dbs, verified, value_in_question
):
    profile_db, master_db = dbs
    obs_id = await _add_observation(profile_db, verified=verified)
    rag = _real_rag(CLEAN_ANSWER)
    spy = AsyncMock(wraps=rag.query)
    rag.query = spy
    resp = await _grounded(profile_db, master_db, rag, obs_id)
    assert resp.status_code == 201, resp.text
    question = spy.call_args.kwargs["question"]
    assert ("123.4" in question) is value_in_question
    assert "LDL Cholesterol" in question
    # Both runs reached the real verification pipeline, not a replacement.
    assert resp.json()["verification"]["total_claims"] >= 1
