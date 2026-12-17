from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class User(Base):
    """用户模型"""

    __tablename__ = "users"
    __table_args__ = {"comment": "用户信息表"}
    username: Mapped[str] = mapped_column(
        String(50), nullable=False, unique=True, index=True, comment="账号"
    )
    password: Mapped[str] = mapped_column(String(255), nullable=False, comment="密码")
    name: Mapped[str] = mapped_column(String(50), nullable=False, comment="名称")
    role: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="角色：student-学生，admin-管理员"
    )
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True, comment="邮箱"
    )
    phone: Mapped[str | None] = mapped_column(String(50), comment="手机号")
    avatar: Mapped[str | None] = mapped_column(String(255), comment="头像")
    signature: Mapped[str | None] = mapped_column(String(255), comment="个性签名")
    status: Mapped[int] = mapped_column(default=1, comment="状态：0-禁用，1-正常")
