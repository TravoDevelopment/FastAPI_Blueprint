"""add version column to registry_embeddings and outbox_events

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
Create Date: 2026-12-31 13:26:00.000000

"""

from collections.abc import Sequence

from alembic import op

from app.core.config import config

revision: str = "b9c0d1e2f3a4"
down_revision: str | Sequence[str] | None = "a8b9c0d1e2f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Ensure AuditColumnsMixin.version exists on registry_embeddings and outbox_events."""
    op.execute(
        f'ALTER TABLE "{SCHEMA}".registry_embeddings ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1'
    )
    op.execute(f'ALTER TABLE "{SCHEMA}".outbox_events ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1')


def downgrade() -> None:
    """No-op: version belongs to AuditColumnsMixin."""
    pass
