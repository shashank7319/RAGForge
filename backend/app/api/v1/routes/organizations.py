"""
Organizations and Memberships API Endpoints
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    get_current_user,
    get_db,
)
from app.models.user import User
from app.schemas.common import MessageResponse
from app.schemas.organization import (
    MemberAddRequest,
    MemberResponse,
    MemberUpdateRequest,
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
)
from app.services.organization import OrganizationService

router = APIRouter()


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create organization",
    description="Create a new organization workspace. The creator is assigned the Owner role.",
)
async def create_organization(
    org_in: OrganizationCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OrganizationResponse:
    org_service = OrganizationService(db)
    return await org_service.create_organization(current_user, org_in)


@router.get(
    "",
    response_model=list[OrganizationResponse],
    summary="List user organizations",
    description="List all organizations that the current user belongs to.",
)
async def list_user_organizations(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[OrganizationResponse]:
    org_service = OrganizationService(db)
    return await org_service.get_user_organizations(current_user)


@router.get(
    "/{org_id}",
    response_model=OrganizationResponse,
    summary="Get organization",
    description="Retrieve organization details. User must be a member.",
)
async def get_organization(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OrganizationResponse:
    org_service = OrganizationService(db)
    return await org_service.get_organization(org_id, current_user)


@router.patch(
    "/{org_id}",
    response_model=OrganizationResponse,
    summary="Update organization",
    description="Update organization settings. Requires Owner role.",
)
async def update_organization(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    org_update: OrganizationUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> OrganizationResponse:
    org_service = OrganizationService(db)
    return await org_service.update_organization(org_id, current_user, org_update)


@router.get(
    "/{org_id}/members",
    response_model=list[MemberResponse],
    summary="List organization members",
    description="List all members and their roles within the organization.",
)
async def list_organization_members(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[MemberResponse]:
    org_service = OrganizationService(db)
    return await org_service.list_members(org_id, current_user)


@router.post(
    "/{org_id}/members",
    response_model=MemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add member to organization",
    description="Add an existing user to the organization by email. Requires Owner or Admin role.",
)
async def add_organization_member(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    member_in: MemberAddRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MemberResponse:
    org_service = OrganizationService(db)
    return await org_service.add_member(org_id, current_user, member_in)


@router.patch(
    "/{org_id}/members/{user_id}",
    response_model=MemberResponse,
    summary="Update member role",
    description="Update a member's role within the organization. Requires Owner or Admin role.",
)
async def update_member_role(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    user_id: Annotated[uuid.UUID, Path(..., description="Target Member User ID")],
    role_update: MemberUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MemberResponse:
    org_service = OrganizationService(db)
    return await org_service.update_member_role(org_id, user_id, role_update, current_user)


@router.delete(
    "/{org_id}/members/{user_id}",
    response_model=MessageResponse,
    summary="Remove organization member",
    description="Remove a member from the organization or leave it. Prevents sole owner removal.",
)
async def remove_organization_member(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    user_id: Annotated[uuid.UUID, Path(..., description="Target Member User ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    org_service = OrganizationService(db)
    await org_service.remove_member(org_id, user_id, current_user)
    return MessageResponse(message="Member removed successfully")
