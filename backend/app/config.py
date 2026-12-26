"""应用配置：统一从环境变量读取，支持 .env 文件（若存在 python-dotenv）。"""
from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except ImportError:
    pass


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "AI 电商平台")
    APP_ENV: str = os.getenv("APP_ENV", "development")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "dev-only-secret-change-me-in-production-2026")
    JWT_EXPIRE_HOURS: int = int(os.getenv("JWT_EXPIRE_HOURS", "24"))
    ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD: str = os.getenv("ADMIN_PASSWORD", "Admin@123456")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./data/ai_ecommerce.db")
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CACHE_TTL: int = int(os.getenv("CACHE_TTL", "300"))
    ENABLE_SCHEDULER: bool = _bool("ENABLE_SCHEDULER", True)
    SYNC_INTERVAL_MINUTES: int = int(os.getenv("SYNC_INTERVAL_MINUTES", "30"))

    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    IMAGE_API_KEY: str = os.getenv("IMAGE_API_KEY", "")
    IMAGE_BASE_URL: str = os.getenv("IMAGE_BASE_URL", "https://api.openai.com/v1")
    IMAGE_MODEL: str = os.getenv("IMAGE_MODEL", "dall-e-3")

    TAOBAO_APP_KEY: str = os.getenv("TAOBAO_APP_KEY", "")
    TAOBAO_APP_SECRET: str = os.getenv("TAOBAO_APP_SECRET", "")
    DOUYIN_APP_KEY: str = os.getenv("DOUYIN_APP_KEY", "")
    DOUYIN_APP_SECRET: str = os.getenv("DOUYIN_APP_SECRET", "")
    PDD_APP_KEY: str = os.getenv("PDD_APP_KEY", "")
    PDD_APP_SECRET: str = os.getenv("PDD_APP_SECRET", "")

    @property
    def llm_enabled(self) -> bool:
        return bool(self.LLM_API_KEY)

    @property
    def image_api_enabled(self) -> bool:
        return bool(self.IMAGE_API_KEY)


settings = Settings()
