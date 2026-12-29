"""
Observation (lab values) API endpoints.

Handles retrieval, filtering, verification, and trend data.
All endpoints require authentication.

Phase 3: Observations are now stored in per-profile encrypted databases.
Uses ProfileDbSession for database access instead of master database.
"""

import json
import logging
import math
import re
from collections import defaultdict
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.audit import audit_and_commit, audit_intent, log_observation_event, log_profile_event
from core.auth import ProfileDbSession, RequireAuth, Session
from core.database import get_db
from core.denial_audit import audit_denial
from core.time import NaiveUtcDatetime, utcnow
from models import Document, Observation
from models.interpretation import LabInterpretation, PanelInterpretation
from modules.normalize import (
    canonical_unit_for,
    convert_to_canonical,
    normalize_unit,
)
from modules.reference_range import (
    NORMAL_FLAGS,  # noqa: F401 - read as router attributes by unedited tests (HC-RDM-004)
    observation_range_status,
    ordered_range,  # noqa: F401 - read as router attributes by unedited tests (HC-RDM-004)
    recalc_verified_flag,
    stale_range_flag_basis,
    status_is_abnormal,
)

logger = logging.getLogger(__name__)

# UUID validation pattern
UUID_PATTERN = re.compile(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$',
    re.IGNORECASE
)


def validate_uuid(value: str, field_name: str = "ID") -> str:
    """Validate that a string is a valid UUID format."""
    if not UUID_PATTERN.match(value):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_name} format"
        )
    return value


async def verify_observation_access(observation: Observation, session: Session) -> None:
    """
    Verify that the session has access to the observation.

    Args:
        observation: The observation to check access for
        session: The authenticated session

    Raises:
        HTTPException: 403 if access is denied
    """
    if observation.profile_id != session.profile_id:
        logger.warning("Observation access denied for session profile %s", session.profile_id)
        await audit_denial(session.profile_id, "observation")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied to this observation"
        )


router = APIRouter()

# Panel definitions - maps panel IDs to the analyte names the normalizer stores, plus the
# older names listed before it, kept so existing matches still match (order = display order).
PANEL_DEFINITIONS = {
    "cbc": {
        "name": "Complete Blood Count",
        "analytes": ["wbc", "white_blood_cells", "rbc", "red_blood_cells", "hemoglobin", "hematocrit", "mcv", "mch", "mchc", "rdw", "platelets", "mpv"],
    },
    "cmp": {
        "name": "Comprehensive Metabolic Panel",
        "analytes": ["glucose", "bun", "creatinine", "sodium", "potassium", "chloride", "co2", "carbon_dioxide", "calcium", "protein_total", "total_protein", "albumin", "bilirubin_total", "alkaline_phosphatase", "ast", "alt"],
    },
    "lipid": {
        "name": "Lipid Panel",
        "analytes": ["cholesterol_total", "total_cholesterol", "triglycerides", "hdl", "hdl_cholesterol", "ldl", "ldl_cholesterol", "vldl"],
    },
    "thyroid": {
        "name": "Thyroid Panel",
        "analytes": ["tsh", "t3_free", "free_t3", "t4_free", "free_t4", "t3_total", "t4_total"],
    },
}


class ObservationResponse(BaseModel):
    """Response model for observation data."""
    id: str
    profile_id: str
    doc_id: str
    analyte_canonical: str
    analyte_raw: str
    value: Optional[float] = None
    value_text: Optional[str] = None
    unit: Optional[str] = None
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    ref_range_text: Optional[str] = None
    flag: Optional[str] = None
    is_abnormal: Optional[bool] = None
    collected_at: Optional[str] = None
    user_verified: bool
    extraction_confidence: Optional[float] = None
    source_page: Optional[int] = None
    source_bbox_json: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def from_model(cls, obs: Observation) -> "ObservationResponse":
        return cls(
            id=obs.id,
            profile_id=obs.profile_id,
            doc_id=obs.doc_id,
            analyte_canonical=obs.analyte_canonical,
            analyte_raw=obs.analyte_raw,
            value=obs.value,
            value_text=obs.value_text,
            unit=obs.unit,
            ref_low=obs.ref_low,
            ref_high=obs.ref_high,
            ref_range_text=obs.ref_range_text,
            flag=obs.flag,
            is_abnormal=obs.is_abnormal,
            collected_at=obs.collected_at.isoformat() if obs.collected_at else None,
            user_verified=obs.user_verified,
            extraction_confidence=obs.extraction_confidence,
            source_page=obs.source_page,
            source_bbox_json=obs.source_bbox_json,
        )


class ObservationVerify(BaseModel):
    """Request model for verifying/editing an observation."""
    value: Optional[float] = None
    value_text: Optional[str] = None
    unit: Optional[str] = None
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    collected_at: Optional[NaiveUtcDatetime] = None
    notes: Optional[str] = None


