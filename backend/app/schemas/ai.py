from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatRequest(BaseModel):
    """发起对话的请求"""

    conversation_id: int | None = Field(
        default=None, gt=0, description="会话 ID，不传表示新建会话"
    )
    content: str = Field(min_length=1, max_length=2000, description="用户输入内容")

    @field_validator("content", mode="before")
    @classmethod
    def _strip_content(cls, value: object) -> object:
        """去除首尾空白"""
        if isinstance(value, str):
            return value.strip()
        return value


class ConversationResponse(BaseModel):
    """会话列表的响应字段"""

    id: int
    title: str
    message_count: int
    last_message_time: str | None = None
    create_time: str | None = None


class MessageResponse(BaseModel):
    """会话消息的响应字段"""

    id: int
    role: str
    content: str
    status: int
    error_message: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    create_time: str | None = None


class UsageLogResponse(BaseModel):
    """用量流水列表的响应字段"""

    id: int
    request_id: str
    user_id: int
    username: str
    user_name: str
    conversation_id: int | None = None
    conversation_title: str | None = None
    question: str
    model: str
    status: int
    error_message: str | None = None
    llm_call_count: int
    tool_call_count: int
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cached_tokens: int
    total_tokens: int
    kb_search_count: int
    first_token_ms: int | None = None
    duration_ms: int | None = None
    estimated_cost: float | None = None
    cache_hit: bool = False
    create_time: str | None = None

    model_config = ConfigDict(from_attributes=True)


class LlmCallResponse(BaseModel):
    """模型调用明细的响应字段"""

    id: int
    step_no: int
    model: str
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cached_tokens: int
    total_tokens: int
    latency_ms: int
    finish_reason: str | None = None

    model_config = ConfigDict(from_attributes=True)


class UsageLogDetailResponse(UsageLogResponse):
    """用量流水详情的响应字段"""

    answer: str | None = None
    tool_calls: list[dict[str, Any]] | None = None
    llm_calls: list[LlmCallResponse] = Field(default_factory=list)


class UsageStatsResponse(BaseModel):
    """用量统计的响应字段"""

    total_requests: int = 0
    success_count: int = 0
    failed_count: int = 0
    interrupted_count: int = 0
    running_count: int = 0
    total_tokens: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0
    cached_tokens: int = 0
    model_cache_hit_rate: float = 0
    kb_search_count: int = 0
    estimated_cost: float | None = None
    has_cost_config: bool = False
