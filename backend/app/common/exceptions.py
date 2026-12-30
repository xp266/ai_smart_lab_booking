import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.common.response import Response

logger = logging.getLogger(__name__)


class BusinessException(Exception):
    """业务异常类"""

    def __init__(self, message: str, code: int = 400, status_code: int | None = None):
        self.message = message
        self.code = code
        if status_code is None:
            status_code = code if 100 <= code <= 599 else 400
        self.status_code = status_code
        super().__init__(message)


async def business_exception_handler(
    request: Request, exc: BusinessException
) -> JSONResponse:
    """业务异常处理器：HTTP 状态码与业务码一并透出"""
    return JSONResponse(
        status_code=exc.status_code,
        content=Response.error(code=exc.code, message=exc.message).model_dump(),
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """HTTP 异常处理器：覆盖框架层抛出的 404 / 405，保证信封统一"""
    return JSONResponse(
        status_code=exc.status_code,
        content=Response.error(
            code=exc.status_code, message=str(exc.detail)
        ).model_dump(),
    )


async def database_exception_handler(
    request: Request, exc: OperationalError | InterfaceError
) -> JSONResponse:
    """数据库连接异常处理器：返回明确的 JSON 提示，避免被误判为网络异常"""
    logger.exception("数据库访问失败: %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=503,
        content=Response.error(
            code=503, message="数据库连接异常，请稍后重试"
        ).model_dump(),
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """参数异常处理器：把出错字段一并返回，便于前端定位"""
    errors = [
        {
            "field": ".".join(str(part) for part in err.get("loc", ())[1:]),
            "message": err.get("msg", ""),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content=Response.error(
            code=422, message="请求参数校验错误", data=errors
        ).model_dump(),
    )


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """全局兜底处理器：对外隐藏细节，对内记录完整堆栈"""
    logger.exception("未处理异常: %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content=Response.error(code=500, message="服务器内部错误").model_dump(),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """统一注册业务、数据库、参数与全局异常处理器"""
    app.add_exception_handler(BusinessException, business_exception_handler)
    app.add_exception_handler(OperationalError, database_exception_handler)
    app.add_exception_handler(InterfaceError, database_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, global_exception_handler)
