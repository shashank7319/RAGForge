"""
Hybrid Retriever with Reciprocal Rank Fusion (RRF)

Combines semantic vector retrieval (Qdrant) and exact keyword retrieval (BM25)
into a unified, deduplicated result set.
"""

import asyncio
import uuid
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.rag.retrievers.base import BaseRetriever, RetrievedChunk
from app.rag.retrievers.bm25 import BM25Retriever
from app.rag.retrievers.vector import VectorRetriever

logger = get_logger(__name__)

RRF_K_CONSTANT = 60


class HybridRetriever(BaseRetriever):
    """
    Executes parallel semantic and keyword searches, fusing results via Reciprocal Rank Fusion.
    """

    def __init__(
        self,
        vector_retriever: VectorRetriever | None = None,
        bm25_retriever: BM25Retriever | None = None,
        alpha: float | None = None,
    ):
        self.vector_retriever = vector_retriever or VectorRetriever()
        self.bm25_retriever = bm25_retriever or BM25Retriever()
        self.alpha = alpha if alpha is not None else settings.rag_hybrid_alpha

    async def retrieve(
        self,
        query: str,
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        limit: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievedChunk]:
        candidate_pool = limit * 2

        # 1. Execute vector and BM25 searches in parallel
        vector_task = self.vector_retriever.retrieve(
            query=query,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            limit=candidate_pool,
            filters=filters,
        )
        bm25_task = self.bm25_retriever.retrieve(
            query=query,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            limit=candidate_pool,
            filters=filters,
        )

        vector_results, bm25_results = await asyncio.gather(
            vector_task, bm25_task, return_exceptions=False
        )

        # 2. Reciprocal Rank Fusion (RRF) scoring with deduplication
        top_results = self.fuse_results(vector_results, bm25_results, limit=limit)

        logger.debug(
            "Hybrid retrieval completed",
            extra={
                "organization_id": str(organization_id),
                "knowledge_base_id": str(knowledge_base_id),
                "vector_candidates": len(vector_results),
                "bm25_candidates": len(bm25_results),
                "fused_results": len(top_results),
            },
        )
        return top_results

    def fuse_results(
        self,
        vector_results: list[RetrievedChunk],
        bm25_results: list[RetrievedChunk],
        limit: int = 10,
    ) -> list[RetrievedChunk]:
        """
        Merge and rank semantic and keyword chunks via Reciprocal Rank Fusion (RRF).
        """
        fused_map: dict[str, tuple[float, RetrievedChunk]] = {}
        weight_vec = self.alpha
        weight_bm25 = 1.0 - self.alpha

        # Score vector results
        for rank, chunk in enumerate(vector_results, start=1):
            rrf_score = weight_vec / (RRF_K_CONSTANT + rank)
            chunk.score = rrf_score
            fused_map[chunk.chunk_id] = (rrf_score, chunk)

        # Merge BM25 results
        for rank, chunk in enumerate(bm25_results, start=1):
            rrf_score = weight_bm25 / (RRF_K_CONSTANT + rank)
            if chunk.chunk_id in fused_map:
                existing_score, existing_chunk = fused_map[chunk.chunk_id]
                combined_score = existing_score + rrf_score
                existing_chunk.score = combined_score
                existing_chunk.retrieval_method = "hybrid"
                fused_map[chunk.chunk_id] = (combined_score, existing_chunk)
            else:
                chunk.score = rrf_score
                fused_map[chunk.chunk_id] = (rrf_score, chunk)

        ranked_chunks = [entry[1] for entry in fused_map.values()]
        ranked_chunks.sort(key=lambda c: c.score, reverse=True)
        return ranked_chunks[:limit]
