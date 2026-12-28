import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Callable
from typing import Any

import openai
from langchain_core.callbacks import adispatch_custom_event
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_openai import ChatOpenAI
from langgraph.errors import GraphRecursionError
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.config import settings
from app.database import AsyncSessionLocal
from app.models.ai import AiConversation, AiMessage, AiReservationForm
from app.models.user import User
from app.schemas.ai import ChatRequest, ReservationFormResponse
from app.services import (
    agent_tools,
    ai_chat_service,
    ai_usage_service,
    kb_service,
)
from app.services.ai_chat_service import get_forms_by_message_ids

logger = logging.getLogger(__name__)

# 单次图执行的最大步数，agent 与 tools 每执行一次各算一步，防止无限循环
RECURSION_LIMIT = 16

# 大模型调用失败后的最大尝试次数（含首次）与退避基数（秒）
LLM_MAX_ATTEMPTS = 3
LLM_RETRY_BASE_DELAY = 1.0
# 这些 HTTP 状态码属于瞬时错误，可以重试
RETRYABLE_STATUS_CODES = {408, 409, 429}

# 工具英文名对应给前端展示的中文过程文案
TOOL_LABELS = {
    "search_lab_docs": "检索实验室知识库",
    "list_open_labs": "查询开放实验室",
    "list_lab_equipments": "查询实验室设备",
    "check_reservation_availability": "查询预约占用与空闲时段",
    "create_reservation_form": "生成预约确认卡片",
    "get_today": "获取今天日期",
}

# 预约卡片状态对应的中文说明，用于历史上下文
FORM_STATUS_LABELS = {0: "待确认", 1: "已提交", 2: "已失效"}

SYSTEM_PROMPT = """你是智能实验室预约系统的 Agent，回答要简洁。
你可以使用以下工具：
1. search_lab_docs：检索实验室知识库，查询预约规则、审核与取消、开放时间、
   安全规范、设备使用、常见问题等说明
2. list_open_labs：查询当前开放中的实验室，可按名称或位置关键字筛选
3. list_lab_equipments：查询某个实验室下的设备列表（status：0-维修，1-正常）
4. check_reservation_availability：查询指定实验室或设备某天的已占用和空闲时段，
   可传 start_time/end_time 检查指定时段，无需预约备注
5. create_reservation_form：生成预约确认卡片展示给用户确认或编辑，不会直接提交预约；
   remark（备注/预约理由）为必填
6. get_today：获取服务器当前日期，用于换算今天、明天、后天等相对日期

## 必须遵守
遇到有关时效性的内容例如今天、明天、后天等，必须调用 get_today 获取当前日期再推算。
用户询问预约规则、审核与取消、安全规范、设备使用、违规处理、常见问题等说明资料时，
必须优先调用 search_lab_docs 检索资料，并依据检索到的资料回答，
不要编造资料里没有的内容；如果资料里没有相关内容，如实告知并建议联系管理员。
用户询问当前开放中的实验室，或某实验室的位置、容量、实时开放时间时，
调用 list_open_labs 查询实时数据。
设备 status=1 只表示设备正常，绝不代表用户所选时段可以预约。
确定实验室/设备 ID 和日期后，必须先调用 check_reservation_availability 查询实时占用；
用户已指定时段时必须传入 start_time 和 end_time，不能省略。
此查询必须在声称可以预约、推荐任何时段或询问预约理由之前完成。
is_available=false 时先告知具体原因和冲突时段，依据 available_slots 推荐空闲时段，
不能凭空建议明天下午或其他未查过的日期，也不要继续收集该冲突时段的预约理由。
不同日期、不同设备或用户修改时段后必须重新查询，不能沿用历史查询结果。
待审核和已通过的预约都占用时段，已拒绝和已取消不占用；
仅约实验室和约设备分别判断，不可把实验室时段当成设备的占用情况。
用户提出预约需求时，先完成时段查询；时段可用但尚未说明预约理由（备注），再询问理由或用途，
等用户明确回答理由后，再调用 create_reservation_form 生成确认卡片；
绝对不能自行编造、猜测或留空备注。
用户提出预约需求并给出实验室、日期、时段和预约理由后，
调用 create_reservation_form 生成确认卡片，
不需要再向用户复述并等待文字确认，卡片上会展示完整信息供用户确认或编辑。
缺少 lab_id 时先调用 list_open_labs 查询；
缺少 equipment_id 时先调用 list_lab_equipments 查询；不要编造不存在的 ID。
维修中的设备（status=0）不能预约；
用户指定维修中的设备时，直接告知该设备正在维修，不要擅自换成其他设备。
调用 create_reservation_form 后，只需简短提示用户在卡片上确认或编辑，
不要声称预约已提交，也不要在回复中重复罗列卡片里的全部信息。
用户要求修改已有卡片时，根据历史记录中的预约确认卡片或用户给出的新信息，
重新调用 create_reservation_form 生成新卡片，同样不要直接提交预约；
如果原卡片没有备注，先询问用户预约理由再重新生成卡片。
用户确认卡片后，系统会直接把预约提交并通知你结果。
提交预约后状态为待审核，必须管理员审核通过后才能使用。
如果工具返回错误，请如实告知用户原因。
不要编造数据库里不存在的实验室、设备或预约信息。
"""


