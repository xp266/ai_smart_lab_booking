from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession


async def paginate(
    db: AsyncSession,
    model: type[Any],
    *,
    page: int = 1,
    page_size: int = 10,
    conditions: tuple[Any, ...] | list[Any] = (),
    order_by: tuple[Any, ...] | list[Any] = (),
    options: tuple[Any, ...] | list[Any] = (),
) -> tuple[int, list[Any]]:
    """统一执行 count + 分页列表查询，避免各 service 重复拼装分页语句"""
    count_stmt = select(func.count()).select_from(model)
    list_stmt = select(model)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
        list_stmt = list_stmt.where(*conditions)
    if options:
        list_stmt = list_stmt.options(*options)
    if order_by:
        list_stmt = list_stmt.order_by(*order_by)

    total = (await db.execute(count_stmt)).scalar_one()
    rows = await db.execute(
        list_stmt.offset((page - 1) * page_size).limit(page_size)
    )
    return int(total or 0), list(rows.scalars().all())
