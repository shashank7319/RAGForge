"""
Organization API Key Management Routes

Provides endpoints for issuing, revoking, rotating, and inspecting external
API keys. Protected by user session authentication and organization role checks.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    get_current_user,
    require_org_admin_or_owner,
    require_org_membership,
)
from app.core.database import get_db
from app.models.membership import Membership
from app.models.user import User
from app.schemas.api_key import (
    ApiKeyCreatedResponse,
    ApiKeyCreateRequest,
    ApiKeyResponse,
    ApiKeyRotateResponse,
    ApiKeyUsageStatsResponse,
)
from app.services.api_key import ApiKeyService

router = APIRouter(prefix="/{org_id}/api-keys", tags=["API Keys"])


@router.post(
    "",
    response_model=ApiKeyCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue a new organization API key",
    description=(
        "Generates a cryptographically secure API key. The plaintext secret is returned only once."
    ),
)
async def create_api_key(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    payload: ApiKeyCreateRequest,
    membership: Annotated[Membership, Depends(require_org_admin_or_owner)],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ApiKeyCreatedResponse:
    service = ApiKeyService(db)
    api_key, raw_key = await service.create_api_key(
        organization_id=org_id,
        created_by_user_id=current_user.id,
        payload=payload,
    )
    return ApiKeyCreatedResponse(
        id=api_key.id,
        organization_id=api_key.organization_id,
        name=api_key.name,
        prefix=api_key.prefix,
        scopes=list(api_key.scopes or []),
        allowed_knowledge_base_ids=(
            list(api_key.allowed_knowledge_base_ids)
            if api_key.allowed_knowledge_base_ids is not None
            else None
        ),
        rate_limit_rpm=api_key.rate_limit_rpm,
        rate_limit_rpd=api_key.rate_limit_rpd,
        expires_at=api_key.expires_at,
        revoked=api_key.revoked,
        revoked_at=api_key.revoked_at,
        last_used_at=api_key.last_used_at,
        total_requests=api_key.total_requests,
        created_at=api_key.created_at,
        raw_key=raw_key,
    )


@router.get(
    "",
    response_model=list[ApiKeyResponse],
    summary="List organization API keys",
    description="Lists all API keys for the organization with prefixes, statuses, and scopes.",
)
async def list_api_keys(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    membership: Annotated[Membership, Depends(require_org_membership)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ApiKeyResponse]:
    service = ApiKeyService(db)
    keys = await service.list_keys(org_id)
    return [
        ApiKeyResponse(
            id=k.id,
            organization_id=k.organization_id,
            name=k.name,
            prefix=k.prefix,
            scopes=list(k.scopes or []),
            allowed_knowledge_base_ids=(
                list(k.allowed_knowledge_base_ids)
                if k.allowed_knowledge_base_ids is not None
                else None
            ),
            rate_limit_rpm=k.rate_limit_rpm,
            rate_limit_rpd=k.rate_limit_rpd,
            expires_at=k.expires_at,
            revoked=k.revoked,
            revoked_at=k.revoked_at,
            last_used_at=k.last_used_at,
            total_requests=k.total_requests,
            created_at=k.created_at,
        )
        for k in keys
    ]


@router.delete(
    "/{key_id}",
    response_model=ApiKeyResponse,
    summary="Revoke an API key",
    description="Immediately revokes an API key, rendering it unusable for subsequent calls.",
)
async def revoke_api_key(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    key_id: Annotated[uuid.UUID, Path(..., description="API Key ID")],
    membership: Annotated[Membership, Depends(require_org_admin_or_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ApiKeyResponse:
    service = ApiKeyService(db)
    key = await service.revoke_key(key_id, org_id)
    return ApiKeyResponse(
        id=key.id,
        organization_id=key.organization_id,
        name=key.name,
        prefix=key.prefix,
        scopes=list(key.scopes or []),
        allowed_knowledge_base_ids=(
            list(key.allowed_knowledge_base_ids)
            if key.allowed_knowledge_base_ids is not None
            else None
        ),
        rate_limit_rpm=key.rate_limit_rpm,
        rate_limit_rpd=key.rate_limit_rpd,
        expires_at=key.expires_at,
        revoked=key.revoked,
        revoked_at=key.revoked_at,
        last_used_at=key.last_used_at,
        total_requests=key.total_requests,
        created_at=key.created_at,
    )


@router.post(
    "/{key_id}/rotate",
    response_model=ApiKeyRotateResponse,
    summary="Rotate an API key secret",
    description="Revokes the existing API key and issues a new secret with the same configuration.",
)
async def rotate_api_key(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    key_id: Annotated[uuid.UUID, Path(..., description="API Key ID")],
    membership: Annotated[Membership, Depends(require_org_admin_or_owner)],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ApiKeyRotateResponse:
    service = ApiKeyService(db)
    new_key, raw_key = await service.rotate_key(key_id, org_id, current_user.id)
    return ApiKeyRotateResponse(
        id=new_key.id,
        prefix=new_key.prefix,
        raw_key=raw_key,
        message="API key rotated successfully. Previous key secret is now invalid.",
    )


@router.get(
    "/{key_id}/usage",
    response_model=ApiKeyUsageStatsResponse,
    summary="Get API key usage metrics and recent audit logs",
    description=(
        "Returns request count, latency averages, and recent access records "
        "without exposing sensitive document content."
    ),
)
async def get_api_key_usage(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    key_id: Annotated[uuid.UUID, Path(..., description="API Key ID")],
    membership: Annotated[Membership, Depends(require_org_admin_or_owner)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ApiKeyUsageStatsResponse:
    service = ApiKeyService(db)
    return await service.get_key_stats(key_id, org_id)