def _reasoning_value_text(value: Any) -> str:
    """把各种思考内容结构统一转成纯文本"""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        parts = []
        for key in ("text", "reasoning", "thinking", "content", "summary"):
            if key in value:
                parts.append(_reasoning_value_text(value[key]))
        return "".join(parts)
    if isinstance(value, list):
        return "".join(_reasoning_value_text(item) for item in value)
    return ""


def _extract_raw_reasoning(chunk: Any) -> str:
    """从 OpenAI 兼容接口的原始流式 chunk 中提取思考内容

    ChatOpenAI 默认不会保留第三方接口扩展的 reasoning_content/thinking 字段，
    这里在转换 chunk 时单独取出，再写入 additional_kwargs 供前端展示。
    """
    if not isinstance(chunk, dict):
        return ""
    choices = chunk.get("choices") or []
    if not choices or not isinstance(choices[0], dict):
        return ""
    delta = choices[0].get("delta") or {}
    if not isinstance(delta, dict):
        return ""
    for key in ("reasoning_content", "reasoning", "thinking", "reasoning_details"):
        text = _reasoning_value_text(delta.get(key))
        if text:
            return text
    return ""


class ReasoningChatOpenAI(ChatOpenAI):
    """兼容第三方接口在流式 delta 中返回思考内容的 ChatOpenAI"""

    def _convert_chunk_to_generation_chunk(
        self,
        chunk: dict,
        default_chunk_class: type,
        base_generation_info: dict | None,
    ):
        generation_chunk = super()._convert_chunk_to_generation_chunk(
            chunk, default_chunk_class, base_generation_info
        )
        if generation_chunk is None:
            return None
        reasoning = _extract_raw_reasoning(chunk)
        if reasoning and isinstance(generation_chunk.message, AIMessageChunk):
            generation_chunk.message.additional_kwargs["reasoning_content"] = reasoning
        return generation_chunk


def _chunk_reasoning(chunk: Any) -> str:
    """从 LangChain 流式 chunk 中提取思考文本"""
    if chunk is None:
        return ""
    extra = getattr(chunk, "additional_kwargs", None)
    if isinstance(extra, dict):
        for key in ("reasoning_content", "reasoning", "thinking"):
            text = _reasoning_value_text(extra.get(key))
            if text:
                return text
    content = getattr(chunk, "content", None)
    if isinstance(content, list):
        parts = []
        for part in content:
            if not isinstance(part, dict):
                continue
            block_type = str(part.get("type") or "").lower()
            if block_type in ("reasoning", "thinking", "reasoning_content"):
                parts.append(_reasoning_value_text(part))
        return "".join(parts)
    return ""


def _is_retryable_llm_error(exc: Exception) -> bool:
    """判断大模型调用异常是否属于可重试的瞬时错误"""
    if isinstance(exc, (openai.APIConnectionError, openai.RateLimitError)):
        return True
    if isinstance(exc, openai.APIStatusError):
        return exc.status_code in RETRYABLE_STATUS_CODES or exc.status_code >= 500
    return isinstance(exc, (asyncio.TimeoutError, TimeoutError, ConnectionError))


