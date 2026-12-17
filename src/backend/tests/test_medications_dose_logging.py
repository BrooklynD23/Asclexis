"""Tests for dose logging response contract and badge wiring."""

from __future__ import annotations

import re
import sys
import uuid
from pathlib import Path

import pytest

# Add backend to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from api.medications import router as medications_router
from core.auth import get_profile_db_session
from models import DoseTaken, Medication, UserModelSettings
from tests.support.master_db import audit_rows, make_master_db, route_denials_to, use_master
from tests.support.routes import route_client


class _ScalarResult:
    def __init__(self, one=None, all_items=None):
        self._one = one
        self._all_items = all_items or []

    def scalar_one_or_none(self):
        return self._one

    def scalars(self):
        return self

    def all(self):
        return self._all_items


@pytest.fixture
def master(tmp_path):
    """A real file-backed master DB: audit_rows() reads only COMMITTED rows."""
    return make_master_db(tmp_path)


def _post_dose(profile_db, master, profile_id, medication_id, body):
    """POST /medications/{id}/doses through route_client; returns the raw response.
    Audit rows land in the real `master` DB; read them with audit_rows(master)."""
    with route_client(medications_router, "/medications", profile_id=profile_id) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        use_master(client, master)
        return client.post(f"/medications/{medication_id}/doses", json=body)


class _FakeProfileDb:
    def __init__(self, medication: Medication, settings: UserModelSettings):
        self._medication = medication
        self._settings = settings
        self._dose_record: DoseTaken | None = None
        self._added = []
        self._execute_calls = 0
        self.commit_calls = 0
        self.rollback_calls = 0

    async def execute(self, _stmt):
        self._execute_calls += 1
        if self._execute_calls == 1:
            return _ScalarResult(one=self._medication)
        if self._execute_calls == 2:
            return _ScalarResult(one=self._settings)
        if self._execute_calls in {3, 4}:
            return _ScalarResult(all_items=[self._dose_record] if self._dose_record else [])
        return _ScalarResult(all_items=[])

    async def commit(self):
        self.commit_calls += 1

    async def refresh(self, _obj):
        return None

    async def rollback(self):
        self.rollback_calls += 1

    def add(self, obj):
        self._added.append(obj)
        if isinstance(obj, DoseTaken):
            self._dose_record = obj


def _aspirin_setup():
    profile_id = str(uuid.uuid4())
    medication_id = str(uuid.uuid4())
    medication = Medication(
        id=medication_id,
        profile_id=profile_id,
        name="Aspirin",
        frequency="once_daily",
        dosage_amount=81.0,
        dosage_unit="mg",
    )
    settings = UserModelSettings(profile_id=profile_id, timezone="UTC")
    return profile_id, medication_id, _FakeProfileDb(medication, settings)


_DOSE_BODY = {"taken_at": "2026-03-04T08:00:00Z", "log_method": "manual"}


def test_log_dose_returns_badges_in_response(master):
    profile_id, medication_id, profile_db = _aspirin_setup()

    response = _post_dose(profile_db, master, profile_id, medication_id, _DOSE_BODY)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["dose"]["medication_id"] == medication_id
    assert [badge["badge_id"] for badge in body["newly_earned_badges"]] == ["first-log"]
    assert profile_db.commit_calls == 2
    assert profile_db.rollback_calls == 0
    # The audit row carries the new dose's id and the dose-log event; audit_rows reads
    # only rows that were committed on the master DB.
    rows = audit_rows(master)
    assert len(rows) == 1
    audit = rows[0]
    assert audit.event_type == "document.medication_dose_log"
    assert audit.entity_id == body["dose"]["id"]
    assert audit.profile_id == profile_id
    # The route passes details=None: a medication name must never end up in the audit row.
    assert audit.details_json is None


def test_log_dose_for_another_profiles_medication_is_refused_with_no_write(master, monkeypatch):
    route_denials_to(monkeypatch, master)
    # The medication belongs to profile A; the authenticated session is profile B.
    _owner, medication_id, profile_db = _aspirin_setup()

    response = _post_dose(profile_db, master, "profile-b", medication_id, _DOSE_BODY)

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "Access denied to this medication"
    assert profile_db._added == []
    # Exactly one denial row, and no dose-log row.
    rows = audit_rows(master)
    assert [(r.event_type, r.profile_id, r.entity_type, r.entity_id) for r in rows] == [
        ("denial.cross_profile", "profile-b", "medication", None)
    ]


def test_log_dose_rejects_non_uuid_medication_id_with_400(master):
    _profile_id, _medication_id, profile_db = _aspirin_setup()

    response = _post_dose(profile_db, master, "profile-a", "not-a-uuid", _DOSE_BODY)

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Invalid medication_id format"
    assert profile_db._added == []
    assert audit_rows(master) == []


def test_hc_time_007_dose_log_badge_string_has_no_offset(master):
    # TIME-03 (owner row P5-SCOPE): BadgeInfo.earned_at in the dose-log response
    # is naive ISO (same shape gamification.py:102 already returns).
    profile_id, medication_id, profile_db = _aspirin_setup()

    response = _post_dose(profile_db, master, profile_id, medication_id, _DOSE_BODY)

    assert response.status_code == 201, response.text
    badges = response.json()["newly_earned_badges"]
    assert badges
    pattern = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{6})?$")
    assert pattern.match(badges[0]["earned_at"]), badges[0]["earned_at"]
