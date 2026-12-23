"""
RAGForge RAG Engine — Core Orchestration Pipeline

Completely independent Python engine decoupled from FastAPI/HTTP controllers.
Coordinates:
- Retrieval: Semantic vector (Qdrant), keyword (BM25), or Hybrid (RRF)
- Reranking: Lightweight cross-encoder
- Context Construction: Injection-resistant context assembly respecting token limits
- Generation: Evidence-grounded Groq LLM synthesis with source citations
"""

import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger
from app.rag.adaptive.router import RetrievalRouter, RoutingDecision
from app.rag.context.builder import CitationMetadata, ContextBuilder
from app.rag.generation.generator import GenerationResult, GroqAnswerGenerator
from app.rag.reranking.base import BaseReranker
from app.rag.reranking.cross_encoder import LightweightCrossEncoderReranker
from app.rag.retrievers.base import BaseRetriever, RetrievedChunk
from app.rag.retrievers.bm25 import BM25Retriever
from app.rag.retrievers.hybrid import HybridRetriever
from app.rag.retrievers.vector import VectorRetriever

logger = get_logger(__name__)


@dataclass
class RAGQueryResult:
    """Final output of an evidence-grounded RAG query."""

    query: str
    answer: str
    citations: list[CitationMetadata] = field(default_factory=list)
    strategy_used: str = "hybrid"
    retrieved_chunks_count: int = 0
    model: str = ""
    token_count: int = 0
    latency_ms: float = 0.0
    retrieval_latency_ms: float = 0.0
    generation_latency_ms: float = 0.0
    has_sufficient_evidence: bool = True
    routing_decision: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "answer": self.answer,
            "citations": [c.to_dict() for c in self.citations],
            "strategy_used": self.strategy_used,
            "retrieved_chunks_count": self.retrieved_chunks_count,
            "model": self.model,
            "token_count": self.token_count,
            "latency_ms": self.latency_ms,
            "retrieval_latency_ms": self.retrieval_latency_ms,
            "generation_latency_ms": self.generation_latency_ms,
            "has_sufficient_evidence": self.has_sufficient_evidence,
            "routing_decision": self.routing_decision,
        }


