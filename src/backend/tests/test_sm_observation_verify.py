"""AGU-SM-VERIFY: a Hypothesis state machine over the observation verification lifecycle.

Plan: docs/plans/2026-12-08-batch-1208c-agentic-upgrade-plan.md, section W (top flow 2).

States an observation moves through: parsed (written by the extraction pipeline),
edited, verified, unverified, reprocessed. Every transition is an HTTP request through
tests/support/routes.py::route_client, so FastAPI's dependency graph runs. The profile
database is the real one: a vault opened by PerProfileDatabaseManager (key unseal,
SQLCipher when installed, Alembic migrations), reached through the real
`get_profile_db_session` dependency, which this file never overrides. The master DB is
a real file, read back on a separate connection, so only committed audit rows count.

After every step the stored rows are compared with a plain-Python model:

- the version goes up by exactly one per accepted change and never on a refused undo
  or on a repeat plain Verify of an already verified row;
- a verified document drops to parsed when a child is unverified, and is verified
  only while every child is;
- an unverified value never reaches the observation summary block of the legacy RAG
  prompt (the "YOUR RESULTS" block built from Observation rows, modules/rag.py), and
  under strict safety mode never reaches an interpretation: generation is refused,
  a stored card is refused, and GET /recent leaves it out;
- an edit, and the original it replaced, survive unverify;
- each transition commits exactly the audit rows the model expects.

Strict safety mode is switched on once through PATCH /assistant/safety-mode. With the
mode off the interpretation routes serve unverified rows by design
(SAFETY-MODE-VERIFIED, tests/test_safety_mode_verified.py); that mode is not driven here.

What is faked, all below the routes: the stored file (`get_decrypted_document` hands
back PDF bytes kept in memory), entity classification, the embedding model (ingest and
retrieval use a constant vector, so every stored chunk is a retrieval candidate) and the
model runner (the prompt is captured, nothing is generated).
The real ExtractModule parses the PDF; the real InterpretModule writes the cards; the
real `_create_chunks_and_embeddings` chunks the extracted text and stores the rows.

Document chunks (RAG-CHUNKS-VERIFIED, owner answer RAG-CHUNKS-D4-Q 2026-12-10: chunks
from verified documents only): each document's report text is in the vault as real
chunks, and the RAG invariant checks that a report line reaches the prompt only while
its document is verified. HC-SMV-003 drives the same check through POST /assistant/chat.

A repeat plain Verify of an already verified row is a no-op (VERIFY-SINGLE-NOOP, owner
ruling 2026-12-10, matching VERIFY-NOOP for Verify all and Undo): it answers 200 and the
model moves nothing, so the stored-rows invariant shows no version bump and
`_expect_audit` shows no audit row. A Verify that sends an edit is still a change.
"""

from __future__ import annotations

import io
import json
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from types import SimpleNamespace
from typing import Optional
from unittest.mock import AsyncMock

import pytest
from fastapi import APIRouter
from hypothesis import Phase
from hypothesis import settings as hyp_settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    invariant,
    rule,
    run_state_machine_as_test,
)
from sqlalchemy import delete, select

import api.assistant as assistant_api
import api.documents as documents_api
from api.assistant import router as assistant_router
from api.interpretations import router as interpretations_router
from api.observations import router as observations_router
from core.config import settings
from core.profile_database import get_profile_db_manager
from core.security import generate_encryption_key, seal_key_with_dpapi
from models import Chunk, Document, Embedding, LabInterpretation, Observation
from modules.rag import RAGModule
from tests.support.master_db import audit_rows, make_master_db, seed_profile, use_master
from tests.support.minimal_pdf import minimal_pdf
from tests.support.routes import route_client

PROFILE = "5a3c1e52-9d1b-4a7e-8f10-6b2d4c8e0a11"
PASSWORD = "sm-verify-password-1"

# One PDF per document. Both carry the same two analytes, and document 1 is the newer
# one: an unverified row there is "latest" unless the consumer filters on the flag.
# Every value is a token no other value, range or date contains.
ANALYTES = ("hemoglobin", "glucose")
PDF_LINES = (
    [
        "Patient: Jane Test  DOB: 1970-01-01  Collected: 01/10/2026",
        "Hemoglobin: 13.1 g/dL (12.0-16.0)",
        "Glucose: 91.5 mg/dL (70-100)",
    ],
    [
        "Patient: Jane Test  DOB: 1970-01-01  Collected: 02/20/2026",
        "Hemoglobin: 14.3 g/dL (12.0-16.0)",
        "Glucose: 97.5 mg/dL (70-100)",
    ],
)
PARSED = ({"hemoglobin": 13.1, "glucose": 91.5}, {"hemoglobin": 14.3, "glucose": 97.5})
EDIT_VALUES = (12.6, 15.2, 88.4, 93.7)

