"""HC-M20 pinboard tests (HC-PIN-NNN)."""

from __future__ import annotations

import sys
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

sys.path.insert(0, str(Path(__file__).parent.parent))

import api.export as export_api
import api.pinboards as pinboards_api
from core.auth import get_profile_db_session
from core.profile_database import ProfileDatabaseBase
from core.time import utcnow
from tests.support.master_db import audit_rows, make_master_db, route_denials_to
from tests.support.routes import route_client


class _Scalars:
    def __init__(self, items):
        self.items = items

    def all(self):
        return self.items


class _Result:
    def __init__(self, one=None, items=None):
        self.one = one
        self.items = items or []

    def scalar_one_or_none(self):
        return self.one

    def scalars(self):
        return _Scalars(self.items)

    def all(self):  # the export_artifact prune select (EXPORT-LIVE-LOGIN)
        return self.items


def _pinboard(**overrides):
    from models.pinboard import Pinboard

    fields = {
        "id": str(uuid.uuid4()),
        "name": "Next appointment",
        "created_at": utcnow(),
        "updated_at": utcnow(),
    }
    fields.update(overrides)
    return Pinboard(**fields)


def _item(pinboard_id: str, **overrides):
    from models.pinboard import PinboardItem

    fields = {
        "id": str(uuid.uuid4()),
        "pinboard_id": pinboard_id,
        "item_type": "document",
        "item_id": str(uuid.uuid4()),
        "created_at": utcnow(),
    }
    fields.update(overrides)
    return PinboardItem(**fields)


@pytest_asyncio.fixture
async def real_profile_db():
    from models import Pinboard, PinboardItem  # noqa: F401 -- register tables

    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as connection:
        await connection.run_sync(ProfileDatabaseBase.metadata.create_all)
    session = AsyncSession(engine, expire_on_commit=False)
    try:
        yield session
    finally:
        await session.close()
        await engine.dispose()


@contextmanager
def _pin_client(profile_db, master_db=None, profile_id: str = "test-profile"):
    """The pinboards router over HTTP as `profile_id`, with `profile_db` as its vault session."""
    with route_client(
        pinboards_api.router, "/pinboards", profile_id=profile_id, master_db=master_db
    ) as client:
        async def _pdb():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _pdb
        yield client


def _export(client, board_id: str, body: dict) -> dict:
    """POST the export, assert 200, and drop the in-process packet the route published."""
    response = client.post(f"/pinboards/{board_id}/export", json=body)
    assert response.status_code == 200, response.text
    export_api._packet_store.pop(response.json()["packet_id"], None)
    return response.json()


def test_hc_pin_001_create_rename_list_delete_are_profile_scoped_and_audited(monkeypatch):
    board = _pinboard()
    profile_db = AsyncMock()
    profile_db.add = MagicMock()
    profile_db.execute.side_effect = [
        _Result(items=[board]),
        _Result(one=board),
        _Result(one=board),
    ]
    audit = AsyncMock()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", audit)

    with _pin_client(profile_db) as client:
        created = client.post("/pinboards/", json={"name": "  Next appointment  "})
        assert created.status_code == 201, created.text
        assert created.json()["name"] == "Next appointment"
        profile_db.add.assert_called_once()
        assert profile_db.add.call_args.args[0].id == created.json()["id"]

        listed = client.get("/pinboards/")
        assert listed.status_code == 200, listed.text
        assert [entry["id"] for entry in listed.json()] == [board.id]

        renamed = client.patch(
            f"/pinboards/{board.id}", json={"name": "Records to discuss"}
        )
        assert renamed.status_code == 200, renamed.text
        assert renamed.json()["id"] == board.id
        assert renamed.json()["name"] == "Records to discuss"

        deleted = client.delete(f"/pinboards/{board.id}")
        assert deleted.status_code == 204, deleted.text

    assert profile_db.commit.await_count == 3
    assert profile_db.delete.await_count == 1
    assert profile_db.delete.await_args.args[0] is board
    assert audit.await_count == 5  # delete writes a started + completed pair
    assert {call.kwargs["event"] for call in audit.await_args_list} == {
        "create", "view", "update", "delete"
    }
    for call in audit.await_args_list:
        assert call.kwargs["profile_id"] == "test-profile"
        assert "Next appointment" not in str(call.kwargs.get("details"))
        assert "Records to discuss" not in str(call.kwargs.get("details"))


