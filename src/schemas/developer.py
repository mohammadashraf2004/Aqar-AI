from __future__ import annotations

from pydantic import BaseModel, Field

from schemas.common import ORMModel


class DeveloperCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    slug: str | None = Field(default=None, max_length=255)
    description: str | None = None
    website: str | None = Field(default=None, max_length=512)
    logo_url: str | None = Field(default=None, max_length=512)
    contact_information: dict = Field(default_factory=dict)


class DeveloperUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = None
    website: str | None = Field(default=None, max_length=512)
    logo_url: str | None = Field(default=None, max_length=512)
    contact_information: dict | None = None


class DeveloperOut(ORMModel):
    id: int
    name: str
    slug: str | None
    description: str | None
    website: str | None
    logo_url: str | None
    contact_information: dict
    reputation_score: float | None
