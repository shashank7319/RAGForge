"""
Base Retrieval Interface and Data Models
"""

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class RetrievedChunk:
    """Standardized retrieved passage with source citation metadata."""

    chunk_id: str
    content: str
    score: float
    organization_id: str
    knowledge_base_id: str
    document_id: str
    document_title: str | None = None
    filename: str | None = None
    page_number: int | None = None
    section_heading: str | None = None
    chunk_index: int = 0
    token_count: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)
    retrieval_method: str = "semantic"


class BaseRetriever(ABC):
    """Abstract base class for all retrieval strategies."""

    @abstractmethod
    async def retrieve(
        self,
        query: str,
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        limit: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[RetrievedChunk]:
        """
        Retrieve relevant document chunks strictly within tenant boundary.
        """
        pass
