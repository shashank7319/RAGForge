"""
KnowledgeBase Repository

Enforces strict tenant isolation for all KnowledgeBase queries.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_base import KnowledgeBase
from app.repositories.base import BaseRepository


class KnowledgeBaseRepository(BaseRepository[KnowledgeBase]):
    """Data access repository for KnowledgeBase entity with mandatory org scoping."""

    def __init__(self, session: AsyncSession):
        super().__init__(KnowledgeBase, session)

    async def get_by_id_scoped(
        self, kb_id: uuid.UUID, organization_id: uuid.UUID
    ) -> KnowledgeBase | None:
        """
        Fetch a knowledge base strictly scoped to the specified organization.
        Prevents cross-tenant access even if the kb_id exists in another organization.
        """
        stmt = select(KnowledgeBase).where(
            KnowledgeBase.id == kb_id,
            KnowledgeBase.organization_id == organization_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_all_by_org(
        self,
        organization_id: uuid.UUID,
        skip: int = 0,
        limit: int = 20,
    ) -> list[KnowledgeBase]:
        """List knowledge bases belonging strictly to an organization."""
        stmt = (
            select(KnowledgeBase)
            .where(KnowledgeBase.organization_id == organization_id)
            .order_by(KnowledgeBase.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_org(self, organization_id: uuid.UUID) -> int:
        """Count knowledge bases in an organization."""
        stmt = (
            select(func.count())
            .select_from(KnowledgeBase)
            .where(KnowledgeBase.organization_id == organization_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def delete_scoped(self, kb_id: uuid.UUID, organization_id: uuid.UUID) -> bool:
        """Delete a knowledge base strictly verifying tenant ownership first."""
        kb = await self.get_by_id_scoped(kb_id, organization_id)
        if not kb:
            return False
        await self.session.delete(kb)
        await self.session.flush()
        return True
