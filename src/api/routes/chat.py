from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from api.dependencies.auth import DbSession, OptionalUser
from services.conversation.service import ConversationService

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None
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


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest, request: Request, session: DbSession, user: OptionalUser
) -> ChatResponse:
    svc = ConversationService(session, app=request.app)
    res = await svc.chat(
        message=body.message,
        session_id=body.session_id,
        user_id=user.id if user else None,
        language=body.language,
    )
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
