from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_admin, get_current_user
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


@router.get("/list", response_model=Response)
async def get_user_page(
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(default=10, ge=1, le=100, description="每页条数"),
    key_words: str | None = Query(default=None, description="按姓名或用户名模糊搜索"),
    current_admin: User = Depends(get_current_admin),
):
    """获取用户分页列表，仅管理员可访问。"""
    res = await user_service.get_user_page_list(db, page, page_size, key_words)
    return Response.success(data=res)
