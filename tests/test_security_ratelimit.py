"""Rate limiting and brute-force defence (security spec §10, §21–22, §94).

These are the only tests that run with the limiter enabled — the
``ratelimited`` marker in ``conftest.rate_limit_policy`` switches it on and
resets the counters, so limits are exercised without throttling the rest of the
suite.

The backend under test here is the in-process one. It is the fallback for local
development; production sets ``REDIS_URL`` so counters are shared across
workers, which is asserted in ``Settings.production_issues``.
"""
from __future__ import annotations

import uuid

import pytest

pytestmark = [pytest.mark.db, pytest.mark.anyio, pytest.mark.ratelimited]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def _email() -> str:
    return f"rl-{uuid.uuid4().hex[:8]}@example.com"


# ── the limiter itself ────────────────────────────────────────────
@pytest.mark.unit
@pytest.mark.anyio
async def test_fixed_window_counts_and_then_refuses():
    from core.ratelimit import hit, reset_backend

    reset_backend()
    for expected_remaining in (2, 1, 0):
        result = await hit("bucket", "id", limit=3, window=60)
        assert result.allowed
        assert result.remaining == expected_remaining

    blocked = await hit("bucket", "id", limit=3, window=60)
    assert not blocked.allowed
    assert blocked.retry_after >= 1

    # Counters are per identity, not global.
    assert (await hit("bucket", "other", limit=3, window=60)).allowed


@pytest.mark.unit
@pytest.mark.anyio
async def test_buckets_do_not_share_a_counter():
    from core.ratelimit import hit, reset_backend

    reset_backend()
    for _ in range(3):
        await hit("auth", "id", limit=3, window=60)
    assert not (await hit("auth", "id", limit=3, window=60)).allowed
    # Spending the auth budget must not close the search endpoint.
    assert (await hit("search", "id", limit=3, window=60)).allowed


# ── login brute force (§10) ───────────────────────────────────────
async def test_repeated_login_failures_are_throttled_with_a_retry_after(api):
    from tests.conftest import _register

    from core.config import get_settings

    settings = get_settings()
    previous = settings.RATE_LIMIT_PASSWORD
    settings.RATE_LIMIT_PASSWORD = 1000  # isolate the brute-force guard
    try:
        email = _email()
        await _register(api, email)

        statuses = []
        for _ in range(settings.LOGIN_FAILURE_THRESHOLD + 3):
            r = await api.post(
                "/api/v1/auth/login/json", json={"email": email, "password": "wrong-password"}
            )
            statuses.append(r.status_code)

        assert statuses[0] == 401  # the first attempts are simply wrong
        assert 429 in statuses  # then the guard engages
        blocked = await api.post(
            "/api/v1/auth/login/json", json={"email": email, "password": "wrong-password"}
        )
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) >= 1

        # Crucially the account is NOT disabled — that would make this endpoint
        # a denial-of-service button against any known address (§10).
        from models.db_schemes.user import User
        from repositories.user_repository import UserRepository

        async with api._sessionmaker() as s:
            user: User = await UserRepository(s).get_by_email(email)
        assert user.is_active is True
    finally:
        settings.RATE_LIMIT_PASSWORD = previous


async def test_a_successful_login_clears_the_failure_counter(api):
    from tests.conftest import _register

    from core.config import get_settings
    from core.ratelimit import LoginGuard

    settings = get_settings()
    previous = settings.RATE_LIMIT_PASSWORD
    settings.RATE_LIMIT_PASSWORD = 1000
    try:
        email = _email()
        await _register(api, email)

        for _ in range(settings.LOGIN_FAILURE_THRESHOLD - 1):
            await api.post(
                "/api/v1/auth/login/json", json={"email": email, "password": "wrong-password"}
            )
        r = await api.post(
            "/api/v1/auth/login/json", json={"email": email, "password": "supersecret1"}
        )
        assert r.status_code == 200

        # Counter reset, so the guard does not fire on the next mistake.
        await LoginGuard.check(email, "127.0.0.1")
    finally:
        settings.RATE_LIMIT_PASSWORD = previous


async def test_auth_endpoints_are_ip_rate_limited(api):
    """§10: registration is throttled too, or account creation is free."""
    statuses = []
    for _ in range(8):
        r = await api.post(
            "/api/v1/auth/register", json={"email": _email(), "password": "supersecret1"}
        )
        statuses.append(r.status_code)
    assert 429 in statuses
    assert statuses.count(201) <= 5  # RATE_LIMIT_PASSWORD default


# ── AI and search tiers (§21–22) ──────────────────────────────────
async def test_chat_is_rate_limited(api):
    from core.config import get_settings

    limit = get_settings().RATE_LIMIT_AI
    statuses = [
        (await api.post("/api/v1/chat", json={"message": "hi"})).status_code
        for _ in range(limit + 3)
    ]
    assert 429 in statuses
    assert statuses.count(200) <= limit


async def test_search_is_rate_limited_separately_from_chat(api):
    from core.config import get_settings

    settings = get_settings()
    previous = settings.RATE_LIMIT_SEARCH
    settings.RATE_LIMIT_SEARCH = 3
    try:
        statuses = [
            (await api.post("/api/v1/units/search", json={"limit": 1})).status_code
            for _ in range(6)
        ]
        assert statuses.count(429) >= 1
        # The AI bucket is untouched by search traffic.
        assert (await api.post("/api/v1/chat", json={"message": "hi"})).status_code == 200
    finally:
        settings.RATE_LIMIT_SEARCH = previous


