from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from api.dependencies.auth import CurrentUser, DbSession
from schemas.knowledge import (
    KnowledgeAnswer,
    KnowledgeAnswerRequest,
    KnowledgeRetrieval,
)
from services.knowledge.service import KnowledgeRetrievalService

router = APIRouter(prefix="/knowledge", tags=["knowledge"])


def _service(request: Request, session) -> KnowledgeRetrievalService:
    if not hasattr(request.app, "embedding_client") or not hasattr(request.app, "vectordb_client"):
        raise HTTPException(503, "knowledge subsystem not initialised")
    return KnowledgeRetrievalService.from_app(request.app, session)


@router.post("/{kb_id}/search", response_model=KnowledgeRetrieval)
async def search_knowledge(
    kb_id: int,
    body: KnowledgeAnswerRequest,
    request: Request,
    session: DbSession,
    _user: CurrentUser,
) -> KnowledgeRetrieval:
    return await _service(request, session).retrieve(
        kb_id, body.query, filters=body.filters, top_k=body.top_k
    )


@router.post("/{kb_id}/answer", response_model=KnowledgeAnswer)
async def answer_knowledge(
    kb_id: int,
    body: KnowledgeAnswerRequest,
    request: Request,
    session: DbSession,
    _user: CurrentUser,
) -> KnowledgeAnswer:
    return await _service(request, session).answer(
        kb_id, body.query, filters=body.filters, top_k=body.top_k
    )
