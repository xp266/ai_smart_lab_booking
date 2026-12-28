"""Add reservation audit feedback and expand reservation remarks.

Revision ID: c91e73a4d620
Revises: b3f5a1c9d204
"""

from alembic import op
import sqlalchemy as sa

revision = "c91e73a4d620"
down_revision = "b3f5a1c9d204"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("reservations", "ai_reservation_forms"):
        op.alter_column(
            table,
            "remark",
            existing_type=sa.String(255),
            type_=sa.Text(),
            existing_nullable=True,
            existing_comment="备注",
        )
    op.add_column(
        "reservations",
        sa.Column(
            "audit_reason", sa.Text(), nullable=True, comment="审核理由，预约人可见"
        ),
    )
    op.add_column(
        "reservations",
        sa.Column("audited_at", sa.DateTime(), nullable=True, comment="审核时间"),
    )


def downgrade() -> None:
    # 保留 Text 备注，避免回退时截断已经保存的长备注。
    op.drop_column("reservations", "audited_at")
    op.drop_column("reservations", "audit_reason")
