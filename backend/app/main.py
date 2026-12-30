import asyncio
import logging
import threading
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.common.exceptions import register_exception_handlers
from app.config import settings
from app.services import reservation_service
from app.services.agent import kb_service, models_dev_service
from app.services.file_service import UPLOAD_DIR

logger = logging.getLogger(__name__)

CORS_ALLOW_METHODS = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
CORS_ALLOW_HEADERS = ["Accept", "Authorization", "Content-Type"]


def _warmup_kb() -> None:
    """后台预热向量库，加载向量模型耗时较长，不能阻塞端口监听"""
    try:
        kb_service.warmup()
    except Exception:
        logger.exception("向量库预热失败，服务继续启动")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动时创建上传目录、后台预热向量库、加载模型价格目录并启动后台任务"""
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    # 向量库预热放到后台守护线程：uvicorn 要等 lifespan 启动完成才开始监听端口
    threading.Thread(target=_warmup_kb, name="kb-warmup", daemon=True).start()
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


def create_app() -> FastAPI:
    """应用装配：中间件、路由、静态目录与异常处理器"""
    app = FastAPI(
        title=settings.APP_NAME,
        description="实验室智能预约系统后端接口",
        version="0.0.1",
        debug=False,
        lifespan=lifespan,
    )
    if settings.CORS_ORIGINS:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.CORS_ORIGINS,
            allow_credentials=False,
            allow_methods=CORS_ALLOW_METHODS,
            allow_headers=CORS_ALLOW_HEADERS,
            max_age=600,
        )
    app.include_router(api_router)
    # 上传文件静态访问；目录在 lifespan 中创建，因此关闭导入时的目录检查
    app.mount(
        "/uploads",
        StaticFiles(directory=UPLOAD_DIR, check_dir=False),
        name="uploads",
    )
    register_exception_handlers(app)
    return app


app = create_app()
