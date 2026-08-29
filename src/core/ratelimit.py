"""Tiered rate limiting (security spec §21–22) and auth brute-force defence (§10).

Two storage backends behind one interface:

* **Redis** when ``REDIS_URL`` is set — the only correct choice with more than
  one worker, because a per-process counter is trivially bypassed by spreading
  requests across workers.
* **In-process** fixed-window counters otherwise, so local dev and the test
  suite work with no infrastructure.

Both implement a fixed window (``limit`` hits per ``window`` seconds). Fixed
windows can allow a 2× burst across a boundary; that is an accepted trade for
an O(1) counter, and the per-endpoint limits below are sized with it in mind.

Nothing here is an authorization check — a rate limit only bounds cost. The
authorization layer is ``api/dependencies/auth.py`` plus the service layer.
"""
from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from fastapi import HTTPException, Request, status

from core.config import get_settings
from core.logging import get_logger

log = get_logger("ratelimit")

Scope = Literal["ip", "user", "user_or_ip"]


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after: int


# ── backends ──────────────────────────────────────────────────────
class _MemoryBackend:
    """Fixed-window counters in this process. Not shared across workers."""

    def __init__(self) -> None:
        self._buckets: dict[str, tuple[int, float]] = {}
        self._lock = asyncio.Lock()

    async def incr(self, key: str, window: int, cost: int) -> tuple[int, float]:
        now = time.monotonic()
        async with self._lock:
            count, expires = self._buckets.get(key, (0, 0.0))
            if expires <= now:
                count, expires = 0, now + window
            count += cost
            self._buckets[key] = (count, expires)
            if len(self._buckets) > 50_000:  # bound memory on key explosion
                self._buckets = {
                    k: v for k, v in self._buckets.items() if v[1] > now
                }
            return count, expires - now

    async def reset(self, key: str) -> None:
        async with self._lock:
            self._buckets.pop(key, None)


class _RedisBackend:
    def __init__(self, url: str) -> None:
        import redis.asyncio as redis  # imported lazily: optional in dev

        self._redis = redis.from_url(url, encoding="utf-8", decode_responses=True)

    async def incr(self, key: str, window: int, cost: int) -> tuple[int, float]:
        pipe = self._redis.pipeline()
        pipe.incrby(key, cost)
        pipe.ttl(key)
        count, ttl = await pipe.execute()
        if ttl is None or ttl < 0:  # first hit in this window
            await self._redis.expire(key, window)
            ttl = window
        return int(count), float(ttl)

    async def reset(self, key: str) -> None:
        await self._redis.delete(key)


_backend: _MemoryBackend | _RedisBackend | None = None


def get_backend():
    global _backend
    if _backend is None:
        url = get_settings().REDIS_URL
        if url:
            try:
                _backend = _RedisBackend(url)
                log.info("ratelimit.backend", backend="redis")
            except Exception as exc:  # noqa: BLE001 — never fail startup on this
                log.warning("ratelimit.redis_unavailable", error=str(exc))
                _backend = _MemoryBackend()
        else:
            _backend = _MemoryBackend()
            log.info("ratelimit.backend", backend="memory")
    return _backend


def reset_backend() -> None:
    """Test hook — drops all counters."""
    global _backend
    _backend = None


async def hit(bucket: str, identity: str, limit: int, window: int, cost: int = 1) -> RateLimitResult:
    key = f"rl:{bucket}:{identity}"
    count, ttl = await get_backend().incr(key, window, cost)
    remaining = max(0, limit - count)
    return RateLimitResult(
        allowed=count <= limit,
        limit=limit,
        remaining=remaining,
        retry_after=max(1, int(ttl)),
    )


# ── identity ──────────────────────────────────────────────────────
def client_ip(request: Request) -> str:
    """Left-most `X-Forwarded-For` entry, else the socket peer.

    Only trustworthy behind a proxy that overwrites the header (see
    `docker/nginx/default.conf`); a direct-to-internet deployment must not
    honour it. Used for rate-limit keys and audit records, never for authz.
    """
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def _subject(request: Request) -> str | None:
    """User id from the bearer token without a DB round-trip.

    Signature-verified, so it cannot be spoofed; an invalid token simply falls
    back to IP-based limiting.
    """
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    import jwt

    from core.security import decode_token

    try:
        payload = decode_token(auth[7:].strip(), expected_type="access")
    except jwt.PyJWTError:
        return None
    sub = payload.get("sub")
    return f"u{sub}" if sub else None


