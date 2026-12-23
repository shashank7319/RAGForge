"""
Pydantic Schemas for External API Keys and Public RAG-as-a-Service Endpoints
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.chat import CitationResponse


# Standard API Key Scopes
class ApiKeyScope:
    RAG_QUERY = "rag:query"
    DOCUMENTS_READ = "documents:read"
    DOCUMENTS_WRITE = "documents:write"
    KB_READ = "kb:read"

    ALL_SCOPES = [RAG_QUERY, DOCUMENTS_READ, DOCUMENTS_WRITE, KB_READ]


# ==========================================
# Organization API Key Management Schemas
# ==========================================


class ApiKeyCreateRequest(BaseModel):
    """Payload to issue a new organization API key."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Descriptive name for the API key",
    )
    scopes: list[str] = Field(
        default_factory=lambda: [ApiKeyScope.RAG_QUERY, ApiKeyScope.DOCUMENTS_READ],
        description="Allowed permission scopes for this API key",
    )
    allowed_knowledge_base_ids: list[uuid.UUID] | None = Field(
        default=None,
        description="Optional specific KB UUIDs. Null means all KBs in the organization.",
    )
    rate_limit_rpm: int = Field(
        default=60,
        ge=1,
        le=1000,
        description="Maximum requests per minute allowed",
    )
    rate_limit_rpd: int = Field(
        default=10000,
        ge=1,
        le=1000000,
        description="Maximum requests per day allowed",
    )
    expires_in_days: int | None = Field(
        default=None,
        ge=1,
        le=365,
        description="Days until key expiration. Null means the key never expires.",
    )


class ApiKeyResponse(BaseModel):
    """Public representation of an API key without sensitive raw secrets."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    prefix: str
    scopes: list[str]
    allowed_knowledge_base_ids: list[str] | None
    rate_limit_rpm: int
    rate_limit_rpd: int
    expires_at: datetime | None
    revoked: bool
    revoked_at: datetime | None
    last_used_at: datetime | None
    total_requests: int
    created_at: datetime


class ApiKeyCreatedResponse(ApiKeyResponse):
    """
    Returned ONLY once upon API key creation.
    Contains the full plaintext secret string.
    """

    raw_key: str = Field(
        ...,
        description="Plaintext secret. Save this immediately; it cannot be retrieved again.",
    )


class ApiKeyRotateResponse(BaseModel):
    """Response after rotating an API key secret."""

    id: uuid.UUID
    prefix: str
    raw_key: str
    message: str = "API key rotated successfully. Previous key secret is now invalid."


class ApiKeyUsageItem(BaseModel):
    """Individual audit log record of an API key request."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    api_key_id: uuid.UUID
    knowledge_base_id: uuid.UUID | None
    endpoint: str
    method: str
    status_code: int
    latency_ms: float
    tokens_used: int
    error_code: str | None
    created_at: datetime


class ApiKeyUsageStatsResponse(BaseModel):
    """Aggregated usage metrics for an API key."""

    api_key_id: uuid.UUID
    total_requests: int
    successful_requests: int
    failed_requests: int
    average_latency_ms: float
    recent_usages: list[ApiKeyUsageItem]


# ==========================================
# External Public RAG-as-a-Service Schemas
# ==========================================


class ExternalQueryRequest(BaseModel):
    """Payload for external programmatic RAG queries."""

    message: str = Field(..., min_length=1, max_length=4000, description="The user query or prompt")
    conversation_id: uuid.UUID | None = Field(
        default=None,
        description="Optional session ID for conversational follow-ups",
    )
    strategy: str = Field(
        default="adaptive",
        description="Retrieval strategy: 'adaptive', 'hybrid', 'semantic', or 'bm25'",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of passages to retrieve for answer synthesis",
    )


class ExternalQueryResponse(BaseModel):
    """Programmatic response for external company integrations."""

    answer: str
    conversation_id: uuid.UUID | None
    has_sufficient_evidence: bool
    latency_ms: float
    retrieval_latency_ms: float | None = None
    generation_latency_ms: float | None = None
    citations: list[CitationResponse] = Field(default_factory=list)
    routing_decision: dict[str, Any] | None = None
    strategy: str


class ExternalKnowledgeBaseItem(BaseModel):
    """Representation of an accessible knowledge base for external API keys."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime


class ExternalDocumentItem(BaseModel):
    """Representation of a document accessible via external API keys."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    filename: str
    file_type: str
    file_size_bytes: int
    status: str
    chunk_count: int
    created_at: datetime
