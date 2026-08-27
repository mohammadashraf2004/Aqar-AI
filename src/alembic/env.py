"""Alembic environment — sync engine, URL and metadata from the app (D9)."""
from __future__ import annotations

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

import models.db_schemes  # noqa: F401  (registers every ORM table on Base.metadata)
from alembic import context
from core.config import get_settings
from database.base import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

config.set_main_option("sqlalchemy.url", get_settings().SYNC_DATABASE_URL)

target_metadata = Base.metadata

# PostGIS-managed tables/indexes Alembic must never touch.
_IGNORED_TABLES = {"spatial_ref_sys"}


def _include_object(obj, name, type_, reflected, compare_to):  # noqa: ANN001
    if type_ == "table":
        if name in _IGNORED_TABLES:
            return False
        # per-namespace pgvector collections are created imperatively by
        # PGVectorProvider (D3), not by Alembic.
        if name.startswith("collection_"):
            return False
    # GeoAlchemy2 emits the spatial index itself via the column definition.
    if type_ == "index" and getattr(obj, "name", "").startswith("idx_") and "geom" in name:
        return False
    return True


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=_include_object,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=_include_object,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
