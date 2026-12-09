"""watches (alarms) and custom tools

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-09 18:10:00
"""
import sqlalchemy as sa
from alembic import op

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('watches',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('kind', sa.String(length=32), nullable=False),
    sa.Column('label', sa.String(length=200), nullable=False),
    sa.Column('query', sa.String(length=500), nullable=False),
    sa.Column('connection', sa.String(length=120), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('seen_ids', sa.JSON(), nullable=False),
    sa.Column('last_checked_at', sa.DateTime(), nullable=True),
    sa.Column('last_error', sa.Text(), nullable=False),
    sa.Column('hits', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('workspace_id', sa.String(length=36), server_default='', nullable=False),
    sa.Column('created_by', sa.String(length=36), server_default='', nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_watches_workspace_id'), 'watches', ['workspace_id'], unique=False)
    op.create_table('custom_tools',
    sa.Column('id', sa.String(length=36), nullable=False),
    sa.Column('name', sa.String(length=64), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('config', sa.JSON(), nullable=False),
    sa.Column('secret_enc', sa.Text(), nullable=False),
    sa.Column('enabled', sa.Boolean(), nullable=False),
    sa.Column('scope', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('workspace_id', sa.String(length=36), server_default='', nullable=False),
    sa.Column('created_by', sa.String(length=36), server_default='', nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('workspace_id', 'name', name='uq_custom_tools_workspace_name')
    )
    op.create_index(op.f('ix_custom_tools_workspace_id'), 'custom_tools', ['workspace_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_custom_tools_workspace_id'), table_name='custom_tools')
    op.drop_table('custom_tools')
    op.drop_index(op.f('ix_watches_workspace_id'), table_name='watches')
    op.drop_table('watches')
