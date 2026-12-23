"""
Evaluation & Analytics Service Layer

Coordinates evaluation benchmark runs, metric persistence, and telemetry analytics aggregation.
Enforces multi-tenant authorization server-side.
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models.evaluation import EvaluationRun
from app.rag.engine import RAGEngine, get_engine
from app.rag.evaluation.dataset import STANDARD_EVALUATION_DATASET, EvaluationSample
from app.rag.evaluation.evaluator import EvaluationReport, RAGEvaluator
from app.repositories.evaluation import EvaluationRepository
from app.repositories.knowledge_base import KnowledgeBaseRepository
from app.schemas.evaluation import (
    AnalyticsOverviewResponse,
    EvaluationItemResultResponse,
    EvaluationRunDetailResponse,
    EvaluationRunListResponse,
    EvaluationRunResponse,
    EvaluationRunTriggerRequest,
)

logger = get_logger(__name__)


class EvaluationService:
    """Service orchestrating evaluation runs and analytics reporting."""

    def __init__(self, db: AsyncSession, engine: RAGEngine | None = None):
        self.db = db
        self.eval_repo = EvaluationRepository(db)
        self.kb_repo = KnowledgeBaseRepository(db)
        self.engine = engine or get_engine()
        self.evaluator = RAGEvaluator(engine=self.engine)

    async def execute_evaluation_run(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        request: EvaluationRunTriggerRequest,
        user_id: uuid.UUID | None = None,
    ) -> EvaluationRunDetailResponse:
        """
        Executes an evaluation benchmark on a knowledge base and persists all results.
        """
        # 1. Enforce KB belongs to organization
        kb = await self.kb_repo.get_by_id_scoped(knowledge_base_id, organization_id)
        if not kb:
            raise NotFoundError("KnowledgeBase", str(knowledge_base_id))

        # 2. Parse sample queries (either custom or standard benchmark)
        samples: list[EvaluationSample] = []
        if request.custom_samples:
            for idx, s in enumerate(request.custom_samples, start=1):
                samples.append(
                    EvaluationSample(
                        id=s.get("id", f"custom-{idx}"),
                        query=s["query"],
                        expected_chunk_ids=s.get("expected_chunk_ids", []),
                        expected_evidence_keywords=s.get("expected_evidence_keywords", []),
                        reference_answer=s.get("reference_answer", ""),
                        query_intent=s.get("query_intent", "general"),
                        is_unanswerable=s.get("is_unanswerable", False),
                        document_title=s.get("document_title", ""),
                    )
                )
        else:
            samples = STANDARD_EVALUATION_DATASET

        run_name = request.name or f"{request.dataset_name} ({request.strategy.upper()})"

        # 3. Execute evaluation
        logger.info(
            "Starting evaluation run",
            extra={
                "org_id": str(organization_id),
                "kb_id": str(knowledge_base_id),
                "strategy": request.strategy,
                "samples_count": len(samples),
            },
        )

        report: EvaluationReport = await self.evaluator.run_evaluation(
            samples=samples,
            organization_id=str(organization_id),
            knowledge_base_id=str(knowledge_base_id),
            strategy=request.strategy,
            dataset_name=request.dataset_name,
            top_k=request.top_k,
        )

        # 4. Persist run record
        run = await self.eval_repo.create_run(
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            name=run_name,
            dataset_name=report.dataset_name,
            strategy=report.strategy_evaluated,
            total_queries=report.total_samples,
            recall_at_k=report.mean_recall_at_5,
            precision_at_k=report.mean_precision_at_5,
            mrr=report.mean_mrr,
            faithfulness_score=report.mean_faithfulness,
            citation_accuracy_score=report.mean_citation_accuracy,
            avg_retrieval_latency_ms=report.avg_retrieval_latency_ms,
            avg_generation_latency_ms=report.avg_generation_latency_ms,
            avg_total_latency_ms=report.avg_total_latency_ms,
            intent_breakdown=report.intent_breakdown,
            status="completed",
            created_by_user_id=user_id,
        )

        # 5. Persist item-level results
        items_payload: list[dict[str, Any]] = [s.to_dict() for s in report.sample_results]
        await self.eval_repo.add_item_results_batch(run.id, items_payload)
        await self.db.commit()

        # 6. Fetch full record with loaded items
        full_run = await self.eval_repo.get_run_detail(run.id, organization_id)
        if not full_run:
            raise NotFoundError("EvaluationRun", str(run.id))

        return EvaluationRunDetailResponse(
            id=full_run.id,
            organization_id=full_run.organization_id,
            knowledge_base_id=full_run.knowledge_base_id,
            name=full_run.name,
            dataset_name=full_run.dataset_name,
            strategy=full_run.strategy,
            total_queries=full_run.total_queries,
            recall_at_k=full_run.recall_at_k,
            precision_at_k=full_run.precision_at_k,
            mrr=full_run.mrr,
            faithfulness_score=full_run.faithfulness_score,
            citation_accuracy_score=full_run.citation_accuracy_score,
            avg_retrieval_latency_ms=full_run.avg_retrieval_latency_ms,
            avg_generation_latency_ms=full_run.avg_generation_latency_ms,
            avg_total_latency_ms=full_run.avg_total_latency_ms,
            intent_breakdown=full_run.intent_breakdown,
            status=full_run.status,
            error_message=full_run.error_message,
            created_at=full_run.created_at,
            item_results=[
                EvaluationItemResultResponse(
                    id=it.id,
                    sample_id=it.sample_id,
                    query=it.query,
                    query_intent=it.query_intent,
                    routing_strategy=it.routing_strategy,
                    expected_chunk_ids=it.expected_chunk_ids,
                    retrieved_chunk_ids=it.retrieved_chunk_ids,
                    citations=it.citations,
                    answer=it.answer,
                    reference_answer=it.reference_answer,
                    recall=it.recall,
                    precision=it.precision,
                    reciprocal_rank=it.reciprocal_rank,
                    faithfulness=it.faithfulness,
                    citation_accuracy=it.citation_accuracy,
                    retrieval_latency_ms=it.retrieval_latency_ms,
                    generation_latency_ms=it.generation_latency_ms,
                    total_latency_ms=it.total_latency_ms,
                    token_count=it.token_count,
                    is_faithful=it.is_faithful,
                    unsupported_claims=it.unsupported_claims,
                    citation_errors=it.citation_errors,
                    error=it.error,
                )
                for it in full_run.item_results
            ],
        )

    async def list_runs(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID | None = None,
        skip: int = 0,
        limit: int = 50,
    ) -> EvaluationRunListResponse:
        """List evaluation runs with optional KB filter."""
        items, total = await self.eval_repo.list_runs_scoped(
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            skip=skip,
            limit=limit,
        )

        return EvaluationRunListResponse(
            items=[
                EvaluationRunResponse(
                    id=r.id,
                    organization_id=r.organization_id,
                    knowledge_base_id=r.knowledge_base_id,
                    name=r.name,
                    dataset_name=r.dataset_name,
                    strategy=r.strategy,
                    total_queries=r.total_queries,
                    recall_at_k=r.recall_at_k,
                    precision_at_k=r.precision_at_k,
                    mrr=r.mrr,
                    faithfulness_score=r.faithfulness_score,
                    citation_accuracy_score=r.citation_accuracy_score,
                    avg_retrieval_latency_ms=r.avg_retrieval_latency_ms,
                    avg_generation_latency_ms=r.avg_generation_latency_ms,
                    avg_total_latency_ms=r.avg_total_latency_ms,
                    intent_breakdown=r.intent_breakdown,
                    status=r.status,
                    error_message=r.error_message,
                    created_at=r.created_at,
                )
                for r in items
            ],
            total=total,
        )

    async def get_run_detail(
        self,
        organization_id: uuid.UUID,
        run_id: uuid.UUID,
    ) -> EvaluationRunDetailResponse:
        """Retrieve evaluation run detail and query breakdown."""
        run: EvaluationRun | None = await self.eval_repo.get_run_detail(run_id, organization_id)
        if not run:
            raise NotFoundError("EvaluationRun", str(run_id))

        return EvaluationRunDetailResponse(
            id=run.id,
            organization_id=run.organization_id,
            knowledge_base_id=run.knowledge_base_id,
            name=run.name,
            dataset_name=run.dataset_name,
            strategy=run.strategy,
            total_queries=run.total_queries,
            recall_at_k=run.recall_at_k,
            precision_at_k=run.precision_at_k,
            mrr=run.mrr,
            faithfulness_score=run.faithfulness_score,
            citation_accuracy_score=run.citation_accuracy_score,
            avg_retrieval_latency_ms=run.avg_retrieval_latency_ms,
            avg_generation_latency_ms=run.avg_generation_latency_ms,
            avg_total_latency_ms=run.avg_total_latency_ms,
            intent_breakdown=run.intent_breakdown,
            status=run.status,
            error_message=run.error_message,
            created_at=run.created_at,
            item_results=[
                EvaluationItemResultResponse(
                    id=it.id,
                    sample_id=it.sample_id,
                    query=it.query,
                    query_intent=it.query_intent,
                    routing_strategy=it.routing_strategy,
                    expected_chunk_ids=it.expected_chunk_ids,
                    retrieved_chunk_ids=it.retrieved_chunk_ids,
                    citations=it.citations,
                    answer=it.answer,
                    reference_answer=it.reference_answer,
                    recall=it.recall,
                    precision=it.precision,
                    reciprocal_rank=it.reciprocal_rank,
                    faithfulness=it.faithfulness,
                    citation_accuracy=it.citation_accuracy,
                    retrieval_latency_ms=it.retrieval_latency_ms,
                    generation_latency_ms=it.generation_latency_ms,
                    total_latency_ms=it.total_latency_ms,
                    token_count=it.token_count,
                    is_faithful=it.is_faithful,
                    unsupported_claims=it.unsupported_claims,
                    citation_errors=it.citation_errors,
                    error=it.error,
                )
                for it in run.item_results
            ],
        )

    async def get_analytics_overview(
        self,
        organization_id: uuid.UUID,
    ) -> AnalyticsOverviewResponse:
        """Fetch actual aggregate telemetry data for the analytics dashboard."""
        data = await self.eval_repo.get_organization_telemetry(organization_id)

        recent_responses = [
            EvaluationRunResponse(
                id=r.id,
                organization_id=r.organization_id,
                knowledge_base_id=r.knowledge_base_id,
                name=r.name,
                dataset_name=r.dataset_name,
                strategy=r.strategy,
                total_queries=r.total_queries,
                recall_at_k=r.recall_at_k,
                precision_at_k=r.precision_at_k,
                mrr=r.mrr,
                faithfulness_score=r.faithfulness_score,
                citation_accuracy_score=r.citation_accuracy_score,
                avg_retrieval_latency_ms=r.avg_retrieval_latency_ms,
                avg_generation_latency_ms=r.avg_generation_latency_ms,
                avg_total_latency_ms=r.avg_total_latency_ms,
                intent_breakdown=r.intent_breakdown,
                status=r.status,
                error_message=r.error_message,
                created_at=r.created_at,
            )
            for r in data["recent_runs"]
        ]

        return AnalyticsOverviewResponse(
            total_queries=data["total_queries"],
            total_tokens=data["total_tokens"],
            avg_latency_ms=data["avg_latency_ms"],
            avg_retrieval_latency_ms=data["avg_retrieval_latency_ms"],
            avg_generation_latency_ms=data["avg_generation_latency_ms"],
            faithfulness_score=data["faithfulness_score"],
            routing_accuracy=data["routing_accuracy"],
            strategy_distribution=data["strategy_distribution"],
            intent_distribution=data["intent_distribution"],
            recent_evaluation_runs=recent_responses,
        )
