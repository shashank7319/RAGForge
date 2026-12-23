"""
Retrieval Router for Adaptive RAG Architecture

Inspects query analysis, determines the optimal retrieval strategy,
attaches extracted metadata filters, configures reciprocal rank fusion parameters,
and provides transparent, explainable routing rationales.
"""

from dataclasses import dataclass, field
from typing import Any

from app.rag.adaptive.analyzer import AnalyzedQuery, QueryAnalyzer, QueryIntent
from app.rag.adaptive.decomposer import QueryDecomposer


@dataclass
class RoutingDecision:
    """Observable decision produced by the RetrievalRouter."""

    strategy: str  # "hybrid", "bm25", "semantic", "metadata_filtered", "decomposed_hybrid"
    primary_intent: str
    reason: str
    confidence: float
    alpha: float = 0.5  # Weight between dense vector (alpha) and BM25 (1 - alpha)
    sub_queries: list[str] = field(default_factory=list)
    applied_filters: dict[str, Any] = field(default_factory=dict)
    apply_reranking: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "primary_intent": self.primary_intent,
            "reason": self.reason,
            "confidence": self.confidence,
            "alpha": self.alpha,
            "sub_queries": self.sub_queries,
            "applied_filters": self.applied_filters,
            "apply_reranking": self.apply_reranking,
        }


class RetrievalRouter:
    """
    Deterministic rule-based router.
    Evaluates analyzed query intent and selects the optimal retrieval pipeline.
    Always maintains graceful fallback to Hybrid RRF retrieval.
    """

    def __init__(
        self,
        analyzer: QueryAnalyzer | None = None,
        decomposer: QueryDecomposer | None = None,
    ):
        self.analyzer = analyzer or QueryAnalyzer()
        self.decomposer = decomposer or QueryDecomposer()

    def route(
        self,
        query: str | AnalyzedQuery,
        user_filters: dict[str, Any] | None = None,
    ) -> RoutingDecision:
        """
        Evaluate user query and return an explainable RoutingDecision.
        """
        analyzed = query if isinstance(query, AnalyzedQuery) else self.analyzer.analyze(query)
        applied_filters = dict(user_filters or {})

        # 1. Metadata-targeted routing (explicit document or section mentioned in query)
        if analyzed.primary_intent == QueryIntent.METADATA_TARGETED:
            if analyzed.extracted_filename:
                applied_filters["filename"] = analyzed.extracted_filename
            if analyzed.extracted_section:
                applied_filters["section_heading"] = analyzed.extracted_section

            return RoutingDecision(
                strategy="metadata_filtered",
                primary_intent=analyzed.primary_intent.value,
                reason=(
                    f"Targeted document constraint detected "
                    f"(file: {analyzed.extracted_filename or 'any'}, "
                    f"section: {analyzed.extracted_section or 'any'})."
                ),
                confidence=0.95,
                alpha=0.5,
                sub_queries=[analyzed.clean_query],
                applied_filters=applied_filters,
                apply_reranking=True,
            )

        # 2. Comparative / Multi-part queries -> Query Decomposition
        if analyzed.primary_intent == QueryIntent.COMPARISON:
            sub_queries = self.decomposer.decompose(analyzed)
            return RoutingDecision(
                strategy="decomposed_hybrid",
                primary_intent=analyzed.primary_intent.value,
                reason=(
                    f"Detected comparative/multi-entity inquiry; decomposed into "
                    f"{len(sub_queries)} targeted sub-searches."
                ),
                confidence=0.90,
                alpha=0.5,
                sub_queries=sub_queries,
                applied_filters=applied_filters,
                apply_reranking=True,
            )

        # 3. Exact match: Clause numbers, specific codes, or quoted terms
        if analyzed.primary_intent == QueryIntent.EXACT_MATCH:
            terms = analyzed.exact_terms + analyzed.identifiers
            terms_str = ", ".join(terms[:3])
            # If purely exact clause / code with no conceptual question, use BM25 keyword search
            return RoutingDecision(
                strategy="bm25",
                primary_intent=analyzed.primary_intent.value,
                reason=(
                    f"Detected explicit clause/identifier references ({terms_str}); "
                    "prioritized exact keyword matching via BM25."
                ),
                confidence=0.95,
                alpha=0.0,
                sub_queries=[analyzed.clean_query],
                applied_filters=applied_filters,
                apply_reranking=True,
            )

        # 4. Numerical, tabular, and metric queries
        if analyzed.primary_intent == QueryIntent.NUMERICAL_TABLE:
            return RoutingDecision(
                strategy="hybrid",
                primary_intent=analyzed.primary_intent.value,
                reason=(
                    "Detected quantitative/numerical indicators; applying hybrid retrieval "
                    "with heavy BM25 keyword weighting (alpha=0.25) to preserve exact numbers."
                ),
                confidence=0.88,
                alpha=0.25,  # Skewed toward exact keywords to catch specific numbers/rates
                sub_queries=[analyzed.clean_query],
                applied_filters=applied_filters,
                apply_reranking=True,
            )

        # 5. Conceptual / open-ended queries
        if analyzed.primary_intent == QueryIntent.CONCEPTUAL:
            return RoutingDecision(
                strategy="semantic",
                primary_intent=analyzed.primary_intent.value,
                reason=(
                    "Detected conceptual/thematic inquiry; prioritized dense vector search "
                    "via Qdrant (BGE embeddings) for deep semantic matching."
                ),
                confidence=0.90,
                alpha=1.0,
                sub_queries=[analyzed.clean_query],
                applied_filters=applied_filters,
                apply_reranking=True,
            )

        # 6. Standard / General fallback -> Balanced Hybrid
        return RoutingDecision(
            strategy="hybrid",
            primary_intent=analyzed.primary_intent.value,
            reason="Standard balanced inquiry; applied default Reciprocal Rank Fusion baseline.",
            confidence=0.80,
            alpha=0.5,
            sub_queries=[analyzed.clean_query],
            applied_filters=applied_filters,
            apply_reranking=True,
        )
