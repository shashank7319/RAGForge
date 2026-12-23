"""Documents and Document Chunks schema

Revision ID: 002_documents_and_ingestion
Revises: 001_initial_schema
Create Date: 2026-11-14 21:00:00

"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "002_documents_and_ingestion"
down_revision: str | None = "001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Add embedding & chunking columns to knowledge_base
    op.add_column(
        "knowledge_base",
        sa.Column(
            "embedding_model",
            sa.String(length=100),
            server_default="BAAI/bge-small-en-v1.5",
            nullable=False,
        ),
    )
    op.add_column(
        "knowledge_base",
        sa.Column("rag_strategy", sa.String(length=50), server_default="hybrid", nullable=False),
    )
    op.add_column(
        "knowledge_base",
        sa.Column("chunk_size", sa.Integer(), server_default="512", nullable=False),
    )
    op.add_column(
        "knowledge_base",
        sa.Column("chunk_overlap", sa.Integer(), server_default="50", nullable=False),
    )

    # 2. Document table
    op.create_table(
        "document",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("knowledge_base_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("file_type", sa.String(length=100), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="pending", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("chunk_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("token_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "doc_metadata",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_base.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organization.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_document_id"), "document", ["id"], unique=False)
    op.create_index(
        op.f("ix_document_organization_id"), "document", ["organization_id"], unique=False
    )
    op.create_index(
        op.f("ix_document_knowledge_base_id"), "document", ["knowledge_base_id"], unique=False
    )
    op.create_index(op.f("ix_document_file_hash"), "document", ["file_hash"], unique=False)
    op.create_index(op.f("ix_document_status"), "document", ["status"], unique=False)

    # 3. DocumentChunk table
    op.create_table(
        "document_chunk",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("knowledge_base_id", sa.Uuid(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("token_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section_heading", sa.String(length=255), nullable=True),
        sa.Column("qdrant_point_id", sa.String(length=64), nullable=True),
        sa.Column(
            "chunk_metadata",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_base.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organization.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_document_chunk_id"), "document_chunk", ["id"], unique=False)
    op.create_index(
        op.f("ix_document_chunk_document_id"), "document_chunk", ["document_id"], unique=False
    )
    op.create_index(
        op.f("ix_document_chunk_organization_id"),
        "document_chunk",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_chunk_knowledge_base_id"),
        "document_chunk",
        ["knowledge_base_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_chunk_qdrant_point_id"),
        "document_chunk",
        ["qdrant_point_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("document_chunk")
    op.drop_table("document")
    op.drop_column("knowledge_base", "chunk_overlap")
    op.drop_column("knowledge_base", "chunk_size")
    op.drop_column("knowledge_base", "rag_strategy")
    op.drop_column("knowledge_base", "embedding_model")
