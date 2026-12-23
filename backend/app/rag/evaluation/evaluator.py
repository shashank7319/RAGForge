"""
RAGForge Evaluation Engine

Orchestrates reproducible evaluation runs, computes multi-metric retrieval & generation scores,
identifies unsupported claims, verifies citations, and benchmarks routing performance.
"""

from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger
from app.rag.engine import RAGEngine, RAGQueryResult, get_engine
from app.rag.evaluation.dataset import STANDARD_EVALUATION_DATASET, EvaluationSample
from app.rag.evaluation.metrics import (
    compute_faithfulness,
    compute_mrr,
    compute_precision_at_k,
    compute_recall_at_k,
    validate_citations,
)

logger = get_logger(__name__)


@dataclass
class SampleEvaluationResult:
    """Evaluation result for an individual benchmark question."""

    sample_id: str
    query: str
    query_intent: str
    routing_strategy: str
    expected_chunk_ids: list[str]
    retrieved_chunk_ids: list[str]
    citations: list[dict[str, Any]]
    answer: str
    reference_answer: str
    recall_at_5: float
    precision_at_5: float
    reciprocal_rank: float
    faithfulness_score: float
    citation_accuracy_score: float
    retrieval_latency_ms: float
    generation_latency_ms: float
    total_latency_ms: float
    token_count: int
    is_faithful: bool
    unsupported_claims: list[str] = field(default_factory=list)
    citation_errors: list[str] = field(default_factory=list)
    has_sufficient_evidence: bool = True
    uncertainty_handled_correctly: bool = True
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_id": self.sample_id,
            "query": self.query,
            "query_intent": self.query_intent,
            "routing_strategy": self.routing_strategy,
            "expected_chunk_ids": self.expected_chunk_ids,
            "retrieved_chunk_ids": self.retrieved_chunk_ids,
            "citations": self.citations,
            "answer": self.answer,
            "reference_answer": self.reference_answer,
            "recall_at_5": self.recall_at_5,
            "precision_at_5": self.precision_at_5,
            "reciprocal_rank": self.reciprocal_rank,
            "faithfulness_score": self.faithfulness_score,
            "citation_accuracy_score": self.citation_accuracy_score,
            "retrieval_latency_ms": self.retrieval_latency_ms,
            "generation_latency_ms": self.generation_latency_ms,
            "total_latency_ms": self.total_latency_ms,
            "token_count": self.token_count,
            "is_faithful": self.is_faithful,
            "unsupported_claims": self.unsupported_claims,
            "citation_errors": self.citation_errors,
            "has_sufficient_evidence": self.has_sufficient_evidence,
            "uncertainty_handled_correctly": self.uncertainty_handled_correctly,
            "error": self.error,
        }


@dataclass
class EvaluationReport:
    """Aggregated evaluation benchmark report across all samples."""

    dataset_name: str
    strategy_evaluated: str
    total_samples: int
    mean_recall_at_5: float
    mean_precision_at_5: float
    mean_mrr: float
    mean_faithfulness: float
    mean_citation_accuracy: float
    avg_retrieval_latency_ms: float
    avg_generation_latency_ms: float
    avg_total_latency_ms: float
    intent_breakdown: dict[str, dict[str, float]]
    sample_results: list[SampleEvaluationResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset_name": self.dataset_name,
            "strategy_evaluated": self.strategy_evaluated,
            "total_samples": self.total_samples,
            "mean_recall_at_5": self.mean_recall_at_5,
            "mean_precision_at_5": self.mean_precision_at_5,
            "mean_mrr": self.mean_mrr,
            "mean_faithfulness": self.mean_faithfulness,
            "mean_citation_accuracy": self.mean_citation_accuracy,
            "avg_retrieval_latency_ms": self.avg_retrieval_latency_ms,
            "avg_generation_latency_ms": self.avg_generation_latency_ms,
            "avg_total_latency_ms": self.avg_total_latency_ms,
            "intent_breakdown": self.intent_breakdown,
            "sample_results": [s.to_dict() for s in self.sample_results],
        }


