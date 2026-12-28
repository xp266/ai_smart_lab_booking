from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import settings

# MySQL 异步引擎
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,  # 打印 SQL 语句
    pool_pre_ping=True,  # 每次取出连接前先探测可用性
    pool_recycle=3600,  # 连接池回收时间，单位秒
)

# MySQL 会话工厂
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # 保持对象实例属性可读取
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI 依赖：每个请求一个会话，结束后自动关闭"""
    async with AsyncSessionLocal() as session:
        yield session
