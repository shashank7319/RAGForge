"""
RAGForge Pytest Configuration and Shared Fixtures.

Provides:
  - Test settings override
  - In-memory SQLite async database engine and session factory
  - Async HTTP test client with get_db dependency override
  - Clean database reset before test session
"""

import os
from collections.abc import AsyncGenerator
from typing import Any

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

# ---------------------------------------------------------------------------
# Override env vars BEFORE importing app modules
# ---------------------------------------------------------------------------
os.environ.setdefault("APP_ENV", "testing")
os.environ.setdefault("APP_DEBUG", "true")
os.environ.setdefault("LOG_FORMAT", "console")
os.environ.setdefault("LOG_LEVEL", "WARNING")
os.environ.setdefault(
    "JWT_SECRET_KEY",
    "test-secret-key-for-pytest-use-only-min-32-chars",
)
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://ragforge:ragforge@localhost:5432/ragforge_test",
)
os.environ.setdefault(
    "DATABASE_URL_SYNC",
    "postgresql://ragforge:ragforge@localhost:5432/ragforge_test",
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/14")
os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/13")
os.environ.setdefault("QDRANT_URL", ":memory:")

# Shared in-memory engine for fast test execution
test_async_engine = create_async_engine(
    "sqlite+aiosqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
test_session_factory = async_sessionmaker(
    test_async_engine,
    expire_on_commit=False,
    autoflush=False,
)


@pytest.fixture(scope="session")
def test_settings():
    """Return test settings (singleton, session-scoped)."""
    from app.core.config import Settings

    return Settings()


@pytest_asyncio.fixture(scope="session")
async def init_test_db():
    """Initialize in-memory schema once when integration tests run."""
    from app.core.lifespan import resources
    from app.models import Base

    resources.db_engine = test_async_engine
    resources.db_session_factory = test_session_factory

    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_async_engine.dispose()


@pytest_asyncio.fixture
async def db_session(init_test_db: None) -> AsyncGenerator[AsyncSession, None]:
    """Provide a transactional database session for tests."""
    async with test_session_factory() as session:
        yield session


def build_test_app():
    """
    Build a FastAPI application configured for testing with in-memory DB.
    """
    from collections.abc import AsyncGenerator, Callable
    from contextlib import asynccontextmanager

    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse, Response
    from starlette.exceptions import HTTPException as StarletteHTTPException
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.requests import Request

    from app.core.config import settings
    from app.core.database import get_db
    from app.core.exceptions import RAGForgeException
    from app.core.logging import get_correlation_id, set_correlation_id, setup_logging

    @asynccontextmanager
    async def null_lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        setup_logging()
        from app.core.lifespan import resources

        resources.db_engine = test_async_engine
        resources.db_session_factory = test_session_factory
        yield

    class CorrelationIdMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next: Callable[[Request], Any]) -> Response:
            correlation_id = request.headers.get(settings.log_correlation_id_header)
            if correlation_id:
                set_correlation_id(correlation_id)
            else:
                correlation_id = get_correlation_id()
            response: Response = await call_next(request)
            response.headers[settings.log_correlation_id_header] = correlation_id
            return response

    test_app = FastAPI(
        title="RAGForge API",
        description="RAGForge test application",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=null_lifespan,
    )

    test_app.add_middleware(CorrelationIdMiddleware)
    test_app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

    @test_app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict) and "error" in exc.detail:
            content = exc.detail
        else:
            content = {
                "error": {
                    "code": "HTTP_ERROR",
                    "message": str(exc.detail),
                }
            }
        return JSONResponse(
            status_code=exc.status_code,
            content=content,
            headers=getattr(exc, "headers", None),
        )

    @test_app.exception_handler(RAGForgeException)
    async def ragforge_exception_handler(request: Request, exc: RAGForgeException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @test_app.get("/health", tags=["Health"])
    async def root_health():
        return {
            "status": "ok",
            "service": "ragforge",
            "version": "0.1.0",
            "environment": settings.app_env,
        }

    from app.api.router import api_router

    test_app.include_router(api_router)

    # Dependency override for get_db
    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with test_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    test_app.dependency_overrides[get_db] = override_get_db

    return test_app


@pytest_asyncio.fixture
async def async_client(init_test_db):
    """Async HTTP test client."""
    from httpx import ASGITransport, AsyncClient

    test_app = build_test_app()

    async with AsyncClient(
        transport=ASGITransport(app=test_app),
        base_url="http://testserver",
    ) as client:
        yield client