def test_hc_pin_002_add_list_remove_and_duplicate_conflict(monkeypatch):
    board = _pinboard()
    document_id = str(uuid.uuid4())
    item = _item(board.id, item_id=document_id)
    document = type("Document", (), {"id": document_id, "profile_id": "test-profile"})()
    profile_db = AsyncMock()
    profile_db.add = MagicMock()
    profile_db.execute.side_effect = [
        _Result(one=board), _Result(one=document), _Result(one=None),
        _Result(one=board), _Result(items=[item]),
        _Result(one=board), _Result(one=item),
        _Result(one=board), _Result(one=document), _Result(one=item),
    ]
    audit = AsyncMock()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", audit)
    monkeypatch.setattr(
        "api.pinboards._prune_stale_items",
        AsyncMock(side_effect=lambda _db, items, _profile_id, *_a: items),
    )

    with _pin_client(profile_db) as client:
        added = client.post(
            f"/pinboards/{board.id}/items",
            json={"item_type": "document", "item_id": document_id},
        )
        assert added.status_code == 201, added.text
        assert added.json()["item_type"] == "document"
        assert added.json()["item_id"] == document_id
        assert added.json()["pinboard_id"] == board.id

        listed = client.get(f"/pinboards/{board.id}/items")
        assert listed.status_code == 200, listed.text
        assert [entry["item_id"] for entry in listed.json()] == [document_id]

        removed = client.delete(f"/pinboards/{board.id}/items/{item.id}")
        assert removed.status_code == 204, removed.text
        assert profile_db.delete.await_args.args[0] is item

        duplicate = client.post(
            f"/pinboards/{board.id}/items",
            json={"item_type": "document", "item_id": document_id},
        )
        assert duplicate.status_code == 409, duplicate.text
        assert duplicate.json()["detail"] == "Item is already on this pinboard"

    profile_db.add.assert_called_once()  # the duplicate was never staged
    assert audit.await_count == 3


def test_hc_pin_002b_pinning_another_profiles_document_is_refused(monkeypatch, tmp_path):
    """The vault mock would serve the other profile's document and accept the pin; only
    the owner check stands between the request and a stored item."""
    board = _pinboard()
    document_id = str(uuid.uuid4())
    foreign = type("Document", (), {"id": document_id, "profile_id": "other-profile"})()
    profile_db = AsyncMock()
    profile_db.add = MagicMock()
    profile_db.execute.side_effect = [
        _Result(one=board), _Result(one=foreign), _Result(one=None),
    ]
    audit = AsyncMock()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", audit)
    denials = make_master_db(tmp_path)
    route_denials_to(monkeypatch, denials)

    with _pin_client(profile_db, profile_id="test-profile") as client:
        response = client.post(
            f"/pinboards/{board.id}/items",
            json={"item_type": "document", "item_id": document_id},
        )

    assert response.status_code == 403, response.text
    assert response.json() == {"detail": "Access denied to this document"}
    profile_db.add.assert_not_called()
    profile_db.commit.assert_not_awaited()
    audit.assert_not_awaited()
    # The refusal is audited once (its own session), and nothing else is.
    assert [(r.event_type, r.profile_id, r.entity_type, r.entity_id)
            for r in audit_rows(denials)] == [
        ("denial.cross_profile", "test-profile", "document", None)
    ]


def test_hc_pin_003_rejects_unknown_item_type_before_persistence(monkeypatch):
    audit = AsyncMock()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", audit)
    profile_db = AsyncMock()
    profile_db.add = MagicMock()

    with _pin_client(profile_db) as client:
        response = client.post(
            f"/pinboards/{uuid.uuid4()}/items",
            json={"item_type": "medication", "item_id": str(uuid.uuid4())},
        )

    assert response.status_code == 422, response.text
    assert response.json()["detail"][0]["loc"] == ["body", "item_type"]
    profile_db.execute.assert_not_awaited()
    profile_db.add.assert_not_called()
    profile_db.commit.assert_not_awaited()
    audit.assert_not_awaited()


