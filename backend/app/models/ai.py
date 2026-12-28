from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AiConversation(Base):
    """AI 对话会话模型"""

    __tablename__ = "ai_conversations"
    __table_args__ = {"comment": "AI 对话会话表"}

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="所属用户",
    )
    title: Mapped[str] = mapped_column(
        String(100), nullable=False, default="新对话", comment="会话标题"
    )
    message_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="消息数量"
    )
    last_message_time: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="最后消息时间"
    )


class AiMessage(Base):
    """AI 对话消息模型"""

    __tablename__ = "ai_messages"
    __table_args__ = {"comment": "AI 对话消息表"}

    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("ai_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="所属会话",
    )
    role: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="角色：user-用户，assistant-助手"
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="消息内容")
    thinking: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="模型思考过程内容"
    )
    status: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, comment="状态：1-成功，2-失败，3-已中断"
    )
    error_message: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="失败原因"
    )
    tool_calls: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True, comment="工具调用摘要"
    )
    timeline: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True, comment="思考与工具按发生顺序排列的过程时间线"
    )


class AiReservationForm(Base):
    """AI 预约表单模型"""

    __tablename__ = "ai_reservation_forms"
    __table_args__ = {"comment": "AI 预约表单表"}

    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("ai_conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="所属会话",
    )
    message_id: Mapped[int] = mapped_column(
        ForeignKey("ai_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="展示该表单的助手消息",
    )
    user_id: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True, comment="用户ID"
    )
    lab_id: Mapped[int] = mapped_column(Integer, nullable=False, comment="实验室ID")
    lab_name: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="实验室名称快照"
    )
    equipment_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="设备ID，空表示只预约实验室"
    )
    equipment_name: Mapped[str | None] = mapped_column(
        String(50), nullable=True, comment="设备名称快照"
    )
    date: Mapped[str] = mapped_column(String(20), nullable=False, comment="预约日期")
    start_time: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="开始时间"
    )
    end_time: Mapped[str] = mapped_column(
        String(20), nullable=False, comment="结束时间"
    )
    remark: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="备注"
    )
    status: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="状态：0-待确认，1-已提交，2-已失效",
    )
    reservation_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="提交后生成的预约ID"
    )


class AiUsageLog(Base):
    """AI 用量流水模型"""

    __tablename__ = "ai_usage_logs"
    __table_args__ = (
        Index("ix_ai_usage_logs_create_time", "create_time"),
        {"comment": "AI 用量流水表"},
    )

    request_id: Mapped[str] = mapped_column(
        String(36), nullable=False, unique=True, index=True, comment="请求ID"
    )
    user_id: Mapped[int] = mapped_column(
        Integer, nullable=False, index=True, comment="用户ID"
    )
    username: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="用户账号快照"
    )
    user_name: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="用户姓名快照"
    )
    conversation_id: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="会话ID"
    )
    conversation_title: Mapped[str | None] = mapped_column(
        String(100), nullable=True, comment="会话标题快照"
    )
    question: Mapped[str] = mapped_column(Text, nullable=False, comment="用户问题快照")
    answer: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="助手回答快照"
    )
    model: Mapped[str] = mapped_column(String(100), nullable=False, comment="模型名称")
    status: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        comment="状态：0-处理中，1-成功，2-失败，3-已中断",
    )
    error_message: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="错误信息"
    )
    llm_call_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="模型调用次数"
    )
    tool_call_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="工具调用次数"
    )
    tool_calls: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON, nullable=True, comment="工具调用明细"
    )
    input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="输入token数"
    )
    output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="输出token数"
    )
    reasoning_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="推理token数"
    )
    cached_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="模型缓存命中token数"
    )
    total_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="总token数"
    )
    kb_search_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="知识库检索次数"
    )
    first_token_ms: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="首字耗时（毫秒）"
    )
    duration_ms: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="总耗时（毫秒）"
    )
    estimated_cost: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 6), nullable=True, comment="预估费用（美元）"
    )


class AiLlmCall(Base):
    """AI 模型调用明细模型"""

    __tablename__ = "ai_llm_calls"
    __table_args__ = {"comment": "AI 模型调用明细表"}

    usage_log_id: Mapped[int] = mapped_column(
        ForeignKey("ai_usage_logs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="所属用量流水",
    )
    step_no: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="第几次模型调用"
    )
    model: Mapped[str] = mapped_column(String(100), nullable=False, comment="模型名称")
    input_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="输入token数"
    )
    output_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="输出token数"
    )
    reasoning_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="推理token数"
    )
    cached_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="模型缓存命中token数"
    )
    total_tokens: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="总token数"
    )
    latency_ms: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="调用耗时（毫秒）"
    )
    finish_reason: Mapped[str | None] = mapped_column(
        String(50), nullable=True, comment="结束原因"
    )
