"""bank connection read ended at

Revision ID: b7d41e2c9a05
Revises: a01517bd6dc4
Create Date: 2026-12-17 21:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7d41e2c9a05'
down_revision: Union[str, Sequence[str], None] = 'a01517bd6dc4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'bank_connections', sa.Column('read_ended_at', sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('bank_connections', 'read_ended_at')