def test_hc_pin_004_export_requires_explicit_confirmation(monkeypatch):
    audit = AsyncMock()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", audit)
    profile_db = AsyncMock()
    before = set(export_api._packet_store)

    with _pin_client(profile_db) as client:
        explicit = client.post(f"/pinboards/{uuid.uuid4()}/export", json={"confirm": False})
        omitted = client.post(f"/pinboards/{uuid.uuid4()}/export", json={})

    for response in (explicit, omitted):
        assert response.status_code == 400, response.text
        assert response.json()["detail"] == "Pinboard export requires confirm=true."
    profile_db.execute.assert_not_awaited()
    audit.assert_not_awaited()
    assert set(export_api._packet_store) == before


def test_hc_pin_005_export_excludes_unverified_and_invokes_existing_redaction(monkeypatch):
    from models.pinboard import PinboardItem

    board = _pinboard(name="Visit records")
    verified_id = str(uuid.uuid4())
    unverified_id = str(uuid.uuid4())
    items = [
        PinboardItem(id=str(uuid.uuid4()), pinboard_id=board.id,
                     item_type="observation", item_id=verified_id, created_at=utcnow()),
        PinboardItem(id=str(uuid.uuid4()), pinboard_id=board.id,
                     item_type="observation", item_id=unverified_id, created_at=utcnow()),
    ]
    verified = type("Observation", (), {
        "id": verified_id, "analyte_canonical": "hemoglobin_a1c",
        "analyte_raw": "A1c", "value": 7.2, "value_text": None, "unit": "%",
        "ref_low": 4.0, "ref_high": 5.6, "flag": "H", "is_abnormal": True,
        "user_verified": True,
        "collected_at": datetime(2026, 6, 1, tzinfo=timezone.utc),
    })()
    unverified = type("Observation", (), {
        "id": unverified_id, "analyte_canonical": "private-unverified-marker",
        "analyte_raw": "marker", "value": 1.0, "value_text": None, "unit": "",
        "ref_low": 0.0, "ref_high": 2.0, "flag": "H", "is_abnormal": True,
        "user_verified": False,
        "collected_at": datetime(2026, 6, 1, tzinfo=timezone.utc),
    })()
    profile_db = AsyncMock()
    profile_db.add = MagicMock()
    profile_db.execute.side_effect = [
        _Result(one=board), _Result(items=items), _Result(items=[verified, unverified]),
        _Result(items=[]),  # export_artifact prune (no rows)
    ]
    from modules.redaction import RedactionEngine
    original = RedactionEngine.redact
    redaction_spy = MagicMock()
    def tracked(self, text):
        redaction_spy(text)
        return original(self, text)
    monkeypatch.setattr(RedactionEngine, "redact", tracked)
    audit = AsyncMock()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", audit)
    monkeypatch.setattr(
        "api.pinboards.profile_timezone_name", AsyncMock(return_value="UTC")
    )
    monkeypatch.setattr(
        "api.pinboards._prune_stale_items",
        AsyncMock(side_effect=lambda _db, current_items, _profile_id, *_a: current_items),
    )

    with _pin_client(profile_db) as client:
        body = _export(
            client, board.id, {"reason_for_visit": "Call 555-123-4567", "confirm": True}
        )

    assert body["profile_id"] == "test-profile"
    assert "hemoglobin_a1c" in body["markdown"]
    assert "private-unverified-marker" not in body["markdown"]
    assert "555-123-4567" not in body["markdown"]
    assert redaction_spy.call_count > 0
    audit.assert_awaited_once()
    assert audit.await_args.kwargs["event"] == "export"


