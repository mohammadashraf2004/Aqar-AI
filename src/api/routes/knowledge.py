"""Direct knowledge-base access (security spec §28–29).

This is the tenant-facing retrieval surface: a developer's staff querying their
own knowledge base, and platform admins. It is **not** how end users reach
project information — they go through ``/chat``, where the retrieval scope
restricts them to public documents.

Two controls, both enforced here rather than downstream:

* ``authorized_kb`` resolves ``kb_id`` to a knowledge base the caller owns, and
  answers 404 (not 403) for someone else's, so the endpoint cannot be used to
  enumerate which knowledge bases exist (§14).
* the :class:`RetrievalScope` passed into the service comes from the
  authenticated user, so even an authorized caller sees only the visibility
  levels their role permits.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from api.dependencies.auth import CurrentUser, DbSession, authorized_kb
from core.ratelimit import rate_limit
from models.db_schemes.knowledge import KnowledgeBase
from schemas.knowledge import (
    KnowledgeAnswer,
    KnowledgeAnswerRequest,
    KnowledgeRetrieval,
    RetrievalScope,
)
from services.knowledge.service import KnowledgeRetrievalService
from tools.context import Principal

router = APIRouter(
    prefix="/knowledge",
    tags=["knowledge"],
    dependencies=[Depends(rate_limit("ai", "RATE_LIMIT_AI"))],
)

AuthorizedKB = Annotated[KnowledgeBase, Depends(authorized_kb)]


def _service(request: Request, session) -> KnowledgeRetrievalService:
    if not hasattr(request.app, "embedding_client") or not hasattr(request.app, "vectordb_client"):
        raise HTTPException(503, "knowledge subsystem not initialised")
    return KnowledgeRetrievalService.from_app(request.app, session)


@router.post("/{kb_id}/search", response_model=KnowledgeRetrieval)
async def search_knowledge(
    kb: AuthorizedKB,
    body: KnowledgeAnswerRequest,
    request: Request,
    session: DbSession,
    user: CurrentUser,
) -> KnowledgeRetrieval:
    return await _service(request, session).retrieve(
        kb.id,
        body.query,
        scope=RetrievalScope.for_principal(Principal.from_user(user)),
        filters=body.filters,
        top_k=body.top_k,
    )


@router.post("/{kb_id}/answer", response_model=KnowledgeAnswer)
async def answer_knowledge(
    kb: AuthorizedKB,
    body: KnowledgeAnswerRequest,
    request: Request,
    session: DbSession,
    user: CurrentUser,
) -> KnowledgeAnswer:
    return await _service(request, session).answer(
        kb.id,
        body.query,
        scope=RetrievalScope.for_principal(Principal.from_user(user)),
        filters=body.filters,
        top_k=body.top_k,
    )
