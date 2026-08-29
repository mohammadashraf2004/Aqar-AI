"""Auth dependencies (D8, hardened per security spec §8–15).

``get_current_user`` decodes the bearer token, checks it has not been revoked,
and loads the user with memberships. ``require_role`` / ``require_developer``
enforce access; developer users are scoped to their own ``developer_id``.

Three things this module refuses to do, all of them §1 and §13:

* trust any identifier in the request body or path as proof of ownership —
  ``current_developer_id`` resolves membership from the authenticated user and
  ignores what the client claims to be;
* accept a token whose ``token_version`` no longer matches the user's, so
  "log out everywhere" and password changes take effect immediately (§9);
* accept a token whose ``jti`` is on the revocation list (§9).
"""
from __future__ import annotations

from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Path, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import UserRole
from core.security import decode_token
from database.session import get_db
from models.db_schemes.user import User
from repositories.user_repository import UserRepository
from tools.context import Principal

_oauth2 = OAuth2PasswordBearer(tokenUrl=f"{get_settings().API_PREFIX}/auth/login", auto_error=True)

DbSession = Annotated[AsyncSession, Depends(get_db)]


class TokenRejectedError(Exception):
    """Internal signal — a structurally valid token that must not be honoured."""


async def _user_from_token(token: str, session: AsyncSession) -> User:
    """Decode, check revocation, load. Raises ``jwt.PyJWTError`` / ``TokenRejectedError``."""
    payload = decode_token(token, expected_type="access")

    jti = payload.get("jti")
    if jti and await _is_revoked(session, jti):
        raise TokenRejectedError("token revoked")

    user = await UserRepository(session).get_with_memberships(int(payload["sub"]))
    if user is None or not user.is_active:
        raise TokenRejectedError("inactive or unknown user")

    # Tokens minted before the last global invalidation no longer count (§9).
    if int(payload.get("tv", 0)) != int(user.token_version or 0):
        raise TokenRejectedError("token superseded")
    return user


async def _is_revoked(session: AsyncSession, jti: str) -> bool:
    from models.db_schemes.audit import RevokedToken

    stmt = select(RevokedToken.id).where(RevokedToken.jti == jti).limit(1)
    return (await session.execute(stmt)).first() is not None


async def get_current_user(
    token: Annotated[str, Depends(_oauth2)], session: DbSession, request: Request
) -> User:
    cred_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        return await _user_from_token(token, session)
    except (jwt.PyJWTError, TokenRejectedError, ValueError, KeyError) as exc:
        from core.audit import AUTH_TOKEN_REJECTED, log_security_event
        from core.ratelimit import client_ip

        log_security_event(
            AUTH_TOKEN_REJECTED,
            reason=type(exc).__name__,
            path=request.url.path,
            ip=client_ip(request),
        )
        raise cred_exc from None


CurrentUser = Annotated[User, Depends(get_current_user)]

_oauth2_optional = OAuth2PasswordBearer(
    tokenUrl=f"{get_settings().API_PREFIX}/auth/login", auto_error=False
)


async def get_current_user_optional(
    token: Annotated[str | None, Depends(_oauth2_optional)], session: DbSession
) -> User | None:
    """Anonymous-friendly variant.

    A bad token yields ``None`` rather than a 401 because these routes work
    without one at all — but note that "anonymous" is a *lower* privilege
    level, never a bypass: every downstream check treats ``None`` as the
    weakest principal.
    """
    if not token:
        return None
    try:
        return await _user_from_token(token, session)
    except (jwt.PyJWTError, TokenRejectedError, ValueError, KeyError):
        return None


OptionalUser = Annotated[User | None, Depends(get_current_user_optional)]


def principal_for(user: User | None) -> Principal:
    """Bridge from the ORM user to the identity the tool layer reasons about."""
    return Principal.from_user(user)


async def current_principal(user: OptionalUser) -> Principal:
    return Principal.from_user(user)


CurrentPrincipal = Annotated[Principal, Depends(current_principal)]


def require_role(*roles: UserRole):
    allowed = set(roles)

    async def _dep(user: CurrentUser) -> User:
        if user.role == UserRole.PLATFORM_ADMIN or user.role in allowed:
            return user
        _deny(user, "insufficient role")

    return _dep


async def require_platform_admin(user: CurrentUser) -> User:
    if user.role != UserRole.PLATFORM_ADMIN:
        _deny(user, "platform admin only")
    return user


async def current_developer_id(
    user: CurrentUser,
    developer_id: Annotated[int, Path()],
) -> int:
    """For /developer/{developer_id}/... routes: assert the caller may act for it.

    The path value is only ever used *after* it has been checked against the
    authenticated user's memberships, which is the whole of §13: the client
    proposes a tenant, the backend decides whether that is theirs.
    """
    if user.role == UserRole.PLATFORM_ADMIN:
        return developer_id
    member_dev_ids = {m.developer_id for m in user.memberships}
    if developer_id not in member_dev_ids:
        _deny(user, "not a member of this developer", developer_id=developer_id)
    return developer_id


async def current_developer_admin_id(
    user: CurrentUser,
    developer_id: Annotated[int, Path()],
) -> int:
    """Stricter variant for destructive tenant operations (§12, §24)."""
    if user.role == UserRole.PLATFORM_ADMIN:
        return developer_id
    roles = {m.developer_id: m.role for m in user.memberships}
    if roles.get(developer_id) != UserRole.DEVELOPER_ADMIN:
        _deny(user, "developer admin only", developer_id=developer_id)
    return developer_id


async def authorized_kb(
    kb_id: int,
    user: CurrentUser,
    session: DbSession,
):
    """Resolve a knowledge base the caller is entitled to query directly (§28).

    Direct knowledge-base access is a tenant operation: the owning developer's
    staff and platform admins, nobody else. End users reach the same documents
    through ``/chat``, where the retrieval scope restricts them to public ones.
    """
    from repositories.knowledge_base_repository import KnowledgeBaseRepository

    kb = await KnowledgeBaseRepository(session).get(kb_id)
    if kb is None:
        # Same shape as the denial below, so a probe cannot distinguish
        # "does not exist" from "not yours" (§14).
        raise HTTPException(status.HTTP_404_NOT_FOUND, "knowledge base not found")
    if user.role != UserRole.PLATFORM_ADMIN:
        member_dev_ids = {m.developer_id for m in user.memberships}
        if kb.developer_id is None or kb.developer_id not in member_dev_ids:
            _deny(user, "knowledge base not found", kb_id=kb_id, status_code=404)
    return kb


def _deny(user: User | None, detail: str, *, status_code: int = 403, **meta) -> None:
    from core.audit import PERMISSION_DENIED, log_security_event

    log_security_event(
        PERMISSION_DENIED,
        actor_id=getattr(user, "id", None),
        detail=detail,
        **meta,
    )
    raise HTTPException(status_code, detail)
