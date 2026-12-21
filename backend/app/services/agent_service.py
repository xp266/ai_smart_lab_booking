import logging

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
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

SYSTEM_PROMPT = """你是智能实验室预约系统的 Agent，回答要简洁。
你可以使用以下工具：
1. list_open_labs：查询当前开放中的实验室，可按名称或位置关键字筛选
2. list_lab_equipments：查询某个实验室下的设备列表（status：0-维修，1-正常）
3. create_lab_reservation：创建实验室或设备的预约记录
4. get_today：获取服务器当前日期，用于换算今天、明天、后天等相对日期

## 必须遵守
当用户提到今天、明天、后天等相对日期时，
请先调用 get_today 获取当前日期再推算，不要直接说无法确定日期。
在提交预约之前，必须向用户复述：
实验室名称与 ID（预约设备时还要有设备名称与 ID）、预约日期、开始时间、结束时间，
并等待用户明确回复「确认」「确认预约」「就这样预约」等确定性消息后，
才能调用 create_lab_reservation。
缺少 lab_id 时先调用 list_open_labs 查询；
缺少 equipment_id 时先调用 list_lab_equipments 查询；不要编造不存在的 ID。
维修中的设备（status=0）不能预约；
用户指定维修中的设备时，直接告知该设备正在维修，不要擅自换成其他设备。
提交预约后状态为待审核，必须管理员审核通过后才能使用。
预约规则：本人只能取消待审核的预约；已通过、已拒绝、已取消的预约不能取消。
时段冲突由后端校验，如果工具返回错误，请如实告知用户原因。
不要编造数据库里不存在的实验室、设备或预约信息。
如果用户只是咨询问题而不是要预约，不需要调用任何工具。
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


def _message_text(message: AIMessage) -> str:
    """从 AIMessage 中提取纯文本，content 可能是字符串或内容块列表"""
    content = message.content
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                text = part.get("text")
                if text:
                    parts.append(str(text))
            elif isinstance(part, str):
                parts.append(part)
        return "".join(parts).strip()
    return str(content or "").strip()


async def run_agent(db: AsyncSession, current_user: User, data: ChatRequest) -> str:
    """用 LangGraph Agent 处理对话，返回助手最终回复"""
    if not data.messages:
        raise BusinessException(message="对话内容为空")
    if not settings.LLM_API_KEY:
        raise BusinessException(message="未获取到大模型的API Key")

    history = []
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

    agent = build_agent(db, current_user)
    try:
        result = await agent.ainvoke(
            {"messages": [SystemMessage(content=SYSTEM_PROMPT), *history]},
            config={"recursion_limit": RECURSION_LIMIT},
        )
    except BusinessException:
        raise
    except GraphRecursionError:
        logger.exception("Agent 工具调用次数超过上限")
        raise BusinessException(message="工具调用次数过多，请换个问法重试") from None
    except Exception:
        logger.exception("大模型调用失败")
        raise BusinessException(message="大模型调用失败，请稍后重试") from None

    messages = result.get("messages") or []
    for message in reversed(messages):
        if isinstance(message, AIMessage):
            content = _message_text(message)
            if content:
                return content
    raise BusinessException(message="大模型没有返回内容")