class RepairRangeFlagsRequest(BaseModel):
    """Body of POST /observations/repair-range-flags. A body of {} (or none) is a dry run."""
    dry_run: StrictBool = True


class RepairRangeFlagsResponse(BaseModel):
    """What a dry run would repair, or what a repair did (RANGE-STALE-FLAG-REPAIR)."""
    dry_run: bool
    proven_count: int
    formula_match_count: int
    proven_ids: list[str]
    formula_match_ids: list[str]
    cards_deleted: int = 0
    panels_deleted: int = 0


class TrendPoint(BaseModel):
    """Single point in a trend series."""
    date: str
    value: float
    unit: str
    is_abnormal: bool
    flag: Optional[str] = None
    doc_id: str
    extraction_confidence: Optional[float] = None
    # Provenance when the point was converted from a differently-reported unit
    # (NORM-UNIT-001). Both None when no conversion happened.
    original_value: Optional[float] = None
    original_unit: Optional[str] = None
    # D4 (owner, 2026-09-27): trends may show unverified points but must mark
    # them. Defaults to False so a point is never presented as verified by omission.
    user_verified: bool = False
    # KEPT-FLAG-DISAGREES: this row's printed flag disagrees with this row's own printed range
    # (observation_range_status == "disagrees"). Read from the row's raw value and bounds, not
    # the converted point value or the chart's combined band. Defaults to False.
    flag_range_disagree: bool = False
    # TREND-POINT-RANGE: this point's own report bounds, in the point's unit (converted with
    # the point under unit normalization; a bound that does not convert is None). The series
    # ref_low/ref_high on TrendResponse stay the chart's one band.
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None


class TrendResponse(BaseModel):
    """Response model for analyte trend data."""
    analyte_canonical: str
    analyte_display_name: str
    unit: str
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    data_points: list[TrendPoint]
    excluded_count: int = 0
    summary: str  # Human-readable summary for accessibility


class PanelResponse(BaseModel):
    """Response model for lab panel (CBC, CMP, etc.)."""
    panel_id: str
    panel_name: str
    observations: list[ObservationResponse]
    collection_date: Optional[str] = None


class PanelSnapshotResponse(BaseModel):
    """One logical panel snapshot: observations from the same document and collection day."""
    collection_date: Optional[str] = None  # ISO date (calendar day) when known
    doc_id: str
    observations: list[ObservationResponse]


def _panel_analyte_sort_key(canonical: str, order: list[str]) -> int:
    try:
        return order.index(canonical)
    except ValueError:
        return 9999


@router.get("/panels/{panel_id}/snapshots", response_model=list[PanelSnapshotResponse])
async def get_panel_snapshots(
    panel_id: str,
    session: RequireAuth,
    profile_db: ProfileDbSession = None,
    master_db: AsyncSession = Depends(get_db),
):
    """
    Distinct panel snapshots grouped by source document and collection calendar day.

    Use this when a profile has multiple historical panels (e.g. several lipid panels).
    """
    profile_id = session.profile_id
    panel_def = PANEL_DEFINITIONS.get(panel_id.lower())
    if not panel_def:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown panel: {panel_id}",
        )

    query = (
        select(Observation)
        .where(
            and_(
                Observation.profile_id == profile_id,
                Observation.analyte_canonical.in_(panel_def["analytes"]),
            )
        )
        .order_by(*Observation.newest_first())
    )
    result = await profile_db.execute(query)
    all_obs = result.scalars().all()

    groups: dict[tuple[str, Optional[date]], list[Observation]] = defaultdict(list)
    for obs in all_obs:
        day = obs.collected_at.date() if obs.collected_at else None
        groups[(obs.doc_id, day)].append(obs)

    snapshots: list[PanelSnapshotResponse] = []
    analyte_order = panel_def["analytes"]
    for (doc_id, day), obs_list in groups.items():
        by_analyte: dict[str, Observation] = {}
        for o in sorted(
            obs_list,
            key=lambda x: (x.extraction_confidence or 0.0),
            reverse=True,
        ):
            if o.analyte_canonical not in by_analyte:
                by_analyte[o.analyte_canonical] = o
        chosen = list(by_analyte.values())
        chosen.sort(key=lambda o: _panel_analyte_sort_key(o.analyte_canonical, analyte_order))
        snapshots.append(
            PanelSnapshotResponse(
                collection_date=day.isoformat() if day else None,
                doc_id=doc_id,
                observations=[ObservationResponse.from_model(o) for o in chosen],
            )
        )

    def sort_snap(s: PanelSnapshotResponse) -> str:
        # Newest calendar date first; missing date last. The sort is stable, so two reports
        # from one day keep the query's newest_first order.
        return s.collection_date or "0000-01-01"

    snapshots.sort(key=sort_snap, reverse=True)

    await audit_and_commit(
        master_db,
        log_observation_event,
        event="view",
        profile_id=profile_id,
        observation_id="all",
        analyte=panel_id.lower(),
        details={"action": "panel_snapshots", "count": len(snapshots)},
    )

    return snapshots


