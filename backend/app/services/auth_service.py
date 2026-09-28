"""认证相关的业务逻辑。"""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.utils.password import hash_password, verify_password

# 注册用户的默认角色，绝不接受前端传入
DEFAULT_ROLE = "student"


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


async def _is_username_taken(db: AsyncSession, username: str) -> bool:
    """账号是否已存在。

    依赖数据库排序规则（utf8mb4_0900_ai_ci，大小写不敏感），
    因此 Admin 与 admin 会被判为同一个账号。
    """
    result = await db.execute(select(User.id).where(User.username == username).limit(1))
    return result.scalar_one_or_none() is not None


async def register(db: AsyncSession, data: RegisterRequest) -> User:
    """注册新用户。

    角色固定为学生，状态默认正常。
    """
    if await _is_username_taken(db, data.username):
        raise BusinessException("该账号已被注册", code=409)

    user = User(
        username=data.username,
        password=hash_password(data.password),
        name=data.name or data.username,
        role=DEFAULT_ROLE,
        email=data.email,
        phone=data.phone,
        status=1,
    )
    db.add(user)

    try:
        await db.commit()
    except IntegrityError:
        # 并发注册同名账号时唯一索引兜底：查重与写入之间存在竞态窗口
        await db.rollback()
        raise BusinessException("该账号已被注册", code=409) from None

    await db.refresh(user)
    return user
