"""认证相关的业务逻辑。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.models.user import User
from app.utils.password import verify_password


async def authenticate(db: AsyncSession, username: str, password: str) -> User:
    """校验账号密码，返回通过校验的用户。

    失败时统一抛出同一个错误文案，避免暴露账号是否存在。
    """
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()

    # 账号不存在与密码错误使用同一提示，防止用户名枚举
    if user is None or not verify_password(password, user.password):
        raise BusinessException("账号或密码错误", code=400)

    if user.status != 1:
        raise BusinessException("账号已被禁用", code=403)

    return user
