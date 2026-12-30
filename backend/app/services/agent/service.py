import asyncio
import logging
import time
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.messages import SystemMessage
from langgraph.errors import GraphRecursionError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.config import settings
from app.database import AsyncSessionLocal
from app.models.ai import AiConversation, AiReservationForm
from app.models.user import User
from app.schemas.ai import ChatRequest, ReservationFormResponse
from app.services.agent import chat_service as ai_chat_service
from app.services.agent import kb_service
from app.services.agent import usage_service as ai_usage_service
from app.services.agent.constants import RECURSION_LIMIT, SYSTEM_PROMPT, TOOL_LABELS
from app.services.agent.formatting import (
    build_form,
    extract_usage,
    format_tool_value,
    history_to_messages,
    is_agent_node_event,
    parse_form_payload,
)
from app.services.agent.graph import build_agent
from app.services.agent.reasoning import chunk_reasoning, chunk_text

logger = logging.getLogger(__name__)


async def _expire_source_form(
    session: AsyncSession,
    source_form_id: int | None,
    *,
    conversation_id: int,
    user_id: int,
) -> None:
    """编辑卡片后生成了新卡片，把原卡片标记为已失效"""
    if source_form_id is None:
        return
    source_form = await session.get(AiReservationForm, source_form_id)
    if (
        source_form is not None
        and source_form.user_id == user_id
        and source_form.conversation_id == conversation_id
        and source_form.status == 0
    ):
        source_form.status = 2


async def _finalize_stream(
    collector: ai_usage_service.UsageCollector,
    *,
    conversation_id: int,
    assistant_content: str,
    assistant_status: int,
    error_message: str | None,
    thinking: str = "",
    timeline: list[dict[str, Any]] | None = None,
    pending_form: dict[str, Any] | None = None,
    source_form_id: int | None = None,
) -> tuple[ReservationFormResponse | None, int | None]:
    """保存助手消息、预约表单与用量流水，使用独立会话避免与工具事务互相影响

    返回预约表单响应与助手消息 ID，便于失败时前端携带原消息 ID 重试。
    """
    async with AsyncSessionLocal() as session:
        try:
            message = await ai_chat_service.save_assistant_message(
                session,
                conversation_id,
                assistant_content,
                assistant_status,
                error_message=error_message,
                tool_calls=collector.tool_calls or None,
                thinking=thinking,
                timeline=timeline,
            )
            form: AiReservationForm | None = None
            if pending_form is not None:
                form = build_form(
                    pending_form,
                    conversation_id=conversation_id,
                    message_id=message.id,
                    user_id=collector.user_id,
                )
                session.add(form)
                await session.flush()
                # 只有成功生成新卡片后才让原卡片失效，失败时原卡片仍可继续提交
                await _expire_source_form(
                    session,
                    source_form_id,
                    conversation_id=conversation_id,
                    user_id=collector.user_id,
                )
            await ai_usage_service.save_usage_log(session, collector)
            await session.commit()
            return (
                ReservationFormResponse.model_validate(form)
                if form is not None
                else None,
                message.id,
            )
        except Exception:
            await session.rollback()
            logger.exception("保存 AI 对话记录与用量流水失败")
            # 流水保存失败时至少保留助手消息与预约表单，避免刷新后对话缺失
            try:
                message = await ai_chat_service.save_assistant_message(
                    session,
                    conversation_id,
                    assistant_content,
                    assistant_status,
                    error_message=error_message,
                    tool_calls=collector.tool_calls or None,
                    thinking=thinking,
                    timeline=timeline,
                )
                form = None
                if pending_form is not None:
                    form = build_form(
                        pending_form,
                        conversation_id=conversation_id,
                        message_id=message.id,
                        user_id=collector.user_id,
                    )
                    session.add(form)
                    await _expire_source_form(
                        session,
                        source_form_id,
                        conversation_id=conversation_id,
                        user_id=collector.user_id,
                    )
                await session.commit()
                if form is not None:
                    await session.refresh(form)
                    return ReservationFormResponse.model_validate(form), message.id
                return None, message.id
            except Exception:
                await session.rollback()
                logger.exception("保存 AI 助手消息失败")
            return None, None


