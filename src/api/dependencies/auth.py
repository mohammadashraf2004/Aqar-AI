"""Auth dependencies (D8).

``get_current_user`` decodes the bearer token and loads the user with
memberships. ``require_role`` / ``require_developer`` enforce access; developer
users are scoped to their own ``developer_id``.
"""
from __future__ import annotations

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Path, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import UserRole
from core.security import decode_token
from database.session import get_db
from models.db_schemes.user import User
from repositories.user_repository import UserRepository

_oauth2 = OAuth2PasswordBearer(tokenUrl=f"{get_settings().API_PREFIX}/auth/login", auto_error=True)

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    token: Annotated[str, Depends(_oauth2)], session: DbSession
) -> User:
    cred_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_token(token, expected_type="access")
    except jwt.PyJWTError:
        raise cred_exc from None
    user = await UserRepository(session).get_with_memberships(int(payload["sub"]))
    if user is None or not user.is_active:
        raise cred_exc
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

_oauth2_optional = OAuth2PasswordBearer(
    tokenUrl=f"{get_settings().API_PREFIX}/auth/login", auto_error=False
)


async def get_current_user_optional(
    token: Annotated[str | None, Depends(_oauth2_optional)], session: DbSession
) -> User | None:
    if not token:
        return None
    try:
        payload = decode_token(token, expected_type="access")
    except jwt.PyJWTError:
        return None
    return await UserRepository(session).get_with_memberships(int(payload["sub"]))


OptionalUser = Annotated[User | None, Depends(get_current_user_optional)]


def require_role(*roles: UserRole):
    allowed = set(roles)

    async def _dep(user: CurrentUser) -> User:
        if user.role == UserRole.PLATFORM_ADMIN or user.role in allowed:
            return user
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient role")

    return _dep


async def require_platform_admin(user: CurrentUser) -> User:
    if user.role != UserRole.PLATFORM_ADMIN:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "platform admin only")
    return user


async def current_developer_id(
    user: CurrentUser,
    developer_id: Annotated[int, Path()],
) -> int:
    """For /developer/{developer_id}/... routes: assert the caller may act for it."""
    if user.role == UserRole.PLATFORM_ADMIN:
        return developer_id
    member_dev_ids = {m.developer_id for m in user.memberships}
    if developer_id not in member_dev_ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not a member of this developer")
    return developer_id
