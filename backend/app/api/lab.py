from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_admin, get_current_user
from app.models.user import User
from app.schemas.lab import LabCreateRequest, LabUpdateRequest
from app.services import lab_service

router = APIRouter(prefix="/api/lab", tags=["实验室信息接口"])


@router.get("/list", response_model=Response)
async def get_lab_page(
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(default=10, ge=1, le=100, description="每页条数"),
    key_words: str | None = Query(
        default=None, description="按实验室名称或位置模糊搜索"
    ),
    status: int | None = Query(
        default=None, ge=0, le=1, description="按状态筛选：0-关闭，1-开放"
    ),
    current_user: User = Depends(get_current_user),
):
    """获取实验室分页列表"""
    res = await lab_service.get_lab_page_list(db, page, page_size, key_words, status)
    return Response.success(data=res)


@router.get("/{lab_id}", response_model=Response)
async def get_lab_detail(
    lab_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取实验室详情"""
    res = await lab_service.get_lab(db, lab_id)
    return Response.success(data=res)


@router.post("", response_model=Response)
async def create_lab(
    data: LabCreateRequest,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """创建实验室，仅管理员可访问"""
    res = await lab_service.create_lab(data, db)
    return Response.success(message="创建成功", data=res)


@router.put("/{lab_id}", response_model=Response)
async def update_lab(
    update_data: LabUpdateRequest,
    lab_id: int,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """更新实验室信息，仅管理员可访问"""
    res = await lab_service.update_lab(update_data, lab_id, db)
    return Response.success(message="更新成功", data=res)


@router.delete("/{lab_id}", response_model=Response)
async def delete_lab(
    lab_id: int,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """删除实验室，仅管理员可访问"""
    await lab_service.delete_lab(lab_id, db)
    return Response.success(message="删除成功")
