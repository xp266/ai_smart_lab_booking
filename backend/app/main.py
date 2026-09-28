from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from app.api.auth import router as auth_router
from app.api.user import router as user_router
from app.common.exceptions import (
    BusinessException,
    business_exception_handler,
    global_exception_handler,
    http_exception_handler,
    validation_exception_handler,
)
from app.config import settings

app = FastAPI(
    title=settings.APP_NAME,
    description="实验室智能预约系统后端接口",
    version="0.0.1",
    debug=settings.DEBUG,
)

# 跨域：开发期允许前端 Vite 调试服务器访问
if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# 登录权限验证路由
app.include_router(auth_router)

# 用户信息路由
app.include_router(user_router)

# 注册异常处理器
app.add_exception_handler(BusinessException, business_exception_handler)
# 使用 Starlette 的 HTTPException：FastAPI 的 HTTPException 继承自它，
# 注册父类才能同时接住框架层抛出的 404 / 405
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# 全局的异常兜底
app.add_exception_handler(Exception, global_exception_handler)
