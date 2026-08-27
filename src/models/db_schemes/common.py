"""Shared column helpers for ORM models."""
from __future__ import annotations

from enum import Enum as _PyEnum
from typing import Any

from sqlalchemy import Enum as SAEnum


def pg_enum(enum_cls: type[_PyEnum], name: str) -> SAEnum:
    """Postgres native ENUM that stores the member *value* (lowercase string)."""
    return SAEnum(
        enum_cls,
        name=name,
        native_enum=True,
        values_callable=lambda e: [m.value for m in e],
        validate_strings=True,
    )


# JSONB default factory that is safe to share (returns a fresh object each call)
def jsonb_dict() -> dict[str, Any]:
    return {}


def jsonb_list() -> list[Any]:
    return []
