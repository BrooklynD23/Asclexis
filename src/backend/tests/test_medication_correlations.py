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

from api.medications import router as medications_router
from core.auth import get_profile_db_session
from tests.support.routes import route_client

MEDICATION_ID = "11111111-1111-4111-8111-111111111111"


class _AuditMasterDb:
    """Master DB double with a synchronous `add`, as the real AsyncSession has, so the
    audit row the route writes can be read back (a bare AsyncMock would stay green if the
    audit were deleted: AGU-W1-MEDS)."""

    def __init__(self):
        self.added: list = []
        self.commit_calls = 0

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.commit_calls += 1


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


def _get(profile_db, medication_id=MEDICATION_ID, session_profile="profile-a", **params):
    """GET /medications/{id}/correlations through route_client.

    Returns (response, master_db); master_db.added holds the audit rows the route wrote.
    """
    master_db = _AuditMasterDb()
    with route_client(
        medications_router, "/medications", profile_id=session_profile, master_db=master_db
    ) as client:

        async def _override_profile_db():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        response = client.get(f"/medications/{medication_id}/correlations", params=params)
    return response, master_db


def test_hc_mcorr_001_returns_observations_in_the_active_window():
    med = _medication(
        started=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended=datetime(2026, 6, 1, tzinfo=timezone.utc),
    )
    obs = [
        _observation(collected=datetime(2026, 2, 1, tzinfo=timezone.utc)),
        _observation(collected=datetime(2026, 5, 1, tzinfo=timezone.utc), analyte="A1c"),
    ]
    response, _ = _get(_ProfileDb(med, obs))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["medication_id"] == MEDICATION_ID
    assert body["observation_count"] == 2
    assert body["analytes"] == ["A1c", "Glucose"]
    assert body["started_at"] == "2026-01-01T00:00:00+00:00"
    assert body["ended_at"] == "2026-06-01T00:00:00+00:00"
    assert {o["analyte_canonical"] for o in body["observations"]} == {"A1c", "Glucose"}


def test_hc_mcorr_002_query_bounds_match_the_frontend_overlap_rule():
    """started_at <= collected_at AND (ended_at IS NULL OR collected_at <= ended_at)
    — the same rule as utils/correlation.ts, now in one place."""
    med = _medication(
        started=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ended=datetime(2026, 6, 1, tzinfo=timezone.utc),
    )
    db = _ProfileDb(med, [])
    response, _ = _get(db)

    assert response.status_code == 200, response.text
    obs_query = db.statements[1]
    where = _where_clause(obs_query)
    assert "collected_at >=" in where
    assert "collected_at <=" in where
    assert "IS NOT NULL" in where.upper()


def test_hc_mcorr_003_open_ended_medication_has_no_upper_bound():
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc), ended=None)
    db = _ProfileDb(med, [])
    response, _ = _get(db)

    assert response.status_code == 200, response.text
    assert response.json()["ended_at"] is None
    assert "collected_at <=" not in _where_clause(db.statements[1])


def test_hc_mcorr_004_undated_observations_are_excluded_but_counted():
    """Mirrors the existing rule: undated observations are listed elsewhere but
    never placed on a timeline. Counting them keeps the omission visible."""
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    response, _ = _get(_ProfileDb(med, [], undated_count=3))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["observation_count"] == 0
    assert body["excluded_undated_count"] == 3


def test_hc_mcorr_005_defaults_to_verified_observations_only():
    """An unverified extraction is not a fact worth correlating against."""
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    db = _ProfileDb(med, [])
    response, _ = _get(db)

    assert response.status_code == 200, response.text
    assert "user_verified" in _where_clause(db.statements[1])


def test_hc_mcorr_005b_verified_only_can_be_disabled():
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    db = _ProfileDb(med, [])
    response, _ = _get(db, verified_only="false")

    assert response.status_code == 200, response.text
    assert "user_verified" not in _where_clause(db.statements[1])


def test_hc_mcorr_006_analyte_filter_is_applied():
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    db = _ProfileDb(med, [])
    response, _ = _get(db, analyte="Glucose")

    assert response.status_code == 200, response.text
    assert "analyte_canonical" in _where_clause(db.statements[1])


def test_hc_mcorr_007_missing_medication_returns_404():
    response, master = _get(_ProfileDb(None, []))

    assert response.status_code == 404, response.text
    assert response.json()["detail"] == "Medication not found"
    assert master.added == []


def test_hc_mcorr_008_other_profile_is_rejected():
    """Per-profile isolation: a medication belonging to another profile must
    not be readable even with a valid session."""
    med = _medication(
        started=datetime(2026, 1, 1, tzinfo=timezone.utc), profile_id="profile-b"
    )
    response, master = _get(_ProfileDb(med, []))

    assert response.status_code == 403, response.text
    assert response.json()["detail"] == "Access denied to this medication"
    assert "Metformin" not in response.text
    assert master.added == []


def test_hc_mcorr_009_invalid_uuid_rejected():
    db = _ProfileDb(None, [])
    response, master = _get(db, medication_id="not-a-uuid")

    assert response.status_code == 400, response.text
    assert db.statements == []
    assert master.added == []


def test_hc_mcorr_010_route_is_audit_logged():
    """Audit logging on every route that touches observation data."""
    med = _medication(started=datetime(2026, 1, 1, tzinfo=timezone.utc))
    response, master = _get(_ProfileDb(med, [_observation(
        collected=datetime(2026, 2, 1, tzinfo=timezone.utc))]))

    assert response.status_code == 200, response.text
    assert len(master.added) == 1
    audit = master.added[0]
    assert audit.event_type == "document.view"
    assert audit.entity_id == MEDICATION_ID
    assert audit.profile_id == "profile-a"
    assert master.commit_calls == 1
    details = json.loads(audit.details_json)
    assert details["count"] == 1
    # AUDIT-PHI-001: no analyte or medication name in the audit row.
    assert "analyte" not in details
    assert "medication_name" not in details
    assert "Glucose" not in audit.details_json
    assert "Metformin" not in audit.details_json