async def test_voice_token_minting_is_capped(api, developer_ctx, monkeypatch):
    """§7: each mint is a billable upstream session."""
    import services.voice.service as vs
    from core.config import get_settings
    from voice.gemini_live import EphemeralToken

    monkeypatch.setattr(
        vs, "mint_ephemeral_token",
        lambda **kw: EphemeralToken(
            token="t", expires_at="2099-01-01T00:00:00+00:00", model="m",
            session_id=kw["session_id"],
        ),
    )
    settings = get_settings()
    previous = settings.VOICE_MAX_CONCURRENT_SESSIONS
    settings.VOICE_MAX_CONCURRENT_SESSIONS = 50  # isolate the HTTP tier
    try:
        limit = settings.RATE_LIMIT_VOICE_TOKEN
        statuses = [
            (
                await api.post(
                    "/api/v1/voice/token",
                    headers=developer_ctx["headers"],
                    json={"session_id": f"sess_{i}"},
                )
            ).status_code
            for i in range(limit + 3)
        ]
        assert 429 in statuses
    finally:
        settings.VOICE_MAX_CONCURRENT_SESSIONS = previous


# ── voice session limits (§7) ─────────────────────────────────────
async def test_concurrent_voice_sessions_are_capped_and_released(api, developer_ctx, monkeypatch):
    import services.voice.service as vs
    from core.config import get_settings
    from voice.gemini_live import EphemeralToken

    monkeypatch.setattr(
        vs, "mint_ephemeral_token",
        lambda **kw: EphemeralToken(
            token="t", expires_at="2099-01-01T00:00:00+00:00", model="m",
            session_id=kw["session_id"],
        ),
    )
    settings = get_settings()
    previous_concurrent = settings.VOICE_MAX_CONCURRENT_SESSIONS
    previous_rl = settings.RATE_LIMIT_VOICE_TOKEN
    settings.VOICE_MAX_CONCURRENT_SESSIONS = 2
    settings.RATE_LIMIT_VOICE_TOKEN = 1000  # isolate the concurrency cap
    try:
        headers = developer_ctx["headers"]
        for i in range(2):
            r = await api.post(
                "/api/v1/voice/token", headers=headers, json={"session_id": f"live_{i}"}
            )
            assert r.status_code == 200, r.text

        r = await api.post(
            "/api/v1/voice/token", headers=headers, json={"session_id": "live_over"}
        )
        assert r.status_code == 429

        # Hanging up frees the slot.
        r = await api.post("/api/v1/voice/end", headers=headers, json={"session_id": "live_0"})
        assert r.status_code == 204
        r = await api.post(
            "/api/v1/voice/token", headers=headers, json={"session_id": "live_again"}
        )
        assert r.status_code == 200
    finally:
        settings.VOICE_MAX_CONCURRENT_SESSIONS = previous_concurrent
        settings.RATE_LIMIT_VOICE_TOKEN = previous_rl


async def test_stale_voice_sessions_do_not_hold_a_slot_forever(api, developer_ctx, monkeypatch):
    """A client that never hangs up costs a slot for at most the duration cap (§7)."""
    import datetime as dt

    from sqlalchemy import update

    import services.voice.service as vs
    from core.config import get_settings
    from models.db_schemes.audit import VoiceSession
    from voice.gemini_live import EphemeralToken

    monkeypatch.setattr(
        vs, "mint_ephemeral_token",
        lambda **kw: EphemeralToken(
            token="t", expires_at="2099-01-01T00:00:00+00:00", model="m",
            session_id=kw["session_id"],
        ),
    )
    settings = get_settings()
    previous = settings.VOICE_MAX_CONCURRENT_SESSIONS
    previous_rl = settings.RATE_LIMIT_VOICE_TOKEN
    settings.VOICE_MAX_CONCURRENT_SESSIONS = 1
    settings.RATE_LIMIT_VOICE_TOKEN = 1000
    try:
        headers = developer_ctx["headers"]
        assert (
            await api.post("/api/v1/voice/token", headers=headers, json={"session_id": "stale"})
        ).status_code == 200
        assert (
            await api.post("/api/v1/voice/token", headers=headers, json={"session_id": "next"})
        ).status_code == 429

        # Age the row past the duration cap.
        old = dt.datetime.now(dt.timezone.utc) - dt.timedelta(
            seconds=settings.VOICE_MAX_SESSION_SECONDS + 60
        )
        async with api._sessionmaker() as s:
            await s.execute(update(VoiceSession).values(started_at=old))
            await s.commit()

        r = await api.post("/api/v1/voice/token", headers=headers, json={"session_id": "next"})
        assert r.status_code == 200

        async with api._sessionmaker() as s:
            from sqlalchemy import select

            rows = (
                await s.execute(
                    select(VoiceSession).where(VoiceSession.session_id == "stale")
                )
            ).scalars().all()
        assert rows[0].status.value == "expired"
        assert rows[0].termination_reason == "duration_cap"
        assert rows[0].duration_seconds is not None
    finally:
        settings.VOICE_MAX_CONCURRENT_SESSIONS = previous
        settings.RATE_LIMIT_VOICE_TOKEN = previous_rl
