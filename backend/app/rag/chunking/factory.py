"""
Chunker Factory
"""

from app.rag.chunking.base import BaseChunker
from app.rag.chunking.recursive import RecursiveTokenChunker
from app.rag.chunking.structure_aware import StructureAwareChunker


def get_chunker(strategy: str = "recursive") -> BaseChunker:
    """Return configured chunker based on strategy name."""
    if strategy.lower() in {"structure_aware", "structure", "adaptive"}:
        return StructureAwareChunker()
    return RecursiveTokenChunker()
