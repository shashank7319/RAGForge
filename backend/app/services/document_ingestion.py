"""
Document Ingestion Pipeline Service

Orchestrates:
1. File loading & parsing (PDF, DOCX, TXT, MD)
2. Structure-aware / recursive chunking
3. BGE-small dense vector embedding generation
4. PostgreSQL chunk metadata storage
5. Qdrant vector & tenant payload indexing
6. Status transitions (PENDING -> PROCESSING -> COMPLETED / FAILED)
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import RAGForgeException
from app.core.logging import get_logger
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.enums import DocumentStatus
from app.rag.chunking.factory import get_chunker
from app.rag.embeddings.bge import BGEEmbeddingGenerator
from app.rag.parsers.factory import get_parser_for_file
from app.rag.vector_store.qdrant import vector_store
from app.repositories.document import DocumentRepository
from app.repositories.document_chunk import DocumentChunkRepository
from app.repositories.knowledge_base import KnowledgeBaseRepository

logger = get_logger(__name__)


class IngestionError(RAGForgeException):
    def __init__(self, message: str):
        super().__init__(message=message, error_code="INGESTION_ERROR", status_code=500)


class DocumentIngestionService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.doc_repo = DocumentRepository(session)
        self.chunk_repo = DocumentChunkRepository(session)
        self.kb_repo = KnowledgeBaseRepository(session)
        self.embedding_generator = BGEEmbeddingGenerator()

    async def ingest_document(
        self,
        document_id: uuid.UUID,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
    ) -> Document:
        """
        Execute end-to-end ingestion pipeline for an uploaded document.
        Idempotent: safe against duplicate processing.
        """
        doc = await self.doc_repo.get_by_id_scoped(
            document_id=document_id,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
        )
        if not doc:
            raise IngestionError(f"Document {document_id} not found in scope")

        # Duplicate processing protection
        if doc.status == DocumentStatus.COMPLETED:
            logger.info(
                "Document already processed; skipping", extra={"document_id": str(document_id)}
            )
            return doc

        # Transition status to PROCESSING
        await self.doc_repo.update_status(
            document_id=document_id,
            status=DocumentStatus.PROCESSING,
            error_message=None,
        )

        try:
            # 1. Parse document
            logger.info(
                "Parsing document", extra={"file_path": doc.file_path, "type": doc.file_type}
            )
            parser = get_parser_for_file(doc.file_path)
            parsed_doc = parser.parse(doc.file_path)
            # Ensure original user-uploaded filename and title are retained for citations
            parsed_doc.filename = doc.filename

            # 2. Get Knowledge Base chunking parameters
            kb = await self.kb_repo.get_by_id_scoped(knowledge_base_id, organization_id)
            chunk_size = getattr(kb, "chunk_size", 512) or 512
            chunk_overlap = getattr(kb, "chunk_overlap", 50) or 50
            strategy = getattr(kb, "rag_strategy", "recursive") or "recursive"

            # 3. Chunk parsed document
            chunker = get_chunker(strategy)
            chunks = chunker.chunk(parsed_doc, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
            if not chunks:
                raise IngestionError("Document parser produced no text content to index")

            # Attach document metadata for citation tracking
            for c in chunks:
                c.metadata["filename"] = doc.filename
                c.metadata["original_filename"] = doc.filename
                c.metadata["document_title"] = doc.title

            logger.info(
                "Document chunked successfully",
                extra={"chunks_count": len(chunks), "strategy": strategy},
            )

            # 4. Generate embeddings
            texts = [c.content for c in chunks]
            embeddings = self.embedding_generator.generate_embeddings(texts)

            # 5. Index into Qdrant
            point_ids = vector_store.upsert_chunks(
                chunks=chunks,
                embeddings=embeddings,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                document_id=document_id,
            )

            # 6. Clean up any previous chunk records in DB (for safe re-processing)
            await self.chunk_repo.delete_by_document(document_id, organization_id)

            # 7. Store chunk records in PostgreSQL
            db_chunks: list[DocumentChunk] = []
            total_tokens = 0
            for idx, (chunk, point_id) in enumerate(zip(chunks, point_ids, strict=True)):
                total_tokens += chunk.token_count
                db_chunk = DocumentChunk(
                    id=uuid.uuid4(),
                    document_id=document_id,
                    organization_id=organization_id,
                    knowledge_base_id=knowledge_base_id,
                    chunk_index=idx,
                    content=chunk.content,
                    token_count=chunk.token_count,
                    page_number=chunk.page_number,
                    section_heading=chunk.section_heading,
                    qdrant_point_id=point_id,
                    chunk_metadata=chunk.metadata,
                )
                db_chunks.append(db_chunk)

            await self.chunk_repo.create_many(db_chunks)

            # 8. Update Document status to COMPLETED
            doc_metadata: dict[str, Any] = {
                **(doc.doc_metadata or {}),
                "total_pages": parsed_doc.total_pages,
                "embedding_model": self.embedding_generator.model_name,
                "rag_strategy": strategy,
                "parsed_metadata": parsed_doc.metadata,
            }

            completed_doc = await self.doc_repo.update_status(
                document_id=document_id,
                status=DocumentStatus.COMPLETED,
                chunk_count=len(db_chunks),
                token_count=total_tokens,
                doc_metadata=doc_metadata,
            )

            logger.info(
                "Document ingestion completed successfully",
                extra={
                    "document_id": str(document_id),
                    "chunks": len(db_chunks),
                    "tokens": total_tokens,
                },
            )
            return completed_doc or doc

        except Exception as exc:
            logger.exception(
                "Document ingestion failed",
                extra={"document_id": str(document_id), "error": str(exc)},
            )
            # Mark status as FAILED with error message
            await self.doc_repo.update_status(
                document_id=document_id,
                status=DocumentStatus.FAILED,
                error_message=str(exc),
            )
            raise
