from datetime import datetime, timezone

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """当前 UTC 时间。
    数据库列为 naive DateTime，统一存 UTC，避免服务器时区变更导致
    时间数据错乱（与 JWT 的 exp 语义保持一致）。
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    """基础模型，包含 ID、创建时间、更新时间字段。"""
    id: Mapped[int] = mapped_column(
        primary_key=True, autoincrement=True, comment="主键ID", sort_order=-1
    )
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, comment="创建时间", sort_order=1
    )
    update_time: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, comment="更新时间", sort_order=2
    )
