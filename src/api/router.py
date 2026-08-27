"""Aggregate router for the new real-estate API. Mounted by ``main.create_app``."""
from __future__ import annotations

from fastapi import APIRouter

from api.routes import auth as auth_routes
from api.routes import health as health_routes
from core.config import get_settings

api_router = APIRouter(prefix=get_settings().API_PREFIX)
api_router.include_router(health_routes.router)
api_router.include_router(auth_routes.router)

# Phase 2+ routers are appended here as they land:
#   api_router.include_router(units_routes.router)
#   api_router.include_router(developer_routes.router)
#   api_router.include_router(chat_routes.router)
#   api_router.include_router(voice_routes.router)
