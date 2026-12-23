"""
KnowledgeBase Service

Manages knowledge base entities with strict multi-tenant isolation.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AuthorizationError,
    NotFoundError,
)
from app.models.enums import Role
from app.models.user import User
from app.repositories.knowledge_base import KnowledgeBaseRepository
from app.repositories.membership import MembershipRepository
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)


class KnowledgeBaseService:
    """Service handling multi-tenant Knowledge Bases."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.kb_repo = KnowledgeBaseRepository(session)
        self.member_repo = MembershipRepository(session)

    async def _verify_membership(self, user_id: uuid.UUID, organization_id: uuid.UUID) -> Role:
        """Verify that user is an authorized member of the organization."""
        membership = await self.member_repo.get_membership(user_id, organization_id)
        if not membership:
            # Return NotFound to prevent leaking organization existence
            raise NotFoundError("Organization", str(organization_id))
        return membership.role

    async def create_knowledge_base(
        self,
        organization_id: uuid.UUID,
        user: User,
        kb_in: KnowledgeBaseCreate,
    ) -> KnowledgeBaseResponse:
        """Create a knowledge base strictly associated with an organization."""
        await self._verify_membership(user.id, organization_id)

        kb = await self.kb_repo.create(
            organization_id=organization_id,
            name=kb_in.name,
            description=kb_in.description,
            created_by_user_id=user.id,
        )

        return KnowledgeBaseResponse(
            id=kb.id,
            organization_id=kb.organization_id,
            name=kb.name,
            description=kb.description,
            created_by_user_id=kb.created_by_user_id,
            created_at=kb.created_at,
            updated_at=kb.updated_at,
        )

    async def get_knowledge_base(
        self,
        organization_id: uuid.UUID,
        kb_id: uuid.UUID,
        user: User,
    ) -> KnowledgeBaseResponse:
        """
        Fetch a knowledge base strictly within the organization context.
        Returns 404 if the knowledge base belongs to another organization.
        """
        await self._verify_membership(user.id, organization_id)

        kb = await self.kb_repo.get_by_id_scoped(kb_id, organization_id)
        if not kb:
            raise NotFoundError("KnowledgeBase", str(kb_id))

        return KnowledgeBaseResponse(
            id=kb.id,
            organization_id=kb.organization_id,
            name=kb.name,
            description=kb.description,
            created_by_user_id=kb.created_by_user_id,
            created_at=kb.created_at,
            updated_at=kb.updated_at,
        )

    async def list_knowledge_bases(
        self,
        organization_id: uuid.UUID,
        user: User,
        skip: int = 0,
        limit: int = 20,
    ) -> tuple[list[KnowledgeBaseResponse], int]:
        """List knowledge bases belonging strictly to the organization."""
        await self._verify_membership(user.id, organization_id)

        total = await self.kb_repo.count_by_org(organization_id)
        kbs = await self.kb_repo.get_all_by_org(organization_id, skip=skip, limit=limit)

        items = [
            KnowledgeBaseResponse(
                id=kb.id,
                organization_id=kb.organization_id,
                name=kb.name,
                description=kb.description,
                created_by_user_id=kb.created_by_user_id,
                created_at=kb.created_at,
                updated_at=kb.updated_at,
            )
            for kb in kbs
        ]
        return items, total

    async def update_knowledge_base(
        self,
        organization_id: uuid.UUID,
        kb_id: uuid.UUID,
        user: User,
        kb_update: KnowledgeBaseUpdate,
    ) -> KnowledgeBaseResponse:
        """Update a knowledge base ensuring strict organization isolation."""
        await self._verify_membership(user.id, organization_id)

        kb = await self.kb_repo.get_by_id_scoped(kb_id, organization_id)
        if not kb:
            raise NotFoundError("KnowledgeBase", str(kb_id))

        update_data = {}
        if kb_update.name is not None:
            update_data["name"] = kb_update.name
        if kb_update.description is not None:
            update_data["description"] = kb_update.description

        for key, value in update_data.items():
            setattr(kb, key, value)

        await self.session.flush()
        await self.session.refresh(kb)

        return KnowledgeBaseResponse(
            id=kb.id,
            organization_id=kb.organization_id,
            name=kb.name,
            description=kb.description,
            created_by_user_id=kb.created_by_user_id,
            created_at=kb.created_at,
            updated_at=kb.updated_at,
        )

    async def delete_knowledge_base(
        self,
        organization_id: uuid.UUID,
        kb_id: uuid.UUID,
        user: User,
    ) -> None:
        """Delete a knowledge base with tenant and role validation."""
        role = await self._verify_membership(user.id, organization_id)

        kb = await self.kb_repo.get_by_id_scoped(kb_id, organization_id)
        if not kb:
            raise NotFoundError("KnowledgeBase", str(kb_id))

        # Only Owner, Admin, or the original creator can delete the KB
        can_delete = Role.can_manage_members(role) or (kb.created_by_user_id == user.id)
        if not can_delete:
            raise AuthorizationError("Insufficient permissions to delete this knowledge base")

        await self.kb_repo.delete(kb.id)