REFUSAL = {"code": "observation_unverified", "message": "Verify this result first."}
# The transitions under test write these; reads and interpretation events are not counted.
LIFECYCLE_EVENTS = ("observation.verify", "observation.unverify", "document.verify", "document.parse")


# The report lines that carry a value, as the chunks store them. The observation summary
# never prints a line in this shape, so one of these in a prompt came from a chunk.
REPORT_LINES = tuple(tuple(lines[1:]) for lines in PDF_LINES)


class _StubIngestEmbedder:
    """Stands in for EmbeddingsModule at ingest: no model, one constant vector."""

    def embed_chunks(self, chunks: list) -> list[dict]:
        return [{"model_name": "stub", "vector": [1.0, 0.0], "dimensions": 2} for _ in chunks]

    def vector_to_blob(self, vector: list[float]) -> bytes:
        return b"\x00"


class _StubEmbedder:
    """No model is loaded: retrieval over the stored chunks needs only these three."""

    config = SimpleNamespace(model_name="stub")

    def embed_text(self, text: str) -> list[float]:
        return [1.0, 0.0]

    def blob_to_vector(self, blob: bytes) -> list[float]:
        return [1.0, 0.0]

    def cosine_similarity(self, a: list[float], b: list[float]) -> float:
        return 1.0


class _CapturingRunner:
    """ModelRunner-shaped fake: keeps every prompt the legacy path would send."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def is_available(self) -> bool:
        return True

    async def generate_async(self, prompt: str, config) -> SimpleNamespace:
        self.prompts.append(prompt)
        return SimpleNamespace(
            text="UNCERTAINTIES:\nI don't have enough information", finish_reason="stop"
        )


@dataclass
class _Env:
    client: object
    master: object
    connection: object
    pdfs: dict[str, bytes]
    reached: Counter = field(default_factory=Counter)

    def call(self, fn, *args):
        """Run a coroutine function on the TestClient's own event loop."""
        return self.client.portal.call(fn, *args)


@dataclass
class _Obs:
    id: str
    value: float
    version: int = 1
    verified: bool = False
    original: Optional[float] = None  # the value the first Verify snapshotted
    interpreted: bool = False


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(type(settings), "app_data_path", property(lambda self: tmp_path))
    vault = tmp_path / "vaults" / PROFILE
    vault.mkdir(parents=True)
    sealed, method = seal_key_with_dpapi(
        generate_encryption_key(), fallback_password=PASSWORD, force_password=True
    )
    (vault / "key.bin").write_bytes(sealed)
    (vault / "key.method").write_text(method)

    master = make_master_db(tmp_path)
    seed_profile(master, PROFILE, "Sm Verify")

    pdfs: dict[str, bytes] = {}
    monkeypatch.setattr(
        documents_api, "get_decrypted_document", lambda _pid, doc_id: io.BytesIO(pdfs[doc_id])
    )
    monkeypatch.setattr(documents_api, "EmbeddingsModule", _StubIngestEmbedder)
    monkeypatch.setattr(documents_api, "_classify_and_extract_entities", AsyncMock())

    api = APIRouter()
    api.include_router(observations_router, prefix="/observations")
    api.include_router(documents_api.router, prefix="/documents")
    api.include_router(interpretations_router, prefix="/interpretations")
    api.include_router(assistant_router, prefix="/assistant")

    manager = get_profile_db_manager()
    with route_client(api, "", profile_id=PROFILE) as client:
        use_master(client, master)
        connection = client.portal.call(manager.open_profile_database, PROFILE, PASSWORD)
        try:
            resp = client.patch("/assistant/safety-mode", json={"strict_safety_mode": True})
            assert resp.status_code == 200, resp.text
            yield _Env(client=client, master=master, connection=connection, pdfs=pdfs)
        finally:
            client.portal.call(manager.close_profile_database, PROFILE)


