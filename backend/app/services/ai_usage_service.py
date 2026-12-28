import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.common.response import PageResponse
from app.config import settings
from app.models.ai import AiLlmCall, AiUsageLog
from app.models.base import utc_now
from app.schemas.ai import (
    LlmCallResponse,
    UsageLogDetailResponse,
    UsageLogResponse,
    UsageStatsResponse,
)
from app.services import models_dev_service
from app.utils.datetime_utils import local_date_to_utc_naive, to_local_str

logger = logging.getLogger(__name__)


def _parse_local_date(value: str, *, next_day: bool = False) -> datetime:
    """解析本地日期筛选参数，格式错误时转成业务异常"""
    try:
        return local_date_to_utc_naive(value, next_day=next_day)
    except ValueError:
        raise BusinessException(message="日期格式错误，应为 YYYY-MM-DD") from None


@dataclass
class LlmCallRecord:
    """单次模型调用的采集数据"""

    step_no: int
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    reasoning_tokens: int = 0
    cached_tokens: int = 0
    total_tokens: int = 0
    latency_ms: int = 0
    finish_reason: str | None = None


@dataclass
class UsageCollector:
    """一轮对话的用量采集器，由 Agent 事件流写入，结束时落库"""

    user_id: int
    username: str
    user_name: str
    question: str
    model: str
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    conversation_id: int | None = None
    conversation_title: str | None = None
    started_at: datetime = field(default_factory=utc_now)
    status: int = 0
    error_message: str | None = None
    answer: str = ""
    first_token_ms: int | None = None
    duration_ms: int | None = None
    kb_search_count: int = 0
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    llm_calls: list[LlmCallRecord] = field(default_factory=list)

    def mark_first_token(self) -> None:
        """记录首字耗时，只记第一次"""
        if self.first_token_ms is None:
            elapsed = datetime.now(UTC).replace(tzinfo=None) - self.started_at
            self.first_token_ms = max(0, int(elapsed.total_seconds() * 1000))

    def finish(self, status: int, error_message: str | None = None) -> None:
        """标记本轮结束状态并计算总耗时"""
        self.status = status
        self.error_message = error_message
        elapsed = datetime.now(UTC).replace(tzinfo=None) - self.started_at
        self.duration_ms = max(0, int(elapsed.total_seconds() * 1000))


def _estimate_call_cost(model: str, call: LlmCallRecord) -> Decimal | None:
    """按 models.dev 价格目录估算单次模型调用的费用（美元）"""
    return models_dev_service.estimate_cost(
        model,
        input_tokens=call.input_tokens,
        output_tokens=call.output_tokens,
        cached_tokens=call.cached_tokens,
        reasoning_tokens=call.reasoning_tokens,
        base_url=settings.LLM_BASE_URL,
    )


def _estimate_cost(collector: UsageCollector) -> Decimal | None:
    """逐个模型调用按 models.dev 单价估算本轮费用，未匹配到单价时返回 None"""
    total = Decimal(0)
    priced = False
    for call in collector.llm_calls:
        cost = _estimate_call_cost(call.model, call)
        # 接口返回的模型名可能与配置不一致，匹配不到时退回配置的模型名
        if cost is None and call.model != collector.model:
            cost = _estimate_call_cost(collector.model, call)
        if cost is not None:
            total += cost
            priced = True
    if not priced:
        return None
    return total.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def _sum_tokens(collector: UsageCollector) -> tuple[int, int, int, int, int]:
    """汇总本轮所有模型调用的 token"""
    input_tokens = sum(call.input_tokens for call in collector.llm_calls)
    output_tokens = sum(call.output_tokens for call in collector.llm_calls)
    reasoning_tokens = sum(call.reasoning_tokens for call in collector.llm_calls)
    cached_tokens = sum(call.cached_tokens for call in collector.llm_calls)
    total_tokens = sum(call.total_tokens for call in collector.llm_calls)
    return input_tokens, output_tokens, reasoning_tokens, cached_tokens, total_tokens


