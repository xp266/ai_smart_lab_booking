from fastapi import APIRouter, Depends

from app.common.response import Response
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse

router = APIRouter(prefix="/api/user", tags=["用户信息接口"])


@router.get("/info", response_model=Response)
async def get_user_info(current_user: User = Depends(get_current_user)):
    """获取当前登录用户信息。"""
    return Response.success(data=UserResponse.model_validate(current_user))
