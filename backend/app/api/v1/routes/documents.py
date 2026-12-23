"""
Document Ingestion & Management Routes

Provides endpoints for uploading, listing, retrieving, deleting, and reprocessing documents.
Strictly enforced by server-side multi-tenant and role-based authorization.
"""

import uuid
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Path,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    get_current_user,
    require_org_membership,
    require_roles,
)
from app.core.database import get_db
from app.models.enums import Role
from app.models.membership import Membership
from app.models.user import User
from app.schemas.document import (
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.services.document import DocumentService

router = APIRouter()


@router.post(
    "/{org_id}/knowledge-bases/{kb_id}/documents",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload document for ingestion",
    description=(
        "Upload a PDF, DOCX, TXT, or MD document into a knowledge base for "
        "background parsing and vector indexing."
    ),
)
async def upload_document(
    org_id: Annotated[uuid.UUID, Path(...)],
    kb_id: Annotated[uuid.UUID, Path(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str | None, Form()] = None,
) -> DocumentUploadResponse:
    service = DocumentService(db)
    doc = await service.upload_document(
        organization_id=org_id,
        knowledge_base_id=kb_id,
        user_id=current_user.id,
        file_obj=file.file,
        filename=file.filename or "uploaded_document",
        title=title,
    )
    return DocumentUploadResponse(
        document=DocumentResponse.model_validate(doc),
        message="Document uploaded successfully and queued for background ingestion.",
    )


@router.get(
    "/{org_id}/knowledge-bases/{kb_id}/documents",
    response_model=DocumentListResponse,
    summary="List documents in knowledge base",
)
async def list_documents(
    org_id: Annotated[uuid.UUID, Path(...)],
    kb_id: Annotated[uuid.UUID, Path(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[Membership, Depends(require_org_membership)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> DocumentListResponse:
    offset = (page - 1) * page_size
    service = DocumentService(db)
    docs, total = await service.list_documents(
        organization_id=org_id,
        knowledge_base_id=kb_id,
        status=status_filter,
        limit=page_size,
        offset=offset,
    )
    return DocumentListResponse(
        items=[DocumentResponse.model_validate(d) for d in docs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}",
    response_model=DocumentResponse,
    summary="Get document details",
)
async def get_document(
    org_id: Annotated[uuid.UUID, Path(...)],
    kb_id: Annotated[uuid.UUID, Path(...)],
    doc_id: Annotated[uuid.UUID, Path(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[Membership, Depends(require_org_membership)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DocumentResponse:
    service = DocumentService(db)
    doc = await service.get_document(
        document_id=doc_id,
        organization_id=org_id,
        knowledge_base_id=kb_id,
    )
    return DocumentResponse.model_validate(doc)


@router.delete(
    "/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete document",
    description=(
        "Deletes the document from PostgreSQL, removes chunk vectors from Qdrant, "
        "and cleans up local storage."
    ),
)
async def delete_document(
    org_id: Annotated[uuid.UUID, Path(...)],
    kb_id: Annotated[uuid.UUID, Path(...)],
    doc_id: Annotated[uuid.UUID, Path(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    service = DocumentService(db)
    await service.delete_document(
        document_id=doc_id,
        organization_id=org_id,
        knowledge_base_id=kb_id,
    )


@router.post(
    "/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}/reprocess",
    response_model=DocumentResponse,
    summary="Reprocess document",
    description="Resets document status and triggers re-ingestion, re-chunking, and re-indexing.",
)
async def reprocess_document(
    org_id: Annotated[uuid.UUID, Path(...)],
    kb_id: Annotated[uuid.UUID, Path(...)],
    doc_id: Annotated[uuid.UUID, Path(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DocumentResponse:
    service = DocumentService(db)
    doc = await service.reprocess_document(
        document_id=doc_id,
        organization_id=org_id,
        knowledge_base_id=kb_id,
    )
    return DocumentResponse.model_validate(doc)


@router.put(
    "/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}",
    response_model=DocumentResponse,
    summary="Replace document with updated file",
    description=(
        "Replaces an existing document with a new file version, purges existing vectors "
        "and chunks, resets status to pending, and re-triggers ingestion."
    ),
)
async def replace_document(
    org_id: Annotated[uuid.UUID, Path(...)],
    kb_id: Annotated[uuid.UUID, Path(...)],
    doc_id: Annotated[uuid.UUID, Path(...)],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str | None, Form()] = None,
) -> DocumentResponse:
    service = DocumentService(db)
    doc = await service.replace_document(
        document_id=doc_id,
        organization_id=org_id,
        knowledge_base_id=kb_id,
        file_obj=file.file,
        filename=file.filename or "updated_document",
        title=title,
    )
    return DocumentResponse.model_validate(doc)
