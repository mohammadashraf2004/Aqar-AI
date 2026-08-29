from __future__ import annotations

from fastapi import APIRouter, Depends

from api.dependencies.auth import DbSession
from core.ratelimit import rate_limit
from schemas.recommendation import RecommendationRequest, RecommendationResponse
from services.recommendation.service import RecommendationService

router = APIRouter(
    tags=["recommendation"],
    dependencies=[Depends(rate_limit("search", "RATE_LIMIT_SEARCH"))],
)


@router.post("/recommendations", response_model=RecommendationResponse)
async def recommendations(
    req: RecommendationRequest, session: DbSession
) -> RecommendationResponse:
    return await RecommendationService(session).recommend(req)
