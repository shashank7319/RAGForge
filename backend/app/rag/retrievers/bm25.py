"""
BM25 Keyword Retriever

Performs exact and keyword matching using the BM25Okapi algorithm over document chunks.
"""

import re
import uuid
from collections.abc import Sequence
from typing import Any

from rank_bm25 import BM25Okapi  # type: ignore[import-untyped]
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.models.document_chunk import DocumentChunk
from app.rag.retrievers.base import BaseRetriever, RetrievedChunk
from app.repositories.document_chunk import DocumentChunkRepository

logger = get_logger(__name__)


def _tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase alphanumeric terms for BM25."""
    return [term for term in re.findall(r"\w+", text.lower()) if len(term) > 1]


class BM25Retriever(BaseRetriever):
    """
    Keyword retriever using BM25Okapi over PostgreSQL stored document chunks.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ):
        self._session_factory = session_factory

    @property
    def session_factory(self) -> async_sessionmaker[AsyncSession]:
        if self._session_factory is not None:
            return self._session_factory
        return get_session_factory()

    async def retrieve(
        self,
        query: str,
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        limit: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievedChunk]:
        query_terms = _tokenize(query)
        if not query_terms:
            return []

        org_uuid = uuid.UUID(str(organization_id))
        kb_uuid = uuid.UUID(str(knowledge_base_id))

        doc_uuids: list[uuid.UUID] | None = None
        if filters and "document_ids" in filters:
            doc_uuids = [uuid.UUID(str(d)) for d in filters["document_ids"]]

        # 1. Fetch chunks for the target KB from database
        async with self.session_factory() as session:
            repo = DocumentChunkRepository(session)
            chunks: Sequence[DocumentChunk] = await repo.list_by_knowledge_base(
                organization_id=org_uuid,
                knowledge_base_id=kb_uuid,
                document_ids=doc_uuids,
            )

        if not chunks:
            return []

        # 2. Tokenize corpus
        corpus = [_tokenize(chunk.content) for chunk in chunks]
        bm25 = BM25Okapi(corpus)

        # 3. Score corpus against query
        scores = bm25.get_scores(query_terms)

        # 4. Filter positive scores and rank
        scored_pairs: list[tuple[float, DocumentChunk]] = []
        for score, chunk in zip(scores, chunks, strict=True):
            if score > 0:
                scored_pairs.append((float(score), chunk))

        if not scored_pairs:
            return []

        scored_pairs.sort(key=lambda x: x[0], reverse=True)
        top_pairs = scored_pairs[:limit]

        # 5. Normalize scores between 0.0 and 1.0 for ranking fusion
        max_score = top_pairs[0][0]
        min_score = top_pairs[-1][0]
        score_range = max_score - min_score

        results: list[RetrievedChunk] = []
        for raw_score, chunk in top_pairs:
            norm_score = (raw_score - min_score) / score_range if score_range > 1e-6 else 1.0
            meta = chunk.chunk_metadata or {}
            results.append(
                RetrievedChunk(
                    chunk_id=str(chunk.id),
                    content=chunk.content,
                    score=float(norm_score),
                    organization_id=str(org_uuid),
                    knowledge_base_id=str(kb_uuid),
                    document_id=str(chunk.document_id),
                    page_number=chunk.page_number,
                    section_heading=chunk.section_heading,
                    chunk_index=chunk.chunk_index,
                    token_count=chunk.token_count,
                    metadata=meta,
                    retrieval_method="bm25",
                )
            )

        logger.debug(
            "BM25 retrieval completed",
            extra={
                "organization_id": str(org_uuid),
                "knowledge_base_id": str(kb_uuid),
                "query": query[:50],
                "retrieved_count": len(results),
            },
        )
        return results
