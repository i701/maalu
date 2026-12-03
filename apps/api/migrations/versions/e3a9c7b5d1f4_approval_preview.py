"""approvals keep the transaction they would make and what they would create

Revision ID: e3a9c7b5d1f4
Revises: c5e8a1f3b7d2
Create Date: 2026-12-03 16:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e3a9c7b5d1f4'
down_revision: Union[str, Sequence[str], None] = 'c5e8a1f3b7d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('approvals', sa.Column('preview', sa.JSON(), nullable=True))
    op.add_column('approvals', sa.Column('creates', sa.JSON(), server_default=sa.text("'[]'"), nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('approvals', 'creates')
    op.drop_column('approvals', 'preview')
