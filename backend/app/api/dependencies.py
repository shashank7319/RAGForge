"""
FastAPI Dependencies for Authentication and Server-Side Multi-Tenant Authorization
"""

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, Path, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.rate_limiter import rate_limiter
from app.core.security import decode_token, hash_token
from app.models.api_key import ApiKey
from app.models.enums import Role
from app.models.knowledge_base import KnowledgeBase
from app.models.membership import Membership
from app.models.user import User
from app.repositories.api_key import ApiKeyRepository
from app.repositories.knowledge_base import KnowledgeBaseRepository
from app.repositories.membership import MembershipRepository
from app.repositories.user import UserRepository


async def get_token_from_header(
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """Extract Bearer token from Authorization HTTP header."""
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "AUTHENTICATION_REQUIRED",
                    "message": "Authorization header missing",
                }
            },
            headers={"WWW-Authenticate": "Bearer"},
        )

    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "INVALID_TOKEN",
                    "message": "Invalid Authorization header format. Expected 'Bearer <token>'",
                }
            },
            headers={"WWW-Authenticate": "Bearer"},
        )

    return parts[1]


async def get_current_user(
    token: Annotated[str, Depends(get_token_from_header)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """
    Authenticate request by validating JWT access token and retrieving current user.
    """
    try:
        payload = decode_token(token)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "INVALID_TOKEN", "message": str(exc)}},
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "INVALID_TOKEN", "message": "Token is not an access token"}},
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "INVALID_TOKEN", "message": "Token subject missing"}},
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id = uuid.UUID(user_id_str)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "INVALID_TOKEN", "message": "Invalid user ID format"}},
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_repo = UserRepository(db)
    user = await user_repo.get(user_id)

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {"code": "USER_INACTIVE", "message": "User account not found or inactive"}
            },
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def require_org_membership(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Membership:
    """
    Server-side multi-tenant authorization boundary:
    Ensures that the authenticated user is an authorized member of the specified organization.
    Returns 404 if not found to prevent leaking tenant existence.
    """
    member_repo = MembershipRepository(db)
    membership = await member_repo.get_membership(current_user.id, org_id)

    if not membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": f"Organization not found: {org_id}"}},
        )

    return membership


def require_roles(allowed_roles: list[Role]) -> Callable[..., Any]:
    """
    Role-based authorization dependency factory.
    Verifies that the user holds one of the specified roles within the organization.
    """

    async def role_checker(
        membership: Annotated[Membership, Depends(require_org_membership)],
    ) -> Membership:
        if membership.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error": {
                        "code": "INSUFFICIENT_PERMISSIONS",
                        "message": "Insufficient permissions in organization",
                    }
                },
            )
        return membership

    return role_checker


# Convenient role-based dependencies
require_org_admin_or_owner = require_roles([Role.OWNER, Role.ADMIN])
require_org_owner = require_roles([Role.OWNER])


# =========================================================================
# External RAG-as-a-Service API Key Authentication & Tenant Dependencies
# =========================================================================


@dataclass
class ApiKeyPrincipal:
    """Represents an authenticated external application principal."""

    api_key: ApiKey
    organization_id: uuid.UUID
    scopes: list[str]
    allowed_knowledge_base_ids: list[str] | None


async def get_api_key_principal(
    db: Annotated[AsyncSession, Depends(get_db)],
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> ApiKeyPrincipal:
    """
    Authenticate external programmatic requests using an organization API key.
    Accepts keys via X-API-Key header or Authorization: Bearer <key>.
    Enforces hash validation, revocation, expiration, and sliding-window rate limiting.
    """
    raw_key: str | None = None

    if x_api_key:
        raw_key = x_api_key.strip()
    elif authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].startswith("rf_live_"):
            raw_key = parts[1].strip()

    if not raw_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "API_KEY_REQUIRED",
                    "message": "Valid API key required via X-API-Key header or Bearer token",
                }
            },
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # Compute SHA-256 hash
    key_hash = hash_token(raw_key)

    key_repo = ApiKeyRepository(db)
    api_key = await key_repo.get_by_hash(key_hash)

    if not api_key or api_key.revoked:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "INVALID_API_KEY",
                    "message": "API key is invalid or has been revoked",
                }
            },
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # Expiry verification
    if api_key.expires_at and api_key.expires_at < datetime.now(UTC):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "API_KEY_EXPIRED",
                    "message": "API key has expired",
                }
            },
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # Rate limit verification
    rate_res = rate_limiter.check_and_record(
        key_id=str(api_key.id),
        limit_rpm=api_key.rate_limit_rpm,
        limit_rpd=api_key.rate_limit_rpd,
    )

    if not rate_res.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error": {
                    "code": "RATE_LIMIT_EXCEEDED",
                    "message": (
                        f"Rate limit exceeded ({rate_res.limit} requests allowed). "
                        f"Please retry after {rate_res.retry_after_seconds} seconds."
                    ),
                }
            },
            headers={
                "Retry-After": str(rate_res.retry_after_seconds),
                "X-RateLimit-Limit": str(rate_res.limit),
                "X-RateLimit-Remaining": "0",
            },
        )

    # Record usage metric
    await key_repo.record_usage_metric(api_key)

    return ApiKeyPrincipal(
        api_key=api_key,
        organization_id=api_key.organization_id,
        scopes=list(api_key.scopes or []),
        allowed_knowledge_base_ids=(
            list(api_key.allowed_knowledge_base_ids)
            if api_key.allowed_knowledge_base_ids is not None
            else None
        ),
    )


def require_api_key_scope(required_scope: str) -> Callable[..., Any]:
    """
    Authorization dependency ensuring the API key contains the requested permission scope.
    """

    async def scope_checker(
        principal: Annotated[ApiKeyPrincipal, Depends(get_api_key_principal)],
    ) -> ApiKeyPrincipal:
        if required_scope not in principal.scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error": {
                        "code": "INSUFFICIENT_SCOPE",
                        "message": f"API key lacks required scope: '{required_scope}'",
                    }
                },
            )
        return principal

    return scope_checker


async def verify_external_kb_access(
    kb_id: Annotated[uuid.UUID, Path(..., description="Target Knowledge Base ID")],
    principal: Annotated[ApiKeyPrincipal, Depends(get_api_key_principal)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeBase:
    """
    Server-side boundary for external API key knowledge base access:
    1. Verifies knowledge base belongs strictly to principal.organization_id.
    2. Verifies knowledge base is in the key's allowed_knowledge_base_ids whitelist (if restricted).
    """
    kb_repo = KnowledgeBaseRepository(db)
    kb = await kb_repo.get(kb_id)

    # Tenant boundary: return 404 if KB doesn't belong to this organization
    # to avoid leaking ID presence across tenants
    if not kb or kb.organization_id != principal.organization_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "KNOWLEDGE_BASE_NOT_FOUND",
                    "message": f"Knowledge base not found: {kb_id}",
                }
            },
        )

    # Check key whitelist restrictions
    if (
        principal.allowed_knowledge_base_ids is not None
        and str(kb_id) not in principal.allowed_knowledge_base_ids
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "KB_ACCESS_DENIED",
                    "message": "API key is not permitted to access the requested knowledge base",
                }
            },
        )

    return kb
