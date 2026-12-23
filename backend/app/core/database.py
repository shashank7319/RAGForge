"""
RAGForge Database Connection and Session Management
"""

from collections.abc import AsyncGenerator
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.lifespan import resources


def get_engine():
    """Get the active async engine or create a fallback one."""
    if resources.db_engine is not None:
        return resources.db_engine

    engine = create_async_engine(
        settings.database_url,
        echo=settings.app_debug,
        future=True,
    )
    resources.db_engine = engine
    resources.db_session_factory = async_sessionmaker(
        engine,
        expire_on_commit=False,
        autoflush=False,
    )
    return engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Get the active session factory."""
    if resources.db_session_factory is None:
        get_engine()
    return cast(async_sessionmaker[AsyncSession], resources.db_session_factory)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides an asynchronous database session.
    Automatically commits on success or rolls back on exception.
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
