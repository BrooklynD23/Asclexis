"""Wearable summaries stored in each encrypted profile database (WEAR-02).

Daily values live in their own tables, never in ``observations`` or
``documents``, so no existing reader can reach them. Rows are immutable per
import; ``wearable_metric_reviews`` is the patient's per-metric review and
"reviewed" never means "verified".
"""

import uuid
from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from core.profile_database import ProfileDatabaseBase
from core.time import utcnow


def _uuid() -> str:
    return str(uuid.uuid4())


class WearableImport(ProfileDatabaseBase):
    __tablename__ = "wearable_imports"
    __table_args__ = (
        UniqueConstraint("profile_id", "content_hash", name="uq_wearable_import_hash"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    source_vendor: Mapped[str] = mapped_column(String(20), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(8), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    imported_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    records_read: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    days_covered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped_reasons_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    first_local_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    last_local_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class WearableDailyMetric(ProfileDatabaseBase):
    __tablename__ = "wearable_daily_metrics"
    __table_args__ = (
        UniqueConstraint("import_id", "metric", "local_date", name="uq_wearable_metric_day"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    import_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("wearable_imports.id", ondelete="CASCADE"), nullable=False
    )
    source_vendor: Mapped[str] = mapped_column(String(20), nullable=False)
    metric: Mapped[str] = mapped_column(String(40), nullable=False)
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(16), nullable=False)
    utc_offset_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    tz_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    n_records: Mapped[int] = mapped_column(Integer, nullable=False)
    device_class: Mapped[str] = mapped_column(String(20), nullable=False)
    source_name: Mapped[str] = mapped_column(String(255), nullable=False)
    duplicate_sources: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


class WearableMetricReview(ProfileDatabaseBase):
    __tablename__ = "wearable_metric_reviews"

    import_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("wearable_imports.id", ondelete="CASCADE"),
        primary_key=True,
    )
    metric: Mapped[str] = mapped_column(String(40), primary_key=True)
    patient_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    include_in_packet: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