@router.get("/", response_model=list[ObservationResponse])
async def list_observations(
    session: RequireAuth,
    analyte: Optional[str] = Query(None, description="Filter by analyte"),
    doc_id: Optional[str] = Query(None, description="Filter by source document ID"),
    from_date: Optional[NaiveUtcDatetime] = Query(None, description="Start date"),
    to_date: Optional[NaiveUtcDatetime] = Query(None, description="End date"),
    abnormal_only: bool = Query(False, description="Only show abnormal values"),
    needs_verification: bool = Query(False, description="Only show unverified"),
    profile_db: ProfileDbSession = None,
    master_db: AsyncSession = Depends(get_db),
):
    """
    List observations for the authenticated profile.

    Phase 3: Queries per-profile encrypted database.
    Supports filtering by analyte, date range, abnormal status,
    and verification status.
    """
    profile_id = session.profile_id

    # Build query with filters - observations are in per-profile database
    query = select(Observation).where(Observation.profile_id == profile_id)

    if analyte:
        query = query.where(Observation.analyte_canonical == analyte.lower())

    if doc_id:
        validate_uuid(doc_id, "doc_id")
        query = query.where(Observation.doc_id == doc_id)

    if from_date:
        query = query.where(Observation.collected_at >= from_date)

    if to_date:
        query = query.where(Observation.collected_at <= to_date)

    # abnormal_only is filtered below in Python, not here: the stored is_abnormal alone
    # cannot say that an unflagged 300 against 70-100 is abnormal (VALUE-RANGE-COMPARE).

    if needs_verification:
        query = query.where(Observation.user_verified == False)

    query = query.order_by(
        Observation.collected_at.desc(), Observation.analyte_canonical, *Observation.newest_first()
    )

    result = await profile_db.execute(query)
    observations = result.scalars().all()

    if abnormal_only:
        observations = [
            obs for obs in observations
            if status_is_abnormal(
                observation_range_status(
                    obs.flag, obs.value, obs.ref_low, obs.ref_high,
                    bool((obs.ref_range_text or "").strip()),
                ),
                obs.is_abnormal,
            )
        ]

    await audit_and_commit(
        master_db,
        log_observation_event,
        event="view",
        profile_id=profile_id,
        observation_id="all",
        analyte=analyte or "all",
        details={"action": "list", "count": len(observations)},
    )

    return [ObservationResponse.from_model(obs) for obs in observations]


@router.get("/{observation_id}", response_model=ObservationResponse)
async def get_observation(
    observation_id: str,
    session: RequireAuth,
    profile_db: ProfileDbSession = None,
    master_db: AsyncSession = Depends(get_db),
):
    """Get single observation details from per-profile encrypted database."""
    # Validate observation_id format
    validate_uuid(observation_id, "observation_id")

    result = await profile_db.execute(select(Observation).where(Observation.id == observation_id))
    observation = result.scalar_one_or_none()

    if not observation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Observation not found"
        )

    # Verify session has access to this observation
    await verify_observation_access(observation, session)

    await audit_and_commit(
        master_db,
        log_observation_event,
        event="view",
        profile_id=observation.profile_id,
        observation_id=observation_id,
        analyte=observation.analyte_canonical,
    )

    return ObservationResponse.from_model(observation)


