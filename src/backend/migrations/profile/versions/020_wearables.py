"""Add wearable summary tables (WEAR-02).

Three empty tables for daily wearable values: ``wearable_imports`` (one row per
uploaded file, unique per profile and content hash), ``wearable_daily_metrics``
(one daily value per import, metric and day) and ``wearable_metric_reviews``
(the patient's per-metric review). They sit apart from ``observations`` and
``documents`` on purpose. Both child tables cascade from the import.

``downgrade()`` drops the three tables (children first) and the rows in them.

Revision ID: 020_wearables
Revises: 019_export_artifacts
Create Date: 2026-12-08
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "020_wearables"
down_revision: Union[str, None] = "019_export_artifacts"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "wearable_imports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("profile_id", sa.String(36), nullable=False),
        sa.Column("source_vendor", sa.String(20), nullable=False),
        sa.Column("schema_version", sa.String(8), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("imported_at", sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("records_read", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_skipped", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("days_covered", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_reasons_json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("first_local_date", sa.Date(), nullable=True),
        sa.Column("last_local_date", sa.Date(), nullable=True),
        sa.UniqueConstraint("profile_id", "content_hash", name="uq_wearable_import_hash"),
    )
    op.create_index("ix_wearable_imports_profile_id", "wearable_imports", ["profile_id"])

    op.create_table(
        "wearable_daily_metrics",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("profile_id", sa.String(36), nullable=False),
        sa.Column(
            "import_id", sa.String(36),
            sa.ForeignKey("wearable_imports.id", ondelete="CASCADE"), nullable=False,
        ),
        sa.Column("source_vendor", sa.String(20), nullable=False),
        sa.Column("metric", sa.String(40), nullable=False),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(16), nullable=False),
        sa.Column("utc_offset_minutes", sa.Integer(), nullable=False),
        sa.Column("tz_changed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("n_records", sa.Integer(), nullable=False),
        sa.Column("device_class", sa.String(20), nullable=False),
        sa.Column("source_name", sa.String(255), nullable=False),
        sa.Column("duplicate_sources", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.current_timestamp()),
        sa.UniqueConstraint("import_id", "metric", "local_date", name="uq_wearable_metric_day"),
    )
    op.create_index("ix_wearable_daily_metrics_profile_id", "wearable_daily_metrics", ["profile_id"])

    op.create_table(
        "wearable_metric_reviews",
        sa.Column(
            "import_id", sa.String(36),
            sa.ForeignKey("wearable_imports.id", ondelete="CASCADE"), primary_key=True,
        ),
        sa.Column("metric", sa.String(40), primary_key=True),
        sa.Column("patient_reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("include_in_packet", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_table("wearable_metric_reviews")
    op.drop_index("ix_wearable_daily_metrics_profile_id", table_name="wearable_daily_metrics")
    op.drop_table("wearable_daily_metrics")
    op.drop_index("ix_wearable_imports_profile_id", table_name="wearable_imports")
    op.drop_table("wearable_imports")
