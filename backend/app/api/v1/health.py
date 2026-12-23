"""
RAGForge Health Check Endpoints

Provides:
  GET /api/v1/health        — Liveness probe (is the process running?)
  GET /api/v1/health/ready  — Readiness probe (can it serve traffic?)
  GET /api/v1/health/detail — Detailed component health (for ops/monitoring)
"""

import time
from typing import Literal

from fastapi import APIRouter

from app.core.config import settings
from app.core.lifespan import get_db_session_factory, get_qdrant_client, get_redis_client
from app.core.logging import get_logger
from app.schemas.health import (
    DetailedHealthResponse,
    HealthComponent,
    HealthResponse,
    ReadinessResponse,
)

logger = get_logger(__name__)

router = APIRouter()

# Track application start time for uptime reporting
_start_time = time.time()


@router.get(
    "",
    response_model=HealthResponse,
    summary="Liveness probe",
    description="Returns 200 OK if the process is running. Does not check dependencies.",
)
async def health_liveness() -> HealthResponse:
    """Liveness probe — always returns ok if the process is alive."""
    return HealthResponse(environment=settings.app_env)


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    summary="Readiness probe",
    description=(
        "Checks whether the application can serve traffic. "
        "Database is required; Redis and Qdrant are optional in development."
    ),
)
async def health_readiness() -> ReadinessResponse:
    """
    Readiness probe.

    - Database: required (unhealthy → not_ready)
    - Redis: optional (unhealthy → degraded, still ready in development)
    - Qdrant: optional (unhealthy → degraded, still ready in development)
    """
    components: dict[str, HealthComponent] = {}
    checks_passed = 0

    # ----- Database -----
    db_factory = get_db_session_factory()
    if db_factory is None:
        components["database"] = HealthComponent(
            status="unhealthy",
            details={"error": "Database session factory not initialized"},
        )
    else:
        start = time.perf_counter()
        try:
            from sqlalchemy import text as sa_text

            async with db_factory() as session:
                await session.execute(sa_text("SELECT 1"))
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            components["database"] = HealthComponent(status="healthy", latency_ms=latency_ms)
            checks_passed += 1
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            components["database"] = HealthComponent(
                status="unhealthy",
                details={"error": str(exc)},
                latency_ms=latency_ms,
            )

    # ----- Redis -----
    redis_client = get_redis_client()
    if redis_client is None:
        components["redis"] = HealthComponent(
            status="unhealthy",
            details={"error": "Redis client not initialized"},
        )
    else:
        start = time.perf_counter()
        try:
            await redis_client.ping()
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            components["redis"] = HealthComponent(status="healthy", latency_ms=latency_ms)
            checks_passed += 1
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            components["redis"] = HealthComponent(
                status="unhealthy",
                details={"error": str(exc)},
                latency_ms=latency_ms,
            )

    # ----- Qdrant -----
    qdrant_client = get_qdrant_client()
    if qdrant_client is None:
        components["qdrant"] = HealthComponent(
            status="degraded",
            details={"warning": "Qdrant client not initialized"},
        )
    else:
        start = time.perf_counter()
        try:
            qdrant_client.get_collections()
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            components["qdrant"] = HealthComponent(status="healthy", latency_ms=latency_ms)
            checks_passed += 1
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            components["qdrant"] = HealthComponent(
                status="degraded",
                details={"error": str(exc)},
                latency_ms=latency_ms,
            )

    # ----- File Storage -----
    from app.core.storage import storage_manager

    start = time.perf_counter()
    try:
        test_file = storage_manager.base_path / ".health_check"
        test_file.write_text("ok")
        if test_file.exists():
            test_file.unlink()
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        components["storage"] = HealthComponent(
            status="healthy",
            latency_ms=latency_ms,
            details={"path": str(storage_manager.base_path)},
        )
        checks_passed += 1
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        components["storage"] = HealthComponent(
            status="degraded",
            details={"error": str(exc), "path": str(storage_manager.base_path)},
            latency_ms=latency_ms,
        )

    # Database is mandatory for readiness
    db_ok = components.get("database", HealthComponent(status="unhealthy")).status == "healthy"
    overall: Literal["ready", "not_ready"] = (
        "ready" if (db_ok or not settings.is_production) else "not_ready"
    )

    # In development, we are "ready" even without DB so the app can start
    if settings.is_development:
        overall = "ready"

    return ReadinessResponse(
        status=overall,
        environment=settings.app_env,
        components=components,
        checks_passed=checks_passed,
        checks_total=len(components),
    )


@router.get(
    "/detail",
    response_model=DetailedHealthResponse,
    summary="Detailed health",
    description="Full component status including uptime and metadata. Intended for ops monitoring.",
)
async def health_detail() -> DetailedHealthResponse:
    """Detailed health check with uptime and metadata."""
    uptime = time.time() - _start_time

    # Reuse readiness logic to populate components
    readiness = await health_readiness()

    overall_status: str
    statuses = {c.status for c in readiness.components.values()}
    if "unhealthy" in statuses:
        overall_status = "degraded" if settings.is_development else "unhealthy"
    elif "degraded" in statuses:
        overall_status = "degraded"
    else:
        overall_status = "healthy"

    return DetailedHealthResponse(
        status=overall_status,  # type: ignore[arg-type]
        environment=settings.app_env,
        uptime_seconds=round(uptime, 2),
        components=readiness.components,
        metadata={
            "python_version": "3.x",
            "app_version": "0.1.0",
        },
    )