async def save_usage_log(db: AsyncSession, collector: UsageCollector) -> AiUsageLog:
    """写入用量流水和模型明细，由调用方统一提交事务。"""
    input_tokens, output_tokens, reasoning_tokens, cached_tokens, total_tokens = (
        _sum_tokens(collector)
    )
    log = AiUsageLog(
        request_id=collector.request_id,
        user_id=collector.user_id,
        username=collector.username,
        user_name=collector.user_name,
        conversation_id=collector.conversation_id,
        conversation_title=collector.conversation_title,
        question=collector.question,
        answer=collector.answer or None,
        model=collector.model,
        status=collector.status,
        error_message=(
            (collector.error_message or None) and collector.error_message[:500]
        ),
        llm_call_count=len(collector.llm_calls),
        tool_call_count=len(collector.tool_calls),
        tool_calls=collector.tool_calls or None,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        reasoning_tokens=reasoning_tokens,
        cached_tokens=cached_tokens,
        total_tokens=total_tokens,
        kb_search_count=collector.kb_search_count,
        first_token_ms=collector.first_token_ms,
        duration_ms=collector.duration_ms,
        estimated_cost=_estimate_cost(collector),
        create_time=collector.started_at,
        update_time=utc_now(),
    )
    db.add(log)
    await db.flush()
    for call in collector.llm_calls:
        db.add(
            AiLlmCall(
                usage_log_id=log.id,
                step_no=call.step_no,
                model=call.model,
                input_tokens=call.input_tokens,
                output_tokens=call.output_tokens,
                reasoning_tokens=call.reasoning_tokens,
                cached_tokens=call.cached_tokens,
                total_tokens=call.total_tokens,
                latency_ms=call.latency_ms,
                finish_reason=call.finish_reason,
            )
        )
    await db.flush()
    return log


def _to_usage_response(item: AiUsageLog) -> UsageLogResponse:
    """流水 ORM 转响应，补充缓存命中标记与本地时间"""
    return UsageLogResponse(
        id=item.id,
        request_id=item.request_id,
        user_id=item.user_id,
        username=item.username,
        user_name=item.user_name,
        conversation_id=item.conversation_id,
        conversation_title=item.conversation_title,
        question=item.question,
        model=item.model,
        status=item.status,
        error_message=item.error_message,
        llm_call_count=item.llm_call_count,
        tool_call_count=item.tool_call_count,
        input_tokens=item.input_tokens,
        output_tokens=item.output_tokens,
        reasoning_tokens=item.reasoning_tokens,
        cached_tokens=item.cached_tokens,
        total_tokens=item.total_tokens,
        kb_search_count=item.kb_search_count,
        first_token_ms=item.first_token_ms,
        duration_ms=item.duration_ms,
        estimated_cost=(
            float(item.estimated_cost) if item.estimated_cost is not None else None
        ),
        cache_hit=item.cached_tokens > 0,
        create_time=to_local_str(item.create_time),
    )


def _build_conditions(
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    user_key_words: str | None = None,
    status: int | None = None,
    cache_hit: bool | None = None,
    model: str | None = None,
) -> list:
    """组装流水查询条件"""
    conditions = []
    if start_date and end_date and start_date > end_date:
        raise BusinessException(message="结束日期不能早于开始日期")
    if start_date:
        conditions.append(AiUsageLog.create_time >= _parse_local_date(start_date))
    if end_date:
        conditions.append(
            AiUsageLog.create_time < _parse_local_date(end_date, next_day=True)
        )
    if user_key_words:
        keyword = f"%{user_key_words}%"
        conditions.append(
            or_(AiUsageLog.username.like(keyword), AiUsageLog.user_name.like(keyword))
        )
    if status is not None:
        conditions.append(AiUsageLog.status == status)
    if cache_hit is True:
        conditions.append(AiUsageLog.cached_tokens > 0)
    elif cache_hit is False:
        conditions.append(AiUsageLog.cached_tokens == 0)
    if model:
        conditions.append(AiUsageLog.model == model)
    return conditions


