from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.utils.password import MAX_PASSWORD_BYTES


class UserResponse(BaseModel):
    """用户响应的字段。"""

    id: int
    username: str
    name: str
    role: str
    phone: str | None = None
    email: str
    avatar: str | None = None
    signature: str | None = None
    status: int

    # ORM对象直接给Pydantic模型，不用手动转字典
    model_config = ConfigDict(from_attributes=True)


class UserCreateRequest(BaseModel):
    """新增用户的请求。"""

    username: str = Field(min_length=1, max_length=50, description="账号，不可重复")
    password: str = Field(
        default="123456",
        min_length=6,
        max_length=MAX_PASSWORD_BYTES,
        description="密码，至少 6 位，不传默认为 123456",
    )
    name: str | None = Field(
        default=None, max_length=50, description="姓名，不传则默认与账号一致"
    )
    # 数据库 email 为 NOT NULL 且有唯一索引，必须由前端传入
    email: EmailStr = Field(description="邮箱，不可重复")
    phone: str | None = Field(default=None, max_length=50)
    avatar: str | None = Field(default=None, max_length=255)
    role: str = Field(default="student", pattern=r"^(student|admin)$")
    status: int = Field(default=1, ge=0, le=1)

    @field_validator("username", mode="before")
    @classmethod
    def _strip_username(cls, value: object) -> object:
        """去除首尾空白。"""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("password")
    @classmethod
    def _check_password_bytes(cls, value: str) -> str:
        """bcrypt 上限是字节数，中文密码按 UTF-8 计算。"""
        if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise ValueError(f"密码过长，UTF-8 编码后最多 {MAX_PASSWORD_BYTES} 字节")
        return value

    @field_validator("name", "phone", "avatar", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        """未填写的可选字段统一转为 None，避免写入空串。"""
        if isinstance(value, str) and not value.strip():
            return None
        return value


class UserUpdateRequest(BaseModel):
    """用户更新的字段，均为可选，未提交的字段保持原值。"""

    name: str | None = Field(default=None, max_length=50)
    phone: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    avatar: str | None = Field(default=None, max_length=255)
    role: str | None = Field(default=None, pattern=r"^(student|admin)$")
    status: int | None = Field(default=None, ge=0, le=1)


class PasswordUpdateRequest(BaseModel):
    """用户更新密码的请求。"""

    old_password: str = Field(min_length=1, max_length=MAX_PASSWORD_BYTES)
    new_password: str = Field(
        min_length=6,
        max_length=MAX_PASSWORD_BYTES,
        description="新密码，至少 6 位",
    )

    @field_validator("new_password")
    @classmethod
    def _check_password_bytes(cls, value: str) -> str:
        """bcrypt 上限是字节数，中文密码按 UTF-8 计算。"""
        if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise ValueError(f"密码过长，UTF-8 编码后最多 {MAX_PASSWORD_BYTES} 字节")
        return value
