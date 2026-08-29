from __future__ import annotations

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict


class ORMModel(BaseModel):
    """Base for response models read from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class StrictModel(BaseModel):
    """Base for request bodies (security spec §16–17).

    ``extra="forbid"`` is the mass-assignment defence: a field the schema does
    not declare is refused rather than ignored. Ignoring is what lets a
    hopeful ``{"role": "platform_admin"}`` or ``{"developer_id": 7}`` ride along
    unnoticed if a service ever starts doing ``**payload``.

    Strings are stripped, so " " never sneaks past a ``min_length`` check.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def _validate_url(value: str | None) -> str | None:
    if value is None:
        return None
    from core.urls import UrlValidationError, validate_stored_url

    try:
        return validate_stored_url(value)
    except UrlValidationError as exc:
        raise ValueError(str(exc)) from None


# A link supplied by a client, stored, and later rendered by mobile/portal.
# Validated here so ``javascript:`` and ``data:`` never reach the database
# (§33, §42).
StoredUrl = Annotated[str, AfterValidator(_validate_url)]


class Page(BaseModel):
    total: int
    limit: int
    offset: int