def test_hc_pin_006_migration_012_has_exact_parent_and_unique_item_key():
    migration = Path(__file__).parent.parent / "migrations/profile/versions/012_pinboards.py"
    text = migration.read_text(encoding="utf-8")
    assert 'revision: str = "012_pinboards"' in text
    assert 'down_revision: Union[str, None] = "011_care_plan_tasks"' in text
    assert 'sa.UniqueConstraint("pinboard_id", "item_type", "item_id"' in text


def test_hc_pin_007_unique_constraint_race_returns_conflict(monkeypatch):
    from sqlalchemy.exc import IntegrityError

    board = _pinboard()
    document_id = str(uuid.uuid4())
    document = type("Document", (), {"id": document_id, "profile_id": "test-profile"})()
    profile_db = AsyncMock()
    profile_db.add = MagicMock()
    profile_db.execute.side_effect = [
        _Result(one=board), _Result(one=document), _Result(one=None),
    ]
    profile_db.commit.side_effect = IntegrityError("insert", {}, Exception("unique"))
    audit = AsyncMock()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", audit)

    with _pin_client(profile_db) as client:
        response = client.post(
            f"/pinboards/{board.id}/items",
            json={"item_type": "document", "item_id": document_id},
        )

    assert response.status_code == 409, response.text
    assert response.json()["detail"] == "Item is already on this pinboard"
    profile_db.rollback.assert_awaited_once()
    audit.assert_not_awaited()


def test_hc_pin_008_export_excludes_unverified_source_documents(monkeypatch):
    board = _pinboard()
    verified_id = str(uuid.uuid4())
    unverified_id = str(uuid.uuid4())
    items = [
        _item(board.id, item_id=verified_id),
        _item(board.id, item_id=unverified_id),
    ]
    verified = type("Document", (), {
        "id": verified_id,
        "source": "verified-record.pdf",
        "collection_date": datetime(2026, 6, 1, tzinfo=timezone.utc),
        "status": "verified",
    })()
    unverified = type("Document", (), {
        "id": unverified_id,
        "source": "unverified-private-record.pdf",
        "collection_date": datetime(2026, 6, 2, tzinfo=timezone.utc),
        "status": "parsed",
    })()
    profile_db = AsyncMock()
    profile_db.add = MagicMock()
    profile_db.execute.side_effect = [
        _Result(one=board),
        _Result(items=items),
        _Result(items=[verified, unverified]),
        _Result(items=[]),  # export_artifact prune (no rows)
    ]
    monkeypatch.setattr("api.pinboards.log_pinboard_event", AsyncMock())
    monkeypatch.setattr(
        "api.pinboards.profile_timezone_name", AsyncMock(return_value="UTC")
    )
    monkeypatch.setattr(
        "api.pinboards._prune_stale_items",
        AsyncMock(side_effect=lambda _db, current_items, _profile_id, *_a: current_items),
    )

    with _pin_client(profile_db) as client:
        body = _export(client, board.id, {"confirm": True})

    assert "verified-record.pdf" in body["markdown"]
    assert "unverified-private-record.pdf" not in body["markdown"]


@pytest.mark.asyncio
async def test_hc_pin_009_list_prunes_stale_polymorphic_targets(
    real_profile_db, monkeypatch
):
    from models import PinboardItem

    board = _pinboard()
    stale = _item(board.id, item_type="observation", item_id=str(uuid.uuid4()))
    real_profile_db.add_all([board, stale])
    await real_profile_db.commit()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", AsyncMock())

    with _pin_client(real_profile_db) as client:
        response = client.get(f"/pinboards/{board.id}/items")

    assert response.status_code == 200, response.text
    assert response.json() == []
    remaining = await real_profile_db.execute(
        select(PinboardItem).where(PinboardItem.id == stale.id)
    )
    assert remaining.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_hc_pin_010_export_skips_and_prunes_stale_targets(
    real_profile_db, monkeypatch
):
    from models import PinboardItem

    board = _pinboard()
    stale = _item(board.id, item_type="document", item_id=str(uuid.uuid4()))
    real_profile_db.add_all([board, stale])
    await real_profile_db.commit()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", AsyncMock())

    with _pin_client(real_profile_db) as client:
        body = _export(client, board.id, {"confirm": True})

    assert "Source Documents" not in body["section_titles"]
    remaining = await real_profile_db.execute(
        select(PinboardItem).where(PinboardItem.id == stale.id)
    )
    assert remaining.scalar_one_or_none() is None


