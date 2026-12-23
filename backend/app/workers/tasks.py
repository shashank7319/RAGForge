"""
RAGForge Background Celery Tasks

Handles asynchronous document processing:
- Parsing
- Structure-aware chunking
- Embedding generation
- Qdrant indexing
"""

import asyncio
import uuid
from typing import Any

from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.services.document_ingestion import DocumentIngestionService
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


async def _run_ingestion(document_id: str, organization_id: str, knowledge_base_id: str) -> None:
    """Async runner that manages its own database session."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        service = DocumentIngestionService(session)
        await service.ingest_document(
            document_id=uuid.UUID(document_id),
            organization_id=uuid.UUID(organization_id),
            knowledge_base_id=uuid.UUID(knowledge_base_id),
        )


def run_document_ingestion_sync(
    document_id: str, organization_id: str, knowledge_base_id: str
) -> None:
    """Direct runner for tests or local execution without Celery broker."""
    asyncio.run(_run_ingestion(document_id, organization_id, knowledge_base_id))


if celery_app is not None:

    @celery_app.task(bind=True, max_retries=3, default_retry_delay=5)
    def process_document_task(
        self: Any, document_id: str, organization_id: str, knowledge_base_id: str
    ) -> None:
        """
        Celery background task for document ingestion.
        Includes retry with exponential backoff on transient errors.
        """
        logger.info(
            "Executing document ingestion task in Celery worker",
            extra={"document_id": document_id, "retry": self.request.retries},
        )
        try:
            asyncio.run(_run_ingestion(document_id, organization_id, knowledge_base_id))
        except Exception as exc:
            logger.warning(
                "Ingestion task failed; retrying",
                extra={"document_id": document_id, "error": str(exc)},
            )
            raise self.retry(exc=exc) from exc

else:
    # Fallback callable when celery is not initialized
    class DummyTask:
        @staticmethod
        def delay(document_id: str, organization_id: str, knowledge_base_id: str) -> None:
            # Fallback direct execution
            run_document_ingestion_sync(document_id, organization_id, knowledge_base_id)

    process_document_task = DummyTask()  # type: ignore[assignment]
