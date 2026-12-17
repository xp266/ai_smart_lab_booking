from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.lab import Lab


class Equipment(Base):
    """实验室设备模型"""

    __tablename__ = "equipments"
    __table_args__ = {"comment": "实验室设备表"}

    lab_id: Mapped[int] = mapped_column(
        ForeignKey("labs.id"), nullable=False, comment="所属实验室"
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False, comment="设备名称")
    description: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="说明"
    )
    img: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="图片")
    spec: Mapped[str | None] = mapped_column(
        String(100), nullable=True, comment="型号规格"
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, comment="数量")
    status: Mapped[int] = mapped_column(default=1, comment="状态：0-维修，1-正常")

    lab: Mapped[Lab] = relationship()
