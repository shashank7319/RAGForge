"""
External Public RAG-as-a-Service Endpoints

Designed for third-party application integration via organization API keys.
Supports programmatic querying, document ingestion, status tracking, and KB access.
Includes request audit metrics and strict tenant boundaries.
"""

import time
import uuid
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Path,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    ApiKeyPrincipal,
    require_api_key_scope,
    verify_external_kb_access,
)
from app.core.database import get_db
from app.models.knowledge_base import KnowledgeBase
from app.repositories.api_key import ApiKeyUsageRepository
from app.repositories.knowledge_base import KnowledgeBaseRepository
from app.schemas.api_key import (
    ApiKeyScope,
    ExternalDocumentItem,
    ExternalKnowledgeBaseItem,
    ExternalQueryRequest,
    ExternalQueryResponse,
)
from app.schemas.chat import ChatQueryRequest
from app.services.chat import ChatService
from app.services.document import DocumentService

router = APIRouter(prefix="/public", tags=["External RAG API"])


@router.get(
    "/knowledge-bases",
    response_model=list[ExternalKnowledgeBaseItem],
    summary="List accessible knowledge bases",
    description="Returns all knowledge bases permitted for the authenticated API key.",
)
async def list_accessible_knowledge_bases(
    principal: Annotated[
        ApiKeyPrincipal,
        Depends(require_api_key_scope(ApiKeyScope.KB_READ)),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ExternalKnowledgeBaseItem]:
    kb_repo = KnowledgeBaseRepository(db)
    all_kbs = await kb_repo.get_all_by_org(principal.organization_id, skip=0, limit=100)

    # Filter by key's allowed whitelist if specified
    if principal.allowed_knowledge_base_ids is not None:
        allowed_set = set(principal.allowed_knowledge_base_ids)
        accessible = [kb for kb in all_kbs if str(kb.id) in allowed_set]
    else:
        accessible = all_kbs

    return [
        ExternalKnowledgeBaseItem(
            id=kb.id,
            name=kb.name,
            description=kb.description,
            created_at=kb.created_at,
        )
        for kb in accessible
    ]


@router.get(
    "/knowledge-bases/{kb_id}",
    response_model=ExternalKnowledgeBaseItem,
    summary="Get knowledge base details",
    description="Retrieves metadata for an authorized knowledge base.",
)
async def get_knowledge_base_details(
    kb: Annotated[KnowledgeBase, Depends(verify_external_kb_access)],
) -> ExternalKnowledgeBaseItem:
    return ExternalKnowledgeBaseItem(
        id=kb.id,
        name=kb.name,
        description=kb.description,
        created_at=kb.created_at,
    )


@router.post(
    "/knowledge-bases/{kb_id}/query",
    response_model=ExternalQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Programmatic RAG Query",
    description=(
        "Executes intelligent adaptive retrieval, reranking, and grounded answer synthesis "
        "for external applications. Authenticated via X-API-Key or Bearer token."
    ),
)
async def query_knowledge_base(
    kb_id: Annotated[uuid.UUID, Path(..., description="Target Knowledge Base ID")],
    payload: ExternalQueryRequest,
    principal: Annotated[
        ApiKeyPrincipal,
        Depends(require_api_key_scope(ApiKeyScope.RAG_QUERY)),
    ],
    kb: Annotated[KnowledgeBase, Depends(verify_external_kb_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
    request: Request,
) -> ExternalQueryResponse:
    start_time = time.perf_counter()
    usage_repo = ApiKeyUsageRepository(db)

    # Map to internal ChatQueryRequest
    chat_req = ChatQueryRequest(
        message=payload.message,
        conversation_id=payload.conversation_id,
        strategy=payload.strategy,
        top_k=payload.top_k,
    )

    chat_service = ChatService(db)
    status_code = status.HTTP_200_OK
    tokens_used = 0

    try:
        result = await chat_service.execute_query(
            organization_id=principal.organization_id,
            knowledge_base_id=kb.id,
            user_id=principal.api_key.created_by_user_id,
            request=chat_req,
        )
        tokens_used = result.message.token_count
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0

        # Log audit usage record (never log query message or document content)
        await usage_repo.log_request(
            api_key_id=principal.api_key.id,
            organization_id=principal.organization_id,
            knowledge_base_id=kb.id,
            endpoint=f"/api/v1/public/knowledge-bases/{kb.id}/query",
            method="POST",
            status_code=status_code,
            latency_ms=elapsed_ms,
            tokens_used=tokens_used,
            ip_address=request.client.host if request.client else None,
        )
        await db.commit()

        return ExternalQueryResponse(
            answer=result.message.content,
            conversation_id=result.conversation_id,
            has_sufficient_evidence=result.has_sufficient_evidence,
            latency_ms=result.message.latency_ms or elapsed_ms,
            retrieval_latency_ms=result.retrieval_latency_ms,
            generation_latency_ms=result.generation_latency_ms,
            citations=result.message.citations or [],
            routing_decision=result.routing_decision,
            strategy=payload.strategy,
        )

    except Exception as exc:
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        await usage_repo.log_request(
            api_key_id=principal.api_key.id,
            organization_id=principal.organization_id,
            knowledge_base_id=kb.id,
            endpoint=f"/api/v1/public/knowledge-bases/{kb.id}/query",
            method="POST",
            status_code=500,
            latency_ms=elapsed_ms,
            tokens_used=0,
            error_code=type(exc).__name__,
            ip_address=request.client.host if request.client else None,
        )
        await db.commit()
        raise


@router.post(
    "/knowledge-bases/{kb_id}/documents",
    response_model=ExternalDocumentItem,
    status_code=status.HTTP_201_CREATED,
    summary="Upload document for ingestion",
    description="Programmatically uploads a document (PDF, DOCX, TXT, MD) into the knowledge base.",
)
async def upload_document_external(
    kb_id: Annotated[uuid.UUID, Path(..., description="Target Knowledge Base ID")],
    file: Annotated[UploadFile, File(...)],
    principal: Annotated[
        ApiKeyPrincipal,
        Depends(require_api_key_scope(ApiKeyScope.DOCUMENTS_WRITE)),
    ],
    kb: Annotated[KnowledgeBase, Depends(verify_external_kb_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
    title: Annotated[str | None, Form()] = None,
) -> ExternalDocumentItem:
    service = DocumentService(db)
    doc = await service.upload_document(
        organization_id=principal.organization_id,
        knowledge_base_id=kb.id,
        user_id=principal.api_key.created_by_user_id or uuid.uuid4(),
        file_obj=file.file,
        filename=file.filename or "uploaded_document",
        title=title,
    )
    return ExternalDocumentItem(
        id=doc.id,
        knowledge_base_id=doc.knowledge_base_id,
        filename=doc.filename,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        status=doc.status.value if hasattr(doc.status, "value") else str(doc.status),
        chunk_count=doc.chunk_count,
        created_at=doc.created_at,
    )


@router.get(
    "/knowledge-bases/{kb_id}/documents",
    response_model=list[ExternalDocumentItem],
    summary="List documents in knowledge base",
    description="Returns metadata and ingestion statuses of documents in the knowledge base.",
)
async def list_documents_external(
    kb_id: Annotated[uuid.UUID, Path(..., description="Target Knowledge Base ID")],
    principal: Annotated[
        ApiKeyPrincipal,
        Depends(require_api_key_scope(ApiKeyScope.DOCUMENTS_READ)),
    ],
    kb: Annotated[KnowledgeBase, Depends(verify_external_kb_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
    status_filter: str | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> list[ExternalDocumentItem]:
    service = DocumentService(db)
    docs, _ = await service.list_documents(
        organization_id=principal.organization_id,
        knowledge_base_id=kb.id,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return [
        ExternalDocumentItem(
            id=d.id,
            knowledge_base_id=d.knowledge_base_id,
            filename=d.filename,
            file_type=d.file_type,
            file_size_bytes=d.file_size_bytes,
            status=d.status.value if hasattr(d.status, "value") else str(d.status),
            chunk_count=d.chunk_count,
            created_at=d.created_at,
        )
        for d in docs
    ]


@router.get(
    "/knowledge-bases/{kb_id}/documents/{doc_id}",
    response_model=ExternalDocumentItem,
    summary="Get document ingestion status",
    description="Check whether a document is pending, processing, completed, or failed.",
)
async def get_document_status_external(
    kb_id: Annotated[uuid.UUID, Path(..., description="Target Knowledge Base ID")],
    doc_id: Annotated[uuid.UUID, Path(..., description="Document ID")],
    principal: Annotated[
        ApiKeyPrincipal,
        Depends(require_api_key_scope(ApiKeyScope.DOCUMENTS_READ)),
    ],
    kb: Annotated[KnowledgeBase, Depends(verify_external_kb_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ExternalDocumentItem:
    service = DocumentService(db)
    doc = await service.get_document(
        organization_id=principal.organization_id,
        knowledge_base_id=kb.id,
        document_id=doc_id,
    )
    return ExternalDocumentItem(
        id=doc.id,
        knowledge_base_id=doc.knowledge_base_id,
        filename=doc.filename,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        status=doc.status.value if hasattr(doc.status, "value") else str(doc.status),
        chunk_count=doc.chunk_count,
        created_at=doc.created_at,
    )


@router.delete(
    "/knowledge-bases/{kb_id}/documents/{doc_id}",
    summary="Delete document",
    description="Removes document metadata, file storage, and vector index embeddings.",
)
async def delete_document_external(
    kb_id: Annotated[uuid.UUID, Path(..., description="Target Knowledge Base ID")],
    doc_id: Annotated[uuid.UUID, Path(..., description="Document ID")],
    principal: Annotated[
        ApiKeyPrincipal,
        Depends(require_api_key_scope(ApiKeyScope.DOCUMENTS_WRITE)),
    ],
    kb: Annotated[KnowledgeBase, Depends(verify_external_kb_access)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, Any]:
    service = DocumentService(db)
    await service.delete_document(
        organization_id=principal.organization_id,
        knowledge_base_id=kb.id,
        document_id=doc_id,
    )
    return {"deleted": True, "id": str(doc_id)}
