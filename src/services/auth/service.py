"""Authentication service (security spec §8–11).

Everything credential-shaped happens here so the routes stay thin and no
verification path can be accidentally skipped:

* **Registration / login** with argon2id hashing, plus an opportunistic re-hash
  when a stored hash falls behind the configured scheme (§8).
* **Brute force** — failures are counted per identifier *and* per IP and answered
  with a progressive delay. The account is never disabled, because that turns a
  known email address into a denial-of-service button (§10).
* **MFA** — TOTP enrolment and verification, aimed at ``DEVELOPER_ADMIN`` and
  ``PLATFORM_ADMIN`` (§11).
* **Sessions** — refresh rotation with the old jti revoked on use, logout that
  actually invalidates, and a ``token_version`` bump for "everywhere" (§9).
* **Password reset** — single-use, time-boxed, only the hash stored (§8).

Two responses are deliberately uninformative. Login failure never says whether
the email exists; password reset always reports success. Both would otherwise
be account-enumeration oracles (§26 in spirit, §59 in practice).
"""
from __future__ import annotations

import datetime as _dt

import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import UserRole
from core.security import (
    constant_time_equals,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_reset_token,
    generate_totp_secret,
    hash_password,
    hash_reset_token,
    needs_rehash,
    token_expiry,
    totp_provisioning_uri,
    verify_password,
    verify_totp,
)
from models.db_schemes.audit import RevokedToken
from models.db_schemes.user import User
from repositories.user_repository import UserRepository
from schemas.auth import RegisterRequest, TokenPair


class AuthError(Exception):
    """Raised for auth failures; the route maps this to 401/403/409/429."""

    def __init__(self, message: str, *, status_code: int = 401, **extra) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.extra = extra


