import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from app.api.auth import router as auth_router
from app.api.equipment import router as equipment_router
from app.api.files import router as files_router
from app.api.health import router as health_router
from app.api.lab import router as lab_router
from app.api.reservation import router as reservation_router
from app.api.user import router as user_router
from app.common.exceptions import (
    BusinessException,
    business_exception_handler,
    global_exception_handler,
    http_exception_handler,
    validation_exception_handler,
)
from app.config import settings
from app.database import AsyncSessionLocal
from app.services import reservation_service

logger = logging.getLogger(__name__)

# 过期预约自动取消任务的执行间隔，单位秒
AUTO_CANCEL_INTERVAL = 60


async def _auto_cancel_expired_reservations() -> None:
    """后台任务：定时把结束时间已过的待审核预约置为已取消"""
    while True:
        await asyncio.sleep(AUTO_CANCEL_INTERVAL)
        try:
            async with AsyncSessionLocal() as db:
                await reservation_service.cancel_expired_reservations(db)
        except Exception:
            # 单次失败不能中断循环，否则之后的过期预约都不会再被处理
            logger.exception("自动取消过期预约失败")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动时确保上传目录存在，并启动过期预约自动取消任务"""
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    task = asyncio.create_task(_auto_cancel_expired_reservations())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title=settings.APP_NAME,
    description="实验室智能预约系统后端接口",
    version="0.0.1",
    debug=settings.DEBUG,
    lifespan=lifespan,
)


# 跨域中间件
if settings.CORS_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# 健康检查路由
app.include_router(health_router)

# 登录权限验证路由
app.include_router(auth_router)

# 用户信息路由
app.include_router(user_router)

# 文件上传路由
app.include_router(files_router)

# 实验室信息路由
app.include_router(lab_router)

# 设备信息路由
app.include_router(equipment_router)

# 预约信息路由
app.include_router(reservation_router)

# 上传文件静态访问；目录在 lifespan 中创建，因此关闭导入时的目录检查
app.mount(
    "/uploads",
    StaticFiles(directory=settings.UPLOAD_DIR, check_dir=False),
    name="uploads",
)

# 注册异常处理器
app.add_exception_handler(BusinessException, business_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# 全局的异常兜底
app.add_exception_handler(Exception, global_exception_handler)
