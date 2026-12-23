"""
Service Layer for ApiKey Management
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.security import generate_api_key
from app.models.api_key import ApiKey
from app.repositories.api_key import ApiKeyRepository, ApiKeyUsageRepository
from app.schemas.api_key import (
    ApiKeyCreateRequest,
    ApiKeyUsageItem,
    ApiKeyUsageStatsResponse,
)


class ApiKeyService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.key_repo = ApiKeyRepository(db)
        self.usage_repo = ApiKeyUsageRepository(db)

    async def create_api_key(
        self,
        organization_id: uuid.UUID,
        created_by_user_id: uuid.UUID,
        payload: ApiKeyCreateRequest,
    ) -> tuple[ApiKey, str]:
        """
        Creates and persists a new organization API key.
        Returns the saved model and the raw plaintext key secret (displayed only once).
        """
        raw_key, prefix, key_hash = generate_api_key()

        expires_at: datetime | None = None
        if payload.expires_in_days:
            expires_at = datetime.now(UTC) + timedelta(days=payload.expires_in_days)

        allowed_kb_ids: list[str] | None = None
        if payload.allowed_knowledge_base_ids is not None:
            allowed_kb_ids = [str(k) for k in payload.allowed_knowledge_base_ids]

        api_key = ApiKey(
            organization_id=organization_id,
            name=payload.name,
            prefix=prefix,
            key_hash=key_hash,
            scopes=payload.scopes,
            allowed_knowledge_base_ids=allowed_kb_ids,
            rate_limit_rpm=payload.rate_limit_rpm,
            rate_limit_rpd=payload.rate_limit_rpd,
            expires_at=expires_at,
            created_by_user_id=created_by_user_id,
        )
        self.db.add(api_key)
        await self.db.commit()
        await self.db.refresh(api_key)

        return api_key, raw_key

    async def list_keys(self, organization_id: uuid.UUID) -> list[ApiKey]:
        """Lists all API keys for an organization."""
        return await self.key_repo.list_for_organization(organization_id)

    async def revoke_key(
        self,
        api_key_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> ApiKey:
        """Revokes an active API key immediately."""
        key = await self.key_repo.get(api_key_id)
        if not key or key.organization_id != organization_id:
            raise NotFoundError("API key", str(api_key_id))

        await self.key_repo.revoke(key)
        await self.db.commit()
        return key

    async def rotate_key(
        self,
        api_key_id: uuid.UUID,
        organization_id: uuid.UUID,
        user_id: uuid.UUID,
    ) -> tuple[ApiKey, str]:
        """
        Rotates an API key:
        1. Revokes the existing key immediately.
        2. Generates a new key inheriting the original configuration.
        """
        old_key = await self.key_repo.get(api_key_id)
        if not old_key or old_key.organization_id != organization_id:
            raise NotFoundError("API key", str(api_key_id))

        # Revoke old key
        await self.key_repo.revoke(old_key)

        # Generate replacement key
        raw_key, prefix, key_hash = generate_api_key()

        new_key = ApiKey(
            organization_id=organization_id,
            name=f"{old_key.name} (Rotated)",
            prefix=prefix,
            key_hash=key_hash,
            scopes=old_key.scopes,
            allowed_knowledge_base_ids=old_key.allowed_knowledge_base_ids,
            rate_limit_rpm=old_key.rate_limit_rpm,
            rate_limit_rpd=old_key.rate_limit_rpd,
            expires_at=old_key.expires_at,
            created_by_user_id=user_id,
        )
        self.db.add(new_key)
        await self.db.commit()
        await self.db.refresh(new_key)

        return new_key, raw_key

    async def get_key_stats(
        self,
        api_key_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> ApiKeyUsageStatsResponse:
        """Retrieves aggregated usage statistics and recent access logs."""
        key = await self.key_repo.get(api_key_id)
        if not key or key.organization_id != organization_id:
            raise NotFoundError("API key", str(api_key_id))

        total, success, failed, avg_lat, recent = await self.usage_repo.get_stats_for_key(
            api_key_id
        )

        items = [
            ApiKeyUsageItem(
                id=u.id,
                api_key_id=u.api_key_id,
                knowledge_base_id=u.knowledge_base_id,
                endpoint=u.endpoint,
                method=u.method,
                status_code=u.status_code,
                latency_ms=u.latency_ms,
                tokens_used=u.tokens_used,
                error_code=u.error_code,
                created_at=u.created_at,
            )
            for u in recent
        ]

        return ApiKeyUsageStatsResponse(
            api_key_id=api_key_id,
            total_requests=total,
            successful_requests=success,
            failed_requests=failed,
            average_latency_ms=round(avg_lat, 2),
            recent_usages=items,
        )
