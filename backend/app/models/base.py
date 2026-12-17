from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utc_now() -> datetime:
    """当前 UTC 时间"""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    """基础模型"""

    id: Mapped[int] = mapped_column(
        primary_key=True, autoincrement=True, sort_order=-1, comment="主键ID"
    )
    create_time: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, sort_order=1, comment="创建时间"
    )
    update_time: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, sort_order=2, comment="更新时间"
    )