@router.post("/{observation_id}/verify", response_model=ObservationResponse)
async def verify_observation(
    observation_id: str,
    verify_data: ObservationVerify,
    session: RequireAuth,
    profile_db: ProfileDbSession = None,
    master_db: AsyncSession = Depends(get_db),
):
    """
    Verify and optionally edit an observation.

    Phase 3: Observation in per-profile DB, audit log in master DB.

    - Applies user edits (value, unit, dates, etc.)
    - Tracks original values for audit
    - Marks as verified
    - Creates audit log entry
    """
    # Validate observation_id format
    validate_uuid(observation_id, "observation_id")

    result = await profile_db.execute(select(Observation).where(Observation.id == observation_id))
    observation = result.scalar_one_or_none()

    if not observation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Observation not found"
        )

    # Verify session has access to this observation
    await verify_observation_access(observation, session)

    # Fail closed on bad numbers before any write or audit row. Pydantic
    # accepts NaN/+-inf for Optional[float]; a NaN comparison is always
    # False, so the recalculation below would silently erase a stored flag
    # (VERIFY-NONFINITE). A schema-level Field(allow_inf_nan=False) returns
    # 422, not the specified 400, so the check lives here. An inverted pair
    # the patient typed is rejected, never silently reordered (owner answer
    # RANGE-ORDER-STORE-VERIFY, 2026-11-07).
    for field_name in ("value", "ref_low", "ref_high"):
        field_value = getattr(verify_data, field_name)
        if field_value is not None and not math.isfinite(field_value):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{field_name} must be a finite number",
            )
    if (
        verify_data.ref_low is not None
        and verify_data.ref_high is not None
        and verify_data.ref_low > verify_data.ref_high
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="ref_low must not exceed ref_high",
        )
    # RANGE-ORDER-BACKEND (owner Q2): one bound sent against the stored other bound must not leave
    # the pair upside down either. Same text, nothing stored, no audit row. A plain Verify of a
    # legacy inverted row sends no bound and is not refused.
    if (verify_data.ref_low is None) != (verify_data.ref_high is None):
        kept_low = observation.ref_low if verify_data.ref_low is None else verify_data.ref_low
        kept_high = observation.ref_high if verify_data.ref_high is None else verify_data.ref_high
        if kept_low is not None and kept_high is not None and kept_low > kept_high:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="ref_low must not exceed ref_high",
            )

    # VERIFY-SINGLE-NOOP (owner answer VERIFY-SINGLE-NOOP-Q): a Verify that sends
    # no edit on a row already verified returns it unchanged, with no version
    # bump, the original check date kept, no audit row and no write.
    if observation.user_verified is True and not verify_data.model_dump(exclude_none=True):
        return ObservationResponse.from_model(observation)

    # Store original values if this is first edit
    if not observation.original_value_json:
        original = {
            "value": observation.value,
            "value_text": observation.value_text,
            "unit": observation.unit,
            "ref_low": observation.ref_low,
            "ref_high": observation.ref_high,
            "collected_at": observation.collected_at.isoformat() if observation.collected_at else None,
            # FLAG-OLD-ON-REWRITE: the printed flag survives a recalculation.
            "flag": observation.flag,
            "is_abnormal": observation.is_abnormal,
        }
        observation.original_value_json = json.dumps(original)

    # Apply edits
    changes = {}
    if verify_data.value is not None:
        changes["value"] = {"old": observation.value, "new": verify_data.value}
        observation.value = verify_data.value

    if verify_data.value_text is not None:
        changes["value_text"] = {"old": observation.value_text, "new": verify_data.value_text}
        observation.value_text = verify_data.value_text

        # VERIFY-EDIT-LT-VALUE-SEMANTICS: text alone must not leave the old number
        # standing as "checked". Non-numeric text clears value, flag and
        # is_abnormal (nothing numeric remains to compare); text that parses as a
        # finite number sets value, and the recalculation below runs on it.
        if verify_data.value is None:
            text = verify_data.value_text.strip()
            try:
                parsed = float(text)
                if not math.isfinite(parsed) or "_" in text:
                    parsed = None
            except ValueError:
                parsed = None
            if observation.value != parsed:
                changes["value"] = {"old": observation.value, "new": parsed}
                observation.value = parsed
            if parsed is None:
                if observation.flag is not None:
                    changes["flag"] = {"old": observation.flag, "new": None}
                    observation.flag = None
                if observation.is_abnormal:
                    changes["is_abnormal"] = {"old": True, "new": False}
                observation.is_abnormal = False

    if verify_data.unit is not None:
        changes["unit"] = {"old": observation.unit, "new": verify_data.unit}
        observation.unit = verify_data.unit

    if verify_data.ref_low is not None:
        changes["ref_low"] = {"old": observation.ref_low, "new": verify_data.ref_low}
        observation.ref_low = verify_data.ref_low

    if verify_data.ref_high is not None:
        changes["ref_high"] = {"old": observation.ref_high, "new": verify_data.ref_high}
        observation.ref_high = verify_data.ref_high

    if verify_data.collected_at is not None:
        changes["collected_at"] = {
            "old": observation.collected_at.isoformat() if observation.collected_at else None,
            "new": verify_data.collected_at.isoformat(),
        }
        observation.collected_at = verify_data.collected_at

    if verify_data.notes is not None:
        observation.notes = verify_data.notes

    # Mark as verified
    observation.user_verified = True
    observation.verified_at = utcnow()
    observation.version += 1

    # Recalculate abnormal status when this request really changed value,
    # ref_low or ref_high AND a range exists after the edit, or whenever the
    # row has no flag or a normal word (NORMAL_FLAGS). Any other stored flag
    # is kept with its is_abnormal exactly, by a plain Verify (even one that
    # disagrees with the number) and by a real edit with both bounds null after
    # the edit (owner row VERIFY-EDIT-NO-RANGE; normal words per
    # VERIFY-FLAG-WORDS and the L0 ruling on #479): with no range there is
    # nothing to recalculate against, and the report's own flag must not be
    # erased by a corrected number. The bounds are read from the row after the
    # edit block, never from verify_data, where None means "not sent".
    # A value_text-only edit has already cleared value/flag/is_abnormal (or set
    # value) in the edit block above (VERIFY-EDIT-LT-VALUE-SEMANTICS).
    numbers_changed = any(
        f in changes and changes[f]["old"] != changes[f]["new"]
        for f in ("value", "ref_low", "ref_high")
    )
    has_range = observation.ref_low is not None or observation.ref_high is not None
    recalculated = recalc_verified_flag(
        observation.flag,
        observation.value,
        observation.ref_low,
        observation.ref_high,
        edited_with_range=numbers_changed and has_range,
    )
    if recalculated is not None:
        old_flag, old_abnormal = observation.flag, observation.is_abnormal
        observation.flag, observation.is_abnormal = recalculated
        # The audit records every field the route changed (L0 ruling R14).
        if observation.flag != old_flag and "flag" not in changes:
            changes["flag"] = {"old": old_flag, "new": observation.flag}
        if observation.is_abnormal != old_abnormal and "is_abnormal" not in changes:
            changes["is_abnormal"] = {"old": old_abnormal, "new": observation.is_abnormal}

    await profile_db.flush()

    remaining = await profile_db.execute(
        select(Observation.id).where(
            Observation.doc_id == observation.doc_id,
            Observation.user_verified.is_(False),
        )
    )
    if remaining.first() is None:
        doc_result = await profile_db.execute(
            select(Document).where(Document.id == observation.doc_id)
        )
        document = doc_result.scalar_one_or_none()
        if document is not None and document.status != "verified":
            document.status = "verified"
            document.verified_at = utcnow()

    await profile_db.commit()

    # Create audit log in master database
    await log_observation_event(
        db=master_db,
        event="verify",
        profile_id=observation.profile_id,
        observation_id=observation_id,
        analyte=observation.analyte_canonical,
        # AUDIT-PHI-001: field names only. The old {"changes": {...}} shape wrote
        # verbatim lab values, units and reference ranges into the unencrypted
        # master DB. Which fields the user corrected is the auditable fact; what
        # they corrected them to lives in the encrypted profile DB.
        details={"changed_fields": sorted(changes)} if changes else None,
    )
    await master_db.commit()

    return ObservationResponse.from_model(observation)


