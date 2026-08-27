from __future__ import annotations

import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from core.enums import UserRole
from core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from models.db_schemes.user import User
from repositories.user_repository import UserRepository
from schemas.auth import RegisterRequest, TokenPair


class AuthError(Exception):
    """Raised for auth failures; the route maps this to 401/409."""

    def __init__(self, message: str, *, status_code: int = 401) -> None:
        super().__init__(message)
        self.status_code = status_code


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    async def register(self, data: RegisterRequest) -> User:
        email = data.email.lower().strip()
        if await self.users.email_exists(email):
            raise AuthError("email already registered", status_code=409)
        user = User(
            email=email,
            password_hash=hash_password(data.password),
            full_name=data.full_name,
            phone=data.phone,
            locale=data.locale,
            role=UserRole.USER,
        )
        await self.users.add(user)
        await self.session.commit()
        # Reload with memberships eagerly so response serialization does no lazy IO.
        return await self.users.get_with_memberships(user.id)  # type: ignore[return-value]

    async def authenticate(self, email: str, password: str) -> User:
        user = await self.users.get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            raise AuthError("invalid credentials")
        if not user.is_active:
            raise AuthError("account disabled", status_code=403)
        return user

    def issue_tokens(self, user: User) -> TokenPair:
        claims = {"role": user.role.value}
        return TokenPair(
            access_token=create_access_token(str(user.id), **claims),
            refresh_token=create_refresh_token(str(user.id)),
        )

    async def refresh(self, refresh_token: str) -> TokenPair:
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
        except jwt.PyJWTError as exc:
            raise AuthError("invalid refresh token") from exc
        user = await self.users.get(int(payload["sub"]))
        if user is None or not user.is_active:
            raise AuthError("user not found or disabled")
        return self.issue_tokens(user)
