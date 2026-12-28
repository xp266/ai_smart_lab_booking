from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.common.response import PageResponse
from app.models.user import User
from app.schemas.user import (
    PasswordUpdateRequest,
    UserCreateRequest,
    UserResponse,
    UserUpdateRequest,
)
from app.utils.password import hash_password, verify_password


def get_user_info(user: User) -> UserResponse:
    """获取用户信息"""
    return UserResponse.model_validate(user)


async def update_user_info(
    update_data: UserUpdateRequest, user: User, db: AsyncSession
) -> UserResponse:
    """更新用户信息，返回更新后的用户"""
    # 只更新调用方显式提交的字段，未提交的保持原值
    # role / status 只能由管理员在后台修改，这里必须排除，否则普通用户可以给自己提权
    data = update_data.model_dump(exclude_unset=True, exclude={"role", "status"})
    for key, value in data.items():
        setattr(user, key, value)
    try:
        await db.commit()
    except IntegrityError:
        # 邮箱有唯一索引，改成别人已用的邮箱时会抛此异常
        await db.rollback()
        raise BusinessException(message="邮箱已被其他账号使用", code=409) from None
    await db.refresh(user)
    return UserResponse.model_validate(user)


async def update_password(
    update_data: PasswordUpdateRequest, user: User, db: AsyncSession
) -> None:
    """更新用户密码"""
    if not verify_password(update_data.old_password, user.password):
        raise BusinessException(message="旧密码错误")
    if update_data.old_password == update_data.new_password:
        raise BusinessException(message="新密码不能与旧密码相同")
    user.password = hash_password(update_data.new_password)
    await db.commit()


async def get_user_page_list(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    key_words: str | None = None,
) -> PageResponse:
    """获取用户分页列表"""
    # 异步 Session 没有 query()，统一用 select() + execute()
    conditions = []
    if key_words:
        # name 是姓名，username 是用户名，任意一个包含关键词即可命中，
        # 必须用 or_ 组合成一个条件，直接 append 两个会被 where 用 AND 连接
        keyword = f"%{key_words}%"
        conditions.append(or_(User.name.like(keyword), User.username.like(keyword)))

    # 总数单独查一次，用于前端计算分页
    count_stmt = select(func.count()).select_from(User)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
    total = (await db.execute(count_stmt)).scalar_one()

    # 按 id 倒序，分页取当前页数据
    list_stmt = (
        select(User)
        .where(*conditions)
        .order_by(User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = (await db.execute(list_stmt)).scalars().all()

    return PageResponse(
        list=[UserResponse.model_validate(item) for item in items],
        total=total,
    )


async def create_user(data: UserCreateRequest, db: AsyncSession) -> UserResponse:
    """新增用户"""
    # username 和 email 都有唯一索引，先查一次给出友好提示
    existing = await db.execute(
        select(User.id).where(
            or_(User.username == data.username, User.email == data.email)
        )
    )
    if existing.first() is not None:
        raise BusinessException(message="账号或邮箱已存在", code=409)

    user = User(
        username=data.username,
        password=hash_password(data.password),
        name=data.name or data.username,
        email=data.email,
        phone=data.phone,
        avatar=data.avatar,
        role=data.role,
        status=data.status,
    )
    # add() 是同步方法，不要加 await
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        # 查重与写入之间仍有竞态窗口，靠唯一索引兜底
        await db.rollback()
        raise BusinessException(message="账号或邮箱已存在", code=409) from None
    await db.refresh(user)
    return UserResponse.model_validate(user)


async def update_user(
    data: UserUpdateRequest, user_id: int, db: AsyncSession
) -> UserResponse:
    """管理员更新用户信息"""
    # await 只作用于 db.execute()，scalar_one_or_none() 是同步方法，
    # 必须写在括号外面，否则会变成「对协程调用 xxx」而报 AttributeError
    user = (
        await db.execute(select(User).where(User.id == user_id))
    ).scalar_one_or_none()
    if user is None:
        raise BusinessException(message="用户不存在")

    # exclude_none 表示前端没填的字段保持原值，也避免把 NOT NULL 列改成 NULL
    payload = data.model_dump(exclude_none=True)
    if "email" in payload:
        existing = await db.execute(
            select(User.id).where(User.email == payload["email"], User.id != user_id)
        )
        if existing.first() is not None:
            raise BusinessException(message="邮箱已被其他账号使用", code=409)

    for field, value in payload.items():
        setattr(user, field, value)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise BusinessException(message="邮箱已被其他账号使用", code=409) from None
    await db.refresh(user)
    return UserResponse.model_validate(user)


async def delete_user(user_id: int, current_user: User, db: AsyncSession) -> None:
    """删除用户"""
    if user_id == current_user.id:
        raise BusinessException(message="不能删除当前登录的账号")
    user = (
        await db.execute(select(User).where(User.id == user_id))
    ).scalar_one_or_none()
    if user is None:
        raise BusinessException(message="用户不存在")
    await db.delete(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise BusinessException(
            message="用户存在预约记录，请改为禁用账号", code=409
        ) from None