@router.post("/{observation_id}/unverify", response_model=ObservationResponse)
async def unverify_observation(
    observation_id: str,
    session: RequireAuth,
    profile_db: ProfileDbSession = None,
    master_db: AsyncSession = Depends(get_db),
):
    """Re-open a verified observation (VERIFY-UNDO, flag-only).

    Clears user_verified and verified_at and keeps every edit the user made;
    original_value_json is not restored (owner answers VERIFY-UNDO and
    VERIFY-UNDO-SCOPE). A verified parent document drops back to parsed.
    """
    validate_uuid(observation_id, "observation_id")

    result = await profile_db.execute(select(Observation).where(Observation.id == observation_id))
    observation = result.scalar_one_or_none()

    if not observation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Observation not found"
        )

    await verify_observation_access(observation, session)

    # VERIFY-UNDO-NOOP (owner answer VERIFY-NOOP): an empty undo is refused, with
    # no version bump, no audit row and no write.
    if observation.user_verified is not True:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Observation is not verified",
        )

    observation.user_verified = False
    observation.verified_at = None
    observation.version += 1

    if observation.doc_id:
        doc_result = await profile_db.execute(
            select(Document).where(Document.id == observation.doc_id)
        )
        document = doc_result.scalar_one_or_none()
        if document is not None and document.status == "verified":
            document.status = "parsed"
            document.verified_at = None

    await profile_db.commit()

    await log_observation_event(
        db=master_db,
        event="unverify",
        profile_id=observation.profile_id,
        observation_id=observation_id,
        analyte=observation.analyte_canonical,
        # AUDIT-PHI-001: field names only.
        details={"changed_fields": ["user_verified"]},
    )
    await master_db.commit()

    return ObservationResponse.from_model(observation)


REPAIR_REASON = "RANGE-STALE-FLAG-REPAIR"


async def _delete_saved_cards(
    profile_db: AsyncSession, profile_id: str, observation_ids: set[str]
) -> tuple[int, int]:
    """Delete the saved card of each observation and each saved panel that lists one.

    RSF-CARDS-Q: a saved card or panel was written from the false flag; the next view rebuilds
    it. Panel ids are parsed as JSON, never matched as text; an unreadable list matches nothing.
    Runs in the caller's profile transaction. Returns (cards deleted, panels deleted).
    """
    cards = [
        card for card in (await profile_db.execute(
            select(LabInterpretation).where(LabInterpretation.profile_id == profile_id)
        )).scalars().all() if card.observation_id in observation_ids
    ]
    panels = []
    for panel in (await profile_db.execute(
        select(PanelInterpretation).where(PanelInterpretation.profile_id == profile_id)
    )).scalars().all():
        try:
            listed = json.loads(panel.observation_ids_json)
        except (TypeError, ValueError):
            continue
        if isinstance(listed, list) and any(
            isinstance(item, str) and item in observation_ids for item in listed
        ):
            panels.append(panel)
    for row in (*cards, *panels):
        await profile_db.delete(row)
    return len(cards), len(panels)


