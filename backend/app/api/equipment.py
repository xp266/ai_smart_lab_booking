from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.dependencies.auth import get_current_admin, get_current_user
from app.models.user import User
from app.schemas.equipment import EquipmentCreateRequest, EquipmentUpdateRequest
from app.services import equipment_service

router = APIRouter(prefix="/api/equipment", tags=["实验室设备信息接口"])


@router.get("/list", response_model=Response)
async def get_equipment_list(
    db: AsyncSession = Depends(get_db),
    page: int = Query(default=1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(default=10, ge=1, le=100, description="每页条数"),
    key_words: str | None = Query(default=None, description="按设备名称模糊搜索"),
    lab_id: int | None = Query(default=None, ge=1, description="按所属实验室筛选"),
    current_user: User = Depends(get_current_user),
):
    """获取设备分页列表"""
    res = await equipment_service.get_equipment_page_list(
        db, page, page_size, key_words, lab_id
    )
    return Response.success(data=res)


@router.post("", response_model=Response)
async def create_equipment(
    data: EquipmentCreateRequest,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """新增设备，仅管理员可访问"""
    res = await equipment_service.create_equipment(data, db)
    return Response.success(message="创建成功", data=res)


@router.put("/{equipment_id}", response_model=Response)
async def update_equipment(
    update_data: EquipmentUpdateRequest,
    equipment_id: int,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """更新设备信息，仅管理员可访问"""
    res = await equipment_service.update_equipment(update_data, equipment_id, db)
    return Response.success(message="更新成功", data=res)


@router.delete("/{equipment_id}", response_model=Response)
async def delete_equipment(
    equipment_id: int,
    current_admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """删除设备，仅管理员可访问"""
    await equipment_service.delete_equipment(equipment_id, db)
    return Response.success(message="删除成功")
