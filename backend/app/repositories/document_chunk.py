"""
Document Chunk Repository

Handles storage, lookup, and deletion of text chunks.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document_chunk import DocumentChunk
from app.repositories.base import BaseRepository


class DocumentChunkRepository(BaseRepository[DocumentChunk]):
    def __init__(self, session: AsyncSession):
        super().__init__(DocumentChunk, session)

    async def create_many(self, chunks: list[DocumentChunk]) -> Sequence[DocumentChunk]:
        """Bulk insert document chunks."""
        self.session.add_all(chunks)
        await self.session.commit()
        return chunks

    async def list_by_document(
        self,
        document_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> Sequence[DocumentChunk]:
        """List all chunks for a document ordered by chunk_index."""
        stmt = (
            select(DocumentChunk)
            .where(
                DocumentChunk.document_id == document_id,
                DocumentChunk.organization_id == organization_id,
            )
            .order_by(DocumentChunk.chunk_index)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def delete_by_document(
        self,
        document_id: uuid.UUID,
        organization_id: uuid.UUID,
    ) -> int:
        """Delete all chunks belonging to a document."""
        stmt = delete(DocumentChunk).where(
            DocumentChunk.document_id == document_id,
            DocumentChunk.organization_id == organization_id,
        )
        result = await self.session.execute(stmt)
        await self.session.commit()
        return getattr(result, "rowcount", 0)

    async def list_by_knowledge_base(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        document_ids: list[uuid.UUID] | None = None,
        limit: int = 5000,
    ) -> Sequence[DocumentChunk]:
        """List chunks for a knowledge base, optionally filtered by document IDs."""
        stmt = select(DocumentChunk).where(
            DocumentChunk.organization_id == organization_id,
            DocumentChunk.knowledge_base_id == knowledge_base_id,
        )
        if document_ids:
            stmt = stmt.where(DocumentChunk.document_id.in_(document_ids))
        stmt = stmt.order_by(DocumentChunk.document_id, DocumentChunk.chunk_index).limit(limit)
        result = await self.session.execute(stmt)
        return result.scalars().all()