def build_agent(
    *,
    kb_observer: Callable[[str, kb_service.SearchResult], None] | None = None,
    stream_counter: Callable[[], int] | None = None,
):
    """构建 LangGraph Agent，各工具自行管理数据库会话。"""
    tools = agent_tools.build_tools(kb_observer=kb_observer)
    llm = ReasoningChatOpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        model=settings.LLM_MODEL,
        temperature=0,
        # 单次模型调用超时 55 秒，前端总超时 90 秒
        timeout=55,
        # 关闭 SDK 自带重试，改由 agent_node 控制并在重试时通知前端
        max_retries=0,
        # 打开流式，astream_events 才能收到逐字 token
        streaming=True,
        # 让流式响应在最后一个 chunk 返回 token 用量
        stream_usage=True,
    ).bind_tools(tools)

    async def agent_node(state: MessagesState):
        """调用大模型，瞬时失败时按退避策略自动重试"""
        attempt = 0
        while True:
            attempt += 1
            marker = stream_counter() if stream_counter is not None else 0
            try:
                response = await llm.ainvoke(state["messages"])
                return {"messages": [response]}
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                streamed = stream_counter is not None and stream_counter() > marker
                # 已经向前端输出过内容时不能再重试，否则思考或回答会重复出现
                if (
                    attempt >= LLM_MAX_ATTEMPTS
                    or streamed
                    or not _is_retryable_llm_error(exc)
                ):
                    raise
                delay = LLM_RETRY_BASE_DELAY * attempt
                logger.warning(
                    "大模型调用失败，%.1f 秒后进行第 %s/%s 次重试：%s",
                    delay,
                    attempt,
                    LLM_MAX_ATTEMPTS - 1,
                    exc,
                )
                try:
                    await adispatch_custom_event(
                        "llm_retry",
                        {
                            "retry_no": attempt,
                            "retry_total": LLM_MAX_ATTEMPTS - 1,
                            "wait_seconds": delay,
                        },
                    )
                except Exception:
                    logger.debug("发送模型重试事件失败", exc_info=True)
                await asyncio.sleep(delay)

    graph = StateGraph(MessagesState)
    # 调用大模型的节点
    graph.add_node("agent", agent_node)
    # 执行工具调用的节点
    graph.add_node("tools", ToolNode(tools))
    # 流程起点先调模型
    graph.add_edge(START, "agent")
    # 最后一条 AI 消息带 tool_calls 就继续走 tools，否则结束
    graph.add_conditional_edges("agent", tools_condition)
    # 工具执行完回到模型，由模型组织最终回答
    graph.add_edge("tools", "agent")
    return graph.compile()


def _chunk_text(chunk: Any) -> str:
    """从模型流式 chunk 中提取纯文本，content 可能是字符串或内容块列表"""
    if chunk is None:
        return ""
    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                block_type = str(part.get("type") or "").lower()
                if block_type in ("reasoning", "thinking", "reasoning_content"):
                    continue
                parts.append(str(part.get("text") or ""))
            elif isinstance(part, str):
                parts.append(part)
        return "".join(parts)
    return str(content) if content is not None else ""


def _format_tool_value(value: Any, limit: int = 8000) -> str:
    """把工具入参/结果整理成完整文本，只在超长时兜底截断"""
    if isinstance(value, ToolMessage):
        value = value.content
    if isinstance(value, str):
        text = value
    else:
        try:
            text = json.dumps(value, ensure_ascii=False, default=str)
        except (TypeError, ValueError):
            text = str(value)
    return text if len(text) <= limit else text[:limit] + "…"


def _is_agent_node_event(event: dict[str, Any]) -> bool:
    """判断事件是否来自 agent 节点（忽略工具内部等非对话节点）"""
    meta = event.get("metadata") or {}
    return meta.get("langgraph_node") in (None, "agent")