class RAGEngine:
    """
    RAGForge Core Engine.
    Executes multi-tenant retrieval, reranking, context assembly, and answer synthesis.
    Supports intelligent adaptive routing, query decomposition, and metadata-filtered search.
    """

    def __init__(
        self,
        vector_retriever: VectorRetriever | None = None,
        bm25_retriever: BM25Retriever | None = None,
        hybrid_retriever: HybridRetriever | None = None,
        reranker: BaseReranker | None = None,
        context_builder: ContextBuilder | None = None,
        generator: GroqAnswerGenerator | None = None,
        router: RetrievalRouter | None = None,
    ):
        self.vector_retriever = vector_retriever or VectorRetriever()
        self.bm25_retriever = bm25_retriever or BM25Retriever()
        self.hybrid_retriever = hybrid_retriever or HybridRetriever(
            vector_retriever=self.vector_retriever,
            bm25_retriever=self.bm25_retriever,
        )
        self.reranker = reranker or LightweightCrossEncoderReranker()
        self.context_builder = context_builder or ContextBuilder()
        self.generator = generator or GroqAnswerGenerator()
        self.router = router or RetrievalRouter()

    def is_available(self) -> bool:
        """Return True now that Phase 5 & 6 engine implementation is fully operational."""
        return True

    def _get_retriever(self, strategy: str) -> BaseRetriever:
        strategy_clean = strategy.lower().strip()
        if strategy_clean in {"semantic", "vector"}:
            return self.vector_retriever
        if strategy_clean in {"keyword", "bm25"}:
            return self.bm25_retriever
        return self.hybrid_retriever

    async def _retrieve_adaptive(
        self,
        query: str,
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        decision: RoutingDecision,
        top_k: int = 5,
        apply_reranking: bool = True,
    ) -> list[RetrievedChunk]:
        """
        Execute adaptive retrieval based on the router's decision.
        Gracefully falls back to hybrid search if specialized paths return no candidates.
        """
        # 1. Multi-part / Decomposed queries
        if decision.strategy == "decomposed_hybrid" and len(decision.sub_queries) > 1:
            all_chunks_map: dict[str, tuple[float, RetrievedChunk]] = {}
            for sq in decision.sub_queries:
                sub_candidates = await self.hybrid_retriever.retrieve(
                    query=sq,
                    organization_id=organization_id,
                    knowledge_base_id=knowledge_base_id,
                    limit=top_k * 2,
                    filters=decision.applied_filters or None,
                )
                for rank, chunk in enumerate(sub_candidates, start=1):
                    rrf_score = 1.0 / (60.0 + rank)
                    if chunk.chunk_id in all_chunks_map:
                        prev_score, existing_chunk = all_chunks_map[chunk.chunk_id]
                        all_chunks_map[chunk.chunk_id] = (prev_score + rrf_score, existing_chunk)
                    else:
                        all_chunks_map[chunk.chunk_id] = (rrf_score, chunk)

            ranked_merged = [
                item[1]
                for item in sorted(all_chunks_map.values(), key=lambda x: x[0], reverse=True)
            ]
            if ranked_merged:
                if apply_reranking and len(ranked_merged) > 1:
                    return self.reranker.rerank(query=query, chunks=ranked_merged, top_n=top_k)
                return ranked_merged[:top_k]

        # 2. Metadata-filtered path
        if decision.strategy == "metadata_filtered":
            filtered_candidates = await self.hybrid_retriever.retrieve(
                query=query,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                limit=top_k * 2 if apply_reranking else top_k,
                filters=decision.applied_filters or None,
            )
            # If metadata-specific search found results, use them
            if filtered_candidates:
                if apply_reranking and len(filtered_candidates) > 1:
                    return self.reranker.rerank(
                        query=query, chunks=filtered_candidates, top_n=top_k
                    )
                return filtered_candidates[:top_k]
            # Graceful fallback: search without strict metadata constraint
            logger.info("Metadata-filtered search yielded 0 results; falling back to hybrid.")

        # 3. Strategy specific execution (bm25, semantic, or hybrid)
        retriever = self._get_retriever(decision.strategy)
        candidates = await retriever.retrieve(
            query=query,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            limit=top_k * 2 if apply_reranking else top_k,
            filters=decision.applied_filters or None,
        )

        # Fallback to hybrid if specialized BM25 or semantic returned empty
        if not candidates and decision.strategy in {"bm25", "semantic"}:
            logger.info(f"{decision.strategy} retrieval yielded 0 results; falling back to hybrid.")
            candidates = await self.hybrid_retriever.retrieve(
                query=query,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                limit=top_k * 2 if apply_reranking else top_k,
                filters=decision.applied_filters or None,
            )

        if not candidates:
            return []

        if apply_reranking and len(candidates) > 1:
            return self.reranker.rerank(query=query, chunks=candidates, top_n=top_k)

        return candidates[:top_k]

    async def retrieve(
        self,
        query: str,
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        strategy: str = "hybrid",
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
        apply_reranking: bool = True,
    ) -> list[RetrievedChunk]:
        """
        Execute multi-tenant retrieval and optional cross-encoder reranking.
        """
        strategy_clean = strategy.lower().strip()

        # Handle adaptive routing strategy
        if strategy_clean == "adaptive":
            decision = self.router.route(query, user_filters=filters)
            return await self._retrieve_adaptive(
                query=query,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                decision=decision,
                top_k=top_k,
                apply_reranking=apply_reranking,
            )

        retriever = self._get_retriever(strategy)

        # 1. Candidate retrieval
        initial_candidates = await retriever.retrieve(
            query=query,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            limit=top_k * 2 if apply_reranking else top_k,
            filters=filters,
        )

        if not initial_candidates:
            return []

        # 2. Rerank candidates if enabled
        if apply_reranking and len(initial_candidates) > 1:
            reranked = self.reranker.rerank(
                query=query,
                chunks=initial_candidates,
                top_n=top_k,
            )
            return reranked

        return initial_candidates[:top_k]

    async def query(
        self,
        query: str,
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        strategy: str = "hybrid",
        conversation_history: list[dict[str, str]] | None = None,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> RAGQueryResult:
        """
        End-to-end evidence-grounded question answering pipeline.
        """
        strategy_clean = strategy.lower().strip()
        overall_start = time.perf_counter()
        routing_decision: RoutingDecision | None = None

        if strategy_clean == "adaptive":
            routing_decision = self.router.route(query, user_filters=filters)
            logger.info(
                "Adaptive routing decision made",
                extra={
                    "query": query[:60],
                    "chosen_strategy": routing_decision.strategy,
                    "reason": routing_decision.reason,
                    "confidence": routing_decision.confidence,
                },
            )

        logger.info(
            "Executing RAG query",
            extra={
                "organization_id": str(organization_id),
                "knowledge_base_id": str(knowledge_base_id),
                "strategy": strategy,
                "query": query[:60],
            },
        )

        # 1. Retrieve & Rerank chunks under strict tenant boundary
        retrieval_start = time.perf_counter()
        if routing_decision is not None:
            chunks = await self._retrieve_adaptive(
                query=query,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                decision=routing_decision,
                top_k=top_k,
                apply_reranking=True,
            )
            actual_strategy = f"adaptive ({routing_decision.strategy})"
        else:
            chunks = await self.retrieve(
                query=query,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                strategy=strategy,
                top_k=top_k,
                filters=filters,
                apply_reranking=True,
            )
            actual_strategy = strategy
        retrieval_latency_ms = round((time.perf_counter() - retrieval_start) * 1000, 2)

        # 2. Build injection-resistant context block with citations
        built_context = self.context_builder.build_context(chunks)

        # 3. Generate evidence-grounded answer with Groq LLM
        gen_result: GenerationResult = self.generator.generate_answer(
            query=query,
            built_context=built_context,
            conversation_history=conversation_history,
        )
        total_latency_ms = round((time.perf_counter() - overall_start) * 1000, 2)

        return RAGQueryResult(
            query=query,
            answer=gen_result.answer,
            citations=gen_result.citations,
            strategy_used=actual_strategy,
            retrieved_chunks_count=len(chunks),
            model=gen_result.model,
            token_count=gen_result.token_count,
            latency_ms=total_latency_ms,
            retrieval_latency_ms=retrieval_latency_ms,
            generation_latency_ms=gen_result.latency_ms,
            has_sufficient_evidence=gen_result.has_sufficient_evidence,
            routing_decision=routing_decision.to_dict() if routing_decision else None,
        )


# Singleton instance
_engine: RAGEngine | None = None


def get_engine() -> RAGEngine:
    """Get or initialize the RAG engine singleton."""
    global _engine
    if _engine is None:
        _engine = RAGEngine()
    return _engine