class VerifyLifecycle(RuleBasedStateMachine):
    env: _Env  # set by the test before the machine runs

    def __init__(self) -> None:
        super().__init__()
        self.doc_ids = [str(uuid.uuid4()), str(uuid.uuid4())]
        self.doc_status = ["pending", "pending"]
        self.obs: dict[tuple[int, str], _Obs] = {}
        for d, lines in enumerate(PDF_LINES):
            self.env.pdfs[self.doc_ids[d]] = minimal_pdf([lines])
        self.env.call(self._reset_vault)
        self.seen_audit = {row.id for row in audit_rows(self.env.master)}
        # "parsed" is whatever the real extraction pipeline writes.
        for d in range(2):
            self._reprocess(d)

    # -- vault access through the real connection --------------------------------

    async def _reset_vault(self) -> None:
        async with self.env.connection.get_session() as db:
            await db.execute(delete(LabInterpretation))
            await db.execute(delete(Observation))
            await db.execute(delete(Embedding))
            await db.execute(delete(Chunk))
            await db.execute(delete(Document))
            for d, doc_id in enumerate(self.doc_ids):
                db.add(Document(
                    id=doc_id, profile_id=PROFILE, path_hash=f"{d}" * 64,
                    content_hash=uuid.uuid4().hex * 2, doc_type="lab_pdf",
                    source=f"report-{d}.pdf", status="pending",
                    imported_at=datetime(2026, 3, 1, 9, 0),
                ))

    async def _stored(self) -> dict:
        async with self.env.connection.get_session() as db:
            docs = (await db.execute(select(Document))).scalars().all()
            rows = (await db.execute(select(Observation))).scalars().all()
            cards = (await db.execute(select(LabInterpretation.observation_id))).scalars().all()
            return {
                "docs": {doc.id: (doc.status, doc.verified_at is not None) for doc in docs},
                "obs": {
                    row.id: {
                        "doc": row.doc_id, "analyte": row.analyte_canonical, "value": row.value,
                        "version": row.version, "verified": row.user_verified,
                        "has_verified_at": row.verified_at is not None,
                        "original": json.loads(row.original_value_json)["value"]
                        if row.original_value_json else None,
                    }
                    for row in rows
                },
                "cards": sorted(cards),
                "chunk_text": {
                    doc.id: "\n".join((await db.execute(
                        select(Chunk.text).join(Embedding, Embedding.chunk_id == Chunk.id)
                        .where(Chunk.doc_id == doc.id).order_by(Chunk.chunk_index)
                    )).scalars().all())
                    for doc in docs
                },
            }

    async def _rag_prompts(self, analyte: str) -> list[str]:
        rag = RAGModule(enable_verification=False)
        rag._embedder = _StubEmbedder()
        runner = _CapturingRunner()
        async with self.env.connection.get_session() as db:
            await rag.query(
                question=f"How is my {analyte}?", profile_id=PROFILE,
                selected_analytes=[analyte], include_references=False,
                model_runner=runner, master_db=None, profile_db=db,
            )
        return runner.prompts

    # -- helpers -----------------------------------------------------------------

    def _expect_audit(self, expected: list[tuple[str, str]]) -> list:
        """The lifecycle audit rows committed since the last step are exactly `expected`."""
        new = [row for row in audit_rows(self.env.master) if row.id not in self.seen_audit]
        self.seen_audit.update(row.id for row in new)
        lifecycle = [row for row in new if row.event_type in LIFECYCLE_EVENTS]
        assert sorted((row.event_type, row.entity_id) for row in lifecycle) == sorted(expected)
        return lifecycle

    def _siblings(self, d: int) -> list[_Obs]:
        return [self.obs[(d, analyte)] for analyte in ANALYTES]

    def _after_verify(self, d: int) -> None:
        if all(o.verified for o in self._siblings(d)):
            self.doc_status[d] = "verified"

    def _reprocess(self, d: int) -> None:
        doc_id = self.doc_ids[d]
        resp = self.env.client.post(f"/documents/{doc_id}/reprocess")
        assert resp.status_code == 200, resp.text
        assert resp.json()["observations_extracted"] == len(ANALYTES), resp.text
        stored = self.env.call(self._stored)["obs"]
        fresh = {row["analyte"]: obs_id for obs_id, row in stored.items() if row["doc"] == doc_id}
        assert sorted(fresh) == sorted(ANALYTES), fresh
        for analyte in ANALYTES:
            # A rebuild: new ids, the parsed value, version 1, nothing verified or kept.
            self.obs[(d, analyte)] = _Obs(id=fresh[analyte], value=PARSED[d][analyte])
        self.doc_status[d] = "parsed"
        self._expect_audit([("document.parse", doc_id)] * 2)

    def _verify(self, d: int, analyte: str, body: dict) -> None:
        o = self.obs[(d, analyte)]
        resp = self.env.client.post(f"/observations/{o.id}/verify", json=body)
        assert resp.status_code == 200, resp.text
        if o.verified and not body:
            # VERIFY-SINGLE-NOOP: nothing moves, and the invariant below shows it.
            assert resp.json()["user_verified"] is True
            self._expect_audit([])
            return
        if o.original is None:
            o.original = o.value
        if "value" in body:
            o.value = body["value"]
        o.version += 1
        o.verified = True
        self._after_verify(d)
        assert resp.json()["user_verified"] is True
        self._expect_audit([("observation.verify", o.id)])

    # -- transitions -------------------------------------------------------------

    @rule(d=st.integers(0, 1), analyte=st.sampled_from(ANALYTES))
    def verify(self, d, analyte):
        self.env.reached["reverify" if self.obs[(d, analyte)].verified else "verify"] += 1
        self._verify(d, analyte, {})

    @rule(d=st.integers(0, 1), analyte=st.sampled_from(ANALYTES), value=st.sampled_from(EDIT_VALUES))
    def verify_with_edit(self, d, analyte, value):
        self.env.reached["edit"] += 1
        self._verify(d, analyte, {"value": value})

    @rule(d=st.integers(0, 1), analyte=st.sampled_from(ANALYTES))
    def unverify(self, d, analyte):
        o = self.obs[(d, analyte)]
        resp = self.env.client.post(f"/observations/{o.id}/unverify")
        if not o.verified:
            # VERIFY-UNDO-NOOP: refused, and the invariant below shows nothing moved.
            assert resp.status_code == 409, resp.text
            assert resp.json()["detail"] == "Observation is not verified"
            self._expect_audit([])
            self.env.reached["undo_refused"] += 1
            return
        assert resp.status_code == 200, resp.text
        o.version += 1
        o.verified = False
        if self.doc_status[d] == "verified":
            self.doc_status[d] = "parsed"
            self.env.reached["document_dropped_to_parsed"] += 1
        if o.original is not None and o.value != o.original:
            self.env.reached["edit_survived_unverify"] += 1
        assert resp.json()["user_verified"] is False
        self._expect_audit([("observation.unverify", o.id)])

    @rule(d=st.integers(0, 1))
    def verify_all(self, d):
        resp = self.env.client.post(f"/documents/{self.doc_ids[d]}/verify")
        assert resp.status_code == 200, resp.text
        checked = 0
        for o in self._siblings(d):
            if o.verified:
                continue  # VERIFY-NOOP (a): an already checked row keeps its version
            if o.original is None:
                o.original = o.value
            o.version += 1
            o.verified = True
            checked += 1
        self.doc_status[d] = "verified"
        assert resp.json()["verified_count"] == checked
        (row,) = self._expect_audit([("document.verify", self.doc_ids[d])])
        assert json.loads(row.details_json)["verified_count"] == checked
        self.env.reached["verify_all_skipped_some" if checked < len(ANALYTES) else "verify_all"] += 1

    @rule(d=st.integers(0, 1))
    def reprocess(self, d):
        if any(o.version > 1 for o in self._siblings(d)):
            self.env.reached["reprocess_after_changes"] += 1
        self._reprocess(d)

    @rule(d=st.integers(0, 1), analyte=st.sampled_from(ANALYTES))
    def interpret(self, d, analyte):
        o = self.obs[(d, analyte)]
        resp = self.env.client.post(f"/interpretations/observations/{o.id}/interpret")
        if o.verified:
            assert resp.status_code == 201, resp.text
            assert resp.json()["observation_id"] == o.id
            o.interpreted = True
            self.env.reached["interpreted"] += 1
        else:
            assert resp.status_code == 409, resp.text
            assert resp.json()["detail"] == REFUSAL
            self.env.reached["interpret_refused"] += 1
        self._expect_audit([])

    # -- invariants --------------------------------------------------------------

    def check(self) -> None:
        """Every invariant, for the scripted walk (Hypothesis runs them itself)."""
        self.stored_rows_match_the_model()
        self.unverified_values_stay_out_of_the_rag_prompt()
        self.unverified_values_reach_no_interpretation()

    @invariant()
    def stored_rows_match_the_model(self):
        stored = self.env.call(self._stored)
        expected_obs = {
            o.id: {
                "doc": self.doc_ids[d], "analyte": analyte, "value": o.value,
                "version": o.version, "verified": o.verified,
                "has_verified_at": o.verified, "original": o.original,
            }
            for (d, analyte), o in self.obs.items()
        }
        assert stored["obs"] == expected_obs
        assert stored["docs"] == {
            doc_id: (self.doc_status[d], self.doc_status[d] == "verified")
            for d, doc_id in enumerate(self.doc_ids)
        }
        # Read from the stored rows alone, not from the model's own bookkeeping.
        for doc_id, (status, _) in stored["docs"].items():
            children = [row["verified"] for row in stored["obs"].values() if row["doc"] == doc_id]
            assert status == ("verified" if all(children) else "parsed"), (doc_id, status, children)
        assert stored["cards"] == sorted(o.id for o in self.obs.values() if o.interpreted)
        # The chunks are really in the vault, verified document or not: without them the
        # chunk checks below could not fail.
        for d, doc_id in enumerate(self.doc_ids):
            for line in REPORT_LINES[d]:
                assert line in stored["chunk_text"][doc_id], (line, stored["chunk_text"])

    @invariant()
    def unverified_values_stay_out_of_the_rag_prompt(self):
        # The observation summary block, and (RAG-CHUNKS-VERIFIED) the document chunks.
        for analyte in ANALYTES:
            rows = [self.obs[(d, analyte)] for d in (1, 0)]  # newest document first
            verified = [o.value for o in rows if o.verified]
            prompts = self.env.call(self._rag_prompts, analyte)
            if not verified:
                assert prompts == [], f"{analyte}: a prompt was built from unverified rows only"
                self.env.reached["rag_no_verified_rows"] += 1
                continue
            # Positive control first: the observation lookup swallows its own errors.
            assert len(prompts) == 1, prompts
            assert f"Latest value : {verified[0]}" in prompts[0], prompts[0]
            for o in rows:
                if not o.verified and o.value not in verified:
                    assert str(o.value) not in prompts[0], (
                        f"unverified {analyte} value {o.value} reached the RAG prompt"
                    )
                    self.env.reached["rag_unverified_kept_out"] += 1
            # Chunks inherit the parent document's status (D4, RAG-CHUNKS-D4-Q).
            for d in range(2):
                for line in REPORT_LINES[d]:
                    if self.doc_status[d] == "verified":
                        assert line in prompts[0], f"verified document {d} chunk missing: {line}"
                        self.env.reached["rag_chunk_served"] += 1
                    else:
                        assert line not in prompts[0], (
                            f"chunk text of unverified document {d} reached the RAG prompt: {line}"
                        )
                        self.env.reached["rag_chunk_kept_out"] += 1

    @invariant()
    def unverified_values_reach_no_interpretation(self):
        recent = self.env.client.get("/interpretations/recent")
        assert recent.status_code == 200, recent.text
        assert sorted(card["observation_id"] for card in recent.json()) == sorted(
            o.id for o in self.obs.values() if o.interpreted and o.verified
        )
        for o in self.obs.values():
            if o.interpreted and not o.verified:
                stored = self.env.client.get(f"/interpretations/observations/{o.id}/interpretation")
                assert stored.status_code == 409, stored.text
                assert stored.json()["detail"] == REFUSAL
                self.env.reached["stored_card_refused"] += 1