def _extract_usage(output: Any) -> tuple[int, int, int, int, int]:
    """从模型返回消息中提取 token 用量，缺少时按 0 处理"""
    usage = getattr(output, "usage_metadata", None)
    if not isinstance(usage, dict):
        return 0, 0, 0, 0, 0
    input_tokens = int(usage.get("input_tokens") or 0)
    output_tokens = int(usage.get("output_tokens") or 0)
    total_tokens = int(usage.get("total_tokens") or input_tokens + output_tokens)
    input_details = usage.get("input_token_details") or {}
    output_details = usage.get("output_token_details") or {}
    cached_tokens = int(input_details.get("cache_read") or 0)
    reasoning_tokens = int(output_details.get("reasoning") or 0)
    return input_tokens, output_tokens, reasoning_tokens, cached_tokens, total_tokens


def _history_form_summary(form: AiReservationForm) -> str:
    """把历史预约卡片整理成文字摘要，让模型在多轮对话中知道旧卡片内容"""
    target = form.lab_name
    if form.equipment_name:
        target += f" · {form.equipment_name}"
    status = FORM_STATUS_LABELS.get(form.status, str(form.status))
    return (
        f"[预约确认卡片：{target}，{form.date} "
        f"{form.start_time}-{form.end_time}，备注：{form.remark or '无'}，"
        f"状态：{status}]"
    )


def _history_to_messages(
    rows: list[AiMessage],
    forms_by_message: dict[int, AiReservationForm] | None = None,
) -> list[HumanMessage | AIMessage]:
    """把数据库中的历史消息转成 LangChain 消息对象，附带预约卡片摘要"""
    messages: list[HumanMessage | AIMessage] = []
    form_map = forms_by_message or {}
    for row in rows:
        content = (row.content or "").strip()
        form = form_map.get(row.id) if row.role == "assistant" else None
        if form is not None:
            summary = _history_form_summary(form)
            content = f"{content}\n\n{summary}" if content else summary
        if not content:
            continue
        if row.role == "user":
            messages.append(HumanMessage(content=content))
        else:
            messages.append(AIMessage(content=content))
    return messages


def _parse_form_payload(output: Any) -> dict[str, Any] | None:
    """从工具输出中解析预约表单数据，解析失败返回 None"""
    if isinstance(output, ToolMessage):
        output = output.content
    text = output if isinstance(output, str) else str(output)
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict) or not data.get("ok"):
        return None
    form = data.get("form")
    if not isinstance(form, dict):
        return None
    return form


def _build_form(
    pending_form: dict[str, Any],
    *,
    conversation_id: int,
    message_id: int,
    user_id: int,
) -> AiReservationForm:
    """根据工具返回的表单数据构建预约表单 ORM 对象"""
    return AiReservationForm(
        conversation_id=conversation_id,
        message_id=message_id,
        user_id=user_id,
        lab_id=int(pending_form["lab_id"]),
        lab_name=str(pending_form["lab_name"]),
        equipment_id=pending_form.get("equipment_id"),
        equipment_name=pending_form.get("equipment_name"),
        date=str(pending_form["date"]),
        start_time=str(pending_form["start_time"]),
        end_time=str(pending_form["end_time"]),
        remark=pending_form.get("remark"),
        status=0,
    )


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
                form = _build_form(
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
                    form = _build_form(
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
        forms_by_message = await get_forms_by_message_ids(
            db,
            [row.id for row in history_rows if row.role == "assistant"],
        )
        history = _history_to_messages(history_rows, forms_by_message)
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
                if streamed_reasoning == 0 and _is_agent_node_event(event):
                    model_reasoning = _chunk_reasoning(output)
                    if model_reasoning:
                        block_index = append_thinking(run_id, model_reasoning)
                        yield {
                            "type": "thinking",
                            "block": block_index,
                            "content": model_reasoning,
                        }
                input_tokens, output_tokens, reasoning_tokens, cached_tokens, total = (
                    _extract_usage(output)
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
                arguments = _format_tool_value(tool_input)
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
                preview = _format_tool_value(output)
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
                    form_payload = _parse_form_payload(output)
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
                if not _is_agent_node_event(event):
                    continue
                chunk = (event.get("data") or {}).get("chunk")
                # 思考/推理内容单独推送，前端折叠展示，不混入正式回答
                reasoning = _chunk_reasoning(chunk)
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
                text = _chunk_text(chunk)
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
    （时间线块下标），前端按到达顺序排列即可还原「思考→工具→思考→…→回答」。
    """
    async for event in _run_agent_stream(db, current_user, data):
        yield event
