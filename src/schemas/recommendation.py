from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from schemas.common import StrictModel
from schemas.preferences import UserPreferences
from schemas.search import ProjectSummary, UnitOut, UnitSearchRequest


class RecommendationRequest(StrictModel):
    preferences: UserPreferences
    unit_ids: list[int] | None = Field(default=None, description="explicit candidate set")
    search: UnitSearchRequest | None = Field(
        default=None, description="derive candidates from a search instead"
    )
    limit: int = Field(default=10, ge=1, le=50)

    @model_validator(mode="after")
    def _need_candidates(self):
        if not self.unit_ids and self.search is None:
            # default: search using the preferences
            self.search = UnitSearchRequest()
        return self


class UnitRecommendation(BaseModel):
    unit: UnitOut
    project: ProjectSummary
    score: float  # 0..1
    confidence: float  # 0..1
    reasons: list[str]
    matched_preferences: list[str]
    mismatched_preferences: list[str]
    breakdown: dict[str, float]
    availability_label: str


class RecommendationResponse(BaseModel):
    total_considered: int
    weights: dict[str, float]
    items: list[UnitRecommendation]
