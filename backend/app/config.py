from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# 后端根目录
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """应用配置，从 .env 读取同名变量。"""
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str
    DEBUG: bool

    DATABASE_URL: str

    # 跨域白名单，逗号分隔；留空则不启用 CORS 中间件
    # NoDecode 关闭默认的 JSON 解析，交由下方校验器按逗号切分
    CORS_ORIGINS: Annotated[list[str], NoDecode] = []

    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        """支持 `a,b` 形式的逗号分隔写法，同时兼容真正的列表。"""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def _validate_jwt_secret(cls, value: str) -> str:
        """拒绝空密钥或过短密钥。

        空密钥可被任意攻击者离线签发 token，必须启动即失败，
        而不是等到线上被伪造才暴露。
        """
        if not value.strip():
            raise ValueError("JWT_SECRET_KEY 不能为空，请配置足够随机的密钥")
        if len(value) < 32:
            raise ValueError("JWT_SECRET_KEY 长度至少 32 位，请更换更强的密钥")
        return value


@lru_cache
def get_settings() -> Settings:
    """缓存配置实例，避免每次调用都重新读文件。"""
    return Settings()


settings = get_settings()