def identity_for(request: Request, scope: Scope) -> str:
    if scope == "ip":
        return f"ip:{client_ip(request)}"
    sub = _subject(request)
    if scope == "user":
        return f"user:{sub}" if sub else f"ip:{client_ip(request)}"
    return f"user:{sub}" if sub else f"ip:{client_ip(request)}"


# ── FastAPI dependency ────────────────────────────────────────────
def rate_limit(
    bucket: str,
    limit_attr: str,
    *,
    window: int | None = None,
    scope: Scope = "user_or_ip",
) -> Callable[[Request], Awaitable[None]]:
    """Dependency factory. ``limit_attr`` names the ``Settings`` field holding
    the ceiling so limits stay tunable per environment without code changes."""

    async def _dep(request: Request) -> None:
        s = get_settings()
        if not s.RATE_LIMIT_ENABLED:
            return
        limit = getattr(s, limit_attr)
        win = window or s.RATE_LIMIT_WINDOW_SECONDS
        result = await hit(bucket, identity_for(request, scope), limit, win)
        request.state.rate_limit = result
        if not result.allowed:
            from core.audit import log_security_event

            log_security_event(
                "rate_limit.exceeded",
                bucket=bucket,
                path=request.url.path,
                ip=client_ip(request),
            )
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "rate limit exceeded",
                headers={
                    "Retry-After": str(result.retry_after),
                    "X-RateLimit-Limit": str(result.limit),
                    "X-RateLimit-Remaining": "0",
                },
            )

    return _dep


# ── auth brute force (§10) ────────────────────────────────────────
class LoginGuard:
    """Progressive back-off on repeated authentication failures.

    Counts failures per ``(identifier, ip)`` pair. Past the threshold each
    additional failure doubles a temporary block, capped by
    ``LOGIN_BLOCK_MAX_SECONDS``. The account itself is never disabled — that
    would hand any attacker a denial-of-service against a known email (§10).
    """

    @staticmethod
    def _keys(identifier: str, ip: str) -> tuple[str, str]:
        ident = (identifier or "").strip().lower()[:320]
        return f"login:id:{ident}", f"login:ip:{ip}"

    @classmethod
    async def check(cls, identifier: str, ip: str) -> None:
        s = get_settings()
        if not s.RATE_LIMIT_ENABLED:
            return
        backend = get_backend()
        for key in cls._keys(identifier, ip):
            count, ttl = await backend.incr(f"rl:{key}", s.LOGIN_FAILURE_WINDOW_SECONDS, 0)
            if count > s.LOGIN_FAILURE_THRESHOLD:
                over = count - s.LOGIN_FAILURE_THRESHOLD
                delay = min(
                    s.LOGIN_BLOCK_MAX_SECONDS,
                    s.LOGIN_BLOCK_BASE_SECONDS * (2 ** min(over - 1, 10)),
                )
                from core.audit import log_security_event

                log_security_event("auth.throttled", identifier_hash=_hash(identifier), ip=ip)
                raise HTTPException(
                    status.HTTP_429_TOO_MANY_REQUESTS,
                    "too many failed attempts — try again shortly",
                    headers={"Retry-After": str(int(delay))},
                )

    @classmethod
    async def record_failure(cls, identifier: str, ip: str) -> None:
        s = get_settings()
        backend = get_backend()
        for key in cls._keys(identifier, ip):
            await backend.incr(f"rl:{key}", s.LOGIN_FAILURE_WINDOW_SECONDS, 1)

    @classmethod
    async def record_success(cls, identifier: str, ip: str) -> None:
        backend = get_backend()
        for key in cls._keys(identifier, ip):
            await backend.reset(f"rl:{key}")


def _hash(value: str) -> str:
    """Short digest so logs can correlate attempts without storing the email."""
    import hashlib

    return hashlib.sha256((value or "").strip().lower().encode()).hexdigest()[:16]
