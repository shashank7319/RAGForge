"""
Base Embedding Generator
"""

from abc import ABC, abstractmethod


class BaseEmbeddingGenerator(ABC):
    """Abstract interface for dense vector embedding generation."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Vector dimension produced by this model."""
        pass

    @abstractmethod
    def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Generate normalized dense vectors for given texts."""
        pass

    def generate_embedding(self, text: str) -> list[float]:
        """Generate normalized dense vector for a single string."""
        results = self.generate_embeddings([text])
        return results[0] if results else []
