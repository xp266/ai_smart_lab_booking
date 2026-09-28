"""email required unique

Revision ID: 6827cc76e4be
Revises: ca6fa21c7f95
Create Date: 2026-09-28 21:58:49.055779

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '6827cc76e4be'
down_revision: Union[str, Sequence[str], None] = 'ca6fa21c7f95'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """将 email 调整为必填且唯一。"""
    # 历史数据可能存在 NULL 或空串，直接加唯一索引会因重复值失败。
    # 先为这类数据补占位邮箱，用户后续可在个人中心修改。
    op.execute(
        """
        UPDATE users
        SET email = CONCAT('user', id, '@placeholder.local')
        WHERE email IS NULL OR TRIM(email) = ''
        """
    )

    op.alter_column('users', 'email',
               existing_type=mysql.VARCHAR(length=50),
               type_=sa.String(length=255),
               nullable=False,
               existing_comment='邮箱')
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)


def downgrade() -> None:
    """还原为可空且非唯一。"""
    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.alter_column('users', 'email',
               existing_type=sa.String(length=255),
               type_=mysql.VARCHAR(length=50),
               nullable=True,
               existing_comment='邮箱')
