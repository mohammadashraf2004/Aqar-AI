"""Aggregate router for the new real-estate API. Mounted by ``main.create_app``."""
from __future__ import annotations

from fastapi import APIRouter

from api.routes import admin as admin_routes
from api.routes import auth as auth_routes
from api.routes import catalog as catalog_routes
from api.routes import chat as chat_routes
from api.routes import developer as developer_routes
from api.routes import finance as finance_routes
from api.routes import health as health_routes
from api.routes import invitations as invitation_routes
from api.routes import knowledge as knowledge_routes
from api.routes import leads as leads_routes
from api.routes import me as me_routes
from api.routes import recommendation as recommendation_routes
from api.routes import search as search_routes
from api.routes import team as team_routes
from api.routes import voice as voice_routes
from core.config import get_settings

api_router = APIRouter(prefix=get_settings().API_PREFIX)
api_router.include_router(health_routes.router)
api_router.include_router(auth_routes.router)
api_router.include_router(admin_routes.router)
api_router.include_router(developer_routes.router)
api_router.include_router(team_routes.router)
api_router.include_router(invitation_routes.router)
api_router.include_router(search_routes.router)
api_router.include_router(finance_routes.router)
api_router.include_router(recommendation_routes.router)
api_router.include_router(knowledge_routes.router)
api_router.include_router(leads_routes.router)
api_router.include_router(me_routes.router)
api_router.include_router(chat_routes.router)
api_router.include_router(voice_routes.router)
api_router.include_router(catalog_routes.router)
