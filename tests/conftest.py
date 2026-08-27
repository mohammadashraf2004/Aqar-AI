"""Shared test fixtures.

DB tests use ``TEST_DATABASE_URL`` (or the app's configured DB). They are
skipped automatically when no database is reachable, so ``pytest -m "not db"``
is not required for a green run without infra.
"""
from __future__ import annotations

import os

import pytest


@pytest.fixture(scope="session")
def anyio_backend() -> str:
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
