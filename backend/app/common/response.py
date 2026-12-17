from typing import Any

from pydantic import BaseModel, Field


class Response(BaseModel):
    """统一封装的返回格式类

    - HTTP 状态码表示协议层结果
    - body.code 表示业务码，成功固定 200，失败与 HTTP 状态码保持一致
    - body.data 承载业务数据，失败时为 null
    """

    code: int
    message: str
    data: Any = None

    @classmethod
    def success(cls, message: str = "请求成功", data: Any = None) -> "Response":
        return cls(code=200, message=message, data=data)

    @classmethod
    def error(
        cls, code: int = 500, message: str = "请求失败", data: Any = None
    ) -> "Response":
        return cls(code=code, message=message, data=data)


class PageResponse(BaseModel):
    """分页返回格式类"""

    # 不要用可变对象做默认值，否则所有实例会共享同一个 list
    list: Any = Field(default_factory=list)
    total: int = 0
