from fastapi import APIRouter, Depends

from app.common.response import Response
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.ai import ChatMessage, ChatRequest
from app.services import ai_service

router = APIRouter(prefix="/api/ai", tags=["AI相关接口"])


@router.post("/chat", response_model=Response)
def chat(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    """AI 对话，登录用户可访问"""
    content = ai_service.chat(data)
    return Response.success(data=ChatMessage(role="assistant", content=content))
