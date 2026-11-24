"""
Application configuration — loaded from environment variables.
Never commit real secrets; use .env for local development.
"""

import logging
from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env", "../../.env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_ENV: Literal["development", "testing", "production"] = "development"
    APP_BASE_URL: AnyHttpUrl = "http://localhost:5173"  # type: ignore[assignment]
    API_BASE_URL: AnyHttpUrl = "http://localhost:8000"  # type: ignore[assignment]

    # Database
    DATABASE_URL: str

    # Session
    SESSION_SECRET: str
    SESSION_COOKIE_NAME: str = "ts360_session"
    SESSION_TTL_SECONDS: int = 28800  # 8 hours

    # CSRF
    CSRF_SIGNING_KEY: str

    # CORS
    CORS_ALLOWED_ORIGINS: list[str] = ["http://localhost:5173"]

    # Object storage
    STORAGE_PROVIDER: Literal["minio", "s3"] = "minio"
    STORAGE_ENDPOINT: str = "http://minio:9000"
    STORAGE_REGION: str = "local"
    STORAGE_BUCKET: str = "private-evidence"
    STORAGE_ACCESS_KEY_ID: str
    STORAGE_SECRET_ACCESS_KEY: str

    # Upload limits
    MAX_UPLOAD_SIZE_BYTES: int = 10_485_760  # 10 MB

    # Logging
    LOG_LEVEL: str = "INFO"

    # AI — disabled for P0
    AI_PROVIDER: Literal["disabled", "openai", "vertexai"] = "disabled"
    AI_API_KEY: str = ""

    @field_validator("SESSION_SECRET", "CSRF_SIGNING_KEY")
    @classmethod
    def _require_non_placeholder(cls, v: str) -> str:
        if v.startswith("replace-with") or len(v) < 32:
            raise ValueError(
                "SESSION_SECRET and CSRF_SIGNING_KEY must be at least 32 characters "
                "and not placeholder values. Generate with: openssl rand -hex 32"
            )
        return v

    @field_validator("DATABASE_URL")
    @classmethod
    def _require_database_url(cls, v: str) -> str:
        if not v:
            raise ValueError("DATABASE_URL is required")
        return v

    def configure_logging(self) -> None:
        logging.basicConfig(
            level=getattr(logging, self.LOG_LEVEL.upper(), logging.INFO),
            format="%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"
            if self.APP_ENV == "production"
            else "%(asctime)s %(levelname)s %(name)s %(message)s",
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    settings = Settings()  # type: ignore[call-arg]
    settings.configure_logging()
    return settings
