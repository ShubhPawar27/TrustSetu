"""Alembic environment configuration for TrustSetu360."""

import asyncio
import sys
from logging.config import fileConfig

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from trustsetu.core.config import get_settings

# Import all models so Alembic can detect them for autogenerate
from trustsetu.models.identity import (  # noqa: F401
    User, PlatformRole, Organization, OrganizationMembership, ReviewerAssignment
)
from trustsetu.models.finance import (  # noqa: F401
    Project, Grant, FundingReceipt, BudgetAllocation, ImportBatch, Expenditure
)
from trustsetu.models.evidence import (  # noqa: F401
    Document, DocumentVersion, EvidenceLink, SourceRecord
)
from trustsetu.models.review_publication import (  # noqa: F401
    RuleRun, Finding, FindingRecord, ReviewCase, ReviewEvent,
    PublicSnapshot, PublicSnapshotItem, AuditEvent
)
from trustsetu.core.database import Base

config = context.config
fileConfig(config.config_file_name)

target_metadata = Base.metadata

settings = get_settings()


def run_migrations_offline() -> None:
    """Run migrations in offline mode (no DB connection)."""
    context.configure(
        url=settings.DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations using an async connection."""
    connectable = async_engine_from_config(
        {"sqlalchemy.url": settings.DATABASE_URL},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
