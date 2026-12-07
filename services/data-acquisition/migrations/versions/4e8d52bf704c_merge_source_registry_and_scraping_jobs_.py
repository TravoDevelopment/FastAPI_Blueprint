"""merge source registry and scraping jobs heads

Revision ID: 4e8d52bf704c
Revises: 79b0274862f7, c5e9f2b3a1d4
Create Date: 2026-12-04 17:40:43.808843

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = '4e8d52bf704c'
down_revision: str | Sequence[str] | None = ('79b0274862f7', 'c5e9f2b3a1d4')
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
