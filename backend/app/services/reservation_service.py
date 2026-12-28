import asyncio
import logging
from datetime import datetime

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.exceptions import BusinessException
from app.common.response import PageResponse
from app.database import AsyncSessionLocal
from app.models.base import utc_now
from app.models.equipment import Equipment
from app.models.lab import Lab
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.reservation import (
    ReservationAvailabilityRequest,
    ReservationAvailabilityResponse,
    ReservationBusySlot,
    ReservationCreateRequest,
    ReservationResponse,
    ReservationTimeSlot,
)
from app.utils.datetime_utils import business_now, normalize_time

logger = logging.getLogger(__name__)

# 过期预约扫描间隔，单位秒
EXPIRE_SCAN_INTERVAL = 60


def _to_response(reservation: Reservation) -> ReservationResponse:
    """把 ORM 对象转成响应模型，并带上关联的用户、实验室、设备名称"""
    res = ReservationResponse.model_validate(reservation)
    # 这里读取关联对象依赖调用方提前 selectinload，
    # 异步 Session 不允许在序列化阶段触发懒加载
    res.user_name = reservation.user.name if reservation.user else None
    res.lab_name = reservation.lab.name if reservation.lab else None
    res.equipment_name = reservation.equipment.name if reservation.equipment else None
    res.type = "设备" if reservation.equipment_id is not None else "实验室"
    return res


async def _get_reservation_target(
    db: AsyncSession,
    lab_id: int,
    equipment_id: int | None,
    *,
    lock_target: bool = False,
) -> tuple[Lab, Equipment | None]:
    """查询和提交共用资源校验，设备正常不等于时段空闲"""
    lab_stmt = select(Lab).where(Lab.id == lab_id)
    if lock_target:
        lab_stmt = lab_stmt.with_for_update().execution_options(populate_existing=True)
    lab = (await db.execute(lab_stmt)).scalar_one_or_none()
    if lab is None:
        raise BusinessException(message="实验室不存在")
    if lab.status != 1:
        raise BusinessException(message="实验室已关闭")
    equipment: Equipment | None = None
    # equipment_id 不为空表示预约实验室设备，为空表示只预约实验室
    if equipment_id is not None:
        equipment_stmt = select(Equipment).where(Equipment.id == equipment_id)
        if lock_target:
            equipment_stmt = equipment_stmt.with_for_update().execution_options(
                populate_existing=True
            )
        equipment = (await db.execute(equipment_stmt)).scalar_one_or_none()
        if equipment is None:
            raise BusinessException(message="实验室设备不存在")
        if equipment.status != 1:
            raise BusinessException(message="实验室设备正在维修")
        if equipment.lab_id != lab_id:
            raise BusinessException(message="设备不属于该实验室")
    return lab, equipment


def _time_unavailable_reason(
    lab: Lab, date: str, start_time: str, end_time: str, now: datetime
) -> str | None:
    if date < now.strftime("%Y-%m-%d"):
        return "预约日期不能早于当前日期"
    if end_time <= start_time:
        return "结束时间必须晚于开始时间"
    if date == now.strftime("%Y-%m-%d") and start_time < now.strftime("%H:%M"):
        return "预约时间不能早于当前时间"
    open_time, close_time = (
        normalize_time(lab.open_time),
        normalize_time(lab.close_time),
    )
    if open_time and start_time < open_time:
        return "预约时间不能早于实验室开放时间"
    if close_time and end_time > close_time:
        return "预约时间不能晚于实验室关闭时间"
    return None


async def _get_busy_reservations(
    db: AsyncSession,
    data: ReservationAvailabilityRequest,
    *,
    current_read: bool = False,
) -> list[Reservation]:
    """查询所有用户的占用，只返回内部记录，公开响应不含预约人或备注"""

    # 待审核和已通过都算占用，时间段有交集即冲突
    conditions = [
        Reservation.lab_id == data.lab_id,
        Reservation.date == data.date,
        Reservation.status.in_([0, 1]),
    ]
    # 只约实验室和约设备分开判断，互不影响
    if data.equipment_id is not None:
        conditions.append(Reservation.equipment_id == data.equipment_id)
    else:
        conditions.append(Reservation.equipment_id.is_(None))

    statement = select(Reservation).where(*conditions).order_by(Reservation.start_time)
    if current_read:
        # MySQL REPEATABLE READ 下必须读取最新提交的占用，不能沿用鉴权时的快照。
        statement = statement.with_for_update().execution_options(
            populate_existing=True
        )
    rows = await db.execute(statement)
    return list(rows.scalars().all())


