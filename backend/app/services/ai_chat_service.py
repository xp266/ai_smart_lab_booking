import logging
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.common.response import PageResponse
from app.models.ai import AiConversation, AiMessage, AiReservationForm
from app.models.base import utc_now
from app.schemas.ai import (
    ChatRequest,
    ConversationResponse,
    MessageResponse,
    ReservationFormResponse,
)
from app.utils.datetime_utils import to_local_str

logger = logging.getLogger(__name__)

# 每次带给模型的历史消息上限（10 轮问答）
MAX_HISTORY_MESSAGES = 20
# 会话标题最大长度
TITLE_MAX_LENGTH = 30


def build_title(question: str) -> str:
    """用首条问题生成会话标题，过长时截断"""
    title = " ".join(question.split())
    if len(title) <= TITLE_MAX_LENGTH:
        return title or "新对话"
    return title[:TITLE_MAX_LENGTH] + "…"


async def get_or_create_conversation(
    db: AsyncSession, user_id: int, data: ChatRequest
) -> AiConversation:
    """获取当前用户的会话，没有 conversation_id 时新建"""
    if data.conversation_id is not None:
        conversation = (
            await db.execute(
                select(AiConversation).where(AiConversation.id == data.conversation_id)
            )
        ).scalar_one_or_none()
        if conversation is None:
            raise BusinessException(message="会话不存在")
        if conversation.user_id != user_id:
            raise BusinessException(message="无权限访问该会话", code=403)
        return conversation

    conversation = AiConversation(
        user_id=user_id,
        title=build_title(data.content),
        message_count=0,
    )
    db.add(conversation)
    await db.flush()
    return conversation


async def save_user_message(
    db: AsyncSession, conversation: AiConversation, content: str
) -> AiMessage:
    """保存用户消息并更新会话计数，由调用方提交事务"""
    message = AiMessage(
        conversation_id=conversation.id,
        role="user",
        content=content,
        status=1,
    )
    db.add(message)
    conversation.message_count += 1
    conversation.last_message_time = utc_now()
    await db.flush()
    return message


async def save_assistant_message(
    db: AsyncSession,
    conversation_id: int,
    content: str,
    status: int,
    error_message: str | None = None,
    tool_calls: list[dict[str, Any]] | None = None,
    thinking: str | None = None,
    timeline: list[dict[str, Any]] | None = None,
) -> AiMessage:
    """保存助手消息并更新会话计数，由调用方统一提交事务"""
    message = AiMessage(
        conversation_id=conversation_id,
        role="assistant",
        content=content,
        thinking=thinking or None,
        timeline=timeline or None,
        status=status,
        error_message=error_message[:500] if error_message else None,
        tool_calls=tool_calls or None,
    )
    db.add(message)
    conversation = await db.get(AiConversation, conversation_id)
    if conversation is not None:
        conversation.message_count += 1
        conversation.last_message_time = utc_now()
    await db.flush()
    return message


def to_message_response(
    item: AiMessage, reservation_form: ReservationFormResponse | None = None
) -> MessageResponse:
    """把消息 ORM 转成响应，带上时间与可选的预约确认卡片"""
    return MessageResponse(
        id=item.id,
        role=item.role,
        content=item.content,
        thinking=item.thinking,
        timeline=item.timeline,
        status=item.status,
        error_message=item.error_message,
        tool_calls=item.tool_calls,
        reservation_form=reservation_form,
        create_time=to_local_str(item.create_time),
    )


async def get_history_messages(
    db: AsyncSession, conversation_id: int
) -> list[AiMessage]:
    """读取会话最近的若干条成功消息，按时间正序返回，用于传给模型"""
    rows = (
        (
            await db.execute(
                select(AiMessage)
                .where(
                    AiMessage.conversation_id == conversation_id,
                    AiMessage.status == 1,
                )
                .order_by(AiMessage.id.desc())
                .limit(MAX_HISTORY_MESSAGES)
            )
        )
        .scalars()
        .all()
    )
    return list(reversed(rows))


async def get_forms_by_message_ids(
    db: AsyncSession, message_ids: list[int]
) -> dict[int, AiReservationForm]:
    """按助手消息 ID 批量读取预约表单，用于给模型补充卡片上下文"""
    if not message_ids:
        return {}
    rows = (
        (
            await db.execute(
                select(AiReservationForm).where(
                    AiReservationForm.message_id.in_(message_ids)
                )
            )
        )
        .scalars()
        .all()
    )
    return {item.message_id: item for item in rows}


