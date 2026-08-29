from __future__ import annotations

from pydantic import BaseModel, Field

from core.enums import ModelFormat, VisualizationStatus
from schemas.common import StoredUrl, StrictModel


class VisualizationLinks(StrictModel):
    """Developer-supplied links stored against a unit.

    Validated at the schema boundary as well as in ``VisualizationService`` —
    a caller gets a clean 422 here, and the service check still stands for any
    other path into the same field (§33, §42).
    """

    floor_plan_url: StoredUrl | None = Field(default=None, max_length=2048)
    thumbnail_url: StoredUrl | None = Field(default=None, max_length=2048)
    virtual_tour_url: StoredUrl | None = Field(default=None, max_length=2048)


class VisualizationOut(BaseModel):
    unit_id: int
    has_3d: bool
    model_format: ModelFormat | None
    model_url: str | None  # presigned / public
    floor_plan_url: str | None
    thumbnail_url: str | None
    virtual_tour_url: str | None
    visualization_status: VisualizationStatus


class PresignRequest(StrictModel):
    filename: str = Field(max_length=255)
    content_type: str = Field(default="application/octet-stream", max_length=128)


class PresignResponse(BaseModel):
    upload_url: str
    object_key: str
    method: str = "PUT"
    expires_in: int