class MFARequiredError(AuthError):
    """Credentials were correct but a second factor is outstanding (§11)."""

    def __init__(self) -> None:
        super().__init__("mfa code required", status_code=401, mfa_required=True)


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)

    # ── registration ────────────────────────────────────────────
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
            role=UserRole.USER,  # never client-assignable (§17)
        )
        await self.users.add(user)
        await self.session.commit()
        # Reload with memberships eagerly so response serialization does no lazy IO.
        return await self.users.get_with_memberships(user.id)  # type: ignore[return-value]

    # ── login ───────────────────────────────────────────────────
    async def authenticate(
        self, email: str, password: str, *, mfa_code: str | None = None, ip: str = "unknown"
    ) -> User:
        from core.ratelimit import LoginGuard

        await LoginGuard.check(email, ip)

        user = await self.users.get_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            await LoginGuard.record_failure(email, ip)
            # Identical message and status for "no such user" and "wrong
            # password" — anything else enumerates accounts.
            raise AuthError("invalid credentials")
        if not user.is_active:
            await LoginGuard.record_failure(email, ip)
            raise AuthError("account disabled", status_code=403)

        if user.mfa_enabled:
            if not mfa_code:
                raise MFARequiredError()
            if not verify_totp(user.mfa_secret or "", mfa_code):
                await LoginGuard.record_failure(email, ip)
                raise AuthError("invalid mfa code")
        elif self._mfa_is_mandatory(user):
            raise AuthError(
                "this account must enrol in multi-factor authentication before signing in",
                status_code=403,
                mfa_enrolment_required=True,
            )

        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)
            await self.session.commit()

        await LoginGuard.record_success(email, ip)
        return await self.users.get_with_memberships(user.id) or user

    @staticmethod
    def _mfa_is_mandatory(user: User) -> bool:
        """§11: privileged accounts may be required to hold a second factor."""
        if not get_settings().MFA_REQUIRED_FOR_ADMINS:
            return False
        privileged = {UserRole.PLATFORM_ADMIN, UserRole.DEVELOPER_ADMIN}
        roles = {user.role} | {m.role for m in (user.memberships or [])}
        return bool(roles & privileged)

    # ── tokens ──────────────────────────────────────────────────
    def issue_tokens(self, user: User) -> TokenPair:
        tv = int(user.token_version or 0)
        claims = {"role": user.role.value}
        return TokenPair(
            access_token=create_access_token(str(user.id), token_version=tv, **claims),
            refresh_token=create_refresh_token(str(user.id), token_version=tv),
        )

    async def refresh(self, refresh_token: str) -> TokenPair:
        """Rotate: the presented refresh token is revoked as it is exchanged (§9).

        Reuse of an already-rotated token is therefore rejected, which is what
        makes a stolen refresh token detectable rather than indefinitely useful.
        """
        try:
            payload = decode_token(refresh_token, expected_type="refresh")
        except jwt.PyJWTError as exc:
            raise AuthError("invalid refresh token") from exc

        jti = payload.get("jti")
        if jti and await self._is_revoked(jti):
            raise AuthError("refresh token has already been used")

        user = await self.users.get_with_memberships(int(payload["sub"]))
        if user is None or not user.is_active:
            raise AuthError("user not found or disabled")
        if int(payload.get("tv", 0)) != int(user.token_version or 0):
            raise AuthError("refresh token superseded")

        if jti:
            await self._revoke(jti, user.id, "rotated", token_expiry(payload))
        tokens = self.issue_tokens(user)
        await self.session.commit()
        return tokens

    async def logout(self, *, user: User, access_jti: str | None, refresh_token: str | None) -> None:
        """Invalidate this session's tokens (§9)."""
        now = _dt.datetime.now(_dt.timezone.utc)
        if access_jti:
            await self._revoke(
                access_jti,
                user.id,
                "logout",
                now + _dt.timedelta(minutes=get_settings().ACCESS_TOKEN_EXPIRE_MINUTES),
            )
        if refresh_token:
            try:
                payload = decode_token(refresh_token, expected_type="refresh")
            except jwt.PyJWTError:
                payload = None
            if payload and payload.get("jti") and str(payload.get("sub")) == str(user.id):
                await self._revoke(payload["jti"], user.id, "logout", token_expiry(payload))
        await self.session.commit()

    async def logout_everywhere(self, user: User) -> None:
        """Invalidate every token ever issued to this user (§9)."""
        user.token_version = int(user.token_version or 0) + 1
        await self.session.commit()

    # ── MFA (§11) ───────────────────────────────────────────────
    async def begin_mfa_enrolment(self, user: User) -> dict:
        """Generate a secret and return its provisioning URI.

        The secret is stored but ``mfa_enabled`` stays false until a code is
        verified, so a half-finished enrolment cannot lock anyone out.
        """
        secret = generate_totp_secret()
        user.mfa_secret = secret
        user.mfa_enabled = False
        await self.session.commit()
        return {
            "secret": secret,
            "provisioning_uri": totp_provisioning_uri(secret, account=user.email),
            "digits": 6,
            "period": 30,
        }

    async def activate_mfa(self, user: User, code: str) -> None:
        if not user.mfa_secret:
            raise AuthError("start mfa enrolment first", status_code=409)
        if not verify_totp(user.mfa_secret, code):
            raise AuthError("invalid mfa code")
        user.mfa_enabled = True
        await self.session.commit()

    async def disable_mfa(self, user: User, code: str) -> None:
        """Disabling requires a current code — otherwise a stolen access token
        would be enough to strip the second factor off an account."""
        if not user.mfa_enabled:
            return
        if not verify_totp(user.mfa_secret or "", code):
            raise AuthError("invalid mfa code")
        user.mfa_enabled = False
        user.mfa_secret = None
        await self.session.commit()

    # ── password reset (§8) ─────────────────────────────────────
    async def request_password_reset(self, email: str) -> str | None:
        """Issue a single-use reset token, or ``None`` if there is no such user.

        The route reports success either way; the return value exists so the
        delivery adapter has something to send when there *is* an account.
        """
        user = await self.users.get_by_email(email)
        if user is None or not user.is_active:
            return None
        token, digest = generate_reset_token()
        user.password_reset_hash = digest
        user.password_reset_expires_at = _dt.datetime.now(_dt.timezone.utc) + _dt.timedelta(
            minutes=get_settings().PASSWORD_RESET_TTL_MINUTES
        )
        await self.session.commit()
        return token

    async def reset_password(self, email: str, token: str, new_password: str) -> None:
        user = await self.users.get_by_email(email)
        now = _dt.datetime.now(_dt.timezone.utc)
        if (
            user is None
            or not user.password_reset_hash
            or user.password_reset_expires_at is None
            or user.password_reset_expires_at < now
            or not constant_time_equals(user.password_reset_hash, hash_reset_token(token))
        ):
            raise AuthError("invalid or expired reset token", status_code=400)

        user.password_hash = hash_password(new_password)
        user.password_reset_hash = None
        user.password_reset_expires_at = None
        # A password change ends every existing session (§9).
        user.token_version = int(user.token_version or 0) + 1
        await self.session.commit()

    async def change_password(self, user: User, current: str, new_password: str) -> None:
        if not verify_password(current, user.password_hash):
            raise AuthError("current password is incorrect")
        user.password_hash = hash_password(new_password)
        user.token_version = int(user.token_version or 0) + 1
        await self.session.commit()

    # ── revocation helpers ──────────────────────────────────────
    async def _revoke(
        self, jti: str, user_id: int | None, reason: str, expires_at: _dt.datetime
    ) -> None:
        if await self._is_revoked(jti):
            return
        self.session.add(
            RevokedToken(jti=jti, user_id=user_id, reason=reason, expires_at=expires_at)
        )
        await self.session.flush()

    async def _is_revoked(self, jti: str) -> bool:
        from sqlalchemy import select

        stmt = select(RevokedToken.id).where(RevokedToken.jti == jti).limit(1)
        return (await self.session.execute(stmt)).first() is not None
