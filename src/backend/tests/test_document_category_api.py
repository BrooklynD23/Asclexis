"""Tests for GET /documents/{id}/category and GET /documents/{id}/entities endpoints."""

from __future__ import annotations

import sys
import uuid
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent))

from api.documents import router as documents_router
from core.auth import get_profile_db_session
from models.document_category import DocumentCategory, DocumentEntity
from tests.support.master_db import audit_rows, make_master_db, route_denials_to
from tests.support.routes import no_logout_cutoff, route_client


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


@contextmanager
def _documents_client(profile_db, profile_id: str = "test-profile", master_db=None):
    """`route_client` for the documents router with `profile_db` as the profile vault
    (AGU-W1-IMPORT), so auth, the UUID check and the profile-scoping check run for real."""
    with route_client(
        documents_router, "/documents", profile_id=profile_id, master_db=master_db
    ) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        yield client


def _audit_db() -> AsyncMock:
    """A master DB whose `add` is synchronous like the real session, so the audit row the
    route writes can be read back from `add.call_args_list`."""
    db = no_logout_cutoff(AsyncMock())
    db.add = MagicMock()
    return db


def _make_document(doc_id: str, profile_id: str = "test-profile") -> MagicMock:
    doc = MagicMock()
    doc.id = doc_id
    doc.profile_id = profile_id
    doc.source = "report.pdf"
    return doc


class TestGetDocumentCategory:
    def test_returns_category_when_exists(self) -> None:
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        cat = DocumentCategory(
            id=str(uuid.uuid4()),
            doc_id=doc_id,
            category="imaging",
            confidence=0.95,
            classified_by="rule",
        )

        call_count = 0

        async def mock_execute(stmt):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _ScalarResult(one=doc)
            return _ScalarResult(one=cat)

        mock_db = AsyncMock()
        mock_db.execute = mock_execute

        master_db = _audit_db()
        with _documents_client(mock_db, master_db=master_db) as client:
            r = client.get(f"/documents/{doc_id}/category")

        assert r.status_code == 200, r.text
        assert master_db.add.call_count == 1  # the view is audited
        result = r.json()
        assert result["category"] == "imaging"
        assert result["confidence"] == 0.95
        assert result["doc_id"] == doc_id

    def test_404_when_document_not_found(self) -> None:
        doc_id = str(uuid.uuid4())

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=_ScalarResult(one=None))

        with _documents_client(mock_db) as client:
            r = client.get(f"/documents/{doc_id}/category")
        assert r.status_code == 404
        assert r.json()["detail"] == "Document not found"

    def test_404_when_no_category(self) -> None:
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        call_count = 0

        async def mock_execute(stmt):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _ScalarResult(one=doc)
            return _ScalarResult(one=None)

        mock_db = AsyncMock()
        mock_db.execute = mock_execute

        with _documents_client(mock_db) as client:
            r = client.get(f"/documents/{doc_id}/category")
        assert r.status_code == 404
        assert r.json()["detail"] == "No category found for this document"


    def test_403_when_wrong_profile(self, tmp_path, monkeypatch) -> None:
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id, profile_id="other-profile")

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=_ScalarResult(one=doc))
        denials = make_master_db(tmp_path)
        route_denials_to(monkeypatch, denials)

        with _documents_client(mock_db) as client:
            r = client.get(f"/documents/{doc_id}/category")
        assert r.status_code == 403
        assert r.json()["detail"] == "Access denied to this document"
        # Exactly one denial row, and no other row.
        assert [(row.event_type, row.profile_id, row.entity_type, row.entity_id)
                for row in audit_rows(denials)] == [
            ("denial.cross_profile", "test-profile", "document", None)
        ]


class TestGetDocumentEntities:
    def test_returns_entities_list(self) -> None:
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        ent1 = DocumentEntity(
            id=str(uuid.uuid4()),
            doc_id=doc_id,
            category="imaging",
            entity_type="modality",
            entity_value="MRI",
            confidence=0.95,
            source_page=None,
        )
        ent2 = DocumentEntity(
            id=str(uuid.uuid4()),
            doc_id=doc_id,
            category="imaging",
            entity_type="body_region",
            entity_value="brain",
            confidence=0.9,
            source_page=1,
        )

        call_count = 0

        async def mock_execute(stmt):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _ScalarResult(one=doc)
            return _ScalarResult(all_items=[ent1, ent2])

        mock_db = AsyncMock()
        mock_db.execute = mock_execute

        master_db = _audit_db()
        with _documents_client(mock_db, master_db=master_db) as client:
            r = client.get(f"/documents/{doc_id}/entities")
        assert r.status_code == 200, r.text
        assert master_db.add.call_count == 1  # the view is audited
        result = r.json()
        assert len(result) == 2
        assert result[0]["entity_type"] == "modality"
        assert result[1]["entity_type"] == "body_region"

    def test_returns_empty_list_when_no_entities(self) -> None:
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id)
        call_count = 0

        async def mock_execute(stmt):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                return _ScalarResult(one=doc)
            return _ScalarResult(all_items=[])

        mock_db = AsyncMock()
        mock_db.execute = mock_execute

        master_db = _audit_db()
        with _documents_client(mock_db, master_db=master_db) as client:
            r = client.get(f"/documents/{doc_id}/entities")
        assert r.status_code == 200, r.text
        assert master_db.add.call_count == 1  # the view is audited
        assert r.json() == []

    def test_404_when_document_not_found(self) -> None:
        doc_id = str(uuid.uuid4())

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=_ScalarResult(one=None))

        with _documents_client(mock_db) as client:
            r = client.get(f"/documents/{doc_id}/entities")
        assert r.status_code == 404
        assert r.json()["detail"] == "Document not found"

    def test_403_when_wrong_profile(self, tmp_path, monkeypatch) -> None:
        doc_id = str(uuid.uuid4())
        doc = _make_document(doc_id, profile_id="other-profile")

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock(return_value=_ScalarResult(one=doc))
        denials = make_master_db(tmp_path)
        route_denials_to(monkeypatch, denials)

        with _documents_client(mock_db) as client:
            r = client.get(f"/documents/{doc_id}/entities")
        assert r.status_code == 403
        assert r.json()["detail"] == "Access denied to this document"
        # Exactly one denial row, and no other row.
        assert [(row.event_type, row.profile_id, row.entity_type, row.entity_id)
                for row in audit_rows(denials)] == [
            ("denial.cross_profile", "test-profile", "document", None)
        ]
