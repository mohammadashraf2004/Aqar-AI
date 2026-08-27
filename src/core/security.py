"""Password hashing + JWT encode/decode (D8).

Roles and FastAPI dependencies live in ``api/dependencies/auth.py``.
"""
from __future__ import annotations

import datetime as _dt
import uuid
from typing import Any, Literal

import jwt
from passlib.context import CryptContext

from core.config import get_settings

_settings = get_settings()
_pwd = CryptContext(
    schemes=["argon2", "bcrypt"],
    deprecated="auto",
    default=_settings.PASSWORD_HASH_SCHEME,
)

TokenType = Literal["access", "refresh"]


def hash_password(raw: str) -> str:
    return _pwd.hash(raw)


def verify_password(raw: str, hashed: str) -> bool:
    try:
        return _pwd.verify(raw, hashed)
    except ValueError:
        return False


def _create_token(sub: str, token_type: TokenType, expires_delta: _dt.timedelta, **claims: Any) -> str:
    now = _dt.datetime.now(_dt.timezone.utc)
    payload = {
        "sub": str(sub),
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
        "jti": uuid.uuid4().hex,
        **claims,
    }
    return jwt.encode(
        payload,
        _settings.JWT_SECRET.get_secret_value(),
        algorithm=_settings.JWT_ALGORITHM,
    )


def create_access_token(sub: str, **claims: Any) -> str:
    return _create_token(
        sub, "access", _dt.timedelta(minutes=_settings.ACCESS_TOKEN_EXPIRE_MINUTES), **claims
    )


def create_refresh_token(sub: str, **claims: Any) -> str:
    return _create_token(
        sub, "refresh", _dt.timedelta(days=_settings.REFRESH_TOKEN_EXPIRE_DAYS), **claims
    )


def decode_token(token: str, *, expected_type: TokenType | None = None) -> dict[str, Any]:
    """Raises ``jwt.PyJWTError`` on invalid/expired tokens."""
    payload = jwt.decode(
        token,
        _settings.JWT_SECRET.get_secret_value(),
        algorithms=[_settings.JWT_ALGORITHM],
    )
    if expected_type and payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"expected {expected_type} token")
    return payload
