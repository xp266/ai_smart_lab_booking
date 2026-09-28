from pydantic import BaseModel, ConfigDict


class UserResponse(BaseModel):
    """用户响应的字段"""
    id: int
    username: str
    name: str
    role: str
    phone: str | None = None
    email: str | None = None
    avatar: str | None = None
    signature: str | None = None
    status: int

    # ORM对象直接给Pydantic模型，不用手动转字典
    model_config = ConfigDict(from_attributes=True)