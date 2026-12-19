from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.reservation import ReservationCreateRequest
from app.services import reservation_service

router = APIRouter(prefix="/api/reservation", tags=["预约相关接口"])


@router.post("", response_model=Response)
async def create_reservation(
    data: ReservationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建预约，登录用户可访问"""
    await reservation_service.create_reservation(db, current_user, data)
    return Response.success(message="预约成功")
