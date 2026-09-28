from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from app.common.exceptions import (
    BusinessException,
    bussiness_excpetion_hadler,
    http_excpetion_hadler,
    validation_excpetion_hadler,
    global_excpetion_hadler,
)

from app.config import settings

from app.api.auth import router as auth_router
from app.api.user import router as user_router

app = FastAPI(
    title=settings.APP_NAME,
    description="实验室智能预约系统后端接口",
    version="0.0.1",
)

# 登录权限验证路由
app.include_router(auth_router)

# 用户信息路由
app.include_router(user_router)

# 注册异常处理器
app.add_exception_handler(BusinessException, bussiness_excpetion_hadler)
app.add_exception_handler(HTTPException, http_excpetion_hadler)
app.add_exception_handler(RequestValidationError, validation_excpetion_hadler)

# 全局的异常兜底
app.add_exception_handler(Exception, global_excpetion_hadler)