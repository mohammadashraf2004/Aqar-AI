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


# ── rate limiting ─────────────────────────────────────────────────
# Production limits (5 auth calls/min per IP, 20 AI calls/min) would throttle a
# test suite that registers and logs in hundreds of times from one address. So
# the limiter is off by default and switched on only for the tests that are
# actually about it — mark those ``@pytest.mark.ratelimited``.
@pytest.fixture(autouse=True)
def rate_limit_policy(request):
    from core import ratelimit
    from core.config import get_settings

    settings = get_settings()
    ratelimit.reset_backend()
    enabled = "ratelimited" in {m.name for m in request.node.iter_markers()}
    previous = settings.RATE_LIMIT_ENABLED
    settings.RATE_LIMIT_ENABLED = enabled
    try:
        yield
    finally:
        settings.RATE_LIMIT_ENABLED = previous
        ratelimit.reset_backend()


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
async def _dispose_global_engine() -> None:
    """Release the process-wide engine while this test's event loop is alive.

    Overriding ``get_db`` redirects the *request* session, but ``core.audit``
    deliberately writes on its own session from the module-level sessionmaker
    in ``database.session`` — an audit row has to survive a rolled-back
    request. That engine is pooled, so every test that audits anything leaves
    connections checked into a pool bound to an event loop that is about to
    close. Nothing ever closes them and Postgres hits ``max_connections``
    partway through a full run.

    Disposing here, inside the loop that created them, keeps the connection
    count flat across the suite.
    """
    from database.session import dispose_engine

    await dispose_engine()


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

    from core.errors import install_error_handlers
    from main import install_security_middleware

    # Build on the same middleware + error handlers the server runs, so the
    # security behaviour under test is the deployed behaviour.
    app = FastAPI()
    install_security_middleware(app)
    install_error_handlers(app)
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
    await _dispose_global_engine()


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


async def bootstrap_platform_admin(client) -> dict:
    from sqlalchemy import update

    from core.enums import UserRole
    from models.db_schemes.user import User

    email = f"admin-{uuid.uuid4().hex[:8]}@example.com"
    await _register(client, email)
    async with client._sessionmaker() as s:
        await s.execute(update(User).where(User.email == email).values(role=UserRole.PLATFORM_ADMIN))
        await s.commit()
    return {"email": email, "headers": _auth(await _login(client, email))}


async def bootstrap_developer_ctx(client, admin: dict | None = None) -> dict:
    admin = admin or await bootstrap_platform_admin(client)
    slug = f"dev-{uuid.uuid4().hex[:8]}"
    r = await client.post(
        "/api/v1/admin/developers", headers=admin["headers"],
        json={"name": f"Dev {slug}", "slug": slug},
    )
    assert r.status_code == 201, r.text
    developer_id = r.json()["id"]
    member_email = f"member-{uuid.uuid4().hex[:8]}@example.com"
    await _register(client, member_email)
    r = await client.post(
        f"/api/v1/admin/developers/{developer_id}/members", headers=admin["headers"],
        json={"email": member_email, "role": "developer_admin"},
    )
    assert r.status_code == 201, r.text
    tokens = await _login(client, member_email)
    return {"developer_id": developer_id, "headers": _auth(tokens), "email": member_email}


@pytest_asyncio.fixture
async def api_kb(require_db):
    """Like ``api`` but with fake embedding / real pgvector / fake LLM attached to
    ``app`` so document-ingestion and RAG-in-chat routes work offline."""
    import httpx
    from fastapi import FastAPI
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool
    from tests._fakes import FakeEmbedding, FakeGeneration

    from api.dependencies.auth import get_db
    from api.router import api_router
    from core.config import get_settings
    from stores.vectordb.providers.PGVectorProvider import PGVectorProvider

    engine = create_async_engine(get_settings().ASYNC_DATABASE_URL, poolclass=NullPool)
    sm = async_sessionmaker(engine, expire_on_commit=False)

    from core.errors import install_error_handlers
    from main import install_security_middleware

    app = FastAPI()
    install_security_middleware(app)
    install_error_handlers(app)
    app.include_router(api_router)
    app.embedding_client = FakeEmbedding()
    app.generation_client = FakeGeneration()
    app.vectordb_client = PGVectorProvider(
        db_client=sm, default_vector_size=FakeEmbedding.embedding_size,
        distance_method="cosine", index_threshold=10_000,
    )

    async def _get_db():
        async with sm() as s:
            yield s

    app.dependency_overrides[get_db] = _get_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        c._sessionmaker = sm  # type: ignore[attr-defined]
        yield c
    await engine.dispose()
    await _dispose_global_engine()


@pytest_asyncio.fixture
async def platform_admin(api):
    return await bootstrap_platform_admin(api)


@pytest_asyncio.fixture
async def developer_ctx(api, platform_admin):
    return await bootstrap_developer_ctx(api, platform_admin)


@pytest_asyncio.fixture
async def developer_ctx_kb(api_kb):
    return await bootstrap_developer_ctx(api_kb)
