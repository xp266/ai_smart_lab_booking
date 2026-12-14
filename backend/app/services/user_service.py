from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
from app.common.response import PageResponse
from app.models.user import User
from app.schemas.user import PasswordUpdateRequest, UserResponse, UserUpdateRequest
from app.utils.password import hash_password, verify_password


def get_user_info(user: User) -> UserResponse:
    """获取用户信息。"""
    return UserResponse.model_validate(user)


async def update_user_info(
    update_data: UserUpdateRequest, user: User, db: AsyncSession
) -> UserResponse:
    """更新用户信息，返回更新后的用户。"""
    # 只更新调用方显式提交的字段，未提交的保持原值
    data = update_data.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(user, key, value)
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


async def update_password(
    update_data: PasswordUpdateRequest, user: User, db: AsyncSession
) -> None:
    """更新用户密码。"""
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
    """获取用户分页列表。"""
    # 异步 Session 没有 query()，统一用 select() + execute()
    conditions = []
    if key_words:
        # name 是姓名，username 是用户名，任意一个包含关键词即可命中，
        # 必须用 or_ 组合成一个条件，直接 append 两个会被 where 用 AND 连接
        keyword = f"%{key_words}%"
        conditions.append(
            or_(User.name.like(keyword), User.username.like(keyword))
        )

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
