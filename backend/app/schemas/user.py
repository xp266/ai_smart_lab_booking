from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.password import MAX_PASSWORD_BYTES


class UserResponse(BaseModel):
    """用户响应的字段"""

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


class UserUpdateRequest(BaseModel):
    """用户更新的字段，均为可选，未提交的字段保持原值。"""

    name: str | None = None
    phone: str | None = None
    email: str | None = None
    avatar: str | None = None


class PasswordUpdateRequest(BaseModel):
    """用户更新密码的请求"""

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
