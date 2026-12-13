from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user import PasswordUpdateRequest, UserUpdateRequest
from app.services import user_service

router = APIRouter(prefix="/api/user", tags=["用户信息接口"])


@router.get("/me", response_model=Response)
async def get_user_info(current_user: User = Depends(get_current_user)):
    """获取当前登录用户信息。"""
    return Response.success(data=user_service.get_user_info(current_user))


@router.put("/me", response_model=Response)
async def update_user_info(
    update_data: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新当前登录用户信息。"""
    res = await user_service.update_user_info(update_data, current_user, db)
    return Response.success(message="更新成功", data=res)


@router.put("/password", response_model=Response)
async def update_password(
    update_data: PasswordUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新当前登录用户密码。"""
    await user_service.update_password(update_data, current_user, db)
    return Response.success(message="密码修改成功")
