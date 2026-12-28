"""merge_heads_after_pr11

Revision ID: 4693f2fbe418
Revises: 9560e33e58e8, c3d4e5f6a7b9
Create Date: 2026-12-28 20:56:50.934385

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "4693f2fbe418"
down_revision: str | Sequence[str] | None = ("9560e33e58e8", "c3d4e5f6a7b9")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
