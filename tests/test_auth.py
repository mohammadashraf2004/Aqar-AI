"""Auth flow against a real DB. Skips when no DB is reachable.

Isolated app (auth + health routers only) so the legacy lifespan (LLM / vector
clients needing API keys) is not required. Uses an async client + a NullPool
engine so connections are never shared across event loops.
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest_asyncio.fixture
async def client(require_db):
    import httpx
    from fastapi import FastAPI
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool

    from api.dependencies.auth import get_db
    from api.router import api_router
    from core.config import get_settings

    engine = create_async_engine(get_settings().ASYNC_DATABASE_URL, poolclass=NullPool)
    sm = async_sessionmaker(engine, expire_on_commit=False)

    app = FastAPI()
    app.include_router(api_router)

    async def _override_get_db():
        async with sm() as s:
            yield s

    app.dependency_overrides[get_db] = _override_get_db

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        yield c
    await engine.dispose()


@pytest.fixture
def email() -> str:
    return f"user-{uuid.uuid4().hex[:10]}@example.com"


async def _register(client, email, pw="supersecret1", **extra):
    return await client.post(
        "/api/v1/auth/register", json={"email": email, "password": pw, **extra}
    )


async def test_register_login_me_refresh(client, email):
    r = await _register(client, email, full_name="T")
    assert r.status_code == 201, r.text
    assert r.json()["email"] == email and r.json()["role"] == "user"

    r = await client.post(
        "/api/v1/auth/login/json", json={"email": email, "password": "supersecret1"}
    )
    assert r.status_code == 200, r.text
    tokens = r.json()
    assert tokens["token_type"] == "bearer"

    r = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert r.status_code == 200 and r.json()["email"] == email

    r = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert r.status_code == 200 and "access_token" in r.json()


async def test_duplicate_email_rejected(client, email):
    assert (await _register(client, email)).status_code == 201
    assert (await _register(client, email)).status_code == 409


async def test_wrong_password_401(client, email):
    await _register(client, email)
    r = await client.post(
        "/api/v1/auth/login/json", json={"email": email, "password": "nope"}
    )
    assert r.status_code == 401


async def test_me_requires_bearer(client):
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_refresh_token_cannot_be_used_as_access(client, email):
    await _register(client, email)
    tokens = (
        await client.post(
            "/api/v1/auth/login/json", json={"email": email, "password": "supersecret1"}
        )
    ).json()
    r = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"}
    )
    assert r.status_code == 401


async def test_healthz(client):
    assert (await client.get("/api/v1/healthz")).json()["status"] == "ok"
