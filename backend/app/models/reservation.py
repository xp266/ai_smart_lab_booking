from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.equipment import Equipment
from app.models.lab import Lab
from app.models.user import User


class Reservation(Base):
    """实验室预约模型"""

    __tablename__ = "reservations"
    __table_args__ = {"comment": "预约信息"}

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"), nullable=False, comment="预约人"
    )
    lab_id: Mapped[int] = mapped_column(
        ForeignKey("labs.id"), nullable=False, comment="实验室"
    )
    equipment_id: Mapped[int | None] = mapped_column(
        ForeignKey("equipments.id"), nullable=True, comment="设备，空表示预约实验室"
    )
    date: Mapped[str] = mapped_column(String(20), nullable=False, comment="预约日期")
    start_time: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="开始时间"
    )
    end_time: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="结束时间"
    )
    remark: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="备注"
    )
    status: Mapped[int] = mapped_column(
        default=0, comment="预约状态 0待审核，1已通过，2已拒绝，3已取消"
    )

    user: Mapped[User] = relationship()
    lab: Mapped[Lab] = relationship()
    equipment: Mapped[Equipment | None] = relationship()
