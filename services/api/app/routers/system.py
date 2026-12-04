"""Health, identity, module status and platform configuration endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
from aether_engines import ENGINE_REGISTRY
from aether_engines import __version__ as engines_version
from fastapi import APIRouter, Depends

from .. import jobs, supabase_rest
from ..config import Settings, get_settings
from ..security import CurrentUser, get_current_user, require_super_admin
from ..upstream import upstream

router = APIRouter(tags=["system"])
API_VERSION = "0.4.8"


@router.get("/health")
async def health():
    """Liveness probe. Unauthenticated; reveals no configuration."""
    return {"status": "ok", "service": "voyed-aether-api", "version": API_VERSION,
            "time": datetime.now(UTC).isoformat()}


@router.get("/v1/me")
async def me(user: CurrentUser = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "is_super_admin": user.is_super_admin,
            "memberships": user.memberships}


@router.get("/v1/system/modules")
async def modules(_: CurrentUser = Depends(get_current_user)):
    return {"engines_version": engines_version, "modules": [e.to_dict() for e in ENGINE_REGISTRY]}


@router.get("/v1/system/status")
async def status(_: CurrentUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    """Operational status visible to every signed-in user (no secrets)."""
    return {
        "api": {"status": "operational", "version": API_VERSION, "environment": settings.environment},
        "auth": {"status": "operational" if settings.auth_configured else "not_configured"},
        "upstream_sources": upstream.last_status,
        "jobs": jobs.WORKER.status(),
        "checked_at": datetime.now(UTC).isoformat(),
    }


@router.get("/v1/admin/diagnostics")
async def diagnostics(_: CurrentUser = Depends(require_super_admin), settings: Settings = Depends(get_settings)):
    """Super-admin configuration diagnostics. Reports presence, never values."""
    supabase = "not_configured"
    if settings.supabase_url:
        try:
            async with httpx.AsyncClient(timeout=5, transport=supabase_rest._transport) as c:
                r = await c.get(f"{settings.supabase_url.rstrip('/')}/auth/v1/health",
                                headers={"apikey": settings.supabase_anon_key.get_secret_value() if settings.supabase_anon_key else ""})
            supabase = "operational" if r.status_code == 200 else f"http_{r.status_code}"
        except httpx.HTTPError as exc:
            supabase = f"unreachable: {type(exc).__name__}"
    return {
        "configured": {
            "SUPABASE_URL": bool(settings.supabase_url), "SUPABASE_ANON_KEY": bool(settings.supabase_anon_key),
            "SUPABASE_SERVICE_ROLE_KEY": bool(settings.supabase_service_role_key),
            "SUPABASE_JWT_SECRET (legacy HS256)": bool(settings.supabase_jwt_secret),
        },
        "supabase_auth_health": supabase,
        "upstream_sources": upstream.last_status,
    }
