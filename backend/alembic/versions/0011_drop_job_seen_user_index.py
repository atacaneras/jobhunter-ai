"""drop redundant job_seen user index

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-16 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = "0011"
down_revision: Union[str, Sequence[str], None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_job_seen_user_id")


def downgrade() -> None:
    # Redundant with primary key; intentionally no-op.
    pass
