"""Conversational endpoint (security spec §22–23, §77, §80).

The most expensive route in the system and the one an attacker most wants to
drive, so it carries the AI rate-limit tier, a bounded message size, and a
session-ownership check. Context is never shared between callers: the
conversation row is keyed by ``session_id`` and only reachable by its owner.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from api.dependencies.auth import DbSession, OptionalUser
from core.config import get_settings
from core.ratelimit import rate_limit
from services.conversation.service import ConversationAccessError, ConversationService
from tools.context import Principal

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Ceiling mirrors AI_MAX_PROMPT_CHARS; the service re-checks it so the
    # limit holds for the voice channel too (§22).
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    language: str | None = Field(default=None, pattern="^(ar|en)$")


class ChatResponse(BaseModel):
    session_id: str
    response: str
    route: list[str]
    preferences: dict
    selected_units: list[int]
    citations: list[dict]
    property_result: dict | None = None
    investment_result: dict | None = None
    knowledge_result: dict | None = None
    lead_result: dict | None = None


@router.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(rate_limit("ai", "RATE_LIMIT_AI"))],
)
async def chat(
    body: ChatRequest, request: Request, session: DbSession, user: OptionalUser
) -> ChatResponse:
    svc = ConversationService(session, app=request.app)
    try:
        res = await svc.chat(
            message=body.message,
            session_id=body.session_id,
            user_id=user.id if user else None,
            language=body.language,
            principal=Principal.from_user(user),
        )
    except ConversationAccessError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    except ValueError as exc:  # prompt-size ceiling
        raise HTTPException(422, str(exc)[: get_settings().AI_MAX_PROMPT_CHARS]) from exc
    return ChatResponse(
        session_id=res.session_id,
        response=res.response,
        route=res.route,
        preferences=res.preferences,
        selected_units=res.selected_units,
        citations=res.citations,
        property_result=res.property_result,
        investment_result=res.investment_result,
        knowledge_result=res.knowledge_result,
        lead_result=res.lead_result,
    )