def test_hc_pin_013_export_renders_selected_verified_normal_observation(
    monkeypatch,
):
    board = _pinboard()
    observation_id = str(uuid.uuid4())
    items = [
        _item(
            board.id,
            item_type="observation",
            item_id=observation_id,
        )
    ]
    normal = type("Observation", (), {
        "id": observation_id,
        "analyte_canonical": "sodium",
        "analyte_raw": "Sodium",
        "value": 140.0,
        "value_text": None,
        "unit": "mmol/L",
        "ref_low": 135.0,
        "ref_high": 145.0,
        "flag": None,
        "is_abnormal": False,
        "user_verified": True,
        "collected_at": datetime(2026, 6, 1, tzinfo=timezone.utc),
    })()
    profile_db = AsyncMock()
    profile_db.add = MagicMock()
    profile_db.execute.side_effect = [
        _Result(one=board),
        _Result(items=items),
        _Result(items=[normal]),
        _Result(items=[]),  # export_artifact prune (no rows)
    ]
    monkeypatch.setattr("api.pinboards.log_pinboard_event", AsyncMock())
    monkeypatch.setattr(
        "api.pinboards.profile_timezone_name", AsyncMock(return_value="UTC")
    )
    monkeypatch.setattr(
        "api.pinboards._prune_stale_items",
        AsyncMock(side_effect=lambda _db, current_items, _profile_id, *_a: current_items),
    )

    with _pin_client(profile_db) as client:
        body = _export(client, board.id, {"confirm": True})

    assert "Selected Lab Results (verified)" in body["section_titles"]
    assert "sodium: 140.0 mmol/L" in body["markdown"]


@pytest.mark.asyncio
async def test_hc_pin_014_question_pin_requires_live_source_document(
    real_profile_db, monkeypatch
):
    """A verified entity orphaned by a document delete is not a valid
    question source: its quote is verbatim text of a deleted document."""
    from models import PinboardItem
    from models.document_category import DocumentEntity

    board = _pinboard()
    orphan = DocumentEntity(
        id=str(uuid.uuid4()),
        doc_id=str(uuid.uuid4()),
        category="visit_notes",
        entity_type="medication_change",
        entity_value="start metoprolol 25 mg",
        confidence=0.9,
        quote="Start metoprolol 25 mg",
        verified_by_user=True,
    )
    real_profile_db.add_all([board, orphan])
    await real_profile_db.commit()
    audit = AsyncMock()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", audit)

    with _pin_client(real_profile_db) as client:
        response = client.post(
            f"/pinboards/{board.id}/items",
            json={"item_type": "question", "item_id": orphan.id},
        )

    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Verified question source not found"
    stored = await real_profile_db.execute(select(PinboardItem))
    assert stored.scalars().all() == []
    audit.assert_not_awaited()