async def get_usage_page_list(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    start_date: str | None = None,
    end_date: str | None = None,
    user_key_words: str | None = None,
    status: int | None = None,
    cache_hit: bool | None = None,
    model: str | None = None,
) -> PageResponse:
    """获取用量流水分页列表"""
    conditions = _build_conditions(
        start_date=start_date,
        end_date=end_date,
        user_key_words=user_key_words,
        status=status,
        cache_hit=cache_hit,
        model=model,
    )
    count_stmt = select(func.count()).select_from(AiUsageLog)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = (await db.execute(count_stmt)).scalar_one()

    list_stmt = (
        select(AiUsageLog)
        .where(*conditions)
        .order_by(AiUsageLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = (await db.execute(list_stmt)).scalars().all()
    return PageResponse(
        list=[_to_usage_response(item) for item in rows],
        total=total,
    )


async def get_usage_detail(db: AsyncSession, log_id: int) -> UsageLogDetailResponse:
    """获取单条用量流水详情，包含模型调用明细"""
    item = await db.get(AiUsageLog, log_id)
    if item is None:
        raise BusinessException(message="用量流水不存在")
    calls = (
        (
            await db.execute(
                select(AiLlmCall)
                .where(AiLlmCall.usage_log_id == log_id)
                .order_by(AiLlmCall.step_no.asc())
            )
        )
        .scalars()
        .all()
    )
    base = _to_usage_response(item)
    return UsageLogDetailResponse(
        **base.model_dump(),
        answer=item.answer,
        tool_calls=item.tool_calls,
        llm_calls=[LlmCallResponse.model_validate(call) for call in calls],
    )


async def get_usage_stats(
    db: AsyncSession,
    start_date: str | None = None,
    end_date: str | None = None,
    user_key_words: str | None = None,
    status: int | None = None,
    cache_hit: bool | None = None,
    model: str | None = None,
) -> UsageStatsResponse:
    """按筛选条件聚合用量统计"""
    conditions = _build_conditions(
        start_date=start_date,
        end_date=end_date,
        user_key_words=user_key_words,
        status=status,
        cache_hit=cache_hit,
        model=model,
    )
    stmt = select(
        func.count(AiUsageLog.id),
        func.sum(case((AiUsageLog.status == 1, 1), else_=0)),
        func.sum(case((AiUsageLog.status == 2, 1), else_=0)),
        func.sum(case((AiUsageLog.status == 3, 1), else_=0)),
        func.sum(case((AiUsageLog.status == 0, 1), else_=0)),
        func.coalesce(func.sum(AiUsageLog.total_tokens), 0),
        func.coalesce(func.sum(AiUsageLog.input_tokens), 0),
        func.coalesce(func.sum(AiUsageLog.output_tokens), 0),
        func.coalesce(func.sum(AiUsageLog.reasoning_tokens), 0),
        func.coalesce(func.sum(AiUsageLog.cached_tokens), 0),
        func.coalesce(func.sum(AiUsageLog.kb_search_count), 0),
        func.coalesce(func.sum(AiUsageLog.estimated_cost), 0),
        func.count(AiUsageLog.estimated_cost),
    ).select_from(AiUsageLog)
    if conditions:
        stmt = stmt.where(*conditions)
    row = (await db.execute(stmt)).one()
    (
        total,
        success_count,
        failed_count,
        interrupted_count,
        running_count,
        total_tokens,
        input_tokens,
        output_tokens,
        reasoning_tokens,
        cached_tokens,
        kb_search_count,
        cost_sum,
        cost_count,
    ) = row

    total = int(total or 0)
    success_count = int(success_count or 0)
    input_tokens = int(input_tokens or 0)
    cached_tokens = int(cached_tokens or 0)
    kb_search_count = int(kb_search_count or 0)
    cost_count = int(cost_count or 0)

    return UsageStatsResponse(
        total_requests=total,
        success_count=success_count,
        failed_count=int(failed_count or 0),
        interrupted_count=int(interrupted_count or 0),
        running_count=int(running_count or 0),
        total_tokens=int(total_tokens or 0),
        input_tokens=input_tokens,
        output_tokens=int(output_tokens or 0),
        reasoning_tokens=int(reasoning_tokens or 0),
        cached_tokens=cached_tokens,
        model_cache_hit_rate=(
            round(cached_tokens / input_tokens * 100, 1) if input_tokens else 0
        ),
        kb_search_count=kb_search_count,
        estimated_cost=round(float(cost_sum), 6) if cost_count else None,
    )


async def get_usage_models(db: AsyncSession) -> list[str]:
    """获取流水里出现过的模型名称，供筛选项使用"""
    rows = (
        (
            await db.execute(
                select(AiUsageLog.model).distinct().order_by(AiUsageLog.model)
            )
        )
        .scalars()
        .all()
    )
    return list(rows)
