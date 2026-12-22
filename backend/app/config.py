from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# 后端根目录
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """读取配置"""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str
    DEBUG: bool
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

    # AI 用量计费单价（元 / 百万 token）
    LLM_INPUT_PRICE: float = 0
    LLM_OUTPUT_PRICE: float = 0
    LLM_CACHED_INPUT_PRICE: float | None = None

    # 文件上传配置
    MAX_FILE_SIZE: int = 100 * 1024 * 1024  # 100MB
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    ALLOWED_EXTENSIONS: Annotated[set[str], NoDecode] = {
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".webp",
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".zip",
    }

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_cors_origins(cls, value: object) -> object:
        """跨域白名单，逗号分隔和列表"""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("UPLOAD_DIR", mode="after")
    @classmethod
    def _resolve_upload_dir(cls, value: Path) -> Path:
        """相对路径按后端根目录解析，避免受启动目录影响"""
        return value if value.is_absolute() else BASE_DIR / value

    @field_validator("ALLOWED_EXTENSIONS", mode="before")
    @classmethod
    def _parse_allowed_extensions(cls, value: object) -> object:
        """支持逗号分隔的环境变量，并统一为小写、带点后缀"""
        if isinstance(value, str):
            items = value.split(",")
        elif isinstance(value, (list, tuple, set)):
            items = value
        else:
            return value

        extensions = set()
        for item in items:
            extension = str(item).strip().lower()
            if not extension:
                continue
            if not extension.startswith("."):
                extension = f".{extension}"
            extensions.add(extension)
        return extensions

    @field_validator("MAX_FILE_SIZE")
    @classmethod
    def _validate_max_file_size(cls, value: int) -> int:
        """上传文件大小上限必须为正数"""
        if value <= 0:
            raise ValueError("MAX_FILE_SIZE 必须大于 0")
        return value

    @field_validator("LLM_INPUT_PRICE", "LLM_OUTPUT_PRICE", "LLM_CACHED_INPUT_PRICE")
    @classmethod
    def _validate_llm_price(cls, value: float | None) -> float | None:
        """计费单价不能为负数"""
        if value is not None and value < 0:
            raise ValueError("LLM 计费单价不能为负数")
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
