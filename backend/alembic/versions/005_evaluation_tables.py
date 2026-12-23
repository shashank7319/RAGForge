"""Evaluation runs and results schema

Revision ID: 005_evaluation_tables
Revises: 004_api_keys_and_usage
Create Date: 2026-11-16 01:05:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "005_evaluation_tables"
down_revision: str | None = "004_api_keys_and_usage"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Create evaluation_run table
    op.create_table(
        "evaluation_run",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("knowledge_base_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "dataset_name",
            sa.String(length=255),
            nullable=False,
            server_default="Standard Benchmark",
        ),
        sa.Column("strategy", sa.String(length=50), nullable=False, server_default="adaptive"),
        sa.Column("total_queries", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("recall_at_k", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("precision_at_k", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("mrr", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("faithfulness_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("citation_accuracy_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("avg_retrieval_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("avg_generation_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("avg_total_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("intent_breakdown", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="completed"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["organization_id"], ["organization.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["knowledge_base_id"], ["knowledge_base.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_evaluation_run_organization_id",
        "evaluation_run",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_evaluation_run_knowledge_base_id",
        "evaluation_run",
        ["knowledge_base_id"],
        unique=False,
    )
    op.create_index(
        "ix_evaluation_run_status",
        "evaluation_run",
        ["status"],
        unique=False,
    )

    # 2. Create evaluation_item_result table
    op.create_table(
        "evaluation_item_result",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("evaluation_run_id", sa.Uuid(), nullable=False),
        sa.Column("sample_id", sa.String(length=100), nullable=False),
        sa.Column("query", sa.Text(), nullable=False),
        sa.Column("query_intent", sa.String(length=50), nullable=False, server_default="general"),
        sa.Column("routing_strategy", sa.String(length=50), nullable=False),
        sa.Column("expected_chunk_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("retrieved_chunk_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("citations", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("answer", sa.Text(), nullable=False, server_default=""),
        sa.Column("reference_answer", sa.Text(), nullable=True),
        sa.Column("recall", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("precision", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("reciprocal_rank", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("faithfulness", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("citation_accuracy", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("retrieval_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("generation_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("total_latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("token_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_faithful", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("unsupported_claims", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("citation_errors", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["evaluation_run_id"], ["evaluation_run.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_evaluation_item_result_evaluation_run_id",
        "evaluation_item_result",
        ["evaluation_run_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("evaluation_item_result")
    op.drop_table("evaluation_run")
