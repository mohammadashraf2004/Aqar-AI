"""fts search vectors on units and projects

Revision ID: eaae6f607c77
Revises: 6ddabd2db29f
Create Date: 2026-08-27

Adds a ``search_vector tsvector`` column to ``units`` and ``projects``, kept
current by BEFORE INSERT/UPDATE triggers. A GENERATED column can't be used:
``to_tsvector(regconfig, text)`` is STABLE, not IMMUTABLE. Config is ``'simple'``
(no stemming) so one index serves Arabic and English keyword matching.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import TSVECTOR

revision: str = "eaae6f607c77"
down_revision: Union[str, None] = "6ddabd2db29f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_UNIT_EXPR = (
    "to_tsvector('simple', "
    "coalesce(NEW.unit_number,'') || ' ' || "
    "coalesce(NEW.property_type::text,'') || ' ' || "
    "coalesce(NEW.view,'') || ' ' || "
    "coalesce(NEW.finishing::text,''))"
)
_PROJECT_EXPR = (
    "to_tsvector('simple', "
    "coalesce(NEW.name,'') || ' ' || "
    "coalesce(NEW.description,'') || ' ' || "
    "coalesce(NEW.city,'') || ' ' || "
    "coalesce(NEW.area,'') || ' ' || "
    "coalesce(NEW.address,'') || ' ' || "
    "coalesce(NEW.amenities::text,''))"
)


def _install(table: str, expr: str) -> None:
    op.add_column(table, sa.Column("search_vector", TSVECTOR(), nullable=True))
    op.execute(
        f"""
        CREATE FUNCTION {table}_search_vector_update() RETURNS trigger AS $$
        BEGIN
            NEW.search_vector := {expr};
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        f"CREATE TRIGGER trg_{table}_search_vector "
        f"BEFORE INSERT OR UPDATE ON {table} "
        f"FOR EACH ROW EXECUTE FUNCTION {table}_search_vector_update();"
    )
    op.execute(f"UPDATE {table} SET search_vector = search_vector;")  # backfill
    op.create_index(
        f"ix_{table}_search_vector", table, ["search_vector"], postgresql_using="gin"
    )


def _drop(table: str) -> None:
    op.drop_index(f"ix_{table}_search_vector", table_name=table, postgresql_using="gin")
    op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_search_vector ON {table};")
    op.execute(f"DROP FUNCTION IF EXISTS {table}_search_vector_update();")
    op.drop_column(table, "search_vector")


def upgrade() -> None:
    _install("projects", _PROJECT_EXPR)
    _install("units", _UNIT_EXPR)


def downgrade() -> None:
    _drop("units")
    _drop("projects")
