"""
Tests for memory store CRUD API (ASSIST-MEM-001).

Covers: create, list, get, update, delete, auth enforcement, cross-profile denial, limit.
"""

import uuid
from contextlib import contextmanager
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

import api.memory as memory_api
from api.memory import (
    MemoryItemCreate,
    MemoryItemResponse,
    MemoryItemUpdate,
    _validate_uuid,
)
from core.auth import get_profile_db_session
from core.time import utcnow
from models.memory_item import MemoryItem
from tests.support.routes import route_client


@contextmanager
def _memory_client(profile_id: str, profile_db):
    """The memory router over HTTP as `profile_id`, with `profile_db` as its vault session."""
    with route_client(memory_api.router, "/memory", profile_id=profile_id) as client:
        async def _pdb():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _pdb
        yield client


# ---------------------------------------------------------------------------
# Request model validation
# ---------------------------------------------------------------------------

class TestMemoryItemCreate:
    def test_valid_create(self):
        data = MemoryItemCreate(key="allergy", value="Penicillin", category="medical")
        assert data.key == "allergy"
        assert data.value == "Penicillin"
        assert data.category == "medical"

    def test_key_required(self):
        with pytest.raises(ValidationError):
            MemoryItemCreate(key="", value="test")

    def test_value_required(self):
        with pytest.raises(ValidationError):
            MemoryItemCreate(key="test", value="")

    def test_category_optional(self):
        data = MemoryItemCreate(key="test", value="data")
        assert data.category is None


class TestMemoryItemUpdate:
    def test_partial_update(self):
        data = MemoryItemUpdate(value="Updated value")
        assert data.key is None
        assert data.value == "Updated value"

    def test_all_fields_optional(self):
        data = MemoryItemUpdate()
        assert data.key is None
        assert data.value is None
        assert data.category is None


# ---------------------------------------------------------------------------
# Response model
# ---------------------------------------------------------------------------

class TestMemoryItemResponse:
    def test_from_model(self):
        now = utcnow()
        mock_item = MagicMock()
        mock_item.id = "item-1"
        mock_item.profile_id = "profile-1"
        mock_item.key = "allergy"
        mock_item.value = "Penicillin"
        mock_item.category = "medical"
        mock_item.created_at = now
        mock_item.updated_at = now

        resp = MemoryItemResponse.from_model(mock_item)
        assert resp.id == "item-1"
        assert resp.key == "allergy"
        assert resp.value == "Penicillin"
        assert resp.category == "medical"


# ---------------------------------------------------------------------------
# UUID validation
# ---------------------------------------------------------------------------

class TestUUIDValidation:
    def test_valid_uuid(self):
        valid = str(uuid.uuid4())
        assert _validate_uuid(valid) == valid

    @pytest.mark.parametrize(
        "method,body",
        [("GET", None), ("PUT", {"value": "new"}), ("DELETE", None)],
    )
    def test_invalid_uuid_raises(self, method, body):
        profile_db = AsyncMock()

        with _memory_client("profile-B", profile_db) as client:
            response = client.request(method, "/memory/not-a-uuid", json=body)

        assert response.status_code == 400, response.text
        assert response.json()["detail"] == "Invalid item_id format"
        profile_db.execute.assert_not_called()


# ---------------------------------------------------------------------------
# MemoryItem model
# ---------------------------------------------------------------------------

class TestMemoryItemModel:
    def test_model_fields(self):
        """Verify all expected columns exist on the model."""
        assert hasattr(MemoryItem, "id")
        assert hasattr(MemoryItem, "profile_id")
        assert hasattr(MemoryItem, "key")
        assert hasattr(MemoryItem, "value")
        assert hasattr(MemoryItem, "category")
        assert hasattr(MemoryItem, "created_at")
        assert hasattr(MemoryItem, "updated_at")

    def test_tablename(self):
        assert MemoryItem.__tablename__ == "memory_items"


# ---------------------------------------------------------------------------
# Cross-profile isolation (unit-level)
# ---------------------------------------------------------------------------

class TestCrossProfileIsolation:
    """F-007: Avoid leaking cross-profile existence (404 over 403)."""

    def test_get_queries_by_id_and_profile_and_returns_404(self):
        self._assert_scoped_404("GET", None)

    def test_update_queries_by_id_and_profile_and_returns_404(self):
        self._assert_scoped_404("PUT", {"value": "new"})

    def test_delete_queries_by_id_and_profile_and_returns_404(self):
        self._assert_scoped_404("DELETE", None)

    @staticmethod
    def _assert_scoped_404(method, body):
        item_id = str(uuid.uuid4())

        result_mock = MagicMock()
        result_mock.scalar_one_or_none.return_value = None

        profile_db = AsyncMock()
        profile_db.execute.return_value = result_mock

        with _memory_client("profile-B", profile_db) as client:
            response = client.request(method, f"/memory/{item_id}", json=body)

        assert response.status_code == 404, response.text
        # The handler's own 404, not the router's "Not Found" for an unmatched path.
        assert response.json()["detail"] == "Memory item not found"

        stmt = profile_db.execute.call_args.args[0]
        where = {
            getattr(getattr(c, "left", None), "name", None): getattr(
                getattr(c, "right", None), "value", None
            )
            for c in stmt._where_criteria
        }
        assert where == {"id": item_id, "profile_id": "profile-B"}
        profile_db.delete.assert_not_called()
        profile_db.commit.assert_not_called()


# ---------------------------------------------------------------------------
# Config limit
# ---------------------------------------------------------------------------

class TestConfigLimit:
    def test_default_limit(self):
        from core.config import Settings
        s = Settings()
        assert s.max_memory_items_per_profile == 100
