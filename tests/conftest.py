"""Shared test fixtures.

DB tests use the app's configured database and are skipped automatically when it
is unreachable, so a plain ``pytest`` run is green without infra.
"""
from __future__ import annotations

import os
import uuid

import pytest
import pytest_asyncio


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def anyio_backend_name() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def db_url() -> str:
    from core.config import get_settings

    return os.environ.get("TEST_DATABASE_URL") or get_settings().SYNC_DATABASE_URL


@pytest.fixture(scope="session")
def db_available(db_url: str) -> bool:
    try:
        import sqlalchemy as sa

        eng = sa.create_engine(db_url)
        with eng.connect() as c:
            c.execute(sa.text("select 1"))
        eng.dispose()
        return True
    except Exception:
        return False


@pytest.fixture
def require_db(db_available: bool) -> None:
    if not db_available:
        pytest.skip("no database reachable")


_TRUNCATE_SKIP = {"alembic_version", "spatial_ref_sys"}


@pytest.fixture(autouse=True)
def clean_db(request, db_available: bool, db_url: str):
    """Truncate all domain tables before each DB-backed test so tests are isolated."""
    if not db_available:
        yield
        return
    marks = {m.name for m in request.node.iter_markers()}
    if "db" not in marks and "anyio" not in marks:
        yield
        return
    import sqlalchemy as sa

    eng = sa.create_engine(db_url)
    with eng.begin() as c:
        rows = c.execute(
            sa.text("select tablename from pg_tables where schemaname='public'")
        ).scalars().all()
        # dynamic pgvector collections accumulate across tests — drop them
        for t in rows:
            if t.startswith("collection_"):
                c.execute(sa.text(f'DROP TABLE IF EXISTS "{t}" CASCADE'))
        targets = [
            t for t in rows
            if t not in _TRUNCATE_SKIP and not t.startswith("collection_")
        ]
        if targets:
            c.execute(sa.text(f"TRUNCATE {', '.join(targets)} RESTART IDENTITY CASCADE"))
    eng.dispose()
    yield


# ── API client + auth helpers (DB-backed) ──────────────────────
@pytest_asyncio.fixture
async def api(require_db):
    """Isolated app (new api_router only) + async client + NullPool engine."""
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

    async def _get_db():
        async with sm() as s:
            yield s

    app.dependency_overrides[get_db] = _get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        c._sessionmaker = sm  # type: ignore[attr-defined]
        yield c
    await engine.dispose()


async def _register(api, email: str, password: str = "supersecret1", **extra) -> None:
    r = await api.post(
        "/api/v1/auth/register", json={"email": email, "password": password, **extra}
    )
    assert r.status_code == 201, r.text


async def _login(api, email: str, password: str = "supersecret1") -> dict:
    r = await api.post("/api/v1/auth/login/json", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


def _auth(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest_asyncio.fixture
async def platform_admin(api):
    """A logged-in PLATFORM_ADMIN. Promotes the fresh user directly in the DB."""
    from sqlalchemy import update

    from core.enums import UserRole
    from models.db_schemes.user import User

    email = f"admin-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, email)
    sm = api._sessionmaker
    async with sm() as s:
        await s.execute(update(User).where(User.email == email).values(role=UserRole.PLATFORM_ADMIN))
        await s.commit()
    tokens = await _login(api, email)
    return {"email": email, "headers": _auth(tokens)}


@pytest_asyncio.fixture
async def developer_ctx(api, platform_admin):
    """A developer + a DEVELOPER_ADMIN member logged in. Returns ids + headers."""
    slug = f"dev-{uuid.uuid4().hex[:8]}"
    r = await api.post(
        "/api/v1/admin/developers",
        headers=platform_admin["headers"],
        json={"name": f"Dev {slug}", "slug": slug},
    )
    assert r.status_code == 201, r.text
    developer_id = r.json()["id"]

    member_email = f"member-{uuid.uuid4().hex[:8]}@example.com"
    await _register(api, member_email)
    r = await api.post(
        f"/api/v1/admin/developers/{developer_id}/members",
        headers=platform_admin["headers"],
        json={"email": member_email, "role": "developer_admin"},
    )
    assert r.status_code == 201, r.text
    tokens = await _login(api, member_email)
    return {"developer_id": developer_id, "headers": _auth(tokens), "email": member_email}
