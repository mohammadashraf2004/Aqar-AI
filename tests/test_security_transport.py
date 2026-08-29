"""Transport-layer hardening (security spec §44–46, §59–60, §69, §105–107).

Headers, CORS, request-size limits, error sanitisation, health-endpoint
disclosure and request-id correlation.
"""
from __future__ import annotations

import pytest
from pydantic import BaseModel, Field

pytestmark = [pytest.mark.db, pytest.mark.anyio]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class _PasswordBody(BaseModel):
    """Module level on purpose: postponed annotations mean FastAPI cannot
    resolve a model defined inside a test function."""

    password: str = Field(min_length=12)


# ── security headers (§45–46) ─────────────────────────────────────
@pytest.mark.unit
def test_security_headers_present_on_every_response():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from core.http_security import SecurityHeadersMiddleware

    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get("/x")
    def _x():
        return {"ok": True}

    r = TestClient(app).get("/x")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert "microphone=()" in r.headers["Permissions-Policy"]


@pytest.mark.unit
def test_hsts_only_over_tls():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from core.http_security import SecurityHeadersMiddleware

    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get("/x")
    def _x():
        return {"ok": True}

    client = TestClient(app)
    # Plain HTTP: pinning a dev host to https would be actively harmful.
    assert "Strict-Transport-Security" not in client.get("/x").headers
    # Behind a TLS-terminating proxy the header appears.
    r = client.get("/x", headers={"x-forwarded-proto": "https"})
    assert "max-age=" in r.headers["Strict-Transport-Security"]


@pytest.mark.unit
def test_authorized_responses_are_not_cacheable():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from core.http_security import SecurityHeadersMiddleware

    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get("/x")
    def _x():
        return {"ok": True}

    r = TestClient(app).get("/x", headers={"authorization": "Bearer abc"})
    assert "no-store" in r.headers["Cache-Control"]


# ── request size (§35, §69) ───────────────────────────────────────
@pytest.mark.unit
def test_oversized_json_body_rejected_before_the_route_runs():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from core.config import get_settings
    from core.http_security import BodySizeLimitMiddleware

    settings = get_settings()
    previous = settings.MAX_JSON_BYTES
    settings.MAX_JSON_BYTES = 512
    try:
        app = FastAPI()
        app.add_middleware(BodySizeLimitMiddleware)
        seen = []

        @app.post("/x")
        async def _x(payload: dict):
            seen.append(payload)
            return {"ok": True}

        client = TestClient(app)
        assert client.post("/x", json={"a": "b"}).status_code == 200
        big = client.post("/x", json={"a": "x" * 2000})
        assert big.status_code == 413
        # The route body never executed for the oversized request.
        assert len(seen) == 1
    finally:
        settings.MAX_JSON_BYTES = previous


# ── error sanitisation (§59–60) ───────────────────────────────────
@pytest.mark.unit
def test_unhandled_errors_do_not_leak_internals_in_production():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from core.config import get_settings
    from core.errors import install_error_handlers
    from core.middleware import RequestContextMiddleware

    settings = get_settings()
    previous_env = settings.ENV
    settings.ENV = "prod"
    try:
        app = FastAPI()
        app.add_middleware(RequestContextMiddleware)
        install_error_handlers(app)

        @app.get("/boom")
        async def _boom():
            raise RuntimeError("connection to postgresql://user:hunter2@db:5432 failed")

        r = TestClient(app, raise_server_exceptions=False).get("/boom")
        assert r.status_code == 500
        body = r.json()
        assert body["detail"] == "internal server error"
        # No credentials, no driver text, no traceback — but a correlation id.
        assert "hunter2" not in r.text and "postgresql" not in r.text
        assert "RuntimeError" not in r.text
        assert body["request_id"]
    finally:
        settings.ENV = previous_env


@pytest.mark.unit
def test_validation_errors_do_not_echo_submitted_values():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from core.errors import install_error_handlers

    app = FastAPI()
    install_error_handlers(app)

    @app.post("/x")
    async def _x(body: _PasswordBody):
        return {"ok": True}

    r = TestClient(app).post("/x", json={"password": "hunter2"})
    assert r.status_code == 422
    assert "hunter2" not in r.text
    assert "password" in r.text  # the field name is fine; the value is not


# ── request id (§107) ─────────────────────────────────────────────
async def test_request_id_is_echoed_and_sanitised(api):
    r = await api.get("/api/v1/healthz")
    assert r.headers["X-Request-ID"]

    r = await api.get("/api/v1/healthz", headers={"x-request-id": "trace-abc_123"})
    assert r.headers["X-Request-ID"] == "trace-abc_123"

    # A hostile header is replaced rather than echoed into logs and audit rows.
    r = await api.get("/api/v1/healthz", headers={"x-request-id": "<script>x</script>"})
    assert r.headers["X-Request-ID"] != "<script>x</script>"


# ── health disclosure (§105) ──────────────────────────────────────
async def test_public_health_reveals_nothing_about_the_deployment(api):
    r = await api.get("/api/v1/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}

    r = await api.get("/api/v1/readyz")
    assert r.json() == {"status": "ready"}


async def test_internal_health_requires_platform_admin(api, developer_ctx, platform_admin):
    assert (await api.get("/api/v1/internal/health")).status_code == 401
    # A developer admin is privileged inside one tenant, not on the platform.
    r = await api.get("/api/v1/internal/health", headers=developer_ctx["headers"])
    assert r.status_code == 403

    r = await api.get("/api/v1/internal/health", headers=platform_admin["headers"])
    assert r.status_code == 200
    body = r.json()
    assert body["checks"]["database"] == "ok"
    # Detail for an operator, but no secret values: dependencies are reported
    # as booleans and there is no connection string anywhere in the payload.
    from core.config import get_settings

    settings = get_settings()
    assert set(body["configured"].values()) <= {True, False}
    assert settings.POSTGRES_PASSWORD.get_secret_value() not in r.text
    assert settings.JWT_SECRET.get_secret_value() not in r.text
    assert "://" not in r.text
    assert settings.POSTGRES_HOST not in r.text
