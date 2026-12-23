"""
RAGForge Health Check Service

Provides health and readiness checks for all application components.
"""

import time
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.lifespan import get_qdrant_client, get_redis_client
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ComponentHealth:
    """Health status of a single component."""

    status: str  # "healthy", "degraded", "unhealthy"
    details: dict[str, str] | None = None
    latency_ms: float | None = None


class HealthService:
    """Service for performing health and readiness checks."""

    def __init__(self):
        self._start_time = time.time()

    async def check_database(self, session: AsyncSession) -> ComponentHealth:
        """Check database connectivity."""
        start = time.time()
        try:
            await session.execute(text("SELECT 1"))
            latency = (time.time() - start) * 1000
            return ComponentHealth(
                status="healthy",
                latency_ms=round(latency, 2),
            )
        except Exception as e:
            latency = (time.time() - start) * 1000
            logger.error("Database health check failed", extra={"error": str(e)})
            return ComponentHealth(
                status="unhealthy",
                details={"error": str(e)},
                latency_ms=round(latency, 2),
            )

    async def check_redis(self) -> ComponentHealth:
        """Check Redis connectivity."""
        start = time.time()
        try:
            client = get_redis_client()
            if client:
                await client.ping()
                latency = (time.time() - start) * 1000
                return ComponentHealth(
                    status="healthy",
                    latency_ms=round(latency, 2),
                )
            else:
                return ComponentHealth(
                    status="unhealthy",
                    details={"error": "Redis client not initialized"},
                )
        except Exception as e:
            latency = (time.time() - start) * 1000
            logger.error("Redis health check failed", extra={"error": str(e)})
            return ComponentHealth(
                status="unhealthy",
                details={"error": str(e)},
                latency_ms=round(latency, 2),
            )

    async def check_qdrant(self) -> ComponentHealth:
        """Check Qdrant connectivity."""
        start = time.time()
        try:
            client = get_qdrant_client()
            if client:
                client.get_collections()
                latency = (time.time() - start) * 1000
                return ComponentHealth(
                    status="healthy",
                    latency_ms=round(latency, 2),
                )
            else:
                return ComponentHealth(
                    status="degraded",
                    details={"warning": "Qdrant client not initialized"},
                )
        except Exception as e:
            latency = (time.time() - start) * 1000
            logger.warning("Qdrant health check failed", extra={"error": str(e)})
            return ComponentHealth(
                status="degraded",
                details={"error": str(e)},
                latency_ms=round(latency, 2),
            )

    async def get_readiness(self, session: AsyncSession) -> dict[str, ComponentHealth]:
        """Get readiness status of all components."""
        checks = {
            "database": await self.check_database(session),
            "redis": await self.check_redis(),
            "qdrant": await self.check_qdrant(),
        }
        return checks

    def get_uptime(self) -> float:
        """Get application uptime in seconds."""
        return time.time() - self._start_time

    def is_ready(self, checks: dict[str, ComponentHealth]) -> bool:
        """Determine if application is ready based on component health."""
        # Database is required, others are optional (degraded is OK)
        db_health = checks.get("database")
        return bool(db_health and db_health.status == "healthy")


# Singleton instance
_health_service: HealthService | None = None


def get_health_service() -> HealthService:
    """Get or create health service singleton."""
    global _health_service
    if _health_service is None:
        _health_service = HealthService()
    return _health_service
