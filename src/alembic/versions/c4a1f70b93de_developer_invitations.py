"""developer invitations: self-service team management for developer admins

Adds ``developer_invitations`` — a pending offer of membership in a tenant,
addressed to an email, carrying the role it will grant. Only the SHA-256 of the
invite token is stored (same rule as ``users.password_reset_hash``), so a
database read cannot be replayed into an unearned membership.

``user_role`` already exists from the initial schema, so the enum column
references it with ``create_type=False`` rather than trying to CREATE TYPE
again — see the baseline's notes.

Revision ID: c4a1f70b93de
Revises: 1d7d561d6138
Create Date: 2026-08-29 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'c4a1f70b93de'
down_revision: Union[str, None] = '1d7d561d6138'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'developer_invitations',
        sa.Column('developer_id', sa.BigInteger(), nullable=False),
        sa.Column('email', sa.String(length=320), nullable=False),
        sa.Column('role', postgresql.ENUM(name='user_role', create_type=False), nullable=False),
        sa.Column('token_hash', sa.String(length=128), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('invited_by_id', sa.BigInteger(), nullable=True),
        sa.Column('accepted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('accepted_by_id', sa.BigInteger(), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.ForeignKeyConstraint(
            ['developer_id'], ['developers.id'],
            name=op.f('fk_developer_invitations_developer_id_developers'), ondelete='CASCADE',
        ),
        sa.ForeignKeyConstraint(
            ['invited_by_id'], ['users.id'],
            name=op.f('fk_developer_invitations_invited_by_id_users'), ondelete='SET NULL',
        ),
        sa.ForeignKeyConstraint(
            ['accepted_by_id'], ['users.id'],
            name=op.f('fk_developer_invitations_accepted_by_id_users'), ondelete='SET NULL',
        ),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_developer_invitations')),
    )
    op.create_index(
        op.f('ix_developer_invitations_developer_id'),
        'developer_invitations', ['developer_id'], unique=False,
    )
    op.create_index(
        op.f('ix_developer_invitations_email'), 'developer_invitations', ['email'], unique=False
    )
    op.create_index(
        op.f('ix_developer_invitations_token_hash'),
        'developer_invitations', ['token_hash'], unique=True,
    )
    op.create_index(
        'ix_developer_invitations_developer_id_email',
        'developer_invitations', ['developer_id', 'email'], unique=False,
    )


def downgrade() -> None:
    op.drop_index('ix_developer_invitations_developer_id_email', table_name='developer_invitations')
    op.drop_index(op.f('ix_developer_invitations_token_hash'), table_name='developer_invitations')
    op.drop_index(op.f('ix_developer_invitations_email'), table_name='developer_invitations')
    op.drop_index(op.f('ix_developer_invitations_developer_id'), table_name='developer_invitations')
    op.drop_table('developer_invitations')
