import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.models.ai import AiConversation, AiReservationForm
from app.models.user import User
from app.schemas.ai import (
    ReservationFormResponse,
    ReservationFormSubmitRequest,
    ReservationFormSubmitResponse,
)
from app.schemas.reservation import ReservationCreateRequest
from app.services import ai_chat_service, reservation_service

logger = logging.getLogger(__name__)


async def submit_reservation_form(
    db: AsyncSession,
    current_user: User,
    form_id: int,
    data: ReservationFormSubmitRequest,
) -> ReservationFormSubmitResponse:
    """用户确认或编辑预约卡片后提交预约，卡片只能提交一次"""
    # 锁定表单行，避免同一张卡片被并发重复提交
    form = (
        await db.execute(
            select(AiReservationForm)
            .where(AiReservationForm.id == form_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if form is None:
        raise BusinessException(message="预约表单不存在")
    if form.user_id != current_user.id:
        raise BusinessException(message="无权限操作该预约表单", code=403)
    if form.status == 1:
        raise BusinessException(message="该预约表单已提交，请勿重复提交")
    if form.status != 0:
        raise BusinessException(message="该预约表单已失效，请以最新卡片为准")

    payload = ReservationCreateRequest(
        lab_id=data.lab_id,
        equipment_id=data.equipment_id,
        date=data.date,
        start_time=data.start_time,
        end_time=data.end_time,
        remark=data.remark,
    )
    try:
        # 先校验，校验失败不修改任何数据，卡片仍可继续编辑
        lab, equipment = await reservation_service.validate_reservation(db, payload)
        reservation_id = await reservation_service.save_reservation(
            db, current_user, payload
        )
        form.status = 1
        form.reservation_id = reservation_id
        form.lab_id = payload.lab_id
        form.lab_name = lab.name
        form.equipment_id = payload.equipment_id
        form.equipment_name = equipment.name if equipment else None
        form.date = payload.date
        form.start_time = payload.start_time
        form.end_time = payload.end_time
        form.remark = payload.remark
        await _append_messages(db, form, payload, reservation_id)
        await db.commit()
    except BusinessException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.exception("提交预约表单失败")
        raise BusinessException(message="提交预约失败，请稍后重试") from None

    await db.refresh(form)
    rows = await ai_chat_service.get_tail_messages(db, form.conversation_id, 2)
    return ReservationFormSubmitResponse(
        form=ReservationFormResponse.model_validate(form),
        messages=[ai_chat_service.to_message_response(item) for item in rows],
    )


def _format_submit_content(reservation_id: int, form: AiReservationForm) -> str:
    """生成提交成功后的助手回复文案"""
    target = form.lab_name
    if form.equipment_name:
        target += f" · {form.equipment_name}"
    return (
        f"预约已提交，等待管理员审核。\n\n"
        f"- 预约编号：{reservation_id}\n"
        f"- 预约对象：{target}\n"
        f"- 预约日期：{form.date}\n"
        f"- 预约时段：{form.start_time} - {form.end_time}"
    )


async def _append_messages(
    db: AsyncSession,
    form: AiReservationForm,
    payload: ReservationCreateRequest,
    reservation_id: int,
) -> None:
    """提交成功后写入一条用户消息和一条助手确认消息"""
    conversation = await db.get(AiConversation, form.conversation_id)
    if conversation is None:
        raise BusinessException(message="会话不存在")
    target = form.lab_name
    if form.equipment_name:
        target += f" · {form.equipment_name}"
    remark_text = f"，备注：{payload.remark}" if payload.remark else ""
    content = (
        f"确认预约：{target}，{payload.date} "
        f"{payload.start_time}-{payload.end_time}{remark_text}"
    )
    await ai_chat_service.save_user_message(db, conversation, content)
    await ai_chat_service.save_assistant_message(
        db,
        conversation.id,
        _format_submit_content(reservation_id, form),
        status=1,
    )
