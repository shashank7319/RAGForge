"""
Repository Layer for ApiKey and ApiKeyUsage
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import case, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.api_key import ApiKey, ApiKeyUsage
from app.repositories.base import BaseRepository


class ApiKeyRepository(BaseRepository[ApiKey]):
    def __init__(self, session: AsyncSession):
        super().__init__(ApiKey, session)

    async def get_by_hash(self, key_hash: str) -> ApiKey | None:
        """Fetch active or revoked API key by its SHA-256 hash."""
        query = select(ApiKey).where(ApiKey.key_hash == key_hash)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def list_for_organization(self, organization_id: uuid.UUID) -> list[ApiKey]:
        """List all API keys belonging to a specific organization."""
        query = (
            select(ApiKey)
            .where(ApiKey.organization_id == organization_id)
            .order_by(desc(ApiKey.created_at))
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def revoke(self, api_key: ApiKey) -> ApiKey:
        """Mark an API key as revoked."""
        api_key.revoked = True
        api_key.revoked_at = datetime.now(UTC)
        await self.session.flush()
        return api_key

    async def record_usage_metric(self, api_key: ApiKey) -> None:
        """Increment total requests and update last_used_at."""
        api_key.total_requests += 1
        api_key.last_used_at = datetime.now(UTC)
        await self.session.flush()


class ApiKeyUsageRepository(BaseRepository[ApiKeyUsage]):
    def __init__(self, session: AsyncSession):
        super().__init__(ApiKeyUsage, session)

    async def log_request(
        self,
        api_key_id: uuid.UUID,
        organization_id: uuid.UUID,
        endpoint: str,
        method: str,
        status_code: int,
        latency_ms: float,
        knowledge_base_id: uuid.UUID | None = None,
        tokens_used: int = 0,
        error_code: str | None = None,
        ip_address: str | None = None,
    ) -> ApiKeyUsage:
        """Persist request audit metrics."""
        usage = ApiKeyUsage(
            api_key_id=api_key_id,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            endpoint=endpoint,
            method=method,
            status_code=status_code,
            latency_ms=latency_ms,
            tokens_used=tokens_used,
            error_code=error_code,
            ip_address=ip_address,
        )
        self.session.add(usage)
        await self.session.flush()
        return usage

    async def get_stats_for_key(
        self,
        api_key_id: uuid.UUID,
        limit: int = 50,
    ) -> tuple[int, int, int, float, list[ApiKeyUsage]]:
        """
        Calculates total, successful, and failed request counts, average latency,
        and retrieves recent audit records.
        """
        # Recent records
        recent_query = (
            select(ApiKeyUsage)
            .where(ApiKeyUsage.api_key_id == api_key_id)
            .order_by(desc(ApiKeyUsage.created_at))
            .limit(limit)
        )
        recent_res = await self.session.execute(recent_query)
        recent_usages = list(recent_res.scalars().all())

        # Aggregate stats
        agg_query = select(
            func.count(ApiKeyUsage.id).label("total"),
            func.sum(case((ApiKeyUsage.status_code < 400, 1), else_=0)).label("success"),
            func.sum(case((ApiKeyUsage.status_code >= 400, 1), else_=0)).label("failed"),
            func.coalesce(func.avg(ApiKeyUsage.latency_ms), 0.0).label("avg_latency"),
        ).where(ApiKeyUsage.api_key_id == api_key_id)
        agg_res = await self.session.execute(agg_query)
        row = agg_res.one_or_none()

        if not row or row.total == 0:
            return 0, 0, 0, 0.0, recent_usages

        total = int(row.total or 0)
        success = int(row.success or 0)
        failed = int(row.failed or 0)
        avg_lat = float(row.avg_latency or 0.0)

        return total, success, failed, avg_lat, recent_usages
