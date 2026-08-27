"""Current-user profile: preferences + viewing history (frontend spec §6, §28)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import ValidationError

from api.dependencies.auth import CurrentUser, DbSession
from repositories.lead_repository import ViewingRepository
from schemas.lead import ViewingOut
from schemas.preferences import UserPreferences

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/preferences", response_model=UserPreferences)
async def get_preferences(user: CurrentUser) -> UserPreferences:
    return UserPreferences(**(user.preferences or {}))


@router.put("/preferences", response_model=UserPreferences)
async def replace_preferences(
    body: UserPreferences, session: DbSession, user: CurrentUser
) -> UserPreferences:
    user.preferences = body.model_dump(mode="json", exclude_none=True)
    await session.commit()
    return UserPreferences(**user.preferences)


@router.patch("/preferences", response_model=UserPreferences)
async def merge_preferences(
    body: dict, session: DbSession, user: CurrentUser
) -> UserPreferences:
    merged = {**(user.preferences or {}), **{k: v for k, v in body.items() if v is not None}}
    try:
        validated = UserPreferences(**merged)  # reject unknown / bad shapes
    except ValidationError as exc:
        raise HTTPException(422, exc.errors()) from exc
    user.preferences = validated.model_dump(mode="json", exclude_none=True)
    await session.commit()
    return validated


@router.get("/viewings", response_model=list[ViewingOut])
async def my_viewings(session: DbSession, user: CurrentUser) -> list[ViewingOut]:
    rows = await ViewingRepository(session).for_user(user.id)
    return [ViewingOut.model_validate(v) for v in rows]
