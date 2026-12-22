import logging
from collections.abc import AsyncIterator
from typing import Any

from langchain_core.messages import (
    AIMessage,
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
from app.models.user import User
from app.schemas.ai import ChatRequest
from app.services import agent_tools

logger = logging.getLogger(__name__)

# 单次图执行的最大步数，agent 与 tools 每执行一次各算一步，防止无限循环
RECURSION_LIMIT = 10

# 工具英文名对应给前端展示的中文过程文案
TOOL_LABELS = {
    "search_lab_docs": "检索实验室知识库",
    "list_open_labs": "查询开放实验室",
    "list_lab_equipments": "查询实验室设备",
    "create_lab_reservation": "提交预约",
    "get_today": "获取今天日期",
}

SYSTEM_PROMPT = """你是智能实验室预约系统的 Agent，回答要简洁。
你可以使用以下工具：
1. search_lab_docs：检索实验室知识库，查询预约规则、审核与取消、开放时间、
   安全规范、设备使用、常见问题等说明
2. list_open_labs：查询当前开放中的实验室，可按名称或位置关键字筛选
3. list_lab_equipments：查询某个实验室下的设备列表（status：0-维修，1-正常）
4. create_lab_reservation：创建实验室或设备的预约记录
5. get_today：获取服务器当前日期，用于换算今天、明天、后天等相对日期

## 必须遵守
当用户提到今天、明天、后天等相对日期时，
请先调用 get_today 获取当前日期再推算，不要直接说无法确定日期。
用户询问预约规则、审核与取消、安全规范、设备使用、违规处理、常见问题等说明资料时，
必须优先调用 search_lab_docs 检索资料，并依据检索到的资料回答，
不要编造资料里没有的内容；如果资料里没有相关内容，如实告知并建议联系管理员。
用户询问当前开放中的实验室，或某实验室的位置、容量、实时开放时间时，
调用 list_open_labs 查询实时数据。
在提交预约之前，必须向用户复述：
实验室名称与 ID（预约设备时还要有设备名称与 ID）、预约日期、开始时间、结束时间，
并等待用户明确回复「确认」「确认预约」「就这样预约」等确定性消息后，
才能调用 create_lab_reservation。
缺少 lab_id 时先调用 list_open_labs 查询；
缺少 equipment_id 时先调用 list_lab_equipments 查询；不要编造不存在的 ID。
维修中的设备（status=0）不能预约；
用户指定维修中的设备时，直接告知该设备正在维修，不要擅自换成其他设备。
提交预约后状态为待审核，必须管理员审核通过后才能使用。
时段冲突由后端校验，如果工具返回错误，请如实告知用户原因。
不要编造数据库里不存在的实验室、设备或预约信息。
如果用户只是闲聊，不需要调用任何工具。
"""


def build_agent(db: AsyncSession, current_user: User):
    """构建 LangGraph Agent，工具按请求注入 db 和当前用户"""
    tools = agent_tools.build_tools(db, current_user)
    llm = ChatOpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        model=settings.LLM_MODEL,
        temperature=0,
        # 单次模型调用超时 55 秒，前端总超时 90 秒
        timeout=55,
        max_retries=0,
        # 打开流式，astream_events 才能收到逐字 token
        streaming=True,
    ).bind_tools(tools)

    async def agent_node(state: MessagesState):
        """调用大模型，返回模型消息"""
        response = await llm.ainvoke(state["messages"])
        return {"messages": [response]}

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
                parts.append(str(part.get("text") or ""))
            elif isinstance(part, str):
                parts.append(part)
        return "".join(parts)
    return str(content) if content is not None else ""


def _tool_output_preview(output: Any, limit: int = 200) -> str:
    """把工具结果截成短预览，避免整段 JSON 刷到前端过程区"""
    if isinstance(output, ToolMessage):
        output = output.content
    text = output if isinstance(output, str) else str(output)
    return text if len(text) <= limit else text[:limit] + "…"


def _build_history(data: ChatRequest) -> list[HumanMessage | AIMessage]:
    """把前端消息转成 LangChain 消息对象，忽略空白内容"""
    if not data.messages:
        raise BusinessException(message="对话内容为空")
    history: list[HumanMessage | AIMessage] = []
    for message in data.messages:
        content = message.content.strip()
        if not content:
            continue
        if message.role == "user":
            history.append(HumanMessage(content=content))
        else:
            history.append(AIMessage(content=content))
    if not history:
        raise BusinessException(message="请输入你要对话的内容")
    return history


async def stream_agent(
    db: AsyncSession, current_user: User, data: ChatRequest
) -> AsyncIterator[dict]:
    """运行 Agent 并以事件流形式产出结果，供 SSE 推送给前端

    事件类型：status / tool_start / tool_end / token / done / error
    """
    try:
        if not settings.LLM_API_KEY:
            raise BusinessException(message="未获取到大模型的API Key")
        history = _build_history(data)
        agent = build_agent(db, current_user)
        inputs = {"messages": [SystemMessage(content=SYSTEM_PROMPT), *history]}

        yield {"type": "status", "message": "正在思考…"}
        sent_token = False

        async for event in agent.astream_events(
            inputs,
            version="v2",
            config={"recursion_limit": RECURSION_LIMIT},
        ):
            kind = event.get("event")
            if kind == "on_tool_start":
                name = event.get("name") or ""
                yield {
                    "type": "tool_start",
                    "name": name,
                    "label": TOOL_LABELS.get(name, name),
                }
            elif kind == "on_tool_end":
                name = event.get("name") or ""
                yield {
                    "type": "tool_end",
                    "name": name,
                    "label": TOOL_LABELS.get(name, name),
                    "preview": _tool_output_preview(
                        (event.get("data") or {}).get("output")
                    ),
                }
            elif kind == "on_chat_model_stream":
                # 只收 agent 节点吐出的字，其它内部事件忽略
                meta = event.get("metadata") or {}
                if meta.get("langgraph_node") not in (None, "agent"):
                    continue
                text = _chunk_text((event.get("data") or {}).get("chunk"))
                if text:
                    sent_token = True
                    yield {"type": "token", "content": text}

        if not sent_token:
            yield {"type": "error", "message": "大模型没有返回内容"}
            return
        # 正常结束：done 不再携带全文，前端已经用 token 拼接好了
        yield {"type": "done"}
    except BusinessException as exc:
        # 流已经是 SSE，错误也通过事件返回，不抛成普通 JSON
        yield {"type": "error", "message": exc.message}
    except GraphRecursionError:
        logger.exception("Agent 工具调用次数超过上限")
        yield {"type": "error", "message": "工具调用次数过多，请换个问法重试"}
    except Exception:
        logger.exception("大模型调用失败")
        yield {"type": "error", "message": "大模型调用失败，请稍后重试"}
