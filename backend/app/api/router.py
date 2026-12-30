from fastapi import APIRouter

from app.api.ai import router as ai_router
from app.api.ai_usage import router as ai_usage_router
from app.api.auth import router as auth_router
from app.api.equipment import router as equipment_router
from app.api.files import router as files_router
from app.api.health import router as health_router
from app.api.lab import router as lab_router
from app.api.reservation import router as reservation_router
from app.api.user import router as user_router

api_router = APIRouter()

for router in (
    health_router,
    auth_router,
    user_router,
    files_router,
    lab_router,
    equipment_router,
    reservation_router,
    ai_router,
    ai_usage_router,
):
    api_router.include_router(router)
