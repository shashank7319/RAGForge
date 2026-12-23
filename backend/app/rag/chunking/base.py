"""
RAG Chunking Base Definitions
"""

import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.rag.parsers.base import ParsedDocument


@dataclass
class Chunk:
    """Represents an atomic, searchable text chunk ready for vector embedding."""

    chunk_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    chunk_index: int = 0
    content: str = ""
    token_count: int = 0
    page_number: int | None = None
    section_heading: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class BaseChunker(ABC):
    """Abstract base class for document chunkers."""

    @abstractmethod
    def chunk(
        self,
        parsed_doc: ParsedDocument,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ) -> list[Chunk]:
        """Split parsed document into structured chunks."""
        pass
