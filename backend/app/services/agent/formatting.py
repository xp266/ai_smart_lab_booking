import json
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.models.ai import AiMessage, AiReservationForm
from app.services.agent.constants import FORM_STATUS_LABELS


def format_tool_value(value: Any, limit: int = 8000) -> str:
    """把工具入参和结果整理成完整文本，超长时截断"""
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


def is_agent_node_event(event: dict[str, Any]) -> bool:
    """判断事件是否来自 agent 节点（忽略工具内部等非对话节点）"""
    meta = event.get("metadata") or {}
    return meta.get("langgraph_node") in (None, "agent")


def extract_usage(output: Any) -> tuple[int, int, int, int, int]:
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


def history_form_summary(form: AiReservationForm) -> str:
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


def history_to_messages(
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
            summary = history_form_summary(form)
            content = f"{content}\n\n{summary}" if content else summary
        if not content:
            continue
        if row.role == "user":
            messages.append(HumanMessage(content=content))
        else:
            messages.append(AIMessage(content=content))
    return messages


def parse_form_payload(output: Any) -> dict[str, Any] | None:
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


def build_form(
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
