"""MED-CORR-001 — GET /medications/{id}/correlations.

Only a frontend heuristic existed (`src/frontend/src/utils/correlation.ts`);
`docs/plans/roadmap_gap_closure.md` had marked the endpoint "COMPLETE" though
it was never built. This ports the same overlap rule to the backend so there
is one definition rather than two that can drift.

Test IDs: HC-MCORR-0NN.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from api.medications import router as medications_router
from core.auth import get_profile_db_session
from tests.support.master_db import (
    audit_rows,
    make_master_db,
    route_denials_to,
    seed_profile,
    use_master,
)
from tests.support.routes import route_client

MEDICATION_ID = "11111111-1111-4111-8111-111111111111"


def _medication(*, started, ended=None, profile_id="profile-a"):
    return SimpleNamespace(
        id=MEDICATION_ID,
        profile_id=profile_id,
        name="Metformin",
        started_at=started,
        ended_at=ended,
    )


def _observation(*, analyte="Glucose", collected, verified=True, value=100.0):
    return SimpleNamespace(
        id=str(uuid.uuid4()),
        analyte_canonical=analyte,
        value=value,
        value_text=None,
        unit="mg/dL",
        ref_low=70.0,
        ref_high=99.0,
        flag="H",
        is_abnormal=True,
        collected_at=collected,
        user_verified=verified,
    )


def _where_clause(statement: str) -> str:
    """Just the WHERE portion — `user_verified` also appears in the SELECT
    column list, so a naive substring check would always match."""
    upper = statement.upper()
    start = upper.find("WHERE")
    return statement[start:] if start != -1 else ""


class _ProfileDb:
    """Returns the medication first, then observations, then the undated count.

    The route's filtering is expressed in SQL, so these tests assert on the
    *query* the route builds rather than re-implementing the filter in Python.
    """

    def __init__(self, medication, observations, undated_count=0):
        self._medication = medication
        self._observations = observations
        self._undated_count = undated_count
        self.statements: list[str] = []
        self._call = 0

    async def execute(self, stmt):
        self.statements.append(str(stmt))
        self._call += 1
        if self._call == 1:
            return SimpleNamespace(scalar_one_or_none=lambda: self._medication)
        if self._call == 2:
            rows = self._observations
            return SimpleNamespace(
                scalars=lambda: SimpleNamespace(all=lambda: rows)
            )
        return SimpleNamespace(scalar_one=lambda: self._undated_count)


@pytest.fixture
def master(tmp_path):
    """A real file-backed master DB: audit_rows() reads only COMMITTED rows."""
    db = make_master_db(tmp_path)
    seed_profile(db, "profile-a", "Own")
    return db


def _get(master, profile_db, medication_id=MEDICATION_ID, session_profile="profile-a", **params):
    """GET /medications/{id}/correlations through route_client.

    Audit rows land in `master`, a real master DB; read them with audit_rows(master).
    """
    with route_client(
        medications_router, "/medications", profile_id=session_profile
    ) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        use_master(client, master)
        return client.get(f"/medications/{medication_id}/correlations", params=params)


def test_hc_mcorr_001_returns_observations_in_the_active_window(master):
    med = _medication(
        started=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended=datetime(2026, 6, 1, tzinfo=timezone.utc),
    )
    obs = [
        _observation(collected=datetime(2026, 2, 1, tzinfo=timezone.utc)),
        _observation(collected=datetime(2026, 5, 1, tzinfo=timezone.utc), analyte="A1c"),
    ]
    response = _get(master, _ProfileDb(med, obs))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["medication_id"] == MEDICATION_ID
    assert body["observation_count"] == 2
    assert body["analytes"] == ["A1c", "Glucose"]
    assert body["started_at"] == "2026-01-01T00:00:00+00:00"
    assert body["ended_at"] == "2026-06-01T00:00:00+00:00"
    assert {o["analyte_canonical"] for o in body["observations"]} == {"A1c", "Glucose"}


def test_hc_mcorr_002_query_bounds_match_the_frontend_overlap_rule(master):
    """started_at <= collected_at AND (ended_at IS NULL OR collected_at <= ended_at)
    — the same rule as utils/correlation.ts, now in one place."""
    med = _medication(
        started=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended=datetime(2026, 6, 1, tzinfo=timezone.utc),
    )
    db = _ProfileDb(med, [])
    response = _get(master, db)

    assert response.status_code == 200, response.text
    obs_query = db.statements[1]
    where = _where_clause(obs_query)
    assert "collected_at >=" in where
    assert "collected_at <=" in where
    assert "IS NOT NULL" in where.upper()


def test_hc_mcorr_003_open_ended_medication_has_no_upper_bound(master):
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc), ended=None)
    db = _ProfileDb(med, [])
    response = _get(master, db)

    assert response.status_code == 200, response.text
    assert response.json()["ended_at"] is None
    assert "collected_at <=" not in _where_clause(db.statements[1])


def test_hc_mcorr_004_undated_observations_are_excluded_but_counted(master):
    """Mirrors the existing rule: undated observations are listed elsewhere but
    never placed on a timeline. Counting them keeps the omission visible."""
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    response = _get(master, _ProfileDb(med, [], undated_count=3))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["observation_count"] == 0
    assert body["excluded_undated_count"] == 3


def test_hc_mcorr_005_defaults_to_verified_observations_only(master):
    """An unverified extraction is not a fact worth correlating against."""
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    db = _ProfileDb(med, [])
    response = _get(master, db)

    assert response.status_code == 200, response.text
    assert "user_verified" in _where_clause(db.statements[1])


def test_hc_mcorr_005b_verified_only_can_be_disabled(master):
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    db = _ProfileDb(med, [])
    response = _get(master, db, verified_only="false")

    assert response.status_code == 200, response.text
    assert "user_verified" not in _where_clause(db.statements[1])


def test_hc_mcorr_006_analyte_filter_is_applied(master):
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    db = _ProfileDb(med, [])
    response = _get(master, db, analyte="Glucose")

    assert response.status_code == 200, response.text
    assert "analyte_canonical" in _where_clause(db.statements[1])


def test_hc_mcorr_007_missing_medication_returns_404(master):
    response = _get(master, _ProfileDb(None, []))

    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Medication not found"
    assert audit_rows(master) == []


def test_hc_mcorr_008_other_profile_is_rejected(master, monkeypatch):
    """Per-profile isolation: a medication belonging to another profile must
    not be readable even with a valid session."""
    route_denials_to(monkeypatch, master)
    med = _medication(
        started=datetime(2026, 1, 1, tzinfo=timezone.utc), profile_id="profile-b"
    )
    db = _ProfileDb(med, [])
    response = _get(master, db)

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "Access denied to this medication"
    # Only the medication lookup ran: the other profile's observations were
    # never read before the ownership check refused.
    assert len(db.statements) == 1
    assert "Metformin" not in response.text
    # Exactly one denial row, and no correlations "viewed" row.
    assert [(r.event_type, r.profile_id, r.entity_type, r.entity_id)
            for r in audit_rows(master)] == [
        ("denial.cross_profile", "profile-a", "medication", None)
    ]


def test_hc_mcorr_009_invalid_uuid_rejected(master):
    db = _ProfileDb(None, [])
    response = _get(master, db, medication_id="not-a-uuid")

    assert response.status_code == 400, response.text
    assert response.json()["detail"] == "Invalid medication_id format"
    assert db.statements == []
    assert audit_rows(master) == []


def test_hc_mcorr_010_route_is_audit_logged(master):
    """Audit logging on every route that touches observation data."""
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    response = _get(master, _ProfileDb(med, [_observation(
        collected=datetime(2026, 2, 1, tzinfo=timezone.utc))]))

    assert response.status_code == 200, response.text
    rows = audit_rows(master)
    assert len(rows) == 1
    audit = rows[0]
    assert audit.event_type == "document.view"
    assert audit.entity_id == MEDICATION_ID
    assert audit.profile_id == "profile-a"
    details = json.loads(audit.details_json)
    # Exact equality: a PHI key added at the call site is dropped by
    # _scrub_details but leaves a `_scrubbed` count, so it fails here.
    assert details == {"count": 1, "entity_type": "medication_correlations"}
    # AUDIT-PHI-001: no analyte or medication name in the audit row.
    assert "Glucose" not in audit.details_json
    assert "Metformin" not in audit.details_json
