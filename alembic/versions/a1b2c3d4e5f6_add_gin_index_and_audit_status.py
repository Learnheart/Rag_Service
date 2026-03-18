"""Thêm GIN index cho chunks.metadata và cột status/error_message cho audit_logs

Revision ID: a1b2c3d4e5f6
Revises: d3fb6550d5bb
Create Date: 2026-03-16 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, None] = 'd3fb6550d5bb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # GIN index cho truy vấn JSONB metadata trên bảng chunks
    op.create_index(
        'idx_chunks_metadata_gin',
        'chunks',
        ['metadata'],
        postgresql_using='gin',
    )

    # Thêm cột status và error_message cho audit_logs (chuẩn bị cho audit mở rộng)
    op.add_column('audit_logs', sa.Column('status', sa.String(20), nullable=False, server_default='SUCCESS'))
    op.add_column('audit_logs', sa.Column('error_message', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('audit_logs', 'error_message')
    op.drop_column('audit_logs', 'status')
    op.drop_index('idx_chunks_metadata_gin', table_name='chunks')
