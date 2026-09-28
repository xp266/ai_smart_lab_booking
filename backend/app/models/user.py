from app.models.base import Base
from sqlalchemy import String
from sqlalchemy.orm import mapped_column, Mapped


class User(Base):
    """用户模型，包含账号、密码、名称、角色、邮箱、手机号、头像、状态字段。"""
    __tablename__ = "users"
    __table_args__ = {"comment": "用户信息表"}
    username: Mapped[str] = mapped_column(String(50), comment="账号", nullable=False,unique=True,index=True)
    password: Mapped[str] = mapped_column(String(255), comment="密码", nullable=False)
    name: Mapped[str] = mapped_column(String(50), comment="名称", nullable=False)
    role: Mapped[str] = mapped_column(
        String(50), comment="角色：student-学生，admin-管理员", nullable=False
    )
    email: Mapped[str] = mapped_column(
        String(255), comment="邮箱", nullable=False, unique=True, index=True
    )
    phone: Mapped[str | None] = mapped_column(String(50), comment="手机号")
    avatar: Mapped[str | None] = mapped_column(String(255), comment="头像")
    signature: Mapped[str | None] = mapped_column(String(255), comment="个性签名")
    status: Mapped[int] = mapped_column(default=1, comment="状态：0-禁用，1-正常")
