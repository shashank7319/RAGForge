"""
TenderLens Pydantic Schemas

Defines request and response data models for government tenders, corrigenda,
requirements extraction, evidence matching, and bid-readiness reporting.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# ---------------------------------------------------------------------------
# Tender Schemas
# ---------------------------------------------------------------------------


class TenderCreateRequest(BaseModel):
    """Payload to create a new tender project."""

    title: str = Field(..., min_length=2, max_length=255)
    reference_number: str = Field(..., min_length=2, max_length=100)
    issuing_authority: str = Field(..., min_length=2, max_length=255)
    category: str = Field(default="general", max_length=100)
    knowledge_base_id: uuid.UUID | None = None
    tender_document_id: uuid.UUID | None = None
    submission_deadline: datetime | None = None
    estimated_value: float | None = None
    currency: str = Field(default="INR", max_length=10)
    summary: str | None = None
    metadata_json: dict[str, Any] | None = None


class TenderUpdateRequest(BaseModel):
    """Payload to update tender details."""

    title: str | None = Field(None, min_length=2, max_length=255)
    issuing_authority: str | None = Field(None, min_length=2, max_length=255)
    category: str | None = Field(None, max_length=100)
    submission_deadline: datetime | None = None
    estimated_value: float | None = None
    currency: str | None = None
    status: str | None = None
    summary: str | None = None
    metadata_json: dict[str, Any] | None = None


class TenderRequirementResponse(BaseModel):
    """Extracted tender requirement item."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tender_id: uuid.UUID
    corrigendum_id: uuid.UUID | None = None
    category: str
    clause_number: str
    title: str
    description: str
    mandatory: bool
    required_value: float | None = None
    unit: str | None = None
    comparison_operator: str | None = None
    source_page: int | None = None
    source_section: str | None = None
    source_clause_text: str | None = None
    confidence_score: float
    uncertainty_notes: str | None = None
    is_modified_by_corrigendum: bool
    original_text: str | None = None
    created_at: datetime


class TenderCorrigendumResponse(BaseModel):
    """Tender corrigendum / addendum."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tender_id: uuid.UUID
    document_id: uuid.UUID | None = None
    corrigendum_number: str
    issue_date: datetime | None = None
    summary_of_changes: str
    changes_json: list[dict[str, Any]] | None = None
    created_at: datetime


class TenderEvidenceResponse(BaseModel):
    """Registered company evidence document."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tender_id: uuid.UUID
    organization_id: uuid.UUID
    document_id: uuid.UUID
    title: str
    evidence_type: str
    extracted_entities: dict[str, Any] | None = None
    verified: bool
    created_at: datetime


class RequirementMatchResponse(BaseModel):
    """Requirement vs Evidence match finding."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tender_id: uuid.UUID
    requirement_id: uuid.UUID
    evidence_id: uuid.UUID | None = None
    status: str  # supported, unsupported, conflicting, requires_human_review
    confidence_score: float
    match_method: str  # deterministic, semantic_rag, hybrid
    matched_text: str | None = None
    source_citation: dict[str, Any] | None = None
    evaluation_reasoning: str
    gap_severity: str  # none, critical, moderate, advisory
    missing_evidence_description: str | None = None
    human_review_reason: str | None = None
    created_at: datetime


class BidReadinessReportResponse(BaseModel):
    """Preliminary bid-readiness report."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tender_id: uuid.UUID
    overall_score: float
    total_requirements: int
    supported_count: int
    unsupported_count: int
    conflicting_count: int
    requires_human_review_count: int
    critical_gaps: list[dict[str, Any]]
    corrigenda_impact_summary: list[dict[str, Any]]
    unresolved_questions: list[str]
    disclaimer: str
    generated_at: datetime


class TenderResponse(BaseModel):
    """Summary representation of a tender project."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    created_by_user_id: uuid.UUID | None = None
    knowledge_base_id: uuid.UUID
    tender_document_id: uuid.UUID | None = None
    title: str
    reference_number: str
    issuing_authority: str
    category: str
    submission_deadline: datetime | None = None
    estimated_value: float | None = None
    currency: str
    status: str
    summary: str | None = None
    metadata_json: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class TenderDetailResponse(TenderResponse):
    """Full detail of a tender including requirements, corrigenda, and evidence."""

    requirements: list[TenderRequirementResponse] = []
    corrigenda: list[TenderCorrigendumResponse] = []
    evidence_documents: list[TenderEvidenceResponse] = []
    latest_report: BidReadinessReportResponse | None = None


class TenderListResponse(BaseModel):
    """Paginated list of tenders."""

    items: list[TenderResponse]
    total: int


# ---------------------------------------------------------------------------
# Action Requests
# ---------------------------------------------------------------------------


class TenderCorrigendumCreateRequest(BaseModel):
    """Upload and record a new corrigendum."""

    corrigendum_number: str = Field(..., min_length=2, max_length=100)
    summary_of_changes: str = Field(..., min_length=5)
    document_id: uuid.UUID | None = None
    issue_date: datetime | None = None
    changes_json: list[dict[str, Any]] | None = None


class TenderEvidenceCreateRequest(BaseModel):
    """Register a company document as evidence for a tender."""

    document_id: uuid.UUID
    title: str = Field(..., min_length=2, max_length=255)
    evidence_type: str = Field(default="general", max_length=50)
    extracted_entities: dict[str, Any] | None = None


class TenderEvaluateRequest(BaseModel):
    """Trigger evidence evaluation against extracted requirements."""

    top_k_evidence: int = Field(default=3, ge=1, le=10)
    require_citations: bool = Field(default=True)