@pytest.mark.asyncio
async def test_hc_pin_015_list_prunes_question_pins_of_deleted_documents(
    real_profile_db, monkeypatch
):
    from models import PinboardItem
    from models.document_category import DocumentEntity

    board = _pinboard()
    orphan = DocumentEntity(
        id=str(uuid.uuid4()),
        doc_id=str(uuid.uuid4()),
        category="visit_notes",
        entity_type="medication_change",
        entity_value="start metoprolol 25 mg",
        confidence=0.9,
        quote="Start metoprolol 25 mg",
        verified_by_user=True,
    )
    pin = _item(board.id, item_type="question", item_id=orphan.id)
    real_profile_db.add_all([board, orphan, pin])
    await real_profile_db.commit()
    monkeypatch.setattr("api.pinboards.log_pinboard_event", AsyncMock())

    with _pin_client(real_profile_db) as client:
        response = client.get(f"/pinboards/{board.id}/items")

    assert response.status_code == 200, response.text
    assert response.json() == []
    remaining = await real_profile_db.execute(
        select(PinboardItem).where(PinboardItem.id == pin.id)
    )
    assert remaining.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_hc_exptz_008_pinboard_export_uses_profile_local_today(
    real_profile_db, monkeypatch
):
    """HC-EXPTZ-008: through HTTP, the pinboard export derives the question window
    and the "Generated:" line from the profile's stored zone, not from UTC.

    Frozen 2026-01-16 01:00 UTC = Jan 15 17:00 America/Los_Angeles. Local window
    ends Jan 29; the UTC window would end Jan 30. Zone comes from the
    UserModelSettings row (not stubbed).
    """
    import api.export as export_api
    import api.pinboards as pinboards_api
    from core.auth import get_profile_db_session
    from models import CarePlanTask, UserModelSettings
    from tests.support.routes import route_client

    frozen = datetime(2026, 1, 16, 1, 0)
    for target in ("api.export.utcnow", "api.pinboards.utcnow", "modules.export.utcnow"):
        monkeypatch.setattr(target, lambda: frozen)

    db = real_profile_db
    db.add(UserModelSettings(profile_id="profile-a", timezone="America/Los_Angeles"))
    in_window = CarePlanTask(
        id=str(uuid.uuid4()), title="In local window", status="open",
        due_date=date(2026, 1, 29),
    )
    outside = CarePlanTask(
        id=str(uuid.uuid4()), title="Outside local window", status="open",
        due_date=date(2026, 1, 30),
    )
    board = _pinboard()
    db.add_all([in_window, outside, board])
    await db.flush()
    for task in (in_window, outside):
        db.add(_item(board.id, item_type="question", item_id=task.id))
    await db.commit()

    packet_id = None
    try:
        with route_client(pinboards_api.router, "/pinboards", profile_id="profile-a") as client:

            async def _override_profile_db():
                return db

            client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
            response = client.post(f"/pinboards/{board.id}/export", json={"confirm": True})
            assert response.status_code == 200, response.text
            packet_id = response.json()["packet_id"]
            stored = export_api._packet_store[packet_id]
        questions = stored["questions"]

        texts = [q["question"] for q in questions if q["category"] == "follow_up"]
        assert any("In local window" in text for text in texts)
        assert not any("Outside local window" in text for text in texts)
        assert "Generated: 2026-01-15" in response.json()["markdown"]
    finally:
        if packet_id is not None:
            export_api._packet_store.pop(packet_id, None)


@pytest.mark.asyncio
async def test_hc_pkt_025_pinboard_export_stored_questions_are_strict_redacted(
    real_profile_db,
):
    """HC-PKT-025: through HTTP, the pinboard export stores strict-redacted
    questions (PKT-QUESTIONS-REDACT)."""
    import api.export as export_api
    import api.pinboards as pinboards_api
    from core.auth import get_profile_db_session
    from models import CarePlanTask
    from tests.support.routes import route_client

    db = real_profile_db
    task = CarePlanTask(
        id=str(uuid.uuid4()),
        title="Call Dr. Jane Smith, MRN: A1234567",
        status="open",
        due_date=date.today() + timedelta(days=2),
    )
    board = _pinboard()
    db.add_all([task, board])
    await db.flush()
    db.add(_item(board.id, item_type="question", item_id=task.id))
    await db.commit()

    packet_id = None
    try:
        with route_client(pinboards_api.router, "/pinboards", profile_id="profile-a") as client:

            async def _override_profile_db():
                return db

            client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
            response = client.post(f"/pinboards/{board.id}/export", json={"confirm": True})
            assert response.status_code == 200, response.text
            packet_id = response.json()["packet_id"]
            questions = export_api._packet_store[packet_id]["questions"]

        assert questions, "task-derived question missing; check would pass vacuously"
        for entry in questions:
            for phi in ("Jane", "Smith", "A1234567"):
                assert phi not in entry["question"]
            assert "[MRN-REDACTED]" in entry["question"]
            assert "[NAME-REDACTED]" in entry["question"]
    finally:
        if packet_id is not None:
            export_api._packet_store.pop(packet_id, None)
