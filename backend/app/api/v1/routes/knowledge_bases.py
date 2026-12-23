"""
Knowledge Bases API Endpoints

Provides CRUD for organization-scoped knowledge bases with strict multi-tenant boundary checks.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.knowledge_base import (
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    KnowledgeBaseUpdate,
)
from app.services.knowledge_base import KnowledgeBaseService

router = APIRouter()


@router.post(
    "/{org_id}/knowledge-bases",
    response_model=KnowledgeBaseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create knowledge base",
    description="Create a knowledge base within the specified organization.",
)
async def create_knowledge_base(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_in: KnowledgeBaseCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeBaseResponse:
    kb_service = KnowledgeBaseService(db)
    return await kb_service.create_knowledge_base(org_id, current_user, kb_in)


@router.get(
    "/{org_id}/knowledge-bases",
    response_model=PaginatedResponse[KnowledgeBaseResponse],
    summary="List organization knowledge bases",
    description="List all knowledge bases belonging to the specified organization with pagination.",
)
async def list_knowledge_bases(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
) -> PaginatedResponse[KnowledgeBaseResponse]:
    skip = (page - 1) * page_size
    kb_service = KnowledgeBaseService(db)
    items, total = await kb_service.list_knowledge_bases(
        org_id, current_user, skip=skip, limit=page_size
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_previous=page > 1,
    )


@router.get(
    "/{org_id}/knowledge-bases/{kb_id}",
    response_model=KnowledgeBaseResponse,
    summary="Get knowledge base",
    description="Retrieve knowledge base details. Fails if not belonging to organization.",
)
async def get_knowledge_base(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_id: Annotated[uuid.UUID, Path(..., description="Knowledge Base ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeBaseResponse:
    kb_service = KnowledgeBaseService(db)
    return await kb_service.get_knowledge_base(org_id, kb_id, current_user)


@router.patch(
    "/{org_id}/knowledge-bases/{kb_id}",
    response_model=KnowledgeBaseResponse,
    summary="Update knowledge base",
    description="Update knowledge base details within the organization context.",
)
async def update_knowledge_base(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_id: Annotated[uuid.UUID, Path(..., description="Knowledge Base ID")],
    kb_update: KnowledgeBaseUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeBaseResponse:
    kb_service = KnowledgeBaseService(db)
    return await kb_service.update_knowledge_base(org_id, kb_id, current_user, kb_update)


@router.delete(
    "/{org_id}/knowledge-bases/{kb_id}",
    response_model=MessageResponse,
    summary="Delete knowledge base",
    description="Delete a knowledge base. Requires Owner/Admin role or to be the creator.",
)
async def delete_knowledge_base(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_id: Annotated[uuid.UUID, Path(..., description="Knowledge Base ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    kb_service = KnowledgeBaseService(db)
    await kb_service.delete_knowledge_base(org_id, kb_id, current_user)
    return MessageResponse(message="Knowledge base deleted successfully")
