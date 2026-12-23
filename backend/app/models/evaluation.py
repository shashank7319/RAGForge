"""
Evaluation Database Models

Persists evaluation runs, aggregate benchmark metrics, and item-by-item query evaluation results.
"""

import uuid
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.knowledge_base import KnowledgeBase
    from app.models.organization import Organization
    from app.models.user import User


class EvaluationRun(BaseModel):
    """
    Record of a completed or running evaluation benchmark run.
    Stores aggregate quality metrics, latency breakdowns, and query-intent distribution.
    """

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    knowledge_base_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("knowledge_base.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    dataset_name: Mapped[str] = mapped_column(
        String(255),
        default="Standard Benchmark",
        nullable=False,
    )
    strategy: Mapped[str] = mapped_column(
        String(50),
        default="adaptive",
        nullable=False,
    )
    total_queries: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    recall_at_k: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    precision_at_k: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    mrr: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    faithfulness_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    citation_accuracy_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    avg_retrieval_latency_ms: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    avg_generation_latency_ms: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    avg_total_latency_ms: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    intent_breakdown: Mapped[dict[str, Any] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        default="completed",
        nullable=False,
        index=True,
    )
    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user.id", ondelete="SET NULL"),
        nullable=True,
    )

    # Relationships
    organization: Mapped["Organization"] = relationship(
        "Organization",
        backref="evaluation_runs",
    )
    knowledge_base: Mapped["KnowledgeBase"] = relationship(
        "KnowledgeBase",
        backref="evaluation_runs",
    )
    created_by: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[created_by_user_id],
    )
    item_results: Mapped[list["EvaluationItemResult"]] = relationship(
        "EvaluationItemResult",
        back_populates="evaluation_run",
        cascade="all, delete-orphan",
    )


class EvaluationItemResult(BaseModel):
    """
    Granular evaluation result for a single sample query within an evaluation run.
    """

    evaluation_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("evaluation_run.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sample_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    query: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    query_intent: Mapped[str] = mapped_column(
        String(50),
        default="general",
        nullable=False,
    )
    routing_strategy: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    expected_chunk_ids: Mapped[list[str] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    retrieved_chunk_ids: Mapped[list[str] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    citations: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    answer: Mapped[str] = mapped_column(
        Text,
        default="",
        nullable=False,
    )
    reference_answer: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    recall: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    precision: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    reciprocal_rank: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    faithfulness: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    citation_accuracy: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    retrieval_latency_ms: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    generation_latency_ms: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    total_latency_ms: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    token_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
    )
    is_faithful: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    unsupported_claims: Mapped[list[str] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    citation_errors: Mapped[list[str] | None] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    error: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    # Relationships
    evaluation_run: Mapped["EvaluationRun"] = relationship(
        "EvaluationRun",
        back_populates="item_results",
    )
