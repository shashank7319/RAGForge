"""
Membership Repository
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.membership import Membership
from app.repositories.base import BaseRepository


class MembershipRepository(BaseRepository[Membership]):
    """Data access repository for Membership entity."""

    def __init__(self, session: AsyncSession):
        super().__init__(Membership, session)

    async def get_membership(
        self, user_id: uuid.UUID, organization_id: uuid.UUID
    ) -> Membership | None:
        """Fetch membership record for a specific user and organization."""
        result = await self.session.execute(
            select(Membership).where(
                Membership.user_id == user_id,
                Membership.organization_id == organization_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_organization_members(self, organization_id: uuid.UUID) -> list[Membership]:
        """Fetch all members of an organization with user details loaded."""
        stmt = (
            select(Membership)
            .where(Membership.organization_id == organization_id)
            .options(selectinload(Membership.user))
            .order_by(Membership.created_at.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def delete_membership(self, user_id: uuid.UUID, organization_id: uuid.UUID) -> bool:
        """Remove user membership from an organization."""
        membership = await self.get_membership(user_id, organization_id)
        if not membership:
            return False
        await self.session.delete(membership)
        await self.session.flush()
        return True
