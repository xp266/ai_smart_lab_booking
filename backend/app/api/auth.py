from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.password import hash_password, verify_password
from app.database import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest
from app.schemas.user import UserResponse
from app.utils.jwt import create_access_token
from app.schemas.auth import LoginResponse


router = APIRouter(prefix="/api/auth", tags=["权限验证"])


@router.post("/login")
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    # 根据用户账号查询数据库
    result = await db.execute(select(User).where(User.username == data.username))
    user = result.scalar_one_or_none()

    # 判断账号和密码是否正确
    if not user or not verify_password(data.password, user.password):
        return {"code": 400, "message": "账号或密码错误"}

    # 验证账号的状态
    if user.status != 1:
        return {"code": 400, "message": "账号已被禁用"}

    # 创建token
    token = create_access_token(user.id)

    return {
        "code": 200,
        "message": "操作成功",
        "data": LoginResponse(token=token, user=UserResponse.model_validate(user)),
    }



