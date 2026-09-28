from fastapi import FastAPI

from app.config import settings

from app.api.auth import router as auth_router


app = FastAPI(
    title=settings.APP_NAME,
    description="实验室智能预约系统后端接口",
    version="0.1.0",
)

app.include_router(auth_router)
