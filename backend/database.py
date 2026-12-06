"""Async SQLAlchemy engine and session dependency."""

from functools import lru_cache
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.engine import make_url

from config import settings


def normalize_database_url(database_url: str) -> str:
    """Prepare a Supabase PostgreSQL URL for asyncpg and transaction pooling."""
    database_url = database_url.strip()
    if not database_url:
        raise ValueError("DATABASE_URL must be set before connecting to PostgreSQL.")

    url = make_url(database_url)
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+asyncpg")
    elif url.drivername != "postgresql+asyncpg":
        raise ValueError("DATABASE_URL must use a PostgreSQL connection URL.")

    query = dict(url.query)
    query.pop("sslmode", None)
    query["prepared_statement_cache_size"] = "0"
    return url.set(query=query).render_as_string(hide_password=False)


@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine:
    """Create the shared async engine only when database access is first needed."""
    return create_async_engine(
        normalize_database_url(settings.DATABASE_URL),
        pool_pre_ping=True,
        pool_size=settings.DATABASE_POOL_SIZE,
        max_overflow=settings.DATABASE_MAX_OVERFLOW,
        connect_args={"statement_cache_size": 0, "ssl": "require"},
    )


@lru_cache(maxsize=1)
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped session; callers own transaction boundaries."""
    async with get_session_factory()() as session:
        yield session
