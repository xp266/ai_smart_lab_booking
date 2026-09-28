"""认证相关的业务逻辑。"""

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.models.user import User
from app.schemas.auth import RegisterRequest
from app.utils.password import hash_password, verify_password

# 注册用户的默认角色，绝不接受前端传入
DEFAULT_ROLE = "student"


async def authenticate(db: AsyncSession, account: str, password: str) -> User:
    """校验账号密码，返回通过校验的用户。

    account 可以是用户名或邮箱。失败时统一抛出同一个错误文案，
    避免暴露账号是否存在。
    """
    result = await db.execute(
        select(User).where(or_(User.username == account, User.email == account))
    )
    user = result.scalar_one_or_none()

    # 账号不存在与密码错误使用同一提示，防止用户名枚举
    if user is None or not verify_password(password, user.password):
        raise BusinessException("账号或密码错误", code=400)

    if user.status != 1:
        raise BusinessException("账号已被禁用", code=403)

    return user


async def _is_taken(db: AsyncSession, username: str, email: str) -> tuple[bool, bool]:
    """返回 (用户名是否已占用, 邮箱是否已占用)。"""
    result = await db.execute(
        select(User.username, User.email).where(
            or_(User.username == username, User.email == email)
        )
    )
    username_taken = email_taken = False
    for existing_username, existing_email in result.all():
        if existing_username == username:
            username_taken = True
        if existing_email == email:
            email_taken = True
    return username_taken, email_taken


def _raise_conflict(username_taken: bool, email_taken: bool) -> None:
    """根据占用情况抛出对应的业务异常。"""
    if username_taken and email_taken:
        raise BusinessException("该账号和邮箱均已被注册", code=409)
    if username_taken:
        raise BusinessException("该账号已被注册", code=409)
    if email_taken:
        raise BusinessException("该邮箱已被注册", code=409)


async def register(db: AsyncSession, data: RegisterRequest) -> User:
    """注册新用户。

    角色固定为学生，状态默认正常。
    """
    username_taken, email_taken = await _is_taken(db, data.username, data.email)
    if username_taken or email_taken:
        _raise_conflict(username_taken, email_taken)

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
        # 唯一索引兜底：查重与写入之间存在竞态窗口，且无法提前确定是哪个字段冲突
        await db.rollback()
        username_taken, email_taken = await _is_taken(db, data.username, data.email)
        _raise_conflict(username_taken, email_taken)
        # 兜底：冲突字段无法识别时给出通用提示
        raise BusinessException("该账号或邮箱已被注册", code=409) from None

    await db.refresh(user)
    return user
