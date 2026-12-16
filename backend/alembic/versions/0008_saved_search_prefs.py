"""saved search notification prefs

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-16 16:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008"
down_revision: Union[str, Sequence[str], None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("saved_searches", sa.Column("notify_in_app", sa.Boolean(), nullable=False, server_default=sa.text("true")))
    op.add_column("saved_searches", sa.Column("notify_email", sa.Boolean(), nullable=False, server_default=sa.text("true")))
    op.add_column("saved_searches", sa.Column("frequency", sa.String(), nullable=False, server_default="instant"))


def downgrade() -> None:
    op.drop_column("saved_searches", "frequency")
    op.drop_column("saved_searches", "notify_email")
    op.drop_column("saved_searches", "notify_in_app")