# Every state the plan names must really be visited: a machine that never undid a
# verified row, or never held an unverified row beside a verified one, proves nothing.
MUST_REACH = (
    "verify", "reverify", "edit", "undo_refused", "document_dropped_to_parsed",
    "edit_survived_unverify", "verify_all", "verify_all_skipped_some",
    "reprocess_after_changes", "interpreted", "interpret_refused", "stored_card_refused",
    "rag_no_verified_rows", "rag_unverified_kept_out", "rag_chunk_served", "rag_chunk_kept_out",
)
# The random walk is derandomized, so what it reaches is fixed for the pinned Hypothesis
# (requirements.txt, 6.170.9). A Hypothesis bump may draw other paths and trip this list
# with no product change: re-measure and edit the list then. The scripted walk above is
# the guarantee that every named state is checked; this list only stops the random walk
# from passing empty.
# Re-measured 2026-12-11 after VERIFY-SINGLE-NOOP and RAG-CHUNKS-VERIFIED met in this file:
# the walk now draws no repeat plain Verify ("reverify", still checked by the scripted
# walk) and does reach "stored_card_refused".
RANDOM_WALK_MUST_REACH = (
    "verify", "edit", "undo_refused", "document_dropped_to_parsed",
    "verify_all", "verify_all_skipped_some", "reprocess_after_changes", "interpreted",
    "interpret_refused", "stored_card_refused", "rag_no_verified_rows",
    "rag_unverified_kept_out", "rag_chunk_served", "rag_chunk_kept_out",
)


