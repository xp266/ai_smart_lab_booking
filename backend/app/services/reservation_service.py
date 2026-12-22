import asyncio
import logging
from datetime import datetime

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.exceptions import BusinessException
from app.common.response import PageResponse
from app.database import AsyncSessionLocal
from app.models.equipment import Equipment
from app.models.lab import Lab
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.reservation import ReservationCreateRequest, ReservationResponse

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


async def validate_reservation(
    db: AsyncSession, data: ReservationCreateRequest
) -> tuple[Lab, Equipment | None]:
    """校验预约信息是否合法，返回实验室与设备对象，不写数据库"""
    now = datetime.now()
    current_date = now.strftime("%Y-%m-%d")
    current_time = now.strftime("%H:%M")

    # 预约日期不能早于今天
    if data.date < current_date:
        raise BusinessException(message="预约日期不能早于当前日期")
    # 结束时间必须晚于开始时间
    if data.end_time < data.start_time:
        raise BusinessException(message="结束时间不能早于开始时间")
    # 当天预约时，开始时间不能早于当前时间
    if data.date == current_date and data.start_time < current_time:
        raise BusinessException(message="预约时间不能早于当前时间")

    lab = await db.get(Lab, data.lab_id)
    if lab is None:
        raise BusinessException(message="实验室不存在")
    if lab.status != 1:
        raise BusinessException(message="实验室已关闭")
    if lab.open_time and data.start_time < lab.open_time:
        raise BusinessException(message="预约时间不能早于实验室开放时间")
    if lab.close_time and data.end_time > lab.close_time:
        raise BusinessException(message="预约时间不能晚于实验室关闭时间")

    equipment: Equipment | None = None
    # equipment_id 不为空表示预约实验室设备，为空表示只预约实验室
    if data.equipment_id is not None:
        equipment = await db.get(Equipment, data.equipment_id)
        if equipment is None:
            raise BusinessException(message="实验室设备不存在")
        if equipment.status != 1:
            raise BusinessException(message="实验室设备正在维修")
        if equipment.lab_id != data.lab_id:
            raise BusinessException(message="设备不属于该实验室")

    # 待审核和已通过都算占用，时间段有交集即冲突
    conditions = [
        Reservation.lab_id == data.lab_id,
        Reservation.date == data.date,
        Reservation.status.in_([0, 1]),
        Reservation.start_time < data.end_time,
        Reservation.end_time > data.start_time,
    ]
    # 只约实验室和约设备分开判断，互不影响
    if data.equipment_id is not None:
        conditions.append(Reservation.equipment_id == data.equipment_id)
    else:
        conditions.append(Reservation.equipment_id.is_(None))

    existing = (await db.execute(select(Reservation.id).where(*conditions))).first()
    if existing is not None:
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
    await validate_reservation(db, data)
    reservation_id = await save_reservation(db, current_user, data)
    if commit:
        await db.commit()
    return reservation_id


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
    item.status = 3
    await db.commit()


async def audit_reservation(db: AsyncSession, reservation_id: int, status: int) -> None:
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
    item.status = status
    await db.commit()


async def cancel_expired_reservations(db: AsyncSession) -> int:
    """把结束时间已过的待审核预约自动置为已取消，返回取消条数"""
    now = datetime.now()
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
