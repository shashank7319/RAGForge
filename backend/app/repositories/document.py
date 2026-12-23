"""
Document Repository

Provides tenant-scoped database access for Document entities.
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.enums import DocumentStatus
from app.repositories.base import BaseRepository


class DocumentRepository(BaseRepository[Document]):
    def __init__(self, session: AsyncSession):
        super().__init__(Document, session)

    async def get_by_id_scoped(
        self,
        document_id: uuid.UUID,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID | None = None,
    ) -> Document | None:
        """Get document strictly scoped to organization and optional knowledge base."""
        stmt = select(Document).where(
            Document.id == document_id,
            Document.organization_id == organization_id,
        )
        if knowledge_base_id:
            stmt = stmt.where(Document.knowledge_base_id == knowledge_base_id)

        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def list_by_kb(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[Sequence[Document], int]:
        """List documents in a knowledge base with pagination and optional status filter."""
        stmt = (
            select(Document)
            .where(
                Document.organization_id == organization_id,
                Document.knowledge_base_id == knowledge_base_id,
            )
            .order_by(Document.created_at.desc())
        )
        count_stmt = select(func.count(Document.id)).where(
            Document.organization_id == organization_id,
            Document.knowledge_base_id == knowledge_base_id,
        )

        if status:
            stmt = stmt.where(Document.status == status)
            count_stmt = count_stmt.where(Document.status == status)

        stmt = stmt.limit(limit).offset(offset)

        docs = (await self.session.execute(stmt)).scalars().all()
        total = (await self.session.execute(count_stmt)).scalar_one()
        return docs, total

    async def find_by_hash(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        file_hash: str,
    ) -> Document | None:
        """Find an existing document by its SHA-256 hash in the same knowledge base."""
        stmt = select(Document).where(
            Document.organization_id == organization_id,
            Document.knowledge_base_id == knowledge_base_id,
            Document.file_hash == file_hash,
            Document.status.in_(
                [DocumentStatus.PENDING, DocumentStatus.PROCESSING, DocumentStatus.COMPLETED]
            ),
        )
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def update_status(
        self,
        document_id: uuid.UUID,
        status: DocumentStatus,
        error_message: str | None = None,
        chunk_count: int | None = None,
        token_count: int | None = None,
        doc_metadata: dict | None = None,
    ) -> Document | None:
        """Update processing status and counters."""
        doc = await self.get(document_id)
        if not doc:
            return None

        doc.status = status
        if error_message is not None:
            doc.error_message = error_message
        if chunk_count is not None:
            doc.chunk_count = chunk_count
        if token_count is not None:
            doc.token_count = token_count
        if doc_metadata is not None:
            doc.doc_metadata = doc_metadata

        await self.session.commit()
        await self.session.refresh(doc)
        return doc

    async def update_file_details(
        self,
        document_id: uuid.UUID,
        filename: str,
        file_path: str,
        file_size_bytes: int,
        file_type: str,
        file_hash: str,
        title: str | None = None,
    ) -> Document | None:
        """Update file content metadata when replacing an existing document."""
        from sqlalchemy import delete

        from app.models.document_chunk import DocumentChunk

        doc = await self.get(document_id)
        if not doc:
            return None

        # Clear prior chunk records from relational DB
        await self.session.execute(
            delete(DocumentChunk).where(DocumentChunk.document_id == document_id)
        )

        doc.filename = filename
        doc.file_path = file_path
        doc.file_size_bytes = file_size_bytes
        doc.file_type = file_type
        doc.file_hash = file_hash
        if title:
            doc.title = title
        doc.status = DocumentStatus.PENDING
        doc.chunk_count = 0
        doc.token_count = 0
        doc.error_message = None

        await self.session.commit()
        await self.session.refresh(doc)
        return doc