@router.post("/repair-range-flags", response_model=RepairRangeFlagsResponse)
async def repair_range_flags(
    session: RequireAuth,
    body: Optional[RepairRangeFlagsRequest] = None,
    profile_db: ProfileDbSession = None,
    master_db: AsyncSession = Depends(get_db),
):
    """Clear the L/H flag the old raw recalculation wrote for a value inside an inverted range.

    RANGE-STALE-FLAG-REPAIR (owner answers RSF-PLAN-Q, RSF-TRIGGER-Q, RSF-UNPROVEN-Q,
    RSF-CARDS-Q). A dry run (the default) reports the proven and formula-match rows and writes
    nothing but one audit row. A repair writes the started audit row first (a failed audit write
    stops it), then sets flag None and is_abnormal False on each row and deletes the saved cards
    and panels built from the false flag, in one profile transaction. It never touches a flag the
    snapshot shows the lab printed. Idempotent: a repaired row has no flag.
    """
    dry_run = body.dry_run if body is not None else True
    profile_id = session.profile_id
    candidates = await profile_db.execute(
        select(Observation).where(
            Observation.profile_id == profile_id,
            Observation.flag.in_(("L", "H")),
            Observation.is_abnormal.is_(True),
            Observation.value.isnot(None),
            Observation.ref_low.isnot(None),
            Observation.ref_high.isnot(None),
            Observation.original_value_json.isnot(None),
            Observation.ref_low > Observation.ref_high,
        ).order_by(Observation.id)
    )
    found: dict[str, list[Observation]] = {"proven": [], "formula_match": []}
    for obs in candidates.scalars().all():
        basis = stale_range_flag_basis(
            obs.original_value_json, obs.flag, obs.is_abnormal, obs.value, obs.ref_low, obs.ref_high
        )
        if basis is not None:
            found[basis].append(obs)
    proven, matched = found["proven"], found["formula_match"]
    counts = {"observation_count": len(proven), "match_count": len(matched)}
    audit = {"log_fn": log_profile_event, "event": "range_flag_repair",
             "profile_id": profile_id, "profile_name": session.profile_name}
    response = RepairRangeFlagsResponse(
        dry_run=dry_run, proven_count=len(proven), formula_match_count=len(matched),
        proven_ids=[o.id for o in proven], formula_match_ids=[o.id for o in matched],
    )

    if dry_run:
        details = {"reason": REPAIR_REASON, "trigger": "dry_run", **counts}
        await audit_and_commit(master_db, details=details, **audit)
        return response

    repair_details = {"reason": REPAIR_REASON, "trigger": "repair", **counts}
    await audit_intent(
        master_db, "started", details={
            **repair_details, "observation_ids": response.proven_ids + response.formula_match_ids,
        }, **audit,
    )
    for obs in (*proven, *matched):
        obs.flag, obs.is_abnormal = None, False
    response.cards_deleted, response.panels_deleted = await _delete_saved_cards(
        profile_db, profile_id, {o.id for o in (*proven, *matched)}
    )
    await profile_db.commit()

    for basis, rows in found.items():
        for obs in rows:
            await log_observation_event(
                db=master_db, event="range_flag_repair", profile_id=profile_id,
                observation_id=obs.id, analyte=obs.analyte_canonical,
                details={"changed_fields": ["flag", "is_abnormal"], "reason": REPAIR_REASON,
                         "decision": basis},
            )
    await master_db.commit()
    item_count = response.cards_deleted + response.panels_deleted
    await audit_intent(
        master_db, "completed", details={**repair_details, "item_count": item_count}, **audit
    )
    return response


def _own_bound(analyte_key: str, bound: Optional[float], unit: Optional[str]) -> Optional[float]:
    """One reference-range bound in the analyte's canonical unit, or None if it cannot convert."""
    if bound is None:
        return None
    converted = convert_to_canonical(analyte_key, bound, unit)
    return converted.canonical_value if converted is not None else None


