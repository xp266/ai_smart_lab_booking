from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_admin, get_current_user
from app.models.user import User
from app.schemas.reservation import (
    AuditReservationRequest,
    ReservationAvailabilityRequest,
    ReservationCreateRequest,
)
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


@router.get("/list", response_model=Response)
async def get_reservation_page_list(
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(default=10, ge=1, le=100, description="每页条数"),
    status: int | None = Query(
        default=None,
        ge=0,
        le=3,
        description="按状态筛选：0-待审核，1-已通过，2-已拒绝，3-已取消",
    ),
    current_user: User = Depends(get_current_user),
):
    """获取预约分页列表，学生只看自己，管理员看全部"""
    res = await reservation_service.get_reservation_page_list(
        db, current_user, page, page_size, status
    )
    return Response.success(data=res)


@router.get("/availability", response_model=Response)
async def get_reservation_availability(
    data: Annotated[ReservationAvailabilityRequest, Query()],
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """查询资源占用，不公开他人的预约人、备注或审核理由"""
    res = await reservation_service.get_reservation_availability(db, data)
    return Response.success(data=res)


@router.get("/{reservation_id}", response_model=Response)
async def get_reservation_detail(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """查看完整预约信息，仅本人或管理员可访问"""
    res = await reservation_service.get_reservation_detail(
        db, current_user, reservation_id
    )
    return Response.success(data=res)


@router.put("/{reservation_id}/cancel", response_model=Response)
async def cancel_reservation(
    reservation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """取消预约，仅本人待审核的预约可以取消"""
    await reservation_service.cancel_reservation(db, current_user, reservation_id)
    return Response.success(message="取消预约成功")


@router.put("/{reservation_id}/audit", response_model=Response)
async def audit_reservation(
    reservation_id: int,
    data: AuditReservationRequest,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """审核预约，仅管理员可访问"""
    await reservation_service.audit_reservation(
        db, reservation_id, data.status, data.audit_reason
    )
    return Response.success(message="审核成功")
