from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.schemas.user import UserResponse, UserUpdate


def get_user_info(user: User) -> UserResponse:
    """获取用户信息。"""
    return UserResponse.model_validate(user)


async def update_user_info(
    user: User, update_data: UserUpdate, db: AsyncSession
) -> UserResponse:
    """更新用户信息，返回更新后的用户。"""
    # 只更新调用方显式提交的字段，未提交的保持原值
    data = update_data.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(user, key, value)
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)
