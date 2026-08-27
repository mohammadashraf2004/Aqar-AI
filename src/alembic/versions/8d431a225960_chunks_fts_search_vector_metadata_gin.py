"""chunks fts search vector + metadata gin

Revision ID: 8d431a225960
Revises: eaae6f607c77
Create Date: 2026-08-27

Phase 6: the FTS half of hybrid RAG retrieval. ``chunks.search_vector`` is
trigger-maintained (same reason as units/projects — ``to_tsvector(regconfig,…)``
is not IMMUTABLE). GIN on ``chunk_metadata`` supports metadata-filtered
retrieval (developer_id / project_id / document_type / language / page).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import TSVECTOR

revision: str = "8d431a225960"
down_revision: Union[str, None] = "eaae6f607c77"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_EXPR = "to_tsvector('simple', coalesce(NEW.chunk_text,''))"


def upgrade() -> None:
    op.add_column("chunks", sa.Column("search_vector", TSVECTOR(), nullable=True))
    op.execute(
        f"""
        CREATE FUNCTION chunks_search_vector_update() RETURNS trigger AS $$
        BEGIN
            NEW.search_vector := {_EXPR};
            RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        "CREATE TRIGGER trg_chunks_search_vector "
        "BEFORE INSERT OR UPDATE ON chunks "
        "FOR EACH ROW EXECUTE FUNCTION chunks_search_vector_update();"
    )
    op.execute("UPDATE chunks SET search_vector = search_vector;")  # backfill
    op.create_index("ix_chunks_search_vector", "chunks", ["search_vector"], postgresql_using="gin")
    op.create_index("ix_chunks_metadata", "chunks", ["chunk_metadata"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_index("ix_chunks_metadata", table_name="chunks", postgresql_using="gin")
    op.drop_index("ix_chunks_search_vector", table_name="chunks", postgresql_using="gin")
    op.execute("DROP TRIGGER IF EXISTS trg_chunks_search_vector ON chunks;")
    op.execute("DROP FUNCTION IF EXISTS chunks_search_vector_update();")
    op.drop_column("chunks", "search_vector")
