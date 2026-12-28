"""add timeline to ai messages

Revision ID: b3f5a1c9d204
Revises: 9c1f2e4b7a31
Create Date: 2026-12-28 18:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b3f5a1c9d204"
down_revision: str | Sequence[str] | None = "9c1f2e4b7a31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "ai_messages",
        sa.Column(
            "timeline",
            sa.JSON(),
            nullable=True,
            comment="思考与工具按发生顺序排列的过程时间线",
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("ai_messages", "timeline")
