"""
Chat and RAG Query Pydantic Schemas
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CitationResponse(BaseModel):
    """Citation coordinates returned alongside answers."""

    model_config = ConfigDict(from_attributes=True)

    source_id: int = Field(default=1, description="1-indexed source number in context")
    document_id: str = Field(description="UUID string of original document")
    filename: str = Field(description="Original filename")
    document_title: str = Field(description="Document title")
    page_number: int | None = Field(default=None, description="Page number if available")
    section_heading: str | None = Field(default=None, description="Section heading if available")
    snippet: str = Field(default="", description="Relevant passage snippet")
    score: float = Field(default=0.0, description="Relevance score")


class ChatMessageResponse(BaseModel):
    """Message item inside a conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    citations: list[CitationResponse] | None = None
    token_count: int = 0
    latency_ms: float | None = None
    created_at: datetime


class ChatQueryRequest(BaseModel):
    """User question submission for RAG processing."""

    message: str = Field(..., min_length=1, max_length=4000, description="User question")
    conversation_id: uuid.UUID | None = Field(
        default=None, description="Existing conversation ID to continue session"
    )
    strategy: str = Field(
        default="hybrid", description="Retrieval strategy: hybrid, semantic, bm25"
    )
    top_k: int = Field(default=5, ge=1, le=20, description="Number of passages to retrieve")
    document_ids: list[uuid.UUID] | None = Field(
        default=None, description="Optional metadata filter to limit search to specific documents"
    )


class ChatQueryResponse(BaseModel):
    """Grounded answer response with citations and session ID."""

    conversation_id: uuid.UUID
    message: ChatMessageResponse
    citations: list[CitationResponse]
    strategy_used: str
    latency_ms: float
    retrieval_latency_ms: float | None = Field(
        default=None, description="Time taken for vector/keyword retrieval in milliseconds"
    )
    generation_latency_ms: float | None = Field(
        default=None, description="Time taken for LLM generation in milliseconds"
    )
    has_sufficient_evidence: bool
    routing_decision: dict[str, Any] | None = Field(
        default=None, description="Adaptive routing rationale and detected parameters"
    )


class ConversationResponse(BaseModel):
    """Conversation session detail."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    knowledge_base_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageResponse] = []


class ConversationListResponse(BaseModel):
    """List of conversations in a knowledge base."""

    items: list[ConversationResponse]
    total: int
