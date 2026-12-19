from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.models.equipment import Equipment
from app.models.lab import Lab
from app.models.reservation import Reservation
from app.models.user import User
from app.schemas.reservation import ReservationCreateRequest


async def create_reservation(
    db: AsyncSession, current_user: User, data: ReservationCreateRequest
) -> None:
    """创建预约"""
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
    await db.commit()
