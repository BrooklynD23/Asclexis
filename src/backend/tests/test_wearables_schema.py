"""WEAR-02 schema: models, profile migration 020 and the synthetic reset (HC-WRB-207..211, 217).

Wearable data lives in its own tables, never in `observations` or `documents`.
"""

from __future__ import annotations

import asyncio
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

sys.path.insert(0, str(Path(__file__).parent.parent))

import models  # noqa: E402
from api.profiles import router as profiles_router  # noqa: E402
from core import migrations  # noqa: E402
from core.config import settings  # noqa: E402
from core.profile_database import ProfileDatabaseBase  # noqa: E402
from core.sqlcipher_driver import get_sqlcipher_module, is_sqlcipher_available  # noqa: E402
from models.wearable import (  # noqa: E402
    WearableDailyMetric,
    WearableImport,
    WearableMetricReview,
)
from tests.support.db import fk_profile_engine  # noqa: E402
from tests.support.migrations import PROFILE_HEAD  # noqa: E402
from tests.support.routes import route_client  # noqa: E402

WEARABLE_MODELS = (WearableImport, WearableDailyMetric, WearableMetricReview)
WEARABLE_TABLES = tuple(m.__tablename__ for m in WEARABLE_MODELS)
MIGRATION = "020_wearables"


def _import(profile_id: str = "profile-a", content_hash: str = "h" * 64, **over) -> WearableImport:
    fields = dict(
        profile_id=profile_id,
        source_vendor="apple",
        schema_version="wdm-1",
        content_hash=content_hash,
        filename="export.zip",
        records_read=10,
        records_skipped=1,
        days_covered=2,
        skipped_reasons_json='{"unsupported_type": 1}',
        first_local_date=date(2026, 7, 1),
        last_local_date=date(2026, 7, 2),
    )
    fields.update(over)
    return WearableImport(**fields)


def _metric(import_id: str, metric: str = "step_count", local_date: date = date(2026, 7, 1)):
    return WearableDailyMetric(
        profile_id="profile-a",
        import_id=import_id,
        source_vendor="apple",
        metric=metric,
        local_date=local_date,
        value=8000.0,
        unit="count",
        utc_offset_minutes=0,
        tz_changed=False,
        n_records=3,
        device_class="iphone",
        source_name="Phone",
        duplicate_sources=0,
    )


async def _engine_with_schema():
    engine = fk_profile_engine()
    async with engine.begin() as conn:
        await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
    return engine


async def _count(session: AsyncSession, model) -> int:
    return (await session.execute(select(func.count()).select_from(model))).scalar_one()


@pytest.mark.asyncio
async def test_hc_wrb_207_create_all_builds_the_tables_and_enforces_the_unique_keys():
    engine = await _engine_with_schema()
    try:
        assert set(WEARABLE_TABLES) <= set(ProfileDatabaseBase.metadata.tables)
        async with AsyncSession(engine, expire_on_commit=False) as session:
            first = _import()
            session.add(first)
            await session.flush()
            first_id = first.id  # a rollback expires `first`
            session.add(_metric(first_id))
            await session.commit()

            # Same (import, metric, day) twice is rejected.
            session.add(_metric(first_id, local_date=date(2026, 7, 1)))
            with pytest.raises(IntegrityError):
                await session.commit()
            await session.rollback()

            # Same (profile, hash) twice is rejected.
            session.add(_import(profile_id="profile-a"))
            with pytest.raises(IntegrityError):
                await session.commit()
            await session.rollback()

            # Same hash for another profile is fine; another metric or day is fine.
            session.add(_import(profile_id="profile-b"))
            session.add(_metric(first_id, metric="resting_heart_rate"))
            session.add(_metric(first_id, local_date=date(2026, 7, 2)))
            await session.commit()
            assert await _count(session, WearableImport) == 2
            assert await _count(session, WearableDailyMetric) == 3
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_hc_wrb_207_foreign_keys_are_enforced_and_cascade():
    engine = await _engine_with_schema()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            session.add(_metric("no-such-import"))
            with pytest.raises(IntegrityError):
                await session.commit()
            await session.rollback()

            parent = _import()
            session.add(parent)
            await session.flush()
            session.add(_metric(parent.id))
            session.add(WearableMetricReview(import_id=parent.id, metric="step_count"))
            await session.commit()
            review = (await session.execute(select(WearableMetricReview))).scalar_one()
            assert review.include_in_packet is False
            assert review.patient_reviewed_at is None

            await session.delete(parent)
            await session.commit()
            assert await _count(session, WearableDailyMetric) == 0
            assert await _count(session, WearableMetricReview) == 0
    finally:
        await engine.dispose()


@pytest.fixture
def migrated_vault(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "database_encryption_required", False)
    path = tmp_path / "vault.db"
    key = b"0" * 32
    migrations.run_profile_migration(path, key)
    config = migrations._get_alembic_config("profile")
    config.attributes["vault_path"] = path
    config.attributes["encryption_key"] = key
    return path, key, config


def _connect(path: Path, key: bytes):
    """Raw DBAPI connection the way the repo's migration tests open a vault."""
    if is_sqlcipher_available():
        conn = get_sqlcipher_module().connect(str(path))
        conn.execute(f"PRAGMA key = \"x'{migrations._key_to_hex(key)}'\"")
        return conn
    return sqlite3.connect(path)


