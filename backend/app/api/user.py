from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user import UserUpdate
from app.services import user_service

router = APIRouter(prefix="/api/user", tags=["用户信息接口"])


@router.get("/info", response_model=Response)
async def get_user_info(current_user: User = Depends(get_current_user)):
    """获取当前登录用户信息。"""
    return Response.success(data=user_service.get_user_info(current_user))


@router.put("/update", response_model=Response)
async def update_user_info(
    update_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新用户信息。"""
    res = await user_service.update_user_info(current_user, update_data, db)
    return Response.success(message="更新成功", data=res)
