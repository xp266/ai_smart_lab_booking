"""add thinking to ai messages

Revision ID: 9c1f2e4b7a31
Revises: 64091bbed4ab
Create Date: 2026-12-28 16:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9c1f2e4b7a31"
down_revision: str | Sequence[str] | None = "64091bbed4ab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "ai_messages",
        sa.Column("thinking", sa.Text(), nullable=True, comment="模型思考过程内容"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("ai_messages", "thinking")