def _assert_reached(env: _Env, names: tuple[str, ...]) -> None:
    missing = [name for name in names if not env.reached[name]]
    assert not missing, f"states never reached: {missing}; reached {dict(env.reached)}"


def test_hc_smv_001_scripted_walk_visits_every_named_state(env):
    """One fixed path through the same rules and invariants, so each named state is
    checked on every run whatever the random walk below happens to draw."""
    VerifyLifecycle.env = env
    try:
        machine = VerifyLifecycle()
        steps = [
            (machine.verify_with_edit, {"d": 0, "analyte": "hemoglobin", "value": 15.2}),
            (machine.unverify, {"d": 0, "analyte": "hemoglobin"}),  # the edit stays
            (machine.unverify, {"d": 0, "analyte": "hemoglobin"}),  # refused, nothing moves
            (machine.verify_all, {"d": 0}),
            (machine.interpret, {"d": 0, "analyte": "glucose"}),
            (machine.unverify, {"d": 0, "analyte": "glucose"}),  # document drops, card refused
            (machine.interpret, {"d": 0, "analyte": "glucose"}),  # refused
            (machine.verify, {"d": 0, "analyte": "glucose"}),
            (machine.verify, {"d": 0, "analyte": "glucose"}),  # repeat
            (machine.verify_all, {"d": 0}),  # nothing left to check
            (machine.reprocess, {"d": 0}),
        ]
        machine.check()
        for step, kwargs in steps:
            step(**kwargs)
            machine.check()
    finally:
        del VerifyLifecycle.env
    _assert_reached(env, MUST_REACH)


