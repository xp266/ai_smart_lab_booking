from typing import Literal

from pydantic import BaseModel


class ChatMessage(BaseModel):
    """对话消息"""

    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    """发起对话的请求"""

    messages: list[ChatMessage]
