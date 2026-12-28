"""Add indexes for reservation availability, lists and expiry scans.

Revision ID: e428bc315902
Revises: c91e73a4d620
"""

from alembic import op
from sqlalchemy import inspect

revision = "e428bc315902"
down_revision = "c91e73a4d620"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_reservation_resource_date_status",
        "reservations",
        ["lab_id", "equipment_id", "date", "status", "start_time"],
    )
    op.create_index(
        "ix_reservation_user_status_id",
        "reservations",
        ["user_id", "status", "id"],
    )
    op.create_index(
        "ix_reservation_status_date_end",
        "reservations",
        ["status", "date", "end_time"],
    )
    # 回退时为外键补的索引已被复合索引覆盖，重新升级时清理。
    indexes = {
        item["name"] for item in inspect(op.get_bind()).get_indexes("reservations")
    }
    for column in ("user_id", "lab_id"):
        name = f"ix_reservation_fk_{column}"
        if name in indexes:
            op.drop_index(name, table_name="reservations")


def downgrade() -> None:
    # MySQL 可能在创建复合索引时移除自动生成的外键索引；先恢复支持索引。
    removing = {
        "ix_reservation_status_date_end",
        "ix_reservation_user_status_id",
        "ix_reservation_resource_date_status",
    }
    indexes = inspect(op.get_bind()).get_indexes("reservations")
    for column in ("user_id", "lab_id"):
        if not any(
            item["name"] not in removing and item["column_names"][0] == column
            for item in indexes
        ):
            op.create_index(f"ix_reservation_fk_{column}", "reservations", [column])
    for name in (
        "ix_reservation_status_date_end",
        "ix_reservation_user_status_id",
        "ix_reservation_resource_date_status",
    ):
        op.drop_index(name, table_name="reservations")
