"""
Base Reranker Interface
"""

from abc import ABC, abstractmethod

from app.rag.retrievers.base import RetrievedChunk


class BaseReranker(ABC):
    """Abstract interface for passage reranking."""

    @abstractmethod
    def rerank(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        top_n: int = 5,
    ) -> list[RetrievedChunk]:
        """
        Rerank a list of candidate chunks for a query and return top_n.
        """
        pass
