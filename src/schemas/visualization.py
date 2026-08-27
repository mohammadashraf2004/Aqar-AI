from __future__ import annotations

from pydantic import BaseModel

from core.enums import ModelFormat, VisualizationStatus


class VisualizationLinks(BaseModel):
    floor_plan_url: str | None = None
    thumbnail_url: str | None = None
    virtual_tour_url: str | None = None


class VisualizationOut(BaseModel):
    unit_id: int
    has_3d: bool
    model_format: ModelFormat | None
    model_url: str | None  # presigned / public
    floor_plan_url: str | None
    thumbnail_url: str | None
    virtual_tour_url: str | None
    visualization_status: VisualizationStatus


class PresignRequest(BaseModel):
    filename: str
    content_type: str = "application/octet-stream"


class PresignResponse(BaseModel):
    upload_url: str
    object_key: str
    method: str = "PUT"
    expires_in: int