def _tables(path: Path, key: bytes) -> set[str]:
    conn = _connect(path, key)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


def test_hc_wrb_208_migration_round_trips_on_a_real_vault(migrated_vault):
    path, key, config = migrated_vault
    down_revision = ScriptDirectory.from_config(config).get_revision(MIGRATION).down_revision
    assert isinstance(down_revision, str)

    assert set(WEARABLE_TABLES) <= _tables(path, key)
    assert migrations.get_profile_current_revision(path, key) == MIGRATION == PROFILE_HEAD

    command.downgrade(config, down_revision)
    assert not set(WEARABLE_TABLES) & _tables(path, key)
    assert migrations.get_profile_current_revision(path, key) == down_revision

    command.upgrade(config, "head")
    assert set(WEARABLE_TABLES) <= _tables(path, key)
    assert migrations.get_profile_current_revision(path, key) == MIGRATION


@pytest.mark.parametrize("model", WEARABLE_MODELS, ids=WEARABLE_TABLES)
def test_hc_wrb_209_migration_columns_match_the_model(migrated_vault, model):
    path, key, _config = migrated_vault
    conn = _connect(path, key)
    try:
        info = list(conn.execute(f"PRAGMA table_info({model.__tablename__})"))
    finally:
        conn.close()

    migrated = [r[1] for r in info]
    assert migrated, "table missing after upgrade"
    assert sorted(migrated) == sorted(model.__table__.columns.keys())
    # Nullability must agree too. SQLite reports notnull=0 for a non-INTEGER primary
    # key that was not declared NOT NULL, so a PK column is only required to match
    # when the migration did declare it NOT NULL; the model never allows a NULL PK.
    mismatched = []
    for _cid, name, _type, notnull, _default, pk in info:
        col = model.__table__.columns[name]
        if pk and not notnull:
            assert not col.nullable, f"{name}: model allows NULL in a primary key"
            continue
        if bool(notnull) != (not col.nullable):
            mismatched.append(name)
    assert not mismatched, f"{model.__tablename__}: nullability differs from the model: {mismatched}"


def test_hc_wrb_209_migration_declares_the_same_unique_keys_and_foreign_keys(migrated_vault):
    path, key, _config = migrated_vault
    conn = _connect(path, key)
    try:
        def unique_sets(table):
            out = set()
            for _seq, name, unique, *_ in conn.execute(f"PRAGMA index_list({table})"):
                if unique:
                    out.add(tuple(r[2] for r in conn.execute(f"PRAGMA index_info({name})")))
            return out

        def fks(table):
            return {
                (r[3], r[2], r[4], r[6]) for r in conn.execute(f"PRAGMA foreign_key_list({table})")
            }

        assert ("profile_id", "content_hash") in unique_sets("wearable_imports")
        assert ("import_id", "metric", "local_date") in unique_sets("wearable_daily_metrics")
        assert fks("wearable_daily_metrics") == {("import_id", "wearable_imports", "id", "CASCADE")}
        assert fks("wearable_metric_reviews") == {("import_id", "wearable_imports", "id", "CASCADE")}
        pk = [r[1] for r in sorted(conn.execute("PRAGMA table_info(wearable_metric_reviews)"), key=lambda r: r[5]) if r[5]]
        assert pk == ["import_id", "metric"]
    finally:
        conn.close()


def test_hc_wrb_210_synthetic_reset_clears_the_wearable_tables_through_http(tmp_path, monkeypatch):
    monkeypatch.setattr(type(settings), "app_data_path", property(lambda self: tmp_path))
    engine = fk_profile_engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def seed():
        async with engine.begin() as conn:
            await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
        async with factory() as session:
            parent = _import()
            session.add(parent)
            await session.flush()
            session.add(_metric(parent.id))
            session.add(_metric(parent.id, local_date=date(2026, 7, 2)))
            session.add(WearableMetricReview(import_id=parent.id, metric="step_count"))
            await session.commit()
            return [await _count(session, m) for m in WEARABLE_MODELS]

    async def counts():
        async with factory() as session:
            return [await _count(session, m) for m in WEARABLE_MODELS]

    try:
        assert asyncio.run(seed()) == [1, 2, 1]
        with route_client(
            profiles_router,
            "/profiles",
            profile_name="Playwright E2E x",
            profile_db=factory,
        ) as client:
            response = client.post("/profiles/test/reset")
        assert response.status_code == 204, response.text
        assert asyncio.run(counts()) == [0, 0, 0]
    finally:
        asyncio.run(engine.dispose())


def test_hc_wrb_211_models_are_exported_and_registered_for_create_all():
    for model in WEARABLE_MODELS:
        assert getattr(models, model.__name__) is model
        assert model.__name__ in models.__all__

    source = (Path(__file__).parent.parent / "core" / "profile_database.py").read_text(encoding="utf-8")
    start = source.index("async def _init_profile_schema_for_tests")
    region = source[start : source.index("async with engine.begin()", start)]
    assert "wearable," in region


def test_hc_wrb_217_profile_chain_has_a_single_head():
    config = migrations._get_alembic_config("profile")
    heads = ScriptDirectory.from_config(config).get_heads()

    assert heads == [MIGRATION], heads
