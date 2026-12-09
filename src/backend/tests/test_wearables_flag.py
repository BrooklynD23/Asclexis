"""WEAR-01: wearables feature flag, status route and gated router skeleton.

HC-WRB-101..111. Plan: docs/plans/2026-10-13-wearables-01-flag-router.md.

Route tests go through HTTP. The bare-router tests use `route_client`, which
cannot see a missing mount in `api/__init__.py`; HC-WRB-107/108/111 therefore
use `TestClient(main.app)` (no `with`, so no lifespan runs) and check that no
file appears under `settings.app_data_path`.
"""

from __future__ import annotations

import ast
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient

import core.config
from api import documents as documents_api
from api.documents import router as documents_router
from core.auth import Session, get_profile_db_session, require_auth
from tests.support.routes import route_client

API_INIT = Path(__file__).resolve().parents[1] / "api" / "__init__.py"


def _set_flag(monkeypatch, value: bool) -> None:
    monkeypatch.setattr(core.config.settings, "wearables_enabled", value)


def _wearables():
    """Import lazily so a missing module is a per-test failure, not a collection error."""
    from api import wearables

    return wearables


def _snapshot(path: Path) -> set[str]:
    if not path.exists():
        return set()
    return {str(p) for p in path.rglob("*")}


async def _override_auth() -> Session:
    return Session(
        profile_id="profile-a",
        profile_name="T",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        token_jti="jti-test",
    )


# ---------------------------------------------------------------- settings


def test_hc_wrb_101_flag_defaults_to_false(monkeypatch):
    monkeypatch.delenv("WEARABLES_ENABLED", raising=False)
    monkeypatch.delenv("wearables_enabled", raising=False)
    assert core.config.Settings(_env_file=None).wearables_enabled is False


def test_hc_wrb_102_env_var_turns_flag_on(monkeypatch):
    monkeypatch.setenv("WEARABLES_ENABLED", "true")
    assert core.config.Settings(_env_file=None).wearables_enabled is True


# ------------------------------------------------- bare-router route tests


@pytest.mark.parametrize("flag", [False, True], ids=["off_103", "on_104"])
def test_hc_wrb_103_104_status_reports_flag(monkeypatch, flag):
    _set_flag(monkeypatch, flag)
    with route_client(_wearables().status_router, "/wearables") as client:
        resp = client.get("/wearables/status")
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"enabled": flag}


def test_hc_wrb_105_gated_router_dependency_returns_404_when_off(monkeypatch):
    """Probe app reuses the real router's dependency list, so deleting the
    dependency from `router` turns the flag-off 404 into a 200."""
    wearables = _wearables()
    probe = APIRouter(dependencies=wearables.router.dependencies)

    @probe.get("/probe")
    async def _probe() -> dict[str, bool]:
        return {"ok": True}

    app = FastAPI()
    app.include_router(probe, prefix="/wearables")
    client = TestClient(app)

    _set_flag(monkeypatch, False)
    off = client.get("/wearables/probe")
    assert off.status_code == 404
    assert off.json() == {"detail": "Not Found"}

    _set_flag(monkeypatch, True)
    on = client.get("/wearables/probe")
    assert on.status_code == 200, on.text


def test_hc_wrb_106_only_gated_router_carries_the_dependency():
    wearables = _wearables()
    assert any(
        d.dependency is wearables.require_wearables_enabled
        for d in wearables.router.dependencies
    )
    assert not wearables.status_router.dependencies


# ------------------------------------------------ real-app (main.app) tests


@pytest.mark.parametrize("flag", [False, True], ids=["off", "on"])
def test_hc_wrb_107_status_mounted_at_real_prefix(monkeypatch, flag):
    import main

    _set_flag(monkeypatch, flag)
    data_dir = Path(core.config.settings.app_data_path)
    before = _snapshot(data_dir)
    main.app.dependency_overrides[require_auth] = _override_auth
    try:
        resp = TestClient(main.app).get("/api/v1/wearables/status")
    finally:
        main.app.dependency_overrides.clear()
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"enabled": flag}
    assert _snapshot(data_dir) == before


def test_hc_wrb_108_status_requires_auth_on_real_app(monkeypatch):
    import main

    _set_flag(monkeypatch, True)
    data_dir = Path(core.config.settings.app_data_path)
    before = _snapshot(data_dir)
    main.app.dependency_overrides.clear()
    try:
        resp = TestClient(main.app).get("/api/v1/wearables/status")
    finally:
        main.app.dependency_overrides.clear()
    assert resp.status_code == 401, resp.text
    assert _snapshot(data_dir) == before


def test_hc_wrb_109_both_routers_are_mounted_in_api_init():
    """Weak source-text guard: no HTTP call can see the empty gated router's
    mount yet. It checks the include_router calls exist, not that they work."""
    tree = ast.parse(API_INIT.read_text(encoding="utf-8"))
    mounted = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "include_router"
            and any(
                kw.arg == "prefix"
                and isinstance(kw.value, ast.Constant)
                and kw.value.value == "/wearables"
                for kw in node.keywords
            )
        ):
            first = node.args[0]
            mounted.append(first.id if isinstance(first, ast.Name) else None)
    assert sorted(m or "" for m in mounted) == [
        "wearables_router",
        "wearables_status_router",
    ]


# -------------------------------------------------- documents characterization


def test_hc_wrb_110_zip_import_still_rejected(monkeypatch, tmp_path):
    """Characterization: passes before WEAR-01 by design. Pins that WEAR-01 did
    not widen `supported_doc_types` (a wearable export.zip is not a document)."""
    monkeypatch.setattr(
        type(documents_api.settings), "app_data_path", property(lambda self: tmp_path)
    )
    monkeypatch.setattr(documents_api, "get_profile_encryption_key", lambda _pid: b"x" * 32)

    with route_client(documents_router, "/documents") as client:

        async def _override_profile_db():
            return None

        client.app.dependency_overrides[get_profile_db_session] = _override_profile_db
        resp = client.post(
            "/documents/import",
            files={"file": ("export.zip", io.BytesIO(b"PK\x03\x04"), "application/zip")},
        )
    assert resp.status_code == 400, resp.text
    assert "Unsupported file type" in resp.json()["detail"]


# ------------------------------------------------------------- M1 exit check


def test_hc_wrb_111_unrouted_wearables_path_is_404_when_off(monkeypatch):
    """LIMIT: with the flag off, `/api/v1/wearables/imports` answers the same
    404 {"detail": "Not Found"} whether the gate fired or the path is simply
    unmounted. Today the gated router has no routes, so this test cannot tell
    the two apart. It only pins the flag-off response shape. Real gate coverage
    on `main.app` arrives when WEAR-06 adds a gated route (plan section 11)."""
    import main

    _set_flag(monkeypatch, False)
    main.app.dependency_overrides[require_auth] = _override_auth
    try:
        resp = TestClient(main.app).get("/api/v1/wearables/imports")
    finally:
        main.app.dependency_overrides.clear()
    assert resp.status_code == 404
    assert resp.json() == {"detail": "Not Found"}
