"""
Document Schemas
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DocumentBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    knowledge_base_id: uuid.UUID
    created_by_user_id: uuid.UUID | None = None
    title: str
    filename: str
    file_size_bytes: int
    file_type: str
    file_hash: str
    status: str
    error_message: str | None = None
    chunk_count: int = 0
    token_count: int = 0
    doc_metadata: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class DocumentChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    document_id: uuid.UUID
    chunk_index: int
    content: str
    token_count: int
    page_number: int | None = None
    section_heading: str | None = None
    created_at: datetime


class DocumentUploadResponse(BaseModel):
    document: DocumentResponse
    message: str


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int
    page: int
    page_size: int
