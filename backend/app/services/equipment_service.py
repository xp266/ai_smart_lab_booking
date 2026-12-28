from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.exceptions import BusinessException
from app.common.response import PageResponse
from app.models.equipment import Equipment
from app.models.lab import Lab
from app.schemas.equipment import (
    EquipmentCreateRequest,
    EquipmentResponse,
    EquipmentUpdateRequest,
)

# 允许通过更新接口显式清空（置为 NULL）的可选字段
NULLABLE_FIELDS = {"description", "img", "spec"}


def _to_response(equipment: Equipment) -> EquipmentResponse:
    """把 ORM 对象转成响应模型，并带上所属实验室名称"""
    res = EquipmentResponse.model_validate(equipment)
    # 这里读取 equipment.lab 依赖调用方提前 selectinload，
    # 异步 Session 不允许在序列化阶段触发懒加载
    res.lab_name = equipment.lab.name if equipment.lab else None
    return res


async def _get_lab(db: AsyncSession, lab_id: int) -> Lab:
    """查询实验室，不存在时抛出业务异常"""
    lab = (await db.execute(select(Lab).where(Lab.id == lab_id))).scalar_one_or_none()
    if lab is None:
        raise BusinessException(message="实验室不存在")
    return lab


async def get_equipment_page_list(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    key_words: str | None = None,
    lab_id: int | None = None,
) -> PageResponse:
    """获取设备分页列表"""
    conditions = []
    if lab_id is not None:
        conditions.append(Equipment.lab_id == lab_id)
    if key_words:
        conditions.append(Equipment.name.like(f"%{key_words}%"))

    count_stmt = select(func.count()).select_from(Equipment)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = (await db.execute(count_stmt)).scalar_one()

    # selectinload 预加载所属实验室，避免逐个 item.lab 触发懒加载报错
    list_stmt = (
        select(Equipment)
        .options(selectinload(Equipment.lab))
        .where(*conditions)
        .order_by(Equipment.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = (await db.execute(list_stmt)).scalars().all()

    return PageResponse(
        list=[_to_response(item) for item in items],
        total=total,
    )


async def create_equipment(
    data: EquipmentCreateRequest, db: AsyncSession
) -> EquipmentResponse:
    """新增设备"""
    lab = await _get_lab(db, data.lab_id)

    # 同一实验室下设备名称不能重复，不同实验室允许同名
    existing = await db.execute(
        select(Equipment.id).where(
            Equipment.lab_id == data.lab_id,
            Equipment.name == data.name,
        )
    )
    if existing.first() is not None:
        raise BusinessException(message="该实验室已存在同名设备", code=409)

    equipment = Equipment(**data.model_dump())
    db.add(equipment)
    await db.commit()
    await db.refresh(equipment)

    res = EquipmentResponse.model_validate(equipment)
    res.lab_name = lab.name
    return res


async def update_equipment(
    data: EquipmentUpdateRequest, equipment_id: int, db: AsyncSession
) -> EquipmentResponse:
    """更新设备信息"""
    equipment = (
        await db.execute(select(Equipment).where(Equipment.id == equipment_id))
    ).scalar_one_or_none()
    if equipment is None:
        raise BusinessException(message="实验室设备不存在")

    # exclude_unset：未提交的字段不动；可选字段传 null 表示清空，
    # 必填字段传 null 视为未提交，避免写入数据库 NOT NULL 列
    payload = data.model_dump(exclude_unset=True)
    payload = {
        field: value
        for field, value in payload.items()
        if value is not None or field in NULLABLE_FIELDS
    }

    target_lab_id = payload.get("lab_id", equipment.lab_id)
    target_name = payload.get("name", equipment.name)
    lab = await _get_lab(db, target_lab_id)

    existing = await db.execute(
        select(Equipment.id).where(
            Equipment.lab_id == target_lab_id,
            Equipment.name == target_name,
            Equipment.id != equipment_id,
        )
    )
    if existing.first() is not None:
        raise BusinessException(message="该实验室已存在同名设备", code=409)

    for field, value in payload.items():
        setattr(equipment, field, value)
    await db.commit()
    await db.refresh(equipment)

    res = EquipmentResponse.model_validate(equipment)
    res.lab_name = lab.name
    return res


async def delete_equipment(equipment_id: int, db: AsyncSession) -> None:
    """删除设备"""
    equipment = (
        await db.execute(select(Equipment).where(Equipment.id == equipment_id))
    ).scalar_one_or_none()
    if equipment is None:
        raise BusinessException(message="实验室设备不存在")
    await db.delete(equipment)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise BusinessException(
            message="设备存在预约记录，请改为停用设备", code=409
        ) from None
