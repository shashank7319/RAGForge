"""
Evaluation & Analytics Pydantic Schemas
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EvaluationRunTriggerRequest(BaseModel):
    """Payload to trigger an automated or custom evaluation run on a knowledge base."""

    name: str | None = Field(
        default=None, description="Optional custom name for this evaluation run"
    )
    dataset_name: str = Field(
        default="Standard RAGForge Benchmark",
        description="Dataset name (standard benchmark or custom dataset)",
    )
    strategy: str = Field(
        default="adaptive",
        description="Retrieval strategy to evaluate: 'adaptive', 'hybrid', 'semantic', or 'bm25'",
    )
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Number of passages to retrieve for answer synthesis",
    )
    custom_samples: list[dict[str, Any]] | None = Field(
        default=None,
        description="Optional list of custom labeled sample dictionaries to evaluate against",
    )


class EvaluationItemResultResponse(BaseModel):
    """Granular evaluation metrics for a single query sample."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    sample_id: str
    query: str
    query_intent: str
    routing_strategy: str
    expected_chunk_ids: list[str] | None = None
    retrieved_chunk_ids: list[str] | None = None
    citations: list[dict[str, Any]] | None = None
    answer: str
    reference_answer: str | None = None
    recall: float
    precision: float
    reciprocal_rank: float
    faithfulness: float
    citation_accuracy: float
    retrieval_latency_ms: float
    generation_latency_ms: float
    total_latency_ms: float
    token_count: int
    is_faithful: bool
    unsupported_claims: list[str] | None = None
    citation_errors: list[str] | None = None
    error: str | None = None


class EvaluationRunResponse(BaseModel):
    """Summary of an evaluation benchmark run."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    knowledge_base_id: uuid.UUID
    name: str
    dataset_name: str
    strategy: str
    total_queries: int
    recall_at_k: float
    precision_at_k: float
    mrr: float
    faithfulness_score: float
    citation_accuracy_score: float
    avg_retrieval_latency_ms: float
    avg_generation_latency_ms: float
    avg_total_latency_ms: float
    intent_breakdown: dict[str, Any] | None = None
    status: str
    error_message: str | None = None
    created_at: datetime


class EvaluationRunDetailResponse(EvaluationRunResponse):
    """Comprehensive evaluation run details including item-by-item breakdown."""

    item_results: list[EvaluationItemResultResponse] = []


class EvaluationRunListResponse(BaseModel):
    """Paginated list of evaluation runs for an organization."""

    items: list[EvaluationRunResponse]
    total: int


class AnalyticsOverviewResponse(BaseModel):
    """Real recorded telemetry and quality overview for the analytics dashboard."""

    total_queries: int = Field(description="Total recorded queries across chat and API keys")
    total_tokens: int = Field(description="Total token consumption recorded")
    avg_latency_ms: float = Field(description="Average end-to-end latency in milliseconds")
    avg_retrieval_latency_ms: float = Field(
        description="Average retrieval duration in milliseconds"
    )
    avg_generation_latency_ms: float = Field(
        description="Average LLM generation latency in milliseconds"
    )
    faithfulness_score: float = Field(
        description="Overall benchmark faithfulness percentage (0-100%)"
    )
    routing_accuracy: float = Field(
        description="Deterministic query routing classification accuracy"
    )
    strategy_distribution: dict[str, int] = Field(
        default_factory=dict,
        description="Counts of queries executed per retrieval strategy",
    )
    intent_distribution: dict[str, int] = Field(
        default_factory=dict,
        description="Counts of evaluated queries per intent class",
    )
    recent_evaluation_runs: list[EvaluationRunResponse] = Field(
        default_factory=list,
        description="Recent completed evaluation runs",
    )
