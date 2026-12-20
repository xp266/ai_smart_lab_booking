import logging

from openai import OpenAI

from app.common.exceptions import BusinessException
from app.config import settings
from app.schemas.ai import ChatRequest

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是智能实验室预约系统的助手，回答要简洁。
你可以介绍本系统的预约流程：
1. 登录后打开实验室列表，选择实验室或设备
2. 填写日期和时段并提交，状态为待审核
3. 管理员审核通过后即可使用
4. 本人只能取消待审核的预约；已通过、已拒绝、已取消的预约不能取消

你目前查不到真实的实验室、设备、预约数据。
如果用户问某个实验室几点开门、有没有某台设备，请说明去「实验室列表」查看，不要编造具体数据。
如果用户问了跟实验室无关的问题，可以直接拒绝回答。
"""


def get_client() -> OpenAI:
    """创建 OpenAI 客户端"""
    if not settings.LLM_API_KEY:
        raise BusinessException(message="未获取到大模型的API Key")
    return OpenAI(
        api_key=settings.LLM_API_KEY,
        base_url=settings.LLM_BASE_URL,
        # 前端请求超时是 60 秒，后端留出余量；不重试，避免超时叠加
        timeout=55.0,
        max_retries=0,
    )


def chat(data: ChatRequest) -> str:
    """与大模型对话，返回助手回复"""
    if not data.messages:
        raise BusinessException(message="对话内容为空")

    history = []
    for message in data.messages:
        if not message.content.strip():
            continue
        history.append(message.model_dump())
    if not history:
        raise BusinessException(message="请输入你要对话的内容")

    client = get_client()
    try:
        res = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                # 系统提示词由后端写死，不接受前端传入
                {"role": "system", "content": SYSTEM_PROMPT},
                *history,
            ],
        )
    except Exception:
        logger.exception("大模型调用失败")
        raise BusinessException(message="大模型调用失败，请稍后重试") from None

    content = (res.choices[0].message.content or "").strip()
    if not content:
        raise BusinessException(message="大模型没有返回内容")
    return content
