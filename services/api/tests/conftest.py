"""Pytest configuration and test environment setup."""

import asyncio
import os
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

# Set test environment variables BEFORE any application module is imported
os.environ["APP_ENV"] = "testing"
os.environ["DATABASE_URL"] = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://trustsetu:change-me-local@localhost:5432/trustsetu",
)
os.environ["SESSION_SECRET"] = "test-session-secret-at-least-32-characters-long-12345"
os.environ["CSRF_SIGNING_KEY"] = "test-csrf-signing-key-at-least-32-characters-long-67890"
os.environ["STORAGE_ACCESS_KEY_ID"] = "test-storage-access-key"
os.environ["STORAGE_SECRET_ACCESS_KEY"] = "test-storage-secret-key"
os.environ["CORS_ALLOWED_ORIGINS"] = '["http://localhost:5173"]'

import pytest


@pytest.fixture(autouse=True)
def reset_settings_cache():
    """Ensure cached settings are reset if needed."""
    from trustsetu.core.config import get_settings
    get_settings.cache_clear()
    yield
