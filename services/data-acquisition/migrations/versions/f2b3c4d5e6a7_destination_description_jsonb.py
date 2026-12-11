"""convert destinations.description from text to jsonb

Revision ID: f2b3c4d5e6a7
Revises: e1a2b3c4d5e6
Create Date: 2026-12-10 23:25:00.000000

"""

from collections.abc import Sequence

from alembic import op

from app.core.config import config

revision: str = "f2b3c4d5e6a7"
down_revision: str | Sequence[str] | None = "e1a2b3c4d5e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Convert destinations.description from TEXT to JSONB, preserving existing text under 'overview'."""
    op.execute(f'ALTER TABLE "{SCHEMA}".destinations ALTER COLUMN description DROP DEFAULT')
    op.execute(
        f"""
        ALTER TABLE "{SCHEMA}".destinations
        ALTER COLUMN description TYPE JSONB
        USING CASE
            WHEN description IS NULL OR btrim(description) = '' THEN '{{}}'::jsonb
            WHEN left(btrim(description), 1) = '{{' THEN description::jsonb
            ELSE jsonb_build_object('overview', description)
        END
        """
    )
    op.execute(f'ALTER TABLE "{SCHEMA}".destinations ALTER COLUMN description SET DEFAULT \'{{}}\'::jsonb')


def downgrade() -> None:
    """Revert destinations.description from JSONB back to TEXT."""
    op.execute(f'ALTER TABLE "{SCHEMA}".destinations ALTER COLUMN description DROP DEFAULT')
    op.execute(
        f"""
        ALTER TABLE "{SCHEMA}".destinations
        ALTER COLUMN description TYPE TEXT
        USING CASE
            WHEN description = '{{}}'::jsonb THEN ''
            ELSE description::text
        END
        """
    )
    op.execute(f"ALTER TABLE \"{SCHEMA}\".destinations ALTER COLUMN description SET DEFAULT ''")
