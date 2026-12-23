"""TenderLens schema: tenders, corrigenda, requirements, evidence, matches, reports

Revision ID: 006_tenderlens_tables
Revises: 005_evaluation_tables
Create Date: 2026-11-16 09:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "006_tenderlens_tables"
down_revision: str | None = "005_evaluation_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create tender table
    op.create_table(
        "tender",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("knowledge_base_id", sa.Uuid(), nullable=False),
        sa.Column("tender_document_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("reference_number", sa.String(length=100), nullable=False),
        sa.Column("issuing_authority", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False, server_default="general"),
        sa.Column("submission_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_value", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="INR"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="draft"),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organization.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_base.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tender_document_id"], ["document.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_tender_organization_id"), "tender", ["organization_id"], unique=False)
    op.create_index(
        op.f("ix_tender_knowledge_base_id"), "tender", ["knowledge_base_id"], unique=False
    )
    op.create_index(
        op.f("ix_tender_reference_number"), "tender", ["reference_number"], unique=False
    )
    op.create_index(op.f("ix_tender_status"), "tender", ["status"], unique=False)

    # 2. Create tender_corrigendum table
    op.create_table(
        "tender_corrigendum",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tender_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column("corrigendum_number", sa.String(length=100), nullable=False),
        sa.Column("issue_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("summary_of_changes", sa.Text(), nullable=False),
        sa.Column("changes_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tender_id"], ["tender.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_tender_corrigendum_tender_id"), "tender_corrigendum", ["tender_id"], unique=False
    )

    # 3. Create tender_requirement table
    op.create_table(
        "tender_requirement",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tender_id", sa.Uuid(), nullable=False),
        sa.Column("corrigendum_id", sa.Uuid(), nullable=True),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("clause_number", sa.String(length=100), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("mandatory", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("required_value", sa.Float(), nullable=True),
        sa.Column("unit", sa.String(length=50), nullable=True),
        sa.Column("comparison_operator", sa.String(length=20), nullable=True),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.Column("source_section", sa.String(length=255), nullable=True),
        sa.Column("source_clause_text", sa.Text(), nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("uncertainty_notes", sa.Text(), nullable=True),
        sa.Column(
            "is_modified_by_corrigendum", sa.Boolean(), nullable=False, server_default="false"
        ),
        sa.Column("original_text", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tender_id"], ["tender.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["corrigendum_id"], ["tender_corrigendum.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_tender_requirement_tender_id"), "tender_requirement", ["tender_id"], unique=False
    )
    op.create_index(
        op.f("ix_tender_requirement_category"), "tender_requirement", ["category"], unique=False
    )

    # 4. Create tender_evidence table
    op.create_table(
        "tender_evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tender_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("evidence_type", sa.String(length=50), nullable=False, server_default="general"),
        sa.Column("extracted_entities", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tender_id"], ["tender.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organization.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_tender_evidence_tender_id"), "tender_evidence", ["tender_id"], unique=False
    )
    op.create_index(
        op.f("ix_tender_evidence_organization_id"),
        "tender_evidence",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_tender_evidence_document_id"), "tender_evidence", ["document_id"], unique=False
    )

    # 5. Create requirement_match table
    op.create_table(
        "requirement_match",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tender_id", sa.Uuid(), nullable=False),
        sa.Column("requirement_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_id", sa.Uuid(), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column(
            "match_method", sa.String(length=30), nullable=False, server_default="deterministic"
        ),
        sa.Column("matched_text", sa.Text(), nullable=True),
        sa.Column("source_citation", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("evaluation_reasoning", sa.Text(), nullable=False),
        sa.Column("gap_severity", sa.String(length=20), nullable=False, server_default="none"),
        sa.Column("missing_evidence_description", sa.Text(), nullable=True),
        sa.Column("human_review_reason", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tender_id"], ["tender.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requirement_id"], ["tender_requirement.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["evidence_id"], ["tender_evidence.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_requirement_match_tender_id"), "requirement_match", ["tender_id"], unique=False
    )
    op.create_index(
        op.f("ix_requirement_match_requirement_id"),
        "requirement_match",
        ["requirement_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_requirement_match_evidence_id"), "requirement_match", ["evidence_id"], unique=False
    )
    op.create_index(
        op.f("ix_requirement_match_status"), "requirement_match", ["status"], unique=False
    )

    # 6. Create bid_readiness_report table
    op.create_table(
        "bid_readiness_report",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tender_id", sa.Uuid(), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("total_requirements", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("supported_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unsupported_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("conflicting_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("requires_human_review_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("critical_gaps", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "corrigenda_impact_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("unresolved_questions", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("disclaimer", sa.Text(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["tender_id"], ["tender.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_bid_readiness_report_tender_id"),
        "bid_readiness_report",
        ["tender_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("bid_readiness_report")
    op.drop_table("requirement_match")
    op.drop_table("tender_evidence")
    op.drop_table("tender_requirement")
    op.drop_table("tender_corrigendum")
    op.drop_table("tender")
