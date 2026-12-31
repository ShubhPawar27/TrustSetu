"""Pytest configuration and test environment setup."""

import asyncio
import os
import sys
from pathlib import Path

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Set test environment variables BEFORE any application module is imported
_root_env = Path(__file__).resolve().parents[3] / ".env"
_env_test_db_url: str | None = None
if _root_env.exists():
    for _raw in _root_env.read_text(encoding="utf-8").splitlines():
        _line = _raw.strip()
        if _line.startswith("TEST_DATABASE_URL="):
            _env_test_db_url = _line.split("=", 1)[1].strip()
            break

os.environ["APP_ENV"] = "testing"
os.environ["DATABASE_URL"] = (
    os.getenv("TEST_DATABASE_URL")
    or _env_test_db_url
    or "postgresql+psycopg://trustsetu:change-me-local@127.0.0.1:5432/trustsetu_full_pytest"
)
os.environ["SESSION_SECRET"] = "test-session-secret-at-least-32-characters-long-12345"
os.environ["CSRF_SIGNING_KEY"] = "test-csrf-signing-key-at-least-32-characters-long-67890"
if not (Path(__file__).resolve().parents[3] / ".env").exists():
    os.environ.setdefault("STORAGE_ACCESS_KEY_ID", "test-storage-access-key")
    os.environ.setdefault("STORAGE_SECRET_ACCESS_KEY", "test-storage-secret-key")
os.environ["CORS_ALLOWED_ORIGINS"] = '["http://localhost:5173"]'

from urllib.parse import urlparse as _urlparse

import pytest

_test_db_name = _urlparse(os.environ["DATABASE_URL"]).path.lstrip("/")
if _test_db_name in ("trustsetu", "postgres", ""):
    raise RuntimeError(
        f"FAIL-CLOSED SAFETY ABORT: Automated tests must NEVER target '{_test_db_name}' database. "
        "Configure TEST_DATABASE_URL to an isolated test database (e.g. trustsetu_full_pytest)."
    )


@pytest.fixture(autouse=True)
def reset_settings_cache():
    """Ensure cached settings and storage client are reset cleanly between tests."""
    from trustsetu.core.config import get_settings
    from trustsetu.core.object_storage import get_object_storage

    get_settings.cache_clear()
    get_object_storage.cache_clear()
    yield
