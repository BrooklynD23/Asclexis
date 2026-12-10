"""Wearables feature flag, status route and gated router (WEAR-01).

Two routers share the /wearables prefix. `status_router` is ungated so the
frontend can ask whether the module is on. `router` carries the flag gate and
has no routes yet; later WEAR packages add theirs here. A router-level
dependency would also gate /status, which is why the two are separate.
"""

from fastapi import APIRouter, Depends, HTTPException, status

from core.auth import RequireAuth
from core.config import settings


def require_wearables_enabled() -> None:
    """404 with the framework's own body when the flag is off.

    Reads `settings` at call time, never a copy taken at import.
    """
    if not settings.wearables_enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not Found")


status_router = APIRouter()
router = APIRouter(dependencies=[Depends(require_wearables_enabled)])


@status_router.get("/status")
async def wearables_status(session: RequireAuth) -> dict[str, bool]:
    """Report whether the wearables module is enabled."""
    return {"enabled": settings.wearables_enabled}
