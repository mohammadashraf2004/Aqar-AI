"""Password hashing, JWT encode/decode, TOTP, and reset tokens (D8 + security spec §8–11).

Roles and FastAPI dependencies live in ``api/dependencies/auth.py``.

Design notes worth keeping in view:

* Passwords are hashed with **argon2id** (§8). ``bcrypt`` stays configured only
  so pre-existing hashes still verify; ``deprecated="auto"`` re-hashes them on
  next login.
* Every token carries ``jti`` (so it can be revoked individually) and ``tv``,
  the user's ``token_version`` at mint time (so every token for a user can be
  invalidated at once, without a table scan) — §9.
* TOTP is implemented against RFC 6238 with ``hmac``/``hashlib`` from the
  standard library rather than a new dependency. This is not custom
  cryptography in the §55 sense — the primitives are the stdlib's, only the
  (short, fully specified) RFC framing is here.
"""
from __future__ import annotations

import base64
import datetime as _dt
import hashlib
import hmac
import secrets
import struct
import time
import uuid
from typing import Any, Literal
from urllib.parse import quote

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


def needs_rehash(hashed: str) -> bool:
    """True when a stored hash uses a superseded scheme or cost (§8)."""
    try:
        return _pwd.needs_update(hashed)
    except ValueError:
        return True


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


def create_access_token(sub: str, *, token_version: int = 0, **claims: Any) -> str:
    return _create_token(
        sub,
        "access",
        _dt.timedelta(minutes=_settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        tv=int(token_version),
        **claims,
    )


def create_refresh_token(sub: str, *, token_version: int = 0, **claims: Any) -> str:
    return _create_token(
        sub,
        "refresh",
        _dt.timedelta(days=_settings.REFRESH_TOKEN_EXPIRE_DAYS),
        tv=int(token_version),
        **claims,
    )


def decode_token(token: str, *, expected_type: TokenType | None = None) -> dict[str, Any]:
    """Raises ``jwt.PyJWTError`` on invalid/expired tokens.

    The algorithm is pinned to the configured one: passing a list containing
    ``none`` — or letting the token's own header choose — is the classic JWT
    forgery route.
    """
    payload = jwt.decode(
        token,
        _settings.JWT_SECRET.get_secret_value(),
        algorithms=[_settings.JWT_ALGORITHM],
    )
    if expected_type and payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"expected {expected_type} token")
    return payload


def token_expiry(payload: dict[str, Any]) -> _dt.datetime:
    """UTC expiry of a decoded token, for sizing a revocation row's lifetime."""
    exp = payload.get("exp")
    if exp is None:
        return _dt.datetime.now(_dt.timezone.utc)
    return _dt.datetime.fromtimestamp(int(exp), tz=_dt.timezone.utc)


# ── one-time secrets (password reset) ─────────────────────────────
def generate_reset_token() -> tuple[str, str]:
    """Return ``(token, token_hash)``.

    Only the hash is stored, so a database read cannot be replayed into an
    account takeover (§8). The token itself is the only copy and goes straight
    to the delivery channel.
    """
    token = secrets.token_urlsafe(32)
    return token, hash_reset_token(token)


def hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a or "", b or "")


# ── TOTP (RFC 6238) ───────────────────────────────────────────────
TOTP_PERIOD = 30
TOTP_DIGITS = 6
TOTP_DRIFT_STEPS = 1  # accept the neighbouring windows for clock skew


def generate_totp_secret() -> str:
    """160-bit base32 secret, the size RFC 4226 recommends for HMAC-SHA1."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def totp_code(secret: str, *, at: int | None = None, step: int = 0) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    counter = int((at if at is not None else time.time()) // TOTP_PERIOD) + step
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return str(code % (10**TOTP_DIGITS)).zfill(TOTP_DIGITS)


def verify_totp(secret: str, code: str, *, at: int | None = None) -> bool:
    """Constant-time comparison across the accepted drift window."""
    candidate = (code or "").strip().replace(" ", "")
    if not secret or not candidate.isdigit() or len(candidate) != TOTP_DIGITS:
        return False
    return any(
        hmac.compare_digest(totp_code(secret, at=at, step=s), candidate)
        for s in range(-TOTP_DRIFT_STEPS, TOTP_DRIFT_STEPS + 1)
    )


def totp_provisioning_uri(secret: str, *, account: str) -> str:
    """``otpauth://`` URI for an authenticator app."""
    issuer = get_settings().MFA_ISSUER
    label = quote(f"{issuer}:{account}", safe="")
    return (
        f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer, safe='')}"
        f"&algorithm=SHA1&digits={TOTP_DIGITS}&period={TOTP_PERIOD}"
    )
