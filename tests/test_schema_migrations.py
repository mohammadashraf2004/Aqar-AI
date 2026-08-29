"""Guards the DB layer: migrations apply cleanly and the ORM matches head.

Skips when no database is reachable.
"""
import pytest

pytestmark = pytest.mark.db

EXPECTED_TABLES = {
    "developers", "projects", "phases", "units", "payment_plans",
    "unit_visualizations", "documents", "knowledge_bases", "assets", "chunks",
    "users", "developer_members", "developer_invitations", "leads", "viewings", "saved_units",
    "conversations",
}


def test_head_has_every_domain_table(require_db, db_url):
    import sqlalchemy as sa

    eng = sa.create_engine(db_url)
    try:
        names = set(sa.inspect(eng).get_table_names())
    finally:
        eng.dispose()
    missing = EXPECTED_TABLES - names
    assert not missing, f"missing tables at head: {sorted(missing)}"


def test_required_extensions_present(require_db, db_url):
    import sqlalchemy as sa

    eng = sa.create_engine(db_url)
    try:
        with eng.connect() as c:
            exts = {r[0] for r in c.execute(sa.text("select extname from pg_extension"))}
    finally:
        eng.dispose()
    assert {"vector", "postgis"} <= exts


def test_orm_matches_migration_head(require_db):
    """`alembic check` equivalent: autogenerate must find nothing to do."""
    import sqlalchemy as sa

    import models.db_schemes  # noqa: F401
    from alembic.autogenerate import compare_metadata
    from alembic.runtime.migration import MigrationContext
    from core.config import get_settings
    from database.base import Base

    eng = sa.create_engine(get_settings().SYNC_DATABASE_URL)
    try:
        with eng.connect() as conn:
            ctx = MigrationContext.configure(
                conn,
                opts={"compare_type": True, "include_object": _skip_postgis},
            )
            diff = compare_metadata(ctx, Base.metadata)
    finally:
        eng.dispose()
    assert diff == [], f"ORM drifted from migration head: {diff}"


def _skip_postgis(obj, name, type_, reflected, compare_to):  # noqa: ANN001
    if type_ == "table" and name == "spatial_ref_sys":
        return False
    return True
