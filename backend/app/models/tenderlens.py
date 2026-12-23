"""
TenderLens Database Models

Persists government tenders, corrigenda, extracted criteria/requirements,
company evidence documents, requirement evaluations/matches, and bid-readiness reports.
"""

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.models.base import BaseModel

if TYPE_CHECKING:
    pass


class Tender(BaseModel):
    """
    Core government tender project entity.
    Scoped strictly to an organization with multi-tenant isolation.
    """

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user.id", ondelete="SET NULL"),
        nullable=True,
    )
    knowledge_base_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_base.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tender_document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    reference_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )
    issuing_authority: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(
        String(100),
        default="general",
        nullable=False,
    )
    submission_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    estimated_value: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    currency: Mapped[str] = mapped_column(
        String(10),
        default="INR",
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        default="draft",
        nullable=False,
        index=True,
    )
    summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )

    # Relationships
    corrigenda: Mapped[list["TenderCorrigendum"]] = relationship(
        "TenderCorrigendum",
        back_populates="tender",
        cascade="all, delete-orphan",
        order_by="TenderCorrigendum.created_at",
    )
    requirements: Mapped[list["TenderRequirement"]] = relationship(
        "TenderRequirement",
        back_populates="tender",
        cascade="all, delete-orphan",
        order_by="TenderRequirement.created_at",
    )
    evidence_documents: Mapped[list["TenderEvidence"]] = relationship(
        "TenderEvidence",
        back_populates="tender",
        cascade="all, delete-orphan",
        order_by="TenderEvidence.created_at",
    )
    matches: Mapped[list["RequirementMatch"]] = relationship(
        "RequirementMatch",
        back_populates="tender",
        cascade="all, delete-orphan",
    )
    reports: Mapped[list["BidReadinessReport"]] = relationship(
        "BidReadinessReport",
        back_populates="tender",
        cascade="all, delete-orphan",
        order_by="BidReadinessReport.created_at.desc()",
    )


class TenderCorrigendum(BaseModel):
    """
    Tender addendum or corrigendum document modifying original clauses.
    """

    tender_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tender.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document.id", ondelete="SET NULL"),
        nullable=True,
    )
    corrigendum_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    issue_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    summary_of_changes: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    changes_json: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )

    # Relationship
    tender: Mapped["Tender"] = relationship("Tender", back_populates="corrigenda")


class TenderRequirement(BaseModel):
    """
    Extracted structured requirement or eligibility clause from a tender document.
    """

    tender_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tender.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    corrigendum_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tender_corrigendum.id", ondelete="SET NULL"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )  # eligibility, technical, financial, experience, compliance
    clause_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    mandatory: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    required_value: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )
    unit: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
    )
    comparison_operator: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
    )  # gte, lte, eq, contains, exists
    source_page: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )
    source_section: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    source_clause_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    confidence_score: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False,
    )
    uncertainty_notes: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    is_modified_by_corrigendum: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    original_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Relationship
    tender: Mapped["Tender"] = relationship("Tender", back_populates="requirements")
    matches: Mapped[list["RequirementMatch"]] = relationship(
        "RequirementMatch",
        back_populates="requirement",
        cascade="all, delete-orphan",
    )


class TenderEvidence(BaseModel):
    """
    Catalog of uploaded company evidence documents (financial statements,
    completion certificates, ISO credentials, etc.).
    """

    tender_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tender.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    evidence_type: Mapped[str] = mapped_column(
        String(50),
        default="general",
        nullable=False,
    )  # financial_statement, experience_certificate, certification, compliance_undertaking, general
    extracted_entities: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    # Relationships
    tender: Mapped["Tender"] = relationship("Tender", back_populates="evidence_documents")
    matches: Mapped[list["RequirementMatch"]] = relationship(
        "RequirementMatch",
        back_populates="evidence",
    )


class RequirementMatch(BaseModel):
    """
    Evaluation result comparing a specific tender requirement against
    company-provided evidence documents.
    """

    tender_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tender.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requirement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tender_requirement.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tender_evidence.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True,
    )  # supported, unsupported, conflicting, requires_human_review
    confidence_score: Mapped[float] = mapped_column(
        Float,
        default=1.0,
        nullable=False,
    )
    match_method: Mapped[str] = mapped_column(
        String(30),
        default="deterministic",
        nullable=False,
    )  # deterministic, semantic_rag, hybrid
    matched_text: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    source_citation: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    evaluation_reasoning: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    gap_severity: Mapped[str] = mapped_column(
        String(20),
        default="none",
        nullable=False,
    )  # none, critical, moderate, advisory
    missing_evidence_description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    human_review_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Relationships
    tender: Mapped["Tender"] = relationship("Tender", back_populates="matches")
    requirement: Mapped["TenderRequirement"] = relationship(
        "TenderRequirement",
        back_populates="matches",
    )
    evidence: Mapped["TenderEvidence | None"] = relationship(
        "TenderEvidence",
        back_populates="matches",
    )


class BidReadinessReport(BaseModel):
    """
    Comprehensive preliminary bid-readiness report generated for a tender.
    Contains overall compliance readiness, critical gaps, corrigenda impact,
    unresolved questions, citations, and non-negotiable legal disclaimers.
    """

    tender_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("tender.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    overall_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    total_requirements: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    supported_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    unsupported_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    conflicting_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    requires_human_review_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    critical_gaps: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        default=list,
        nullable=False,
    )
    corrigenda_impact_summary: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        default=list,
        nullable=False,
    )
    unresolved_questions: Mapped[list[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        default=list,
        nullable=False,
    )
    disclaimer: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    # Relationship
    tender: Mapped["Tender"] = relationship("Tender", back_populates="reports")