@router.get("/trends/{analyte}", response_model=TrendResponse)
async def get_analyte_trend(
    analyte: str,
    session: RequireAuth,
    from_date: Optional[NaiveUtcDatetime] = Query(None, description="Start date"),
    to_date: Optional[NaiveUtcDatetime] = Query(None, description="End date"),
    profile_db: ProfileDbSession = None,
    master_db: AsyncSession = Depends(get_db),
):
    """
    Get trend data for a specific analyte.

    Phase 3: Queries per-profile encrypted database.
    Returns time-series data points with reference ranges
    and a human-readable summary for accessibility.
    """
    profile_id = session.profile_id

    # Build query
    query = select(Observation).where(
        and_(
            Observation.profile_id == profile_id,
            Observation.analyte_canonical == analyte.lower(),
            Observation.value.isnot(None),
        )
    )

    if from_date:
        query = query.where(Observation.collected_at >= from_date)
    if to_date:
        query = query.where(Observation.collected_at <= to_date)

    query = query.order_by(*Observation.oldest_first())

    result = await profile_db.execute(query)
    observations = result.scalars().all()

    if not observations:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No data found for analyte '{analyte}'"
        )

    analyte_key = analyte.lower()
    canonical_unit = canonical_unit_for(analyte_key)
    conversions = [
        (obs, convert_to_canonical(analyte_key, obs.value, obs.unit))
        for obs in observations
    ]
    distinct_units = {normalize_unit(o.unit) for o in observations if o.unit}
    any_convertible = any(conv is not None for _, conv in conversions)
    normalize_units = canonical_unit is not None and len(distinct_units) > 1 and any_convertible
    mixed_unnormalized = len(distinct_units) > 1 and not normalize_units

    data_points = []
    undated_count = 0
    ref_low = None
    ref_high = None
    unit = None
    excluded_count = 0
    excluded_dated_count = 0
    ref_source_both = None
    ref_low_source = None
    ref_high_source = None

    for obs, conv in conversions:
        emitted = True
        if normalize_units:
            if conv is None:
                excluded_count += 1
                if obs.collected_at:
                    excluded_dated_count += 1
                emitted = False
            else:
                point_value = conv.canonical_value
                point_unit = canonical_unit or ""
                original_value = conv.original_value if conv.converted else None
                original_unit = conv.original_unit if conv.converted else None
                unit = canonical_unit
        else:
            point_value = obs.value
            point_unit = obs.unit or ""
            original_value = None
            original_unit = None
            if obs.unit:
                unit = obs.unit

        if emitted:
            if obs.ref_low is not None and obs.ref_high is not None:
                ref_source_both = obs
            else:
                if obs.ref_low is not None:
                    ref_low_source = obs
                if obs.ref_high is not None:
                    ref_high_source = obs

            if obs.collected_at and obs.value is not None:
                point_ref_low, point_ref_high = obs.ref_low, obs.ref_high
                if normalize_units:
                    # Convert each bound in the row's own unit; one that does not convert
                    # is dropped, never shown in another unit.
                    point_ref_low = _own_bound(analyte_key, obs.ref_low, obs.unit)
                    point_ref_high = _own_bound(analyte_key, obs.ref_high, obs.unit)
                data_points.append(TrendPoint(
                    date=obs.collected_at.isoformat(),
                    value=point_value,
                    unit=point_unit,
                    is_abnormal=obs.is_abnormal or False,
                    flag=obs.flag,
                    doc_id=obs.doc_id,
                    extraction_confidence=obs.extraction_confidence,
                    original_value=original_value,
                    original_unit=original_unit,
                    user_verified=obs.user_verified is True,
                    flag_range_disagree=observation_range_status(
                        obs.flag, obs.value, obs.ref_low, obs.ref_high,
                        bool((obs.ref_range_text or "").strip()),
                    ) == "disagrees",
                    ref_low=point_ref_low,
                    ref_high=point_ref_high,
                ))
            elif obs.value is not None:
                # Has a value but no date — count it so the summary is accurate
                undated_count += 1

    def _resolve_ref_bound(value, source_obs):
        # Converts a single reference-range bound using its own source
        # observation's unit; falls back to the raw value if conversion
        # fails or normalization isn't active. Each bound is resolved
        # from its own source only — bounds are never mixed from
        # sources with incompatible units.
        if value is None or source_obs is None:
            return None
        if not normalize_units:
            return value
        result = convert_to_canonical(analyte_key, value, source_obs.unit)
        return result.canonical_value if result is not None else value

    if ref_source_both is not None:
        # A single observation supplies both bounds — prefer it over
        # combining bounds from different observations.
        ref_low = _resolve_ref_bound(ref_source_both.ref_low, ref_source_both)
        ref_high = _resolve_ref_bound(ref_source_both.ref_high, ref_source_both)
    elif ref_low_source is not None or ref_high_source is not None:
        # No single observation has both bounds; combine the latest
        # observation supplying each bound independently rather than
        # dropping one when they come from different observations.
        ref_low = _resolve_ref_bound(
            ref_low_source.ref_low if ref_low_source else None, ref_low_source
        )
        ref_high = _resolve_ref_bound(
            ref_high_source.ref_high if ref_high_source else None, ref_high_source
        )

    # Generate summary
    total_count = len(data_points) + undated_count
    suppress_delta = mixed_unnormalized or (canonical_unit is not None and not any_convertible)
    if len(data_points) >= 2 and not suppress_delta:
        first_val = data_points[0].value
        last_val = data_points[-1].value
        change = last_val - first_val
        change_pct = (change / first_val * 100) if first_val != 0 else 0

        if abs(change_pct) < 5:
            trend = "stable"
        elif change > 0:
            trend = f"increased by {abs(change_pct):.1f}%"
        else:
            trend = f"decreased by {abs(change_pct):.1f}%"

        summary = f"{analyte.upper()} has {trend} over {len(data_points)} dated measurements."
        if undated_count:
            summary += f" {undated_count} additional measurement(s) have no collection date and are not shown on the chart."
    elif len(data_points) >= 2 and suppress_delta:
        if mixed_unnormalized:
            summary = (
                f"{analyte.upper()} has {len(data_points)} dated measurements recorded in multiple units; "
                "change across units is not computed."
            )
        else:
            summary = (
                f"{analyte.upper()} has {len(data_points)} dated measurements recorded, "
                "but the unit is not recognized for this analyte; change across units is not computed."
            )
        if undated_count:
            summary += f" {undated_count} additional measurement(s) have no collection date and are not shown on the chart."
    elif len(data_points) == 1:
        summary = f"Single dated measurement of {analyte.upper()} recorded."
        if undated_count:
            summary += f" {undated_count} additional measurement(s) have no collection date."
    elif undated_count or excluded_count:
        # No dated, plottable points at all — return a response with empty
        # data_points but a helpful summary rather than 404, so the UI can
        # show the latest-values table. State the actual reason(s): a
        # measurement can be missing from the chart either because it has
        # no collection date, or because its unit couldn't be recognized
        # for this analyte (excluded_dated_count) — don't claim "no
        # collection date" for measurements excluded for the latter reason.
        reasons = []
        if undated_count:
            reasons.append("have no collection date")
        if excluded_dated_count:
            reasons.append("use a unit not recognized for this analyte")
        reason_text = " and ".join(reasons) if reasons else "cannot be plotted"
        summary = (
            f"{total_count + excluded_count} measurement(s) of {analyte.upper()} found, "
            f"but no trend line can be drawn: {reason_text}. "
            f"Use the analyte list to see the latest value."
        )
    else:
        summary = f"Single measurement of {analyte.upper()} recorded."

    if normalize_units:
        summary += f" Values normalized to {canonical_unit} for comparison across labs."

    if excluded_count > 0 and len(data_points) > 0:
        summary += f" {excluded_count} measurement(s) hidden — unit not recognized for this analyte."

    await audit_and_commit(
        master_db,
        log_observation_event,
        event="view",
        profile_id=profile_id,
        observation_id="all",
        analyte=analyte,
        details={"action": "trend", "count": len(data_points)},
    )

    return TrendResponse(
        analyte_canonical=analyte.lower(),
        analyte_display_name=analyte.upper(),
        unit=unit or "",
        ref_low=ref_low,
        ref_high=ref_high,
        data_points=data_points,
        excluded_count=excluded_count,
        summary=summary,
    )


