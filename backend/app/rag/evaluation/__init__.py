"""
RAGForge Evaluation Package
"""

from app.rag.evaluation.dataset import STANDARD_EVALUATION_DATASET, EvaluationSample
from app.rag.evaluation.evaluator import (
    EvaluationReport,
    RAGEvaluator,
    SampleEvaluationResult,
)
from app.rag.evaluation.metrics import (
    compute_faithfulness,
    compute_mrr,
    compute_precision_at_k,
    compute_recall_at_k,
    extract_claims,
    validate_citations,
)

__all__ = [
    "STANDARD_EVALUATION_DATASET",
    "EvaluationSample",
    "RAGEvaluator",
    "EvaluationReport",
    "SampleEvaluationResult",
    "compute_recall_at_k",
    "compute_precision_at_k",
    "compute_mrr",
    "compute_faithfulness",
    "extract_claims",
    "validate_citations",
]