async def _run_agent_stream(
    db: AsyncSession,
    current_user: User,
    data: ChatRequest,
) -> AsyncIterator[dict]:
    """执行一次 Agent 对话并产出事件，内部复用"""
    if not settings.LLM_API_KEY:
        yield {"type": "error", "message": "未获取到大模型的API Key"}
        return

    conversation: AiConversation | None = None
    collector: ai_usage_service.UsageCollector | None = None
    answer_parts: list[str] = []
    # 思考与工具按真实发生顺序排列的时间线：
    # 每次模型调用的一段思考是一个 thinking 块，每次工具调用是一个 tool 块
    timeline: list[dict[str, Any]] = []
    persisted = False
    sent_token = False
    saved_message_id: int | None = None
    # 本次请求已推送给前端的思考/文本 chunk 数，用来判断失败后能否安全重试
    stream_event_count = 0
    pending_tools: dict[Any, dict[str, Any]] = {}
    tool_call_indexes: dict[Any, int] = {}
    tool_timeline_indexes: dict[Any, int] = {}
    pending_llm: dict[Any, float] = {}
    llm_stream_reasoning: dict[Any, int] = {}
    # 当前可继续追加思考内容的块（只允许同一模型调用连续追加，遇工具/正文即断开）
    open_thinking_index: int | None = None
    open_thinking_run: Any = None
    # 每次知识库检索一个待匹配槽位，按工具调用结束顺序一一对应
    kb_pending: list[dict[str, Any]] = []
    # 本轮工具生成的预约表单，结束时随助手消息一起落库
    pending_form: dict[str, Any] | None = None

    def append_thinking(run_id: Any, text: str) -> int:
        """把思考文本写入当前思考块；若上次输出不是同一模型思考则新建一个思考块"""
        nonlocal open_thinking_index, open_thinking_run
        if (
            open_thinking_index is not None
            and open_thinking_run == run_id
            and open_thinking_index == len(timeline) - 1
            and timeline[open_thinking_index].get("type") == "thinking"
        ):
            block = timeline[open_thinking_index]
            block["content"] = block.get("content", "") + text
            return open_thinking_index
        timeline.append({"type": "thinking", "content": text})
        open_thinking_index = len(timeline) - 1
        open_thinking_run = run_id
        return open_thinking_index

    def break_thinking_block() -> None:
        """工具开始或正式回答开始时切断当前思考块，后续思考另起新块排在它们后面"""
        nonlocal open_thinking_index, open_thinking_run
        open_thinking_index = None
        open_thinking_run = None

    async def persist(status: int, error_message: str | None) -> AsyncIterator[dict]:
        """落库助手消息与流水，成功/失败/中断都只执行一次"""
        nonlocal persisted, saved_message_id
        if persisted or collector is None or conversation is None:
            return
        persisted = True
        collector.answer = "".join(answer_parts)
        collector.finish(status, error_message)
        thinking_text = "\n\n".join(
            block["content"]
            for block in timeline
            if block.get("type") == "thinking" and block.get("content")
        )
        form, saved_message_id = await _finalize_stream(
            collector,
            conversation_id=conversation.id,
            assistant_content="".join(answer_parts),
            assistant_status=status,
            error_message=error_message,
            thinking=thinking_text,
            timeline=timeline or None,
            pending_form=pending_form,
            source_form_id=data.source_form_id,
        )
        if form is not None:
            yield {"type": "reservation_form", "form": form.model_dump()}
        if saved_message_id is None:
            raise BusinessException(
                message="回复保存失败，请保留当前页面内容并稍后重试", code=503
            )

    def with_message_id(payload: dict) -> dict:
        """给结束事件附带已保存的助手消息 ID，供前端失败重试使用"""
        if saved_message_id is not None:
            payload["message_id"] = saved_message_id
        return payload

    def on_kb_search(query: str, result: kb_service.SearchResult) -> None:
        """知识库检索回调，累计检索次数并记录命中的文档名"""
        if collector is None:
            return
        collector.kb_search_count += 1
        kb_pending.append({"query": query, "sources": list(result.sources)})

    try:
        # 校验会话归属并保存用户消息，先提交再开始调用模型
        conversation = await ai_chat_service.get_or_create_conversation(
            db, current_user.id, data
        )
        # 重试失败回复时不再重复保存用户消息，并清掉上一次失败/中断的助手消息
        is_retry = bool(data.retry and data.conversation_id is not None)
        if is_retry:
            await ai_chat_service.remove_failed_assistant_message(
                db, conversation.id, data.retry_message_id
            )
            # 缺少同内容的末尾用户消息时（如请求根本未到达服务端）仍要补存
            last_message = await ai_chat_service.get_last_message(db, conversation.id)
            has_pending_user_message = (
                last_message is not None
                and last_message.role == "user"
                and last_message.content == data.content
            )
            if not has_pending_user_message:
                await ai_chat_service.save_user_message(db, conversation, data.content)
        else:
            await ai_chat_service.save_user_message(db, conversation, data.content)
        await db.commit()

        collector = ai_usage_service.UsageCollector(
            user_id=current_user.id,
            username=current_user.username,
            user_name=current_user.name,
            question=data.content,
            model=settings.LLM_MODEL,
            conversation_id=conversation.id,
            conversation_title=conversation.title,
        )
        yield {
            "type": "meta",
            "conversation_id": conversation.id,
            "request_id": collector.request_id,
            "title": conversation.title,
        }

        history_rows = await ai_chat_service.get_history_messages(db, conversation.id)
        forms_by_message = await ai_chat_service.get_forms_by_message_ids(
            db,
            [row.id for row in history_rows if row.role == "assistant"],
        )
        history = history_to_messages(history_rows, forms_by_message)
        # 归还连接并分离已加载对象，模型等待期间不保留读取事务。
        await db.close()
        agent = build_agent(
            kb_observer=on_kb_search,
            stream_counter=lambda: stream_event_count,
        )
        inputs = {"messages": [SystemMessage(content=SYSTEM_PROMPT), *history]}

        yield {"type": "status", "message": "正在思考…"}

        async for event in agent.astream_events(
            inputs,
            version="v2",
            config={"recursion_limit": RECURSION_LIMIT},
        ):
            kind = event.get("event")
            run_id = event.get("run_id")
            if kind == "on_chat_model_start":
                pending_llm[run_id] = time.perf_counter()
                llm_stream_reasoning[run_id] = 0
            elif kind == "on_chat_model_end":
                started = pending_llm.pop(run_id, None)
                streamed_reasoning = llm_stream_reasoning.pop(run_id, 0)
                latency_ms = (
                    max(0, int((time.perf_counter() - started) * 1000))
                    if started is not None
                    else 0
                )
                output = (event.get("data") or {}).get("output")
                # 兜底：个别接口只在最终聚合消息里带思考内容，流式未收到时再补发
                if streamed_reasoning == 0 and is_agent_node_event(event):
                    model_reasoning = chunk_reasoning(output)
                    if model_reasoning:
                        block_index = append_thinking(run_id, model_reasoning)
                        yield {
                            "type": "thinking",
                            "block": block_index,
                            "content": model_reasoning,
                        }
                input_tokens, output_tokens, reasoning_tokens, cached_tokens, total = (
                    extract_usage(output)
                )
                response_meta = getattr(output, "response_metadata", None) or {}
                collector.llm_calls.append(
                    ai_usage_service.LlmCallRecord(
                        step_no=len(collector.llm_calls) + 1,
                        model=response_meta.get("model_name") or settings.LLM_MODEL,
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        reasoning_tokens=reasoning_tokens,
                        cached_tokens=cached_tokens,
                        total_tokens=total,
                        latency_ms=latency_ms,
                        finish_reason=response_meta.get("finish_reason"),
                    )
                )
            elif kind == "on_custom_event" and event.get("name") == "llm_retry":
                info = event.get("data") or {}
                retry_no = int(info.get("retry_no") or 1)
                retry_total = int(info.get("retry_total") or 0)
                yield {
                    "type": "status",
                    "message": (
                        f"模型响应异常，正在进行第 {retry_no} 次重试"
                        f"（共 {retry_total} 次）…"
                    ),
                }
            elif kind == "on_tool_start":
                break_thinking_block()
                name = event.get("name") or ""
                label = TOOL_LABELS.get(name, name)
                tool_input = (event.get("data") or {}).get("input")
                arguments = format_tool_value(tool_input)
                tool_call = {
                    "name": name,
                    "label": label,
                    "arguments": arguments,
                    "preview": "",
                    "duration_ms": None,
                    "sources": [],
                }
                collector.tool_calls.append(tool_call)
                tool_call_indexes[run_id] = len(collector.tool_calls) - 1
                timeline.append({"type": "tool", **tool_call})
                tool_timeline_indexes[run_id] = len(timeline) - 1
                pending_tools[run_id] = {"started": time.perf_counter(), "name": name}
                yield {
                    "type": "tool_start",
                    "block": tool_timeline_indexes[run_id],
                    "name": name,
                    "label": label,
                    "arguments": arguments,
                }
            elif kind == "on_tool_end":
                name = event.get("name") or ""
                label = TOOL_LABELS.get(name, name)
                pending = pending_tools.pop(run_id, None)
                started = pending["started"] if pending else None
                duration_ms = (
                    max(0, int((time.perf_counter() - started) * 1000))
                    if started is not None
                    else None
                )
                output = (event.get("data") or {}).get("output")
                preview = format_tool_value(output)
                sources: list[str] = []
                index = tool_call_indexes.pop(run_id, None)
                if index is not None:
                    tool_call = collector.tool_calls[index]
                    tool_call["preview"] = preview
                    tool_call["duration_ms"] = duration_ms
                    if name == "search_lab_docs" and kb_pending:
                        # 把本次知识库检索命中的文档名挂到对应工具调用上
                        item = kb_pending.pop(0)
                        tool_call["sources"] = item["sources"]
                        sources = list(item["sources"])
                block_index = tool_timeline_indexes.pop(run_id, None)
                if block_index is not None and block_index < len(timeline):
                    block = timeline[block_index]
                    block["preview"] = preview
                    block["duration_ms"] = duration_ms
                    if sources:
                        block["sources"] = sources
                if name == "create_reservation_form":
                    form_payload = parse_form_payload(output)
                    if form_payload is not None:
                        pending_form = form_payload
                tool_end_payload: dict[str, Any] = {
                    "type": "tool_end",
                    "name": name,
                    "label": label,
                    "preview": preview,
                    "duration_ms": duration_ms,
                    "sources": sources,
                }
                if block_index is not None:
                    tool_end_payload["block"] = block_index
                yield tool_end_payload
            elif kind == "on_chat_model_stream":
                # 只收 agent 节点吐出的字，其它内部事件忽略
                if not is_agent_node_event(event):
                    continue
                chunk = (event.get("data") or {}).get("chunk")
                # 思考/推理内容单独推送，前端折叠展示，不混入正式回答
                reasoning = chunk_reasoning(chunk)
                if reasoning:
                    stream_event_count += 1
                    block_index = append_thinking(run_id, reasoning)
                    llm_stream_reasoning[run_id] = llm_stream_reasoning.get(
                        run_id, 0
                    ) + len(reasoning)
                    yield {
                        "type": "thinking",
                        "block": block_index,
                        "content": reasoning,
                    }
                text = chunk_text(chunk)
                if text:
                    # 工具调用后的模型调用常以空行开头，过滤掉回答开头的纯空白
                    if not sent_token:
                        text = text.lstrip()
                        if not text:
                            continue
                    break_thinking_block()
                    stream_event_count += 1
                    sent_token = True
                    collector.mark_first_token()
                    answer_parts.append(text)
                    yield {"type": "token", "content": text}

        if not sent_token:
            async for event in persist(2, "大模型没有返回内容"):
                yield event
            yield with_message_id({"type": "error", "message": "大模型没有返回内容"})
            return
        # 正常结束：先把助手消息、预约卡片和用量流水落库，再通知前端完成
        async for event in persist(1, None):
            yield event
        yield with_message_id({"type": "done"})
    except BusinessException as exc:
        async for event in persist(2, exc.message):
            yield event
        yield with_message_id({"type": "error", "message": exc.message})
    except GraphRecursionError:
        logger.exception("Agent 工具调用次数超过上限")
        message = "工具调用次数过多，请换个问法重试"
        async for event in persist(2, message):
            yield event
        yield with_message_id({"type": "error", "message": message})
    except Exception:
        logger.exception("大模型调用失败")
        message = "大模型调用失败，请稍后重试"
        async for event in persist(2, message):
            yield event
        yield with_message_id({"type": "error", "message": message})
    finally:
        # 客户端断开或任务被取消时不会走到上面的结束分支，这里补存已生成的部分
        if not persisted and collector is not None and conversation is not None:
            try:
                # 任务被取消时 shield 让落库操作继续在后台完成
                await asyncio.shield(_drain(persist(3, "用户中断或连接断开")))
            except asyncio.CancelledError:
                # 外层流任务已取消，后台落库任务会继续执行
                pass
            except Exception:
                logger.exception("对话中断后保存记录失败")


async def _drain(events: AsyncIterator[dict]) -> None:
    """消费内部事件生成器，用于只需落库不需要转发事件的场景"""
    async for _ in events:
        pass


async def stream_agent(
    db: AsyncSession, current_user: User, data: ChatRequest
) -> AsyncIterator[dict]:
    """运行 Agent 并以事件流形式产出结果，供 SSE 推送给前端

    事件类型：meta / status / thinking / tool_start / tool_end / token /
    reservation_form / done / error；thinking、tool_start、tool_end 携带 block
    """
    async for event in _run_agent_stream(db, current_user, data):
        yield event