@router.get("/panels/{panel_id}", response_model=PanelResponse)
async def get_panel(
    panel_id: str,
    session: RequireAuth,
    collection_date: Optional[NaiveUtcDatetime] = Query(None, description="Specific collection date"),
    profile_db: ProfileDbSession = None,
    master_db: AsyncSession = Depends(get_db),
):
    """
    Get lab panel data (CBC, CMP, lipids, etc.).

    When ``collection_date`` is omitted, returns the **most recent value per analyte
    across all documents** (not necessarily a single draw). For separate historical
    panels, use ``GET /observations/panels/{panel_id}/snapshots``.
    """
    profile_id = session.profile_id

    panel_def = PANEL_DEFINITIONS.get(panel_id.lower())
    if not panel_def:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown panel: {panel_id}"
        )

    # Query observations for panel analytes from per-profile database
    query = select(Observation).where(
        and_(
            Observation.profile_id == profile_id,
            Observation.analyte_canonical.in_(panel_def["analytes"]),
        )
    )

    if collection_date:
        # Filter by date (within same day)
        start = collection_date.replace(hour=0, minute=0, second=0)
        end = collection_date.replace(hour=23, minute=59, second=59)
        query = query.where(
            and_(
                Observation.collected_at >= start,
                Observation.collected_at <= end,
            )
        )
    else:
        # Get most recent for each analyte
        query = query.order_by(*Observation.newest_first())

    result = await profile_db.execute(query)
    observations = result.scalars().all()

    # If no collection_date specified, get only most recent per analyte
    if not collection_date:
        seen_analytes = set()
        filtered_obs = []
        for obs in observations:
            if obs.analyte_canonical not in seen_analytes:
                seen_analytes.add(obs.analyte_canonical)
                filtered_obs.append(obs)
        observations = filtered_obs

    obs_responses = [ObservationResponse.from_model(obs) for obs in observations]

    # Get collection date from observations
    coll_date = None
    if observations and observations[0].collected_at:
        coll_date = observations[0].collected_at.isoformat()

    await audit_and_commit(
        master_db,
        log_observation_event,
        event="view",
        profile_id=profile_id,
        observation_id="all",
        analyte=panel_def["name"],
        details={"action": "panel", "count": len(obs_responses)},
    )

    return PanelResponse(
        panel_id=panel_id.lower(),
        panel_name=panel_def["name"],
        observations=obs_responses,
        collection_date=coll_date,
    )
