from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.user import UserResponse
from app.utils.password import MAX_PASSWORD_BYTES


class LoginRequest(BaseModel):
    """登录请求，account 可以是用户名或邮箱"""
    account: str = Field(min_length=1, max_length=255, description="用户名或邮箱")
    password: str = Field(min_length=1, max_length=MAX_PASSWORD_BYTES)

    @field_validator("account", mode="before")
    @classmethod
    def _strip_account(cls, value: object) -> object:
        """去除首尾空白"""
        if isinstance(value, str):
            return value.strip()
        return value


class LoginResponse(BaseModel):
    token: str
    user: UserResponse


class RegisterRequest(BaseModel):
    """注册请求。

    role 与 status 一律由服务端决定，此处不接收，避免前端自封管理员。
    """

    username: str = Field(
        min_length=3,
        max_length=50,
        pattern=r"^[a-zA-Z0-9_]+$",
        description="账号，3-50 位字母、数字或下划线",
    )
    password: str = Field(
        min_length=6,
        max_length=MAX_PASSWORD_BYTES,
        description="密码，至少 6 位",
    )
    name: str | None = Field(
        default=None, max_length=50, description="姓名，不传则默认与账号一致"
    )
    email: EmailStr = Field(description="邮箱，作为登录凭证之一，不可重复")
    phone: str | None = Field(default=None, max_length=50)

    @field_validator("username", mode="before")
    @classmethod
    def _strip_username(cls, value: object) -> object:
        """去除首尾空白"""
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("password")
    @classmethod
    def _check_password_bytes(cls, value: str) -> str:
        """bcrypt 按字节截断，中文密码需按 UTF-8 字节数校验。"""
        size = len(value.encode("utf-8"))
        if size > MAX_PASSWORD_BYTES:
            raise ValueError(
                f"密码过长，UTF-8 编码后最多 {MAX_PASSWORD_BYTES} 字节"
            )
        return value

    @field_validator("name", "phone", mode="before")
    @classmethod
    def _empty_to_none(cls, value: object) -> object:
        """未填写的可选字段统一转为 None，避免写入空串。"""
        if isinstance(value, str) and not value.strip():
            return None
        return value
