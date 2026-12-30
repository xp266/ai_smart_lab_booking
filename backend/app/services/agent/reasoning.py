from typing import Any

from langchain_core.messages import AIMessageChunk
from langchain_openai import ChatOpenAI


def reasoning_value_text(value: Any) -> str:
    """把各种思考内容结构统一转成纯文本"""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        parts = []
        for key in ("text", "reasoning", "thinking", "content", "summary"):
            if key in value:
                parts.append(reasoning_value_text(value[key]))
        return "".join(parts)
    if isinstance(value, list):
        return "".join(reasoning_value_text(item) for item in value)
    return ""


def extract_raw_reasoning(chunk: Any) -> str:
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
        text = reasoning_value_text(delta.get(key))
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
        reasoning = extract_raw_reasoning(chunk)
        if reasoning and isinstance(generation_chunk.message, AIMessageChunk):
            generation_chunk.message.additional_kwargs["reasoning_content"] = reasoning
        return generation_chunk


def chunk_reasoning(chunk: Any) -> str:
    """从 LangChain 流式 chunk 中提取思考文本"""
    if chunk is None:
        return ""
    extra = getattr(chunk, "additional_kwargs", None)
    if isinstance(extra, dict):
        for key in ("reasoning_content", "reasoning", "thinking"):
            text = reasoning_value_text(extra.get(key))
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
                parts.append(reasoning_value_text(part))
        return "".join(parts)
    return ""


def chunk_text(chunk: Any) -> str:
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