async def get_reservation_availability(
    db: AsyncSession, data: ReservationAvailabilityRequest
) -> ReservationAvailabilityResponse:
    """返回全天占用和开放时间内空闲时段，查询与提交采用相同冲突规则"""
    lab, equipment = await _get_reservation_target(db, data.lab_id, data.equipment_id)
    now = business_now()
    busy = await _get_busy_reservations(db, data)
    busy_slots = [
        ReservationBusySlot(
            start_time=item.start_time, end_time=item.end_time, status=item.status
        )
        for item in busy
    ]
    open_time = normalize_time(lab.open_time) or "00:00"
    close_time = normalize_time(lab.close_time) or "23:59"
    cursor = open_time
    today = now.strftime("%Y-%m-%d")
    if data.date == today:
        cursor = max(cursor, now.strftime("%H:%M"))
    available_slots = []
    if data.date >= today:
        for slot in busy_slots:
            start = max(slot.start_time, open_time)
            end = min(slot.end_time, close_time)
            if end <= cursor or start >= close_time:
                continue
            if start > cursor:
                available_slots.append(
                    ReservationTimeSlot(start_time=cursor, end_time=start)
                )
            cursor = max(cursor, end)
        if cursor < close_time:
            available_slots.append(
                ReservationTimeSlot(start_time=cursor, end_time=close_time)
            )
    conflicts = []
    reason = None
    is_available = None
    if data.start_time is not None and data.end_time is not None:
        reason = _time_unavailable_reason(
            lab, data.date, data.start_time, data.end_time, now
        )
        conflicts = [
            slot
            for slot in busy_slots
            if slot.start_time < data.end_time and slot.end_time > data.start_time
        ]
        if reason is None and conflicts:
            reason = "该时段已预约（待审核和已通过的预约均占用时段）"
        is_available = reason is None
    elif data.date < today:
        reason = "预约日期不能早于当前日期"
    return ReservationAvailabilityResponse(
        lab_id=lab.id,
        lab_name=lab.name,
        equipment_id=equipment.id if equipment else None,
        equipment_name=equipment.name if equipment else None,
        date=data.date,
        open_time=open_time,
        close_time=close_time,
        start_time=data.start_time,
        end_time=data.end_time,
        is_available=is_available,
        reason=reason,
        busy_slots=busy_slots,
        available_slots=available_slots,
        conflicts=conflicts,
    )


async def validate_reservation(
    db: AsyncSession, data: ReservationCreateRequest, *, lock_target: bool = False
) -> tuple[Lab, Equipment | None]:
    """生成卡片及正式提交时均重新校验，不依赖此前的空闲查询结果"""
    # 锁定稳定的父行，覆盖当前没有任何预约记录的情况；两种提交入口共用。
    lab, equipment = await _get_reservation_target(
        db, data.lab_id, data.equipment_id, lock_target=lock_target
    )
    reason = _time_unavailable_reason(
        lab, data.date, data.start_time, data.end_time, business_now()
    )
    if reason:
        raise BusinessException(message=reason)
    busy = await _get_busy_reservations(db, data, current_read=lock_target)
    if any(
        item.start_time < data.end_time and item.end_time > data.start_time
        for item in busy
    ):
        raise BusinessException(message="该时段已预约")
    return lab, equipment


async def save_reservation(
    db: AsyncSession, current_user: User, data: ReservationCreateRequest
) -> int:
    """写入预约记录并返回新预约 ID，调用方需先调用 validate_reservation 校验"""
    reservation = Reservation(
        user_id=current_user.id,
        lab_id=data.lab_id,
        equipment_id=data.equipment_id,
        date=data.date,
        start_time=data.start_time,
        end_time=data.end_time,
        remark=data.remark,
        status=0,
    )
    # add() 是同步方法，不加 await
    db.add(reservation)
    # flush 拿到自增 ID，是否提交由调用方决定
    await db.flush()
    return reservation.id


async def create_reservation(
    db: AsyncSession,
    current_user: User,
    data: ReservationCreateRequest,
    *,
    commit: bool = True,
) -> int:
    """创建预约并返回新预约 ID，commit 为 False 时由调用方统一提交事务"""
    try:
        await validate_reservation(db, data, lock_target=True)
        reservation_id = await save_reservation(db, current_user, data)
        if commit:
            await db.commit()
        return reservation_id
    except Exception:
        if commit:
            await db.rollback()
        raise


