from typing import Any

from pydantic import BaseModel


class Response(BaseModel):
    """统一封装的返回格式。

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
    def error(cls, code: int = 500, message: str = "请求失败", data: Any = None) -> "Response":
        return cls(code=code, message=message, data=data)
