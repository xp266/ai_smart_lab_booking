from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# 后端根目录
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """应用配置，从 .env 读取同名变量。"""
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str
    APP_NAME: str
    DEBUG: bool


@lru_cache
def get_settings() -> Settings:
    """缓存配置实例，避免每次调用都重新读文件。"""
    return Settings()


settings = get_settings()
