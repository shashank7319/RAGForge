"""
RAGForge Application Lifespan Management

Handles application startup and shutdown events including database connections,
Redis connections, Qdrant client, and other resources.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.core.logging import get_logger, setup_logging

logger = get_logger(__name__)


# Global resource holders (initialized on startup)
class AppResources:
    """Container for application-wide resources."""

    def __init__(self):
        self.db_engine = None
        self.db_session_factory = None
        self.redis_client = None
        self.qdrant_client = None
        self.celery_app = None


resources = AppResources()


async def init_database() -> None:
    """Initialize database connection pool."""
    try:
        from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

        resources.db_engine = create_async_engine(
            settings.database_url,
            pool_size=settings.database_pool_size,
            max_overflow=settings.database_max_overflow,
            pool_timeout=settings.database_pool_timeout,
            pool_recycle=settings.database_pool_recycle,
            pool_pre_ping=True,
            echo=settings.app_debug,
        )

        resources.db_session_factory = async_sessionmaker(
            resources.db_engine,
            expire_on_commit=False,
            autoflush=False,
        )

        # Test connection (SQLAlchemy 2.x requires text() for raw SQL)
        from sqlalchemy import text as sa_text

        async with resources.db_engine.begin() as conn:
            await conn.execute(sa_text("SELECT 1"))

        logger.info("Database connection pool initialized")
    except Exception as e:
        logger.error("Failed to initialize database", extra={"error": str(e)})
        raise


async def close_database() -> None:
    """Close database connection pool."""
    if resources.db_engine:
        await resources.db_engine.dispose()
        logger.info("Database connection pool closed")


async def init_redis() -> None:
    """Initialize Redis connection."""
    try:
        import redis.asyncio as redis

        resources.redis_client = redis.from_url(
            settings.redis_url,
            max_connections=settings.redis_max_connections,
            socket_timeout=settings.redis_socket_timeout,
            socket_connect_timeout=settings.redis_socket_connect_timeout,
            decode_responses=True,
        )

        # Test connection
        await resources.redis_client.ping()

        logger.info("Redis connection initialized")
    except Exception as e:
        logger.error("Failed to initialize Redis", extra={"error": str(e)})
        raise


async def close_redis() -> None:
    """Close Redis connection."""
    if resources.redis_client:
        await resources.redis_client.close()
        logger.info("Redis connection closed")


async def init_qdrant() -> None:
    """Initialize Qdrant client."""
    try:
        from qdrant_client import QdrantClient

        resources.qdrant_client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
            prefer_grpc=settings.qdrant_prefer_grpc,
            timeout=settings.qdrant_timeout,
        )

        # Test connection
        resources.qdrant_client.get_collections()

        logger.info("Qdrant client initialized")
    except Exception as e:
        logger.warning(
            "Failed to initialize Qdrant (will retry on first use)", extra={"error": str(e)}
        )
        # Don't raise - Qdrant might not be ready yet


async def close_qdrant() -> None:
    """Close Qdrant client."""
    if resources.qdrant_client:
        resources.qdrant_client.close()
        logger.info("Qdrant client closed")


def init_celery() -> None:
    """Initialize Celery app."""
    try:
        from app.workers.celery_app import create_celery_app

        resources.celery_app = create_celery_app()
        logger.info("Celery app initialized")
    except Exception as e:
        logger.warning("Failed to initialize Celery", extra={"error": str(e)})


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan manager.

    Handles startup and shutdown of all application resources.
    """
    # Startup
    logger.info("Starting RAGForge application", extra={"environment": settings.app_env})

    # Setup logging first
    setup_logging()

    # Initialize resources
    try:
        await init_database()
    except Exception as e:
        logger.error("Database initialization failed", extra={"error": str(e)})
        if settings.is_production:
            raise

    try:
        await init_redis()
    except Exception as e:
        logger.error("Redis initialization failed", extra={"error": str(e)})
        if settings.is_production:
            raise

    try:
        await init_qdrant()
    except Exception as e:
        logger.warning("Qdrant initialization failed (non-blocking)", extra={"error": str(e)})

    try:
        init_celery()
    except Exception as e:
        logger.warning("Celery initialization failed (non-blocking)", extra={"error": str(e)})

    logger.info("RAGForge application started successfully")

    yield

    # Shutdown
    logger.info("Shutting down RAGForge application")

    await close_qdrant()
    await close_redis()
    await close_database()

    logger.info("RAGForge application shutdown complete")


def get_db_session_factory():
    """Get database session factory."""
    return resources.db_session_factory


def get_redis_client():
    """Get Redis client."""
    return resources.redis_client


def get_qdrant_client():
    """Get Qdrant client."""
    return resources.qdrant_client


def get_celery_app():
    """Get Celery app."""
    return resources.celery_app
