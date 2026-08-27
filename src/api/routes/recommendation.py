from __future__ import annotations

from fastapi import APIRouter

from api.dependencies.auth import DbSession
from schemas.recommendation import RecommendationRequest, RecommendationResponse
from services.recommendation.service import RecommendationService

router = APIRouter(tags=["recommendation"])


@router.post("/recommendations", response_model=RecommendationResponse)
async def recommendations(
    req: RecommendationRequest, session: DbSession
) -> RecommendationResponse:
    return await RecommendationService(session).recommend(req)
