from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import BusinessException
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
