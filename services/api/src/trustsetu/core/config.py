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
    STORAGE_TIMEOUT_SECONDS: int = 15
    SIGNED_URL_TTL_SECONDS: int = 120

    # Upload limits & malware scan policy (Decision D-09)
    MAX_UPLOAD_SIZE_BYTES: int = 10_485_760  # 10 MB
    MAX_CSV_IMPORT_SIZE_BYTES: int = 5_242_880  # 5 MB CSV import cap (Decision D-P9-02)
    MAX_CSV_IMPORT_ROWS: int = 2_000
    MAX_CSV_FIELD_LENGTH: int = 2_000
    MAX_CSV_VALIDATION_ERRORS_STORED: int = 500
    MALWARE_SCAN_POLICY: Literal["disabled", "clamav_required"] = "disabled"
    CLAMAV_HOST: str = "localhost"
    CLAMAV_PORT: int = 3310

    # Logging
    LOG_LEVEL: str = "INFO"

    # Public JANVISHWAS portal & provisional D-15 rate limits
    PUBLIC_SEARCH_RATE_LIMIT_PER_MIN: int = 60
    PUBLIC_DETAIL_RATE_LIMIT_PER_MIN: int = 120
    TRUST_PROXY_HEADERS: bool = False
    ENABLE_PUBLIC_INDEXING: bool = False

    # AI — disabled for P0 (Decisions D-17, D-18, D-19)
    AI_PROVIDER: Literal["disabled", "openai", "openai_compatible", "ollama_local", "vertexai"] = "disabled"
    AI_API_KEY: str = ""
    AI_PROVIDER_BASE_URL: str = ""
    AI_MODEL_ID: str = ""
    AI_PROVIDER_PRIVACY_APPROVED: bool = False
    AI_TIMEOUT_SECONDS: float = 10.0

    # Phase 15.2 ProofExtract (strictly fail-closed unless explicitly enabled in synthetic/dev env)
    PROOFEXTRACT_ENABLED: bool = False
    PROOFEXTRACT_ALLOW_IN_PRODUCTION: bool = False
    PROOFEXTRACT_WORKER_PYTHON: str = ""
    PROOFEXTRACT_PREPROCESS_PROFILE: Literal["raw", "light_normalize", "contrast_deskew", "binarize_clean"] = "contrast_deskew"
    OCR_ENGINE: str = "rapidocr_onnxruntime"
    OCR_MAX_PAGES: int = 20
    OCR_TIMEOUT_SECONDS: float = 30.0
    PROOFEXTRACT_MAX_REQUESTS_PER_10_MIN: int = 20

    # Phase 15.3 ExplainMyAlert (deterministic baseline enabled without external keys;
    # optional LLM disabled by default and hard-blocked in production pending D-19)
    EXPLAINMYALERT_ENABLED: bool = True
    EXPLAINMYALERT_LLM_ENABLED: bool = False
    EXPLAINMYALERT_ALLOW_LLM_IN_PRODUCTION: bool = False
    EXPLAINMYALERT_MAX_REQUESTS_PER_10_MIN: int = 60

    # Phase 15.4 AskJANVISHWAS (deterministic + hybrid retrieval over approved public snapshots;
    # production deployment gated on D-20, optional LLM disabled & gated on D-19)
    ASKJANVISHWAS_ENABLED: bool = True
    ASKJANVISHWAS_ALLOW_IN_PRODUCTION: bool = False
    ASKJANVISHWAS_LLM_ENABLED: bool = False
    ASKJANVISHWAS_ALLOW_LLM_IN_PRODUCTION: bool = False
    ASKJANVISHWAS_RATE_LIMIT_PER_MIN: int = 30
    ASKJANVISHWAS_MAX_QUERY_LENGTH: int = 500

    # Phase 16 External Integrations & Notifications (D-16 Pending — fail-closed in production)
    EXTERNAL_INTEGRATIONS_ENABLED: bool = False
    SYNTHETIC_INTEGRATIONS_ENABLED: bool = True
    INTEGRATION_DEFAULT_TIMEOUT_SECONDS: float = 5.0
    INTEGRATION_MAX_RETRIES: int = 1
    INTEGRATION_MAX_RESPONSE_BYTES: int = 2_097_152  # 2 MB cap
    INTEGRATION_CIRCUIT_FAILURE_THRESHOLD: int = 3
    INTEGRATION_CIRCUIT_COOLDOWN_SECONDS: int = 120
    NOTIFICATION_EMAIL_MODE: Literal["disabled", "local_capture", "smtp"] = "local_capture"
    NOTIFICATION_SMTP_HOST: str = ""
    NOTIFICATION_SMTP_PORT: int = 587
    NOTIFICATION_SMTP_FROM: str = "noreply@trustsetu360.local"
    NOTIFICATION_SMS_ENABLED: bool = False
    INTEGRATION_WEBHOOK_SIGNING_SECRET: str = ""
    EXT_DATA_GOV_API_KEY: str = ""
    EXT_IATI_SUBSCRIPTION_KEY: str = ""
    EXT_API_SETU_CLIENT_SECRET: str = ""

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
        from trustsetu.core.observability import JsonLogFormatter, RequestIdLogFilter

        level = getattr(logging, self.LOG_LEVEL.upper(), logging.INFO)
        root_logger = logging.getLogger()
        if not root_logger.handlers:
            logging.basicConfig(level=level)
        root_logger.setLevel(level)
        req_filter = RequestIdLogFilter()
        for handler in root_logger.handlers:
            if not any(isinstance(f, RequestIdLogFilter) for f in handler.filters):
                handler.addFilter(req_filter)
            if self.APP_ENV == "production":
                handler.setFormatter(JsonLogFormatter())
            else:
                handler.setFormatter(
                    logging.Formatter("%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s")
                )


@lru_cache
def get_settings() -> Settings:
    """Return cached settings singleton."""
    settings = Settings()
    settings.configure_logging()
    return settings
