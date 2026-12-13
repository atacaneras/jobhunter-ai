"""add performance indexes

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_jobs_source_is_active",
        "jobs",
        ["source", "is_active"],
        unique=False,
    )
    op.create_index(
        "ix_jobs_active_published_at",
        "jobs",
        ["is_active", "published_at"],
        unique=False,
    )
    op.create_index(
        "ix_applications_user_updated_at",
        "applications",
        ["user_id", "updated_at"],
        unique=False,
    )
    op.create_index(
        "ix_source_sync_events_source_started_at",
        "source_sync_events",
        ["source", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_source_sync_events_source_started_at",
        table_name="source_sync_events",
    )
    op.drop_index(
        "ix_applications_user_updated_at",
        table_name="applications",
    )
    op.drop_index("ix_jobs_active_published_at", table_name="jobs")
    op.drop_index("ix_jobs_source_is_active", table_name="jobs")
