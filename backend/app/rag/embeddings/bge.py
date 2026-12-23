"""
BGE-small-en-v1.5 Dense Embedding Generator

Uses fastembed to generate 384-dimensional dense vectors on CPU using optimized ONNX runtime.
"""

from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.rag.embeddings.base import BaseEmbeddingGenerator

logger = get_logger(__name__)


class BGEEmbeddingGenerator(BaseEmbeddingGenerator):
    """
    Generates 384-dimensional dense embeddings using BAAI/bge-small-en-v1.5 via fastembed.
    Loads ONNX model once as a shared singleton.
    """

    _model_instance: Any = None

    def __init__(self, model_name: str | None = None, batch_size: int = 32):
        self.model_name = model_name or settings.embedding_model
        self.batch_size = batch_size
        self._dimension = 384  # bge-small-en-v1.5 dimension

    def _get_model(self) -> Any:
        if BGEEmbeddingGenerator._model_instance is None:
            try:
                from fastembed import TextEmbedding

                logger.info(
                    "Initializing FastEmbed ONNX model",
                    extra={"model": self.model_name},
                )
                BGEEmbeddingGenerator._model_instance = TextEmbedding(
                    model_name=self.model_name,
                )
            except Exception as exc:
                logger.error("Failed to initialize FastEmbed model", extra={"error": str(exc)})
                raise
        return BGEEmbeddingGenerator._model_instance

    @property
    def dimension(self) -> int:
        return self._dimension

    def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Generate normalized 384-dim embeddings for a list of strings."""
        if not texts:
            return []

        model = self._get_model()
        # FastEmbed returns a generator of numpy arrays
        raw_embeddings = model.embed(texts, batch_size=self.batch_size)
        return [emb.tolist() for emb in raw_embeddings]


_default_embedding_generator: BGEEmbeddingGenerator | None = None


def get_embedding_generator() -> BGEEmbeddingGenerator:
    """Get or create singleton embedding generator."""
    global _default_embedding_generator
    if _default_embedding_generator is None:
        _default_embedding_generator = BGEEmbeddingGenerator()
    return _default_embedding_generator