async def get_reservation_page_list(
    db: AsyncSession,
    current_user: User,
    page: int = 1,
    page_size: int = 10,
    status: int | None = None,
) -> PageResponse:
    """获取预约分页列表，学生只看自己的，管理员看全部"""
    conditions = []
    if current_user.role != "admin":
        conditions.append(Reservation.user_id == current_user.id)
    if status is not None:
        conditions.append(Reservation.status == status)

    count_stmt = select(func.count()).select_from(Reservation)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = (await db.execute(count_stmt)).scalar_one()

    # selectinload 预加载关联对象，避免逐个 item.user 触发懒加载报错
    list_stmt = (
        select(Reservation)
        .options(
            selectinload(Reservation.user),
            selectinload(Reservation.lab),
            selectinload(Reservation.equipment),
        )
        .where(*conditions)
        .order_by(Reservation.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = (await db.execute(list_stmt)).scalars().all()

    return PageResponse(
        list=[_to_response(item) for item in items],
        total=total,
    )


async def cancel_reservation(
    db: AsyncSession, current_user: User, reservation_id: int
) -> None:
    """取消预约，仅本人待审核的预约可以取消"""
    item = (
        await db.execute(select(Reservation).where(Reservation.id == reservation_id))
    ).scalar_one_or_none()
    if item is None:
        raise BusinessException(message="预约记录不存在")
    if item.user_id != current_user.id:
        raise BusinessException(message="无权限", code=403)
    if item.status != 0:
        raise BusinessException(message="当前状态无法取消")
    result = await db.execute(
        update(Reservation)
        .where(
            Reservation.id == reservation_id,
            Reservation.user_id == current_user.id,
            Reservation.status == 0,
        )
        .values(status=3)
    )
    if result.rowcount != 1:
        await db.rollback()
        raise BusinessException(message="预约状态已变化，请刷新后重试", code=409)
    await db.commit()


async def get_reservation_detail(
    db: AsyncSession, current_user: User, reservation_id: int
) -> ReservationResponse:
    item = (
        await db.execute(
            select(Reservation)
            .where(Reservation.id == reservation_id)
            .options(
                selectinload(Reservation.user),
                selectinload(Reservation.lab),
                selectinload(Reservation.equipment),
            )
        )
    ).scalar_one_or_none()
    if item is None:
        raise BusinessException(message="预约记录不存在", code=404)
    if current_user.role != "admin" and item.user_id != current_user.id:
        raise BusinessException(message="无权限查看该预约", code=403)
    return _to_response(item)


async def audit_reservation(
    db: AsyncSession, reservation_id: int, status: int, audit_reason: str | None = None
) -> None:
    """管理员审核预约，通过传 1，拒绝传 2"""
    if status not in (1, 2):
        raise BusinessException(message="审核状态错误")
    item = (
        await db.execute(select(Reservation).where(Reservation.id == reservation_id))
    ).scalar_one_or_none()
    if item is None:
        raise BusinessException(message="预约记录不存在")
    if item.status != 0:
        raise BusinessException(message="当前状态不支持审核")
    result = await db.execute(
        update(Reservation)
        .where(Reservation.id == reservation_id, Reservation.status == 0)
        .values(
            status=status,
            audit_reason=audit_reason.strip() or None if audit_reason else None,
            audited_at=utc_now(),
        )
    )
    if result.rowcount != 1:
        await db.rollback()
        raise BusinessException(message="预约状态已变化，请刷新后重试", code=409)
    await db.commit()


async def cancel_expired_reservations(db: AsyncSession) -> int:
    """把结束时间已过的待审核预约自动置为已取消，返回取消条数"""
    now = business_now()
    current_date = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M")
    stmt = (
        update(Reservation)
        .where(
            Reservation.status == 0,
            or_(
                Reservation.date < current_date,
                and_(
                    Reservation.date == current_date,
                    Reservation.end_time <= current_time,
                ),
            ),
        )
        .values(status=3)
    )
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount or 0


async def run_expire_scan() -> None:
    """后台任务：启动后立即扫描一次，之后每 60 秒把过期的待审核预约置为已取消"""
    while True:
        try:
            async with AsyncSessionLocal() as db:
                await cancel_expired_reservations(db)
        except Exception:
            # 单次失败不能中断循环，否则之后的过期预约都不会再被处理
            logger.exception("自动取消过期预约失败")
        await asyncio.sleep(EXPIRE_SCAN_INTERVAL)
