"""Health endpoints (security spec §105).

Two tiers, because a load balancer and an operator need different things:

* ``/healthz`` and ``/readyz`` are public and say only whether the process is
  up and whether it can reach its database. No version, no environment name, no
  hostname, no dependency detail — a public health endpoint that enumerates
  your stack is free reconnaissance.
* ``/internal/health`` carries the detail, behind platform-admin auth. Even
  there it reports *states*, never connection strings or credentials.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text

from api.dependencies.auth import DbSession, require_platform_admin
from core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict:
    """Liveness. Deliberately says nothing about the deployment."""
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(session: DbSession) -> dict:
    """Readiness. A failed database check surfaces as a 500 from the handler,
    which is all a load balancer needs to know."""
    await session.execute(text("select 1"))
    return {"status": "ready"}


@router.get("/internal/health", dependencies=[Depends(require_platform_admin)])
async def internal_health(session: DbSession) -> dict:
    """Operator view. Platform admins only, and still no secrets (§105)."""
    s = get_settings()
    checks: dict[str, str] = {}
    try:
        await session.execute(text("select 1"))
        checks["database"] = "ok"
    except Exception:  # noqa: BLE001
        checks["database"] = "unavailable"

    return {
        "status": "ok" if all(v == "ok" for v in checks.values()) else "degraded",
        "app": s.APP_NAME,
        "version": s.APP_VERSION,
        "env": s.ENV,
        "checks": checks,
        # Booleans only: whether a dependency is configured, never how.
        "configured": {
            "redis": s.REDIS_URL is not None,
            "object_storage": s.S3_ACCESS_KEY is not None,
            "voice": s.GEMINI_API_KEY is not None,
            "rate_limiting": s.RATE_LIMIT_ENABLED,
            "security_headers": s.SECURITY_HEADERS_ENABLED,
            "audit_log": s.AUDIT_ENABLED,
        },
        "production_issues": s.production_issues(),
    }
