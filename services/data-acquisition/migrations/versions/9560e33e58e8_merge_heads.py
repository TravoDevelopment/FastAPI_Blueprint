"""merge_heads

Revision ID: 9560e33e58e8
Revises: 79b0274862f7, e8a4b2c3d4f6
Create Date: 2026-12-26 09:31:48.387879

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "9560e33e58e8"
down_revision: str | Sequence[str] | None = ("79b0274862f7", "e8a4b2c3d4f6")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
