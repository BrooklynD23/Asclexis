"""HC-M15 care-plan task tests (HC-TASK-NNN).

Follow-up instructions, ordered tests, and referrals extracted from visit
notes become checklist-task *candidates*. Nothing is persisted without
explicit user acceptance, and a candidate NEVER carries an invented due date:
a due date exists only when the source text contains an absolute date, or a
relative expression that can be resolved against an anchored document date.
"""

from __future__ import annotations

import itertools
import sys
import uuid
from datetime import date, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.time import utcnow
from models.care_plan_task import CarePlanTask
from models.document_category import DocumentEntity
from modules.care_tasks import derive_task_candidates
from tests.support.master_db import audit_rows, make_master_db, route_denials_to
from tests.support.migrations import PROFILE_HEAD

# ---------------------------------------------------------------------------
# Shared helpers (mock-session style matches tests/test_source_spans.py)
# ---------------------------------------------------------------------------


def _make_document(
    doc_id: str,
    profile_id: str = "test-profile",
    collection_date: datetime | None = None,
) -> MagicMock:
    doc = MagicMock()
    doc.id = doc_id
    doc.profile_id = profile_id
    doc.source = "visit-note.pdf"
    doc.collection_date = collection_date
    return doc


def _make_entity(doc_id: str, **overrides) -> DocumentEntity:
    fields = dict(
        id=str(uuid.uuid4()),
        doc_id=doc_id,
        category="visit_notes",
        entity_type="follow_up_instruction",
        entity_value="follow-up in 4 weeks",
        confidence=0.75,
        source_page=None,
        char_start=0,
        char_end=20,
        quote="follow-up in 4 weeks",
        verified_by_user=None,
        extraction_version="rule-v2",
    )
    fields.update(overrides)
    return DocumentEntity(**fields)


def _visit_date_entity(doc_id: str, value: str = "04/02/2026") -> DocumentEntity:
    return _make_entity(
        doc_id,
        entity_type="visit_date",
        entity_value=value,
        quote=value,
    )


# ---------------------------------------------------------------------------
# Candidate derivation per entity type
# ---------------------------------------------------------------------------


