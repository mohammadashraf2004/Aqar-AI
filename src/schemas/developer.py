from __future__ import annotations

from pydantic import Field

from schemas.common import ORMModel, StoredUrl, StrictModel


class DeveloperCreate(StrictModel):
    name: str = Field(min_length=2, max_length=255)
    # Slug is used in URLs; keep it to a safe charset rather than trusting
    # whatever an admin pastes.
    slug: str | None = Field(default=None, max_length=255, pattern=r"^[a-z0-9][a-z0-9\-]*$")
    description: str | None = Field(default=None, max_length=4000)
    website: StoredUrl | None = Field(default=None, max_length=512)
    logo_url: StoredUrl | None = Field(default=None, max_length=512)
    contact_information: dict = Field(default_factory=dict)


class DeveloperUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    website: StoredUrl | None = Field(default=None, max_length=512)
    logo_url: StoredUrl | None = Field(default=None, max_length=512)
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