def test_hc_smv_002_random_walk_keeps_every_invariant(env):
    VerifyLifecycle.env = env
    try:
        run_state_machine_as_test(
            VerifyLifecycle,
            settings=hyp_settings(
                max_examples=12, stateful_step_count=15, derandomize=True,
                deadline=None, database=None,
                # No shrink phase: shrinking a failure replays the vault for about five
                # minutes (measured). An unshrunk path is at most 15 steps, and the
                # scripted walk above names the state directly.
                phases=(Phase.explicit, Phase.reuse, Phase.generate),
            ),
        )
    finally:
        del VerifyLifecycle.env
    _assert_reached(env, RANDOM_WALK_MUST_REACH)


def test_hc_smv_003_unverified_document_chunk_never_reaches_the_chat_prompt(env, monkeypatch):
    """RAG-CHUNKS-VERIFIED over HTTP: POST /assistant/chat on the legacy path sends a
    report line to the model only while that line's document is verified."""
    runner = _CapturingRunner()
    rag = RAGModule(enable_verification=False)
    rag._embedder = _StubEmbedder()
    monkeypatch.setattr(assistant_api, "is_agent_enabled", lambda _settings: False)
    monkeypatch.setattr(assistant_api, "_rag_module", rag)
    monkeypatch.setattr(assistant_api, "_strict_rag_module", rag)
    monkeypatch.setattr(
        "core.external_runner.get_runner_for_request", AsyncMock(return_value=runner)
    )

    def ask() -> str:
        before = len(runner.prompts)
        resp = env.client.post("/assistant/chat", json={
            "question": "What does my report show for glucose?",
            "selected_analytes": ["glucose"], "include_references": False,
        })
        assert resp.status_code == 200, resp.text
        assert len(runner.prompts) == before + 1, resp.text
        return runner.prompts[-1]

    older, newer = REPORT_LINES[0][1], REPORT_LINES[1][1]
    assert (older, newer) == ("Glucose: 91.5 mg/dL (70-100)", "Glucose: 97.5 mg/dL (70-100)")

    VerifyLifecycle.env = env
    try:
        machine = VerifyLifecycle()
        machine.verify_all(d=0)
        prompt = ask()
        assert older in prompt, "positive control: the verified document's chunk is missing"
        assert "97.5" not in prompt, "a value from the unverified document reached the prompt"

        machine.verify_all(d=1)
        assert newer in ask(), "the same chunk must be served once its document is verified"

        machine.unverify(d=1, analyte="hemoglobin")  # document 1 drops back to parsed
        prompt = ask()
        assert older in prompt
        assert newer not in prompt, "chunk of a document that is no longer verified was served"
    finally:
        del VerifyLifecycle.env
