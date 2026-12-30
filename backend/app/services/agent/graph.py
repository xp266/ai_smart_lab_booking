import asyncio
import logging
from collections.abc import Callable

import openai
from langchain_core.callbacks import adispatch_custom_event
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.config import settings
from app.services.agent import kb_service, tools
from app.services.agent.constants import (
    LLM_MAX_ATTEMPTS,
    LLM_RETRY_BASE_DELAY,
    RETRYABLE_STATUS_CODES,
)
from app.services.agent.reasoning import ReasoningChatOpenAI

logger = logging.getLogger(__name__)


def is_retryable_llm_error(exc: Exception) -> bool:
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
    graph_tools = tools.build_tools(kb_observer=kb_observer)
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
    ).bind_tools(graph_tools)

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
                    or not is_retryable_llm_error(exc)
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
    graph.add_node("tools", ToolNode(graph_tools))
    # 流程起点先调模型
    graph.add_edge(START, "agent")
    # 最后一条 AI 消息带 tool_calls 就继续走 tools，否则结束
    graph.add_conditional_edges("agent", tools_condition)
    # 工具执行完回到模型，由模型组织最终回答
    graph.add_edge("tools", "agent")
    return graph.compile()