class RAGEvaluator:
    """
    Evaluates RAG pipeline performance against labeled benchmarks or live knowledge bases.
    """

    def __init__(self, engine: RAGEngine | None = None):
        self.engine = engine or get_engine()

    async def evaluate_sample(
        self,
        sample: EvaluationSample,
        organization_id: str,
        knowledge_base_id: str,
        strategy: str = "adaptive",
        top_k: int = 5,
    ) -> SampleEvaluationResult:
        """Evaluate a single benchmark query sample."""
        try:
            rag_result: RAGQueryResult = await self.engine.query(
                query=sample.query,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                strategy=strategy,
                top_k=top_k,
            )

            # Extract retrieved chunk IDs and citation dictionaries
            citations_dicts = [c.to_dict() for c in rag_result.citations]
            retrieved_chunk_ids = [c.document_id for c in rag_result.citations]
            context_snippets = [c.snippet for c in rag_result.citations if c.snippet]

            # 1. Retrieval Metrics
            recall = compute_recall_at_k(retrieved_chunk_ids, sample.expected_chunk_ids, k=top_k)
            precision = compute_precision_at_k(
                retrieved_chunk_ids, sample.expected_chunk_ids, k=top_k
            )
            mrr = compute_mrr(retrieved_chunk_ids, sample.expected_chunk_ids)

            # 2. Faithfulness & Unsupported Claims
            faithfulness, unsupported = compute_faithfulness(rag_result.answer, context_snippets)

            # 3. Citation Validity
            cit_accuracy, cit_errors = validate_citations(
                answer=rag_result.answer,
                citations=citations_dicts,
                tenant_org_id=organization_id,
                tenant_kb_id=knowledge_base_id,
            )

            # 4. Uncertainty Handling
            uncertainty_ok = True
            if sample.is_unanswerable:
                uncertainty_ok = (not rag_result.has_sufficient_evidence) or (
                    "insufficient" in rag_result.answer.lower()
                )

            return SampleEvaluationResult(
                sample_id=sample.id,
                query=sample.query,
                query_intent=sample.query_intent,
                routing_strategy=rag_result.strategy_used,
                expected_chunk_ids=sample.expected_chunk_ids,
                retrieved_chunk_ids=retrieved_chunk_ids,
                citations=citations_dicts,
                answer=rag_result.answer,
                reference_answer=sample.reference_answer,
                recall_at_5=recall,
                precision_at_5=precision,
                reciprocal_rank=mrr,
                faithfulness_score=faithfulness,
                citation_accuracy_score=cit_accuracy,
                retrieval_latency_ms=rag_result.retrieval_latency_ms,
                generation_latency_ms=rag_result.generation_latency_ms,
                total_latency_ms=rag_result.latency_ms,
                token_count=rag_result.token_count,
                is_faithful=(faithfulness >= 0.70 and len(unsupported) == 0),
                unsupported_claims=unsupported,
                citation_errors=cit_errors,
                has_sufficient_evidence=rag_result.has_sufficient_evidence,
                uncertainty_handled_correctly=uncertainty_ok,
            )

        except Exception as exc:
            logger.error(
                "Error evaluating sample query",
                extra={"sample_id": sample.id, "error": str(exc)},
            )
            return SampleEvaluationResult(
                sample_id=sample.id,
                query=sample.query,
                query_intent=sample.query_intent,
                routing_strategy=strategy,
                expected_chunk_ids=sample.expected_chunk_ids,
                retrieved_chunk_ids=[],
                citations=[],
                answer="",
                reference_answer=sample.reference_answer,
                recall_at_5=0.0,
                precision_at_5=0.0,
                reciprocal_rank=0.0,
                faithfulness_score=0.0,
                citation_accuracy_score=0.0,
                retrieval_latency_ms=0.0,
                generation_latency_ms=0.0,
                total_latency_ms=0.0,
                token_count=0,
                is_faithful=False,
                error=str(exc),
            )

    async def run_evaluation(
        self,
        samples: list[EvaluationSample] | None = None,
        organization_id: str = "org-eval-default",
        knowledge_base_id: str = "kb-eval-default",
        strategy: str = "adaptive",
        dataset_name: str = "Standard RAGForge Benchmark",
        top_k: int = 5,
    ) -> EvaluationReport:
        """
        Executes evaluation across all samples and computes aggregate performance metrics.
        """
        evaluation_samples = samples or STANDARD_EVALUATION_DATASET
        results: list[SampleEvaluationResult] = []

        for sample in evaluation_samples:
            res = await self.evaluate_sample(
                sample=sample,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                strategy=strategy,
                top_k=top_k,
            )
            results.append(res)

        total = len(results)
        if total == 0:
            return EvaluationReport(
                dataset_name=dataset_name,
                strategy_evaluated=strategy,
                total_samples=0,
                mean_recall_at_5=0.0,
                mean_precision_at_5=0.0,
                mean_mrr=0.0,
                mean_faithfulness=0.0,
                mean_citation_accuracy=0.0,
                avg_retrieval_latency_ms=0.0,
                avg_generation_latency_ms=0.0,
                avg_total_latency_ms=0.0,
                intent_breakdown={},
                sample_results=[],
            )

        mean_recall = sum(r.recall_at_5 for r in results) / total
        mean_precision = sum(r.precision_at_5 for r in results) / total
        mean_mrr = sum(r.reciprocal_rank for r in results) / total
        mean_faithfulness = sum(r.faithfulness_score for r in results) / total
        mean_citation_acc = sum(r.citation_accuracy_score for r in results) / total
        avg_retrieval_lat = sum(r.retrieval_latency_ms for r in results) / total
        avg_generation_lat = sum(r.generation_latency_ms for r in results) / total
        avg_total_lat = sum(r.total_latency_ms for r in results) / total

        # Intent Breakdown
        by_intent: dict[str, list[SampleEvaluationResult]] = {}
        for r in results:
            by_intent.setdefault(r.query_intent, []).append(r)

        intent_breakdown: dict[str, dict[str, float]] = {}
        for intent, items in by_intent.items():
            n = len(items)
            intent_breakdown[intent] = {
                "count": float(n),
                "recall_at_5": round(sum(i.recall_at_5 for i in items) / n, 4),
                "precision_at_5": round(sum(i.precision_at_5 for i in items) / n, 4),
                "mrr": round(sum(i.reciprocal_rank for i in items) / n, 4),
                "faithfulness": round(sum(i.faithfulness_score for i in items) / n, 4),
                "avg_latency_ms": round(sum(i.total_latency_ms for i in items) / n, 2),
            }

        return EvaluationReport(
            dataset_name=dataset_name,
            strategy_evaluated=strategy,
            total_samples=total,
            mean_recall_at_5=round(mean_recall, 4),
            mean_precision_at_5=round(mean_precision, 4),
            mean_mrr=round(mean_mrr, 4),
            mean_faithfulness=round(mean_faithfulness, 4),
            mean_citation_accuracy=round(mean_citation_acc, 4),
            avg_retrieval_latency_ms=round(avg_retrieval_lat, 2),
            avg_generation_latency_ms=round(avg_generation_lat, 2),
            avg_total_latency_ms=round(avg_total_lat, 2),
            intent_breakdown=intent_breakdown,
            sample_results=results,
        )
