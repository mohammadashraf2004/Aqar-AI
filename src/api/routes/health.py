from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from api.dependencies.auth import DbSession
from core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict:
    s = get_settings()
    return {"status": "ok", "app": s.APP_NAME, "version": s.APP_VERSION, "env": s.ENV}


@router.get("/readyz")
async def readyz(session: DbSession) -> dict:
    await session.execute(text("select 1"))
    return {"status": "ready", "db": "ok"}
