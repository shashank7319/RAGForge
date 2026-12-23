"""
Organization and Membership Service
"""

import re
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    AlreadyExistsError,
    AuthorizationError,
    ConflictError,
    NotFoundError,
)
from app.models.enums import Role
from app.models.user import User
from app.repositories.membership import MembershipRepository
from app.repositories.organization import OrganizationRepository
from app.repositories.user import UserRepository
from app.schemas.organization import (
    MemberAddRequest,
    MemberResponse,
    MemberUpdateRequest,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
)


class OrganizationService:
    """Service handling organization workspaces and multi-tenant user memberships."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.org_repo = OrganizationRepository(session)
        self.member_repo = MembershipRepository(session)
        self.user_repo = UserRepository(session)

    def _slugify(self, text: str) -> str:
        text = text.lower().strip()
        text = re.sub(r"[^\w\s-]", "", text)
        text = re.sub(r"[\s_-]+", "-", text)
        return text.strip("-")

    async def create_organization(
        self, user: User, org_in: OrganizationCreate
    ) -> OrganizationResponse:
        """Create a new organization workspace and designate the creating user as OWNER."""
        base_slug = self._slugify(org_in.slug or org_in.name)
        if not base_slug:
            base_slug = "org"

        # Ensure slug uniqueness
        slug = base_slug
        existing = await self.org_repo.get_by_slug(slug)
        if existing:
            slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

        org = await self.org_repo.create(
            name=org_in.name,
            slug=slug,
        )

        await self.member_repo.create(
            user_id=user.id,
            organization_id=org.id,
            role=Role.OWNER,
        )

        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            role=Role.OWNER,
            created_at=org.created_at,
        )

    async def get_user_organizations(self, user: User) -> list[OrganizationResponse]:
        """List all organizations that the current user is a member of."""
        rows = await self.org_repo.get_user_organizations_with_roles(user.id)
        return [
            OrganizationResponse(
                id=org.id,
                name=org.name,
                slug=org.slug,
                role=role,
                created_at=org.created_at,
            )
            for org, role in rows
        ]

    async def get_organization(self, org_id: uuid.UUID, user: User) -> OrganizationResponse:
        """Get organization details ensuring the user is an authorized member."""
        membership = await self.member_repo.get_membership(user.id, org_id)
        if not membership:
            raise NotFoundError("Organization", str(org_id))

        org = await self.org_repo.get(org_id)
        if not org:
            raise NotFoundError("Organization", str(org_id))

        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            role=membership.role,
            created_at=org.created_at,
        )

    async def update_organization(
        self, org_id: uuid.UUID, user: User, org_update: OrganizationUpdate
    ) -> OrganizationResponse:
        """Update organization metadata. Requires OWNER or ADMIN role."""
        membership = await self.member_repo.get_membership(user.id, org_id)
        if not membership or not Role.can_manage_org(membership.role):
            raise AuthorizationError("Only organization owners can modify organization settings")

        update_data = {}
        if org_update.name is not None:
            update_data["name"] = org_update.name

        org = await self.org_repo.update(org_id, **update_data)
        if not org:
            raise NotFoundError("Organization", str(org_id))

        return OrganizationResponse(
            id=org.id,
            name=org.name,
            slug=org.slug,
            role=membership.role,
            created_at=org.created_at,
        )

    async def list_members(self, org_id: uuid.UUID, user: User) -> list[MemberResponse]:
        """List all members of an organization. User must belong to the organization."""
        membership = await self.member_repo.get_membership(user.id, org_id)
        if not membership:
            raise NotFoundError("Organization", str(org_id))

        members = await self.member_repo.get_organization_members(org_id)
        return [
            MemberResponse(
                id=m.id,
                user_id=m.user_id,
                organization_id=m.organization_id,
                email=m.user.email if m.user else "",
                full_name=m.user.full_name if m.user else None,
                role=m.role,
                created_at=m.created_at,
            )
            for m in members
        ]

    async def add_member(
        self, org_id: uuid.UUID, user: User, member_in: MemberAddRequest
    ) -> MemberResponse:
        """Add a user to an organization by email. Requires OWNER or ADMIN role."""
        actor_membership = await self.member_repo.get_membership(user.id, org_id)
        if not actor_membership or not Role.can_manage_members(actor_membership.role):
            raise AuthorizationError("Only organization owners and admins can invite members")

        target_user = await self.user_repo.get_by_email(member_in.email)
        if not target_user:
            raise NotFoundError("User", member_in.email)

        # Check if already a member
        existing = await self.member_repo.get_membership(target_user.id, org_id)
        if existing:
            raise AlreadyExistsError("OrganizationMember", member_in.email)

        # Only owners can add another OWNER
        if member_in.role == Role.OWNER and actor_membership.role != Role.OWNER:
            raise AuthorizationError("Only organization owners can assign the Owner role")

        membership = await self.member_repo.create(
            user_id=target_user.id,
            organization_id=org_id,
            role=member_in.role,
        )

        return MemberResponse(
            id=membership.id,
            user_id=target_user.id,
            organization_id=org_id,
            email=target_user.email,
            full_name=target_user.full_name,
            role=membership.role,
            created_at=membership.created_at,
        )

    async def update_member_role(
        self,
        org_id: uuid.UUID,
        target_user_id: uuid.UUID,
        role_update: MemberUpdateRequest,
        actor: User,
    ) -> MemberResponse:
        """Change a member's role. Requires OWNER or ADMIN privileges."""
        actor_membership = await self.member_repo.get_membership(actor.id, org_id)
        if not actor_membership or not Role.can_manage_members(actor_membership.role):
            raise AuthorizationError("Insufficient permissions to change member roles")

        target_membership = await self.member_repo.get_membership(target_user_id, org_id)
        if not target_membership:
            raise NotFoundError("Member", str(target_user_id))

        # Admins cannot demote or promote Owners
        if target_membership.role == Role.OWNER and actor_membership.role != Role.OWNER:
            raise AuthorizationError("Only owners can modify other owners")

        if role_update.role == Role.OWNER and actor_membership.role != Role.OWNER:
            raise AuthorizationError("Only owners can assign the Owner role")

        target_membership.role = role_update.role
        await self.session.flush()

        target_user = await self.user_repo.get(target_user_id)
        return MemberResponse(
            id=target_membership.id,
            user_id=target_user_id,
            organization_id=org_id,
            email=target_user.email if target_user else "",
            full_name=target_user.full_name if target_user else None,
            role=target_membership.role,
            created_at=target_membership.created_at,
        )

    async def remove_member(
        self, org_id: uuid.UUID, target_user_id: uuid.UUID, actor: User
    ) -> None:
        """Remove a user from an organization. Prevents removing the last owner."""
        actor_membership = await self.member_repo.get_membership(actor.id, org_id)
        if not actor_membership:
            raise NotFoundError("Organization", str(org_id))

        # Users can remove themselves (leave org) unless they are the sole owner
        is_self_removal = actor.id == target_user_id

        if not is_self_removal and not Role.can_manage_members(actor_membership.role):
            raise AuthorizationError("Only owners and admins can remove organization members")

        target_membership = await self.member_repo.get_membership(target_user_id, org_id)
        if not target_membership:
            raise NotFoundError("Member", str(target_user_id))

        if target_membership.role == Role.OWNER:
            # Check if this is the only owner in the organization
            all_members = await self.member_repo.get_organization_members(org_id)
            owners = [m for m in all_members if m.role == Role.OWNER]
            if len(owners) <= 1:
                raise ConflictError("Cannot remove the sole owner of an organization")

        await self.member_repo.delete(target_membership.id)
