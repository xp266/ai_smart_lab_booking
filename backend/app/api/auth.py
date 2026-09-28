from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import Response
from app.database import get_db
from app.schemas.auth import LoginRequest, LoginResponse
from app.schemas.user import UserResponse
from app.services import auth_service
from app.utils.jwt import create_access_token

router = APIRouter(prefix="/api/auth", tags=["权限验证"])


@router.post("/login", response_model=Response)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    """账号密码登录，成功后返回 token 与用户信息。"""
    user = await auth_service.authenticate(db, data.username, data.password)

    token = create_access_token(user.id)

    return Response.success(
        message="登录成功",
        data=LoginResponse(token=token, user=UserResponse.model_validate(user)),
    )
