import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from app.api.ai import router as ai_router
from app.api.ai_usage import router as ai_usage_router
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
from app.services import kb_service, models_dev_service, reservation_service

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动时创建上传目录、预热向量库、加载模型价格目录并启动后台任务"""
    settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    # 预热向量库：把模型加载与首次检索挪到启动阶段，避免拖慢首个请求触发前端超时
    try:
        await asyncio.to_thread(kb_service.warmup)
    except Exception:
        logger.exception("向量库预热失败，服务继续启动")
    # 先读本地价格目录缓存，拉取更新交给后台任务，避免外部网络拖慢启动
    try:
        await asyncio.to_thread(models_dev_service.load_cache)
    except Exception:
        logger.exception("加载模型价格目录缓存失败")
    expire_task = asyncio.create_task(reservation_service.run_expire_scan())
    price_task = asyncio.create_task(models_dev_service.run_refresh_loop())
    try:
        yield
    finally:
        # 关闭项目时同时取消异步任务
        for task in (expire_task, price_task):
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

# 大模型路由
app.include_router(ai_router)

# AI 用量流水路由
app.include_router(ai_usage_router)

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
