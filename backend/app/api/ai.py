import json

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import AsyncSessionLocal, get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.ai import ChatRequest, ReservationFormSubmitRequest
from app.services.agent import chat_service, reservation_form_service

router = APIRouter(prefix="/api/ai", tags=["AI相关接口"])


def _sse_line(payload: dict) -> str:
    """拼一条 SSE 数据帧，以空行结束"""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post("/chat/stream")
async def chat_stream(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
    auth_db: AsyncSession = Depends(get_db),
):
    """AI 流式对话，登录用户可访问，返回 text/event-stream"""
    # 延迟导入 Agent 依赖（langchain / langgraph），避免拖慢后端启动时的端口监听
    from app.services.agent import service as agent_service

    # 只保存标量 ID，不把鉴权依赖中的 ORM 对象交给流式生成器
    user_id = current_user.id
    # 响应开始前归还鉴权连接，避免整个 SSE 生命周期都占用它。
    await auth_db.close()

    async def event_gen():
        # 生成器开始执行时再创建会话，流结束、异常或取消时自动关闭
        async with AsyncSessionLocal() as db:
            stream_user = await db.get(User, user_id)
            # 鉴权完成后账号仍可能被删除或禁用，执行工具前再次核对
            if stream_user is None or stream_user.status != 1:
                yield _sse_line(
                    {"type": "error", "message": "用户不存在或已被禁用，请重新登录"}
                )
                return
            async for event in agent_service.stream_agent(db, stream_user, data):
                yield _sse_line(event)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/conversations", response_model=Response)
async def get_conversations(
    page: int = Query(default=1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(default=50, ge=1, le=100, description="每页条数"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的会话列表"""
    res = await chat_service.get_conversation_page_list(
        db, current_user.id, page, page_size
    )
    return Response.success(data=res)


@router.get("/conversations/{conversation_id}/messages", response_model=Response)
async def get_conversation_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取某个会话的消息记录，仅本人可访问"""
    res = await chat_service.get_conversation_messages(
        db, current_user.id, conversation_id
    )
    return Response.success(data=res)


@router.delete("/conversations/{conversation_id}", response_model=Response)
async def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除会话及其消息，用量流水保留"""
    await chat_service.delete_conversation(db, current_user.id, conversation_id)
    return Response.success(message="删除会话成功")


@router.post("/reservation-forms/{form_id}/submit", response_model=Response)
async def submit_reservation_form(
    form_id: int,
    data: ReservationFormSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """用户确认或编辑预约卡片后提交预约，仅本人可操作且只能提交一次"""
    res = await reservation_form_service.submit_reservation_form(
        db, current_user, form_id, data
    )
    return Response.success(message="预约已提交", data=res)