class TestCandidateDerivation:
    def test_hc_task_001_follow_up_instruction_becomes_candidate(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(
            doc_id,
            entity_type="follow_up_instruction",
            entity_value="Follow-up in 3 months",
            quote="Follow-up in 3 months",
        )
        candidates = derive_task_candidates([ent], doc)
        assert len(candidates) == 1
        cand = candidates[0]
        assert cand["source_entity_id"] == ent.id
        assert cand["source_document_id"] == doc_id
        assert cand["source_quote"] == "Follow-up in 3 months"
        # No anchor date on the document -> relative timing cannot resolve.
        assert cand["due_date"] is None
        assert cand["due_date_confidence"] is None
        assert cand["suggested_status"] == "needs_review"

    def test_hc_task_002_test_ordered_title_is_concise_imperative(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(
            doc_id,
            entity_type="test_ordered",
            entity_value="Repeat CBC in 4 weeks",
            quote="Repeat CBC in 4 weeks",
        )
        candidates = derive_task_candidates([ent], doc)
        assert len(candidates) == 1
        assert candidates[0]["title"] == "Repeat CBC"

    def test_hc_task_003_referral_title_mentions_target(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(
            doc_id,
            entity_type="referral",
            entity_value="cardiology",
            quote="Referred to cardiology",
        )
        candidates = derive_task_candidates([ent], doc)
        assert len(candidates) == 1
        assert "cardiology" in candidates[0]["title"].lower()
        assert candidates[0]["title"][0].isupper()

    def test_hc_task_004_non_task_entity_types_are_ignored(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        entities = [
            _make_entity(doc_id, entity_type="warning_sign", entity_value="call if fever"),
            _make_entity(doc_id, entity_type="medication_change", entity_value="start lisinopril"),
            _visit_date_entity(doc_id),
        ]
        assert derive_task_candidates(entities, doc) == []


# ---------------------------------------------------------------------------
# Due-date rules: never invent a due date
# ---------------------------------------------------------------------------


class TestDueDateRules:
    def test_hc_task_005_relative_with_visit_date_anchor_resolves(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(
            doc_id,
            entity_type="follow_up_instruction",
            entity_value="follow-up in 4 weeks",
            quote="follow-up in 4 weeks",
        )
        candidates = derive_task_candidates([ent, _visit_date_entity(doc_id, "04/02/2026")], doc)
        assert len(candidates) == 1
        cand = candidates[0]
        assert cand["due_date"] == date(2026, 4, 30)
        assert cand["due_date_confidence"] is not None
        assert cand["due_date_confidence"] <= 0.8
        assert cand["suggested_status"] == "open"

    def test_hc_task_006_relative_months_with_collection_date_anchor(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id, collection_date=datetime(2026, 1, 31))
        ent = _make_entity(
            doc_id,
            entity_type="follow_up_instruction",
            entity_value="return in 3 months",
            quote="return in 3 months",
        )
        candidates = derive_task_candidates([ent], doc)
        cand = candidates[0]
        # Calendar-month addition with day clamped to the month's end.
        assert cand["due_date"] == date(2026, 4, 30)
        assert cand["due_date_confidence"] <= 0.8
        assert cand["suggested_status"] == "open"

    def test_hc_task_007_relative_without_anchor_yields_no_due_date(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(
            doc_id,
            entity_type="test_ordered",
            entity_value="repeat CBC in 2 weeks",
            quote="repeat CBC in 2 weeks",
        )
        cand = derive_task_candidates([ent], doc)[0]
        assert cand["due_date"] is None
        assert cand["due_date_confidence"] is None
        assert cand["suggested_status"] == "needs_review"

    def test_hc_task_008_vague_timing_yields_needs_review(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        for phrase in ("follow-up soon", "repeat labs as needed", "schedule appointment"):
            ent = _make_entity(
                doc_id,
                entity_type="follow_up_instruction",
                entity_value=phrase,
                quote=phrase,
            )
            cand = derive_task_candidates([ent, _visit_date_entity(doc_id)], doc)[0]
            assert cand["due_date"] is None, phrase
            assert cand["due_date_confidence"] is None, phrase
            assert cand["suggested_status"] == "needs_review", phrase

    def test_hc_task_009_absolute_date_in_source_text_parses_directly(self):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(
            doc_id,
            entity_type="follow_up_instruction",
            entity_value="Follow-up appointment: May 1, 2026 with Dr. Jones",
            quote="Follow-up appointment: May 1, 2026 with Dr. Jones",
        )
        # No anchor anywhere — absolute dates need none.
        cand = derive_task_candidates([ent], doc)[0]
        assert cand["due_date"] == date(2026, 5, 1)
        assert cand["due_date_confidence"] is not None
        assert cand["suggested_status"] == "open"

    def test_hc_task_026_stray_past_absolute_date_prefers_anchored_relative(self):
        """A stray absolute date in the quote (a past reference, e.g. a
        prior MRI) must not override the real relative expression."""
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        quote = "Will review the MRI performed 01/04/2019, return in 6 weeks"
        ent = _make_entity(
            doc_id,
            entity_type="follow_up_instruction",
            entity_value=quote,
            quote=quote,
        )
        cand = derive_task_candidates(
            [ent, _visit_date_entity(doc_id, "06/10/2026")], doc
        )[0]
        # Anchored relative resolution wins: 2026-06-10 + 6 weeks.
        assert cand["due_date"] == date(2026, 7, 22)
        assert cand["due_date_confidence"] is not None
        assert cand["due_date_confidence"] <= 0.8
        assert cand["suggested_status"] == "open"

    def test_hc_task_027_past_absolute_date_alone_never_becomes_due_date(self):
        """An absolute date earlier than the anchor (document) date is a
        reference to the past, not a follow-up due date."""
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        quote = "Follow up regarding the MRI performed 01/04/2019"
        ent = _make_entity(
            doc_id,
            entity_type="follow_up_instruction",
            entity_value=quote,
            quote=quote,
        )
        cand = derive_task_candidates(
            [ent, _visit_date_entity(doc_id, "06/10/2026")], doc
        )[0]
        assert cand["due_date"] is None
        assert cand["due_date_confidence"] is None
        assert cand["suggested_status"] == "needs_review"

    def test_hc_task_010_property_no_due_date_without_textual_basis(self):
        """Property: a candidate has a due date only when its source text has
        an absolute date, or a relative expression AND the document has an
        anchor date. All other combinations must yield due_date=None."""
        doc_id = str(uuid.uuid4())

        base_phrases = [
            "follow-up with Dr. Jones",
            "repeat CBC",
            "schedule appointment with dermatology",
            "return to clinic",
            "follow-up as needed",
            "recheck labs soon",
        ]
        relative_suffixes = ["", " in 6 weeks", " within 2 months", " in 10 days"]
        absolute_suffixes = ["", " on 05/01/2026", " on May 1, 2026", " 2026-05-01"]
        anchors = [None, "04/02/2026"]

        for phrase, rel, absolute, anchor in itertools.product(
            base_phrases, relative_suffixes, absolute_suffixes, anchors
        ):
            text = f"{phrase}{rel}{absolute}"
            ent = _make_entity(
                doc_id,
                entity_type="follow_up_instruction",
                entity_value=text,
                quote=text,
            )
            entities = [ent]
            if anchor:
                entities.append(_visit_date_entity(doc_id, anchor))
            cand = derive_task_candidates(entities, _make_document(doc_id))[0]

            has_textual_basis = bool(absolute) or (bool(rel) and anchor is not None)
            if not has_textual_basis:
                assert cand["due_date"] is None, f"invented due date for: {text!r}"
                assert cand["due_date_confidence"] is None
                assert cand["suggested_status"] == "needs_review"
            else:
                assert cand["due_date"] is not None, f"expected due date for: {text!r}"
                assert cand["due_date_confidence"] is not None
                assert cand["suggested_status"] == "open"
                if not absolute:
                    # Computed (relative) dates must never look certain.
                    assert cand["due_date_confidence"] <= 0.8


# ---------------------------------------------------------------------------
# API endpoints (mock-session style matches tests/test_document_category_api.py)
# ---------------------------------------------------------------------------

from contextlib import contextmanager  # noqa: E402

from api.care_tasks import router as care_tasks_router  # noqa: E402
from core.auth import get_profile_db_session  # noqa: E402
from tests.support.routes import route_client  # noqa: E402


@contextmanager
def _care_client(profile_db, master_db=None, profile_id: str = "test-profile"):
    """The care-tasks router over HTTP as `profile_id`, with `profile_db` as its vault session."""
    with route_client(
        care_tasks_router, "/care-tasks", profile_id=profile_id, master_db=master_db
    ) as client:
        async def _pdb():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _pdb
        yield client


class _ScalarResult:
    def __init__(self, one: object = None, all_items: list | None = None):
        self._one = one
        self._all_items = all_items or []

    def scalar_one_or_none(self):
        return self._one

    def scalars(self):
        return self

    def all(self):
        return self._all_items


def _make_task(**overrides) -> CarePlanTask:
    fields = dict(
        id=str(uuid.uuid4()),
        title="Repeat CBC",
        due_date=None,
        due_date_confidence=None,
        status="open",
        source_document_id=str(uuid.uuid4()),
        source_entity_id=str(uuid.uuid4()),
        source_quote="Repeat CBC in 4 weeks",
        user_note=None,
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    fields.update(overrides)
    return CarePlanTask(**fields)


def _sequential_db(results: list[_ScalarResult]) -> AsyncMock:
    """Profile DB mock returning canned results in order."""
    it = iter(results)

    async def mock_execute(stmt):
        return next(it)

    db = AsyncMock()
    db.execute = mock_execute
    db.add = MagicMock()
    return db


class TestListCareTasks:
    def test_hc_task_011_list_returns_tasks_and_audits(self, monkeypatch):
        task = _make_task()
        profile_db = _sequential_db([_ScalarResult(all_items=[task])])
        master_db = AsyncMock()
        audit_mock = AsyncMock()
        monkeypatch.setattr("api.care_tasks.log_care_task_event", audit_mock)

        with _care_client(profile_db, master_db) as client:
            response = client.get("/care-tasks/")

        assert response.status_code == 200, response.text
        result = response.json()
        assert len(result) == 1
        assert result[0]["id"] == task.id
        assert result[0]["title"] == "Repeat CBC"
        assert result[0]["status"] == "open"
        audit_mock.assert_awaited_once()
        assert audit_mock.await_args.kwargs["profile_id"] == "test-profile"
        master_db.commit.assert_awaited()

    def test_hc_task_012_list_rejects_invalid_status_filter(self, monkeypatch):
        audit_mock = AsyncMock()
        monkeypatch.setattr("api.care_tasks.log_care_task_event", audit_mock)
        profile_db = AsyncMock()

        with _care_client(profile_db) as client:
            response = client.get("/care-tasks/", params={"status": "bogus"})

        assert response.status_code == 400, response.text
        assert response.json()["detail"] == "Invalid status filter"
        profile_db.execute.assert_not_called()
        audit_mock.assert_not_awaited()


class TestCandidatesEndpoint:
    def test_hc_task_013_excludes_linked_and_rejected_entities(self, monkeypatch):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        fresh = _make_entity(doc_id, entity_value="follow-up in 4 weeks")
        linked = _make_entity(doc_id, entity_value="repeat CBC", entity_type="test_ordered")
        rejected = _make_entity(
            doc_id,
            entity_value="cardiology",
            entity_type="referral",
            verified_by_user=False,
        )
        linked_task = _make_task(source_document_id=doc_id, source_entity_id=linked.id)

        profile_db = _sequential_db([
            _ScalarResult(one=doc),
            _ScalarResult(all_items=[fresh, linked, rejected]),
            _ScalarResult(all_items=[linked_task]),
        ])
        monkeypatch.setattr("api.care_tasks.log_care_task_event", AsyncMock())

        with _care_client(profile_db) as client:
            response = client.get("/care-tasks/candidates", params={"doc_id": doc_id})

        assert response.status_code == 200, response.text
        result = response.json()
        assert len(result) == 1
        assert result[0]["source_entity_id"] == fresh.id
        assert result[0]["source_document_id"] == doc_id
        assert result[0]["source_quote"] == "follow-up in 4 weeks"

    def test_hc_task_014_candidates_403_when_wrong_profile(self, monkeypatch, tmp_path):
        """The other profile's document answers 403, and none of its text reaches the
        caller: the mock vault would serve the entity if the access check were skipped."""
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id, profile_id="other-profile")
        private = _make_entity(
            doc_id,
            entity_value="other-profile-private-follow-up in 4 weeks",
            quote="other-profile-private-follow-up in 4 weeks",
        )
        profile_db = _sequential_db([
            _ScalarResult(one=doc),
            _ScalarResult(all_items=[private]),
            _ScalarResult(all_items=[]),
        ])
        audit_mock = AsyncMock()
        monkeypatch.setattr("api.care_tasks.log_care_task_event", audit_mock)
        denials = make_master_db(tmp_path)
        route_denials_to(monkeypatch, denials)

        with _care_client(profile_db, profile_id="test-profile") as client:
            response = client.get("/care-tasks/candidates", params={"doc_id": doc_id})

        assert response.status_code == 403, response.text
        assert response.json() == {"detail": "Access denied to this document"}
        assert "other-profile-private" not in response.text
        assert private.id not in response.text
        audit_mock.assert_not_awaited()
        # The refusal is audited once, and nothing else is.
        assert [(r.event_type, r.profile_id, r.entity_type, r.entity_id)
                for r in audit_rows(denials)] == [
            ("denial.cross_profile", "test-profile", "document", None)
        ]


class TestAcceptEndpoint:
    def _accept_db(self, doc, entity, existing_task=None, entities=None):
        return _sequential_db([
            _ScalarResult(one=doc),
            _ScalarResult(one=entity),
            _ScalarResult(one=existing_task),
            _ScalarResult(all_items=entities if entities is not None else [entity]),
        ])

    def _refused(self, profile_db, payload: dict, monkeypatch, status_code: int, detail: str):
        """POST /care-tasks/accept must answer `status_code` with the handler's own
        `detail`, and leave no task and no audit row behind."""
        audit_mock = AsyncMock()
        monkeypatch.setattr("api.care_tasks.log_care_task_event", audit_mock)

        with _care_client(profile_db) as client:
            response = client.post("/care-tasks/accept", json=payload)

        assert response.status_code == status_code, response.text
        assert response.json()["detail"] == detail
        profile_db.add.assert_not_called()
        profile_db.commit.assert_not_awaited()
        audit_mock.assert_not_awaited()
        return response

    def test_hc_task_015_accept_persists_task_with_audit(self, monkeypatch):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(
            doc_id,
            entity_type="test_ordered",
            entity_value="Repeat CBC in 4 weeks",
            quote="Repeat CBC in 4 weeks",
        )
        anchor = _visit_date_entity(doc_id, "04/02/2026")
        profile_db = self._accept_db(doc, ent, entities=[ent, anchor])
        master_db = AsyncMock()
        audit_mock = AsyncMock()
        monkeypatch.setattr("api.care_tasks.log_care_task_event", audit_mock)

        with _care_client(profile_db, master_db) as client:
            response = client.post(
                "/care-tasks/accept",
                json={
                    "source_entity_id": ent.id,
                    "source_document_id": doc_id,
                    "source_quote": "Repeat CBC in 4 weeks",
                    "user_note": "before next visit",
                },
            )

        assert response.status_code == 201, response.text
        result = response.json()
        assert result["title"] == "Repeat CBC"
        assert result["source_entity_id"] == ent.id
        assert result["source_quote"] == "Repeat CBC in 4 weeks"
        assert result["due_date"] == "2026-04-30"
        assert result["status"] == "open"
        assert result["user_note"] == "before next visit"

        # Task persisted in the per-profile DB.
        profile_db.add.assert_called_once()
        added = profile_db.add.call_args.args[0]
        assert isinstance(added, CarePlanTask)
        assert added.id == result["id"]
        profile_db.commit.assert_awaited()

        # Audit entry written and committed on the master DB.
        audit_mock.assert_awaited_once()
        kwargs = audit_mock.await_args.kwargs
        assert kwargs["event"] == "create"
        assert kwargs["profile_id"] == "test-profile"
        assert kwargs["details"]["source_entity_id"] == ent.id
        master_db.commit.assert_awaited()

    def test_hc_task_016_accept_409_on_quote_mismatch(self, monkeypatch):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(doc_id, quote="follow-up in 4 weeks")
        profile_db = self._accept_db(doc, ent)

        self._refused(
            profile_db,
            {
                "source_entity_id": ent.id,
                "source_document_id": doc_id,
                "source_quote": "a different quote entirely",
            },
            monkeypatch,
            409,
            "Quote does not match the entity's stored quote",
        )

    def test_hc_task_017_accept_409_when_entity_rejected(self, monkeypatch):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(doc_id, verified_by_user=False)
        profile_db = self._accept_db(doc, ent)

        self._refused(
            profile_db,
            {
                "source_entity_id": ent.id,
                "source_document_id": doc_id,
                "source_quote": ent.quote,
            },
            monkeypatch,
            409,
            "Entity was rejected by the user",
        )

    def test_hc_task_018_accept_409_when_already_linked(self, monkeypatch):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(doc_id)
        existing = _make_task(source_document_id=doc_id, source_entity_id=ent.id)
        profile_db = self._accept_db(doc, ent, existing_task=existing)

        self._refused(
            profile_db,
            {
                "source_entity_id": ent.id,
                "source_document_id": doc_id,
                "source_quote": ent.quote,
            },
            monkeypatch,
            409,
            "A task already exists for this entity",
        )

    def test_hc_task_019_accept_400_for_non_task_entity_type(self, monkeypatch):
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent = _make_entity(doc_id, entity_type="warning_sign")
        profile_db = self._accept_db(doc, ent)

        self._refused(
            profile_db,
            {
                "source_entity_id": ent.id,
                "source_document_id": doc_id,
                "source_quote": ent.quote,
            },
            monkeypatch,
            400,
            "Entity type cannot become a task",
        )

    def test_hc_task_020_accept_403_when_wrong_profile(self, monkeypatch, tmp_path):
        """The other profile's document and entity are fully acceptable apart from the
        owner: without the access check this request would create a task (201)."""
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id, profile_id="other-profile")
        ent = _make_entity(
            doc_id,
            entity_value="other-profile-private-follow-up in 4 weeks",
            quote="other-profile-private-follow-up in 4 weeks",
        )
        profile_db = self._accept_db(doc, ent)
        denials = make_master_db(tmp_path)
        route_denials_to(monkeypatch, denials)

        response = self._refused(
            profile_db,
            {
                "source_entity_id": ent.id,
                "source_document_id": doc_id,
                "source_quote": ent.quote,
            },
            monkeypatch,
            403,
            "Access denied to this document",
        )
        assert "other-profile-private" not in response.text
        # The refusal is audited once, and nothing else is.
        assert [(r.event_type, r.profile_id, r.entity_type, r.entity_id)
                for r in audit_rows(denials)] == [
            ("denial.cross_profile", "test-profile", "document", None)
        ]


class TestUpdateEndpoint:
    @pytest.mark.parametrize("new_status", ["open", "done", "ignored", "needs_review"])
    def test_hc_task_021_patch_sets_status_and_audits(self, new_status, monkeypatch):
        task = _make_task(status="open" if new_status != "open" else "done")
        profile_db = _sequential_db([_ScalarResult(one=task)])
        master_db = AsyncMock()
        audit_mock = AsyncMock()
        monkeypatch.setattr("api.care_tasks.log_care_task_event", audit_mock)

        with _care_client(profile_db, master_db) as client:
            response = client.patch(f"/care-tasks/{task.id}", json={"status": new_status})

        assert response.status_code == 200, response.text
        assert task.status == new_status
        assert response.json()["id"] == task.id
        assert response.json()["status"] == new_status
        profile_db.commit.assert_awaited()
        audit_mock.assert_awaited_once()
        assert audit_mock.await_args.kwargs["event"] == "update"
        master_db.commit.assert_awaited()

    def test_hc_task_022_patch_rejects_invalid_status(self, monkeypatch):
        task = _make_task(status="open")
        profile_db = _sequential_db([_ScalarResult(one=task)])
        audit_mock = AsyncMock()
        monkeypatch.setattr("api.care_tasks.log_care_task_event", audit_mock)

        with _care_client(profile_db) as client:
            response = client.patch(f"/care-tasks/{task.id}", json={"status": "finished"})

        assert response.status_code == 422, response.text
        assert task.status == "open"
        profile_db.commit.assert_not_awaited()
        audit_mock.assert_not_awaited()

    def test_hc_task_023_patch_updates_user_note(self, monkeypatch):
        task = _make_task(user_note=None)
        profile_db = _sequential_db([_ScalarResult(one=task)])
        monkeypatch.setattr("api.care_tasks.log_care_task_event", AsyncMock())

        with _care_client(profile_db) as client:
            response = client.patch(
                f"/care-tasks/{task.id}", json={"user_note": "ask about dose"}
            )

        assert response.status_code == 200, response.text
        assert task.user_note == "ask about dose"
        assert response.json()["user_note"] == "ask about dose"
        assert task.status == "open"  # unchanged when not provided
        assert response.json()["status"] == "open"

    def test_hc_task_024_patch_404_when_task_missing(self, monkeypatch):
        audit_mock = AsyncMock()
        monkeypatch.setattr("api.care_tasks.log_care_task_event", audit_mock)
        profile_db = _sequential_db([_ScalarResult(one=None)])

        with _care_client(profile_db) as client:
            response = client.patch(f"/care-tasks/{uuid.uuid4()}", json={"status": "done"})

        # The handler's own 404, not the router's "Not Found" for an unmatched path.
        assert response.status_code == 404, response.text
        assert response.json()["detail"] == "Task not found"
        profile_db.commit.assert_not_awaited()
        audit_mock.assert_not_awaited()


# ---------------------------------------------------------------------------
# Reprocess resilience: duplicate detection must be content-keyed
# ---------------------------------------------------------------------------

import pytest_asyncio  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine  # noqa: E402

from core.profile_database import ProfileDatabaseBase  # noqa: E402
from models import Document  # noqa: E402


@pytest_asyncio.fixture
async def real_profile_db():
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
    session = AsyncSession(engine, expire_on_commit=False)
    try:
        yield session
    finally:
        await session.close()
        await engine.dispose()


class TestReprocessDuplicateGuards:
    """Reprocess deletes and recreates DocumentEntity rows with fresh UUIDs.
    These tests run on a bare engine with FK enforcement off (production now
    enforces it and nulls task.source_entity_id via SET NULL), so here the id
    dangles silently. Duplicate detection must therefore also key on content
    (source_document_id + source_quote), and nothing may crash on a
    dangling entity id."""

    QUOTE = "Repeat CBC in 4 weeks"

    def _document(self, doc_id: str) -> Document:
        return Document(
            id=doc_id,
            profile_id="test-profile",
            path_hash="x" * 64,
            content_hash="y" * 64,
            doc_type="lab_pdf",
            source="visit-note.pdf",
            status="parsed",
            collection_date=datetime(2026, 4, 2),
            imported_at=datetime(2026, 4, 2, 12, 0, 0),
        )

    def _entity(self, doc_id: str) -> DocumentEntity:
        return _make_entity(
            doc_id,
            entity_type="test_ordered",
            entity_value=self.QUOTE,
            quote=self.QUOTE,
        )

    @pytest.mark.asyncio
    async def test_hc_task_028_reprocess_then_accept_flow(
        self, real_profile_db, monkeypatch
    ):
        monkeypatch.setattr("api.care_tasks.log_care_task_event", AsyncMock())
        db = real_profile_db

        doc_id = str(uuid.uuid4())
        db.add(self._document(doc_id))
        original = self._entity(doc_id)
        db.add(original)
        await db.commit()

        with _care_client(db) as client:
            # Accept the candidate -> task persisted, linked to the entity.
            accepted = client.post(
                "/care-tasks/accept",
                json={
                    "source_entity_id": original.id,
                    "source_document_id": doc_id,
                    "source_quote": self.QUOTE,
                },
            )
            assert accepted.status_code == 201, accepted.text
            task = accepted.json()
            assert task["source_entity_id"] == original.id

            # Simulate reprocess: delete + recreate the entity with a fresh UUID
            # and identical text (this bare engine has FK enforcement off, so the
            # link dangles; production nulls it via SET NULL).
            await db.delete(original)
            recreated = self._entity(doc_id)
            db.add(recreated)
            await db.commit()
            assert recreated.id != task["source_entity_id"]

            # The recreated entity's candidate is excluded (same quote).
            candidates = client.get("/care-tasks/candidates", params={"doc_id": doc_id})
            assert candidates.status_code == 200, candidates.text
            assert candidates.json() == []

            # A second accept for the equivalent entity 409s.
            second = client.post(
                "/care-tasks/accept",
                json={
                    "source_entity_id": recreated.id,
                    "source_document_id": doc_id,
                    "source_quote": self.QUOTE,
                },
            )
            assert second.status_code == 409, second.text
            assert second.json()["detail"] == "A task already exists for this entity"

            # GET /care-tasks still works with the dangling entity id...
            listed = client.get("/care-tasks/")
            assert listed.status_code == 200, listed.text
            tasks = listed.json()
            assert len(tasks) == 1
            assert tasks[0]["id"] == task["id"]
            assert tasks[0]["source_entity_id"] == task["source_entity_id"]

            # ...and so does PATCH.
            updated = client.patch(f"/care-tasks/{tasks[0]['id']}", json={"status": "done"})
            assert updated.status_code == 200, updated.text
            assert updated.json()["status"] == "done"

        stored = (await db.execute(select(CarePlanTask))).scalars().all()
        assert [(row.id, row.status) for row in stored] == [(task["id"], "done")]


# ---------------------------------------------------------------------------
# Migration 011 upgrade/downgrade/upgrade
# ---------------------------------------------------------------------------


def test_hc_task_025_migration_011_upgrade_downgrade_upgrade(tmp_path, monkeypatch):
    from alembic import command

    from core import migrations
    from core.config import settings

    monkeypatch.setattr(settings, "database_encryption_required", False)

    vault_path = tmp_path / "vault.db"
    encryption_key = b"0" * 32

    migrations.run_profile_migration(vault_path, encryption_key)
    assert (
        migrations.get_profile_current_revision(vault_path, encryption_key)
        == PROFILE_HEAD
    )

    config = migrations._get_alembic_config("profile")
    config.attributes["vault_path"] = vault_path
    config.attributes["encryption_key"] = encryption_key

    command.downgrade(config, "010_entity_source_spans")
    assert (
        migrations.get_profile_current_revision(vault_path, encryption_key)
        == "010_entity_source_spans"
    )

    command.upgrade(config, "head")
    assert (
        migrations.get_profile_current_revision(vault_path, encryption_key)
        == PROFILE_HEAD
    )