async def get_tail_messages(
    db: AsyncSession, conversation_id: int, limit: int = 2
) -> list[AiMessage]:
    """读取会话最后若干条消息，按时间正序返回"""
    rows = (
        (
            await db.execute(
                select(AiMessage)
                .where(AiMessage.conversation_id == conversation_id)
                .order_by(AiMessage.id.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return list(reversed(rows))


async def get_conversation_page_list(
    db: AsyncSession, user_id: int, page: int = 1, page_size: int = 50
) -> PageResponse:
    """获取当前用户的会话分页列表，按最后消息时间倒序"""
    total = (
        await db.execute(
            select(func.count())
            .select_from(AiConversation)
            .where(AiConversation.user_id == user_id)
        )
    ).scalar_one()
    rows = (
        (
            await db.execute(
                select(AiConversation)
                .where(AiConversation.user_id == user_id)
                .order_by(
                    # MySQL 不支持 NULLS LAST，用 IS NULL 把空时间排到最后
                    AiConversation.last_message_time.is_(None),
                    AiConversation.last_message_time.desc(),
                    AiConversation.id.desc(),
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .scalars()
        .all()
    )
    return PageResponse(
        list=[
            ConversationResponse(
                id=item.id,
                title=item.title,
                message_count=item.message_count,
                last_message_time=to_local_str(item.last_message_time),
                create_time=to_local_str(item.create_time),
            )
            for item in rows
        ],
        total=total,
    )


async def get_conversation_messages(
    db: AsyncSession, user_id: int, conversation_id: int
) -> list[MessageResponse]:
    """获取会话的全部消息，校验归属"""
    conversation = (
        await db.execute(
            select(AiConversation).where(AiConversation.id == conversation_id)
        )
    ).scalar_one_or_none()
    if conversation is None:
        raise BusinessException(message="会话不存在")
    if conversation.user_id != user_id:
        raise BusinessException(message="无权限访问该会话", code=403)
    rows = (
        (
            await db.execute(
                select(AiMessage)
                .where(AiMessage.conversation_id == conversation_id)
                .order_by(AiMessage.id.asc())
            )
        )
        .scalars()
        .all()
    )
    forms = (
        (
            await db.execute(
                select(AiReservationForm).where(
                    AiReservationForm.conversation_id == conversation_id
                )
            )
        )
        .scalars()
        .all()
    )
    # 一条助手消息最多挂一张预约确认卡片
    form_by_message = {item.message_id: item for item in forms}
    return [
        to_message_response(
            item,
            (
                ReservationFormResponse.model_validate(form_by_message[item.id])
                if item.id in form_by_message
                else None
            ),
        )
        for item in rows
    ]


async def remove_failed_assistant_message(
    db: AsyncSession, conversation_id: int, message_id: int | None = None
) -> None:
    """重试失败回复时删除对应的失败助手消息及关联卡片，避免历史残留重复失败记录"""
    message: AiMessage | None = None
    if message_id is not None:
        message = await db.get(AiMessage, message_id)
        if (
            message is None
            or message.conversation_id != conversation_id
            or message.role != "assistant"
            or message.status == 1
        ):
            message = None
    else:
        # 未传消息 ID 时只处理最后一条助手消息，且必须是失败或中断状态
        message = (
            await db.execute(
                select(AiMessage)
                .where(
                    AiMessage.conversation_id == conversation_id,
                    AiMessage.role == "assistant",
                )
                .order_by(AiMessage.id.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if message is not None and message.status == 1:
            message = None
    if message is None:
        return
    await db.execute(
        delete(AiReservationForm).where(AiReservationForm.message_id == message.id)
    )
    await db.delete(message)
    conversation = await db.get(AiConversation, conversation_id)
    if conversation is not None and conversation.message_count > 0:
        conversation.message_count -= 1


async def get_last_message(db: AsyncSession, conversation_id: int) -> AiMessage | None:
    """读取会话最后一条消息，供重试时判断用户消息是否已保存"""
    return (
        await db.execute(
            select(AiMessage)
            .where(AiMessage.conversation_id == conversation_id)
            .order_by(AiMessage.id.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def delete_conversation(
    db: AsyncSession, user_id: int, conversation_id: int
) -> None:
    """删除会话及其消息，用量流水保留"""
    conversation = (
        await db.execute(
            select(AiConversation).where(AiConversation.id == conversation_id)
        )
    ).scalar_one_or_none()
    if conversation is None:
        raise BusinessException(message="会话不存在")
    if conversation.user_id != user_id:
        raise BusinessException(message="无权限删除该会话", code=403)
    await db.execute(
        delete(AiReservationForm).where(
            AiReservationForm.conversation_id == conversation_id
        )
    )
    await db.execute(
        delete(AiMessage).where(AiMessage.conversation_id == conversation_id)
    )
    await db.delete(conversation)
    await db.commit()
