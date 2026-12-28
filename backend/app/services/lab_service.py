from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.common.response import PageResponse
from app.models.lab import Lab
from app.schemas.lab import (
    LabCreateRequest,
    LabResponse,
    LabUpdateRequest,
    validate_opening_hours,
)
from app.utils.datetime_utils import normalize_time

# 允许通过更新接口显式清空（置为 NULL）的可选字段
NULLABLE_FIELDS = {"location", "open_time", "close_time", "description", "img"}


async def get_lab_page_list(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    key_words: str | None = None,
    status: int | None = None,
) -> PageResponse:
    """获取实验室分页列表"""
    conditions = []
    if key_words:
        keyword = f"%{key_words}%"
        conditions.append(or_(Lab.name.like(keyword), Lab.location.like(keyword)))
    if status is not None:
        conditions.append(Lab.status == status)

    count_stmt = select(func.count()).select_from(Lab)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = (await db.execute(count_stmt)).scalar_one()

    list_stmt = (
        select(Lab)
        .where(*conditions)
        .order_by(Lab.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = (await db.execute(list_stmt)).scalars().all()

    return PageResponse(
        list=[LabResponse.model_validate(item) for item in items],
        total=total,
    )


async def get_lab(db: AsyncSession, lab_id: int) -> LabResponse:
    """获取实验室详情"""
    lab = (await db.execute(select(Lab).where(Lab.id == lab_id))).scalar_one_or_none()
    if lab is None:
        raise BusinessException(message="实验室不存在")
    return LabResponse.model_validate(lab)


async def create_lab(data: LabCreateRequest, db: AsyncSession) -> LabResponse:
    """新增实验室"""
    existing = await db.execute(select(Lab.id).where(Lab.name == data.name))
    if existing.first() is not None:
        raise BusinessException(message="实验室名称已存在", code=409)

    lab = Lab(**data.model_dump())
    db.add(lab)
    await db.commit()
    await db.refresh(lab)
    return LabResponse.model_validate(lab)


async def update_lab(
    data: LabUpdateRequest, lab_id: int, db: AsyncSession
) -> LabResponse:
    """更新实验室信息"""
    lab = (await db.execute(select(Lab).where(Lab.id == lab_id))).scalar_one_or_none()
    if lab is None:
        raise BusinessException(message="实验室不存在")

    # exclude_unset：未提交的字段不动；可选字段传 null 表示清空，
    # 必填字段传 null 视为未提交，避免写入数据库 NOT NULL 列
    payload = data.model_dump(exclude_unset=True)
    payload = {
        field: value
        for field, value in payload.items()
        if value is not None or field in NULLABLE_FIELDS
    }

    if "name" in payload:
        existing = await db.execute(
            select(Lab.id).where(Lab.name == payload["name"], Lab.id != lab_id)
        )
        if existing.first() is not None:
            raise BusinessException(message="实验室名称已存在", code=409)

    try:
        validate_opening_hours(
            payload.get("open_time", normalize_time(lab.open_time)),
            payload.get("close_time", normalize_time(lab.close_time)),
        )
    except ValueError as exc:
        raise BusinessException(message=str(exc)) from exc
    for field, value in payload.items():
        setattr(lab, field, value)
    await db.commit()
    await db.refresh(lab)
    return LabResponse.model_validate(lab)


async def delete_lab(lab_id: int, db: AsyncSession) -> None:
    """删除实验室"""
    lab = (await db.execute(select(Lab).where(Lab.id == lab_id))).scalar_one_or_none()
    if lab is None:
        raise BusinessException(message="实验室不存在")
    await db.delete(lab)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise BusinessException(
            message="实验室存在关联设备或预约记录，请改为关闭实验室", code=409
        ) from None
