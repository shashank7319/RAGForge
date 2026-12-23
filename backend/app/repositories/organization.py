"""
Organization Repository
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import Role
from app.models.membership import Membership
from app.models.organization import Organization
from app.repositories.base import BaseRepository


class OrganizationRepository(BaseRepository[Organization]):
    """Data access repository for Organization entity."""

    def __init__(self, session: AsyncSession):
        super().__init__(Organization, session)

    async def get_by_slug(self, slug: str) -> Organization | None:
        """Fetch organization by unique slug."""
        result = await self.session.execute(select(Organization).where(Organization.slug == slug))
        return result.scalar_one_or_none()

    async def get_user_organizations_with_roles(
        self, user_id: uuid.UUID
    ) -> list[tuple[Organization, Role]]:
        """
        Fetch all organizations a user belongs to along with their role in each.
        """
        stmt = (
            select(Organization, Membership.role)
            .join(Membership, Membership.organization_id == Organization.id)
            .where(Membership.user_id == user_id)
            .order_by(Organization.name.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.all())
