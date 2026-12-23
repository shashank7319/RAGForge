"""
Semantic Vector Retriever

Queries Qdrant vector database using dense embeddings under strict multi-tenant boundary.
"""

import uuid
from typing import Any

from app.core.logging import get_logger
from app.rag.embeddings.base import BaseEmbeddingGenerator
from app.rag.embeddings.bge import get_embedding_generator
from app.rag.retrievers.base import BaseRetriever, RetrievedChunk
from app.rag.vector_store.qdrant import QdrantVectorStore, vector_store

logger = get_logger(__name__)


class VectorRetriever(BaseRetriever):
    """
    Retrieves document chunks using dense semantic vector search via Qdrant.
    """

    def __init__(
        self,
        store: QdrantVectorStore | None = None,
        embedding_generator: BaseEmbeddingGenerator | None = None,
    ):
        self.store = store or vector_store
        self.embedding_generator = embedding_generator or get_embedding_generator()

    async def retrieve(
        self,
        query: str,
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        limit: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievedChunk]:
        if not query.strip():
            return []

        # 1. Generate query embedding vector
        query_vector = self.embedding_generator.generate_embedding(query.strip())

        # 2. Extract document filter if present
        document_ids: list[str | uuid.UUID] | None = None
        if filters and "document_ids" in filters:
            document_ids = filters["document_ids"]

        score_threshold = filters.get("score_threshold") if filters else None

        # 3. Query Qdrant with tenant filter
        raw_results = self.store.search_vectors(
            query_vector=query_vector,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            limit=limit,
            score_threshold=score_threshold,
            document_ids=document_ids,
        )

        chunks: list[RetrievedChunk] = []
        for r in raw_results:
            meta = r.get("metadata") or {}
            chunks.append(
                RetrievedChunk(
                    chunk_id=r["chunk_id"],
                    content=r["content"],
                    score=r["score"],
                    organization_id=str(organization_id),
                    knowledge_base_id=str(knowledge_base_id),
                    document_id=r["document_id"],
                    document_title=meta.get("document_title") or meta.get("title"),
                    filename=meta.get("filename") or meta.get("original_filename"),
                    page_number=r.get("page_number"),
                    section_heading=r.get("section_heading"),
                    chunk_index=r.get("chunk_index", 0),
                    token_count=r.get("token_count", 0),
                    metadata=meta,
                    retrieval_method="semantic",
                )
            )

        logger.debug(
            "Vector retrieval completed",
            extra={
                "organization_id": str(organization_id),
                "knowledge_base_id": str(knowledge_base_id),
                "query": query[:50],
                "retrieved_count": len(chunks),
            },
        )
        return chunks
