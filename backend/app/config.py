from functools import lru_cache
from pathlib import Path
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# 后端根目录
BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    """读取配置"""

    model_config = SettingsConfigDict(
        env_file=PROJECT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "实验室智能预约系统"
    DEBUG: bool
    APP_TIMEZONE: str = "Asia/Shanghai"
    DATABASE_URL: str
    CORS_ORIGINS: Annotated[list[str], NoDecode] = []

    # JWT 配置
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24

    # LLM 配置
    LLM_BASE_URL: str
    LLM_MODEL: str
    LLM_API_KEY: str

    # RAG 知识库向量模型路径
    KB_MODEL_PATH: str = "BAAI/bge-small-zh-v1.5"

    @field_validator("APP_TIMEZONE")
    @classmethod
    def _validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError("APP_TIMEZONE 必须是有效的 IANA 时区") from exc
        return value

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        """跨域白名单，逗号分隔和列表"""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def _validate_jwt_secret(cls, value: str) -> str:
        """拒绝空密钥或过短密钥"""
        if not value.strip():
            raise ValueError("JWT_SECRET_KEY 不能为空，请配置足够随机的密钥")
        if len(value) < 32:
            raise ValueError("JWT_SECRET_KEY 长度至少 32 位，请更换更强的密钥")
        return value


@lru_cache
def get_settings() -> Settings:
    """缓存配置实例，避免每次调用都重新读文件"""
    return Settings()


settings = get_settings()
