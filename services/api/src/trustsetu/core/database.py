"""
Database engine and session factory.

Design rules:
- Uses SQLAlchemy async engine with psycopg3.
- All DB access is in transactions.
- RLS context is set via transaction-local session variables where needed.
- Never expose raw DB credentials or connection strings in responses.
"""

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from trustsetu.core.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.APP_ENV == "development",
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


async def get_db() -> AsyncIterator[AsyncSession]:
    """
    FastAPI dependency: yields an async database session.
    The session is closed after the request completes.
    """
    async with AsyncSessionLocal() as session:
        yield session


async def set_rls_context(session: AsyncSession, user_id: str, org_id: str | None = None) -> None:
    """
    Set transaction-local variables used by PostgreSQL RLS policies.
    Uses set_config(..., is_local=true) because PostgreSQL SET LOCAL does not support bind parameters.
    """
    await session.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": user_id},
    )
    if org_id:
        await session.execute(
            text("SELECT set_config('app.current_org_id', :oid, true)"),
            {"oid": org_id},
        )


async def set_integration_admin_rls_context(session: AsyncSession, user_id: str) -> None:
    """
    Set transaction-local RLS context for restricted Platform Admin integration metadata.
    Never sets app.current_org_id, keeping tenant financial tables strictly inaccessible.
    """
    await session.execute(
        text("SELECT set_config('app.current_user_id', :uid, true)"),
        {"uid": user_id},
    )
    await session.execute(
        text("SELECT set_config('app.integration_admin_mode', 'true', true)"),
    )
