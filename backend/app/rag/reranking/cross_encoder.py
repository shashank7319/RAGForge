"""
Lightweight Cross-Encoder Reranker

Reranks candidate retrieved passages using cross-attention scoring.
Uses ONNX-backed Xenova/ms-marco-MiniLM-L-6-v2 via FastEmbed with graceful
deterministic fallback for offline or unit-testing environments.
"""

import re
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.rag.reranking.base import BaseReranker
from app.rag.retrievers.base import RetrievedChunk

logger = get_logger(__name__)


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


class LightweightCrossEncoderReranker(BaseReranker):
    """
    Reranks retrieved passages using cross-encoder scoring.
    """

    def __init__(
        self,
        model_name: str = "Xenova/ms-marco-MiniLM-L-6-v2",
    ):
        self.model_name = model_name
        self._encoder: Any = None
        self._failed_init: bool = False

    def _get_encoder(self) -> Any:
        if self._encoder is None and not self._failed_init:
            if settings.app_env in {"testing", "test"}:
                # Use fast deterministic fallback during testing to prevent network downloads
                self._failed_init = True
                return None
            try:
                from fastembed.rerank.cross_encoder import TextCrossEncoder

                self._encoder = TextCrossEncoder(model_name=self.model_name)
                logger.info(
                    "Initialized cross-encoder reranker",
                    extra={"model": self.model_name},
                )
            except Exception as exc:
                logger.warning(
                    "Cross-encoder model initialization unavailable; using lexical fallback",
                    extra={"error": str(exc)},
                )
                self._failed_init = True
        return self._encoder

    def rerank(
        self,
        query: str,
        chunks: list[RetrievedChunk],
        top_n: int = 5,
    ) -> list[RetrievedChunk]:
        if not chunks:
            return []
        if len(chunks) == 1:
            return chunks

        encoder = self._get_encoder()
        if encoder is not None:
            try:
                documents = [c.content for c in chunks]
                # FastEmbed rerank returns an iterable of float scores
                scores = list(encoder.rerank(query, documents))
                for chunk, score in zip(chunks, scores, strict=True):
                    chunk.score = float(score)
                chunks.sort(key=lambda c: c.score, reverse=True)
                return chunks[:top_n]
            except Exception as exc:
                logger.warning(
                    "FastEmbed rerank execution failed; using fallback", extra={"error": str(exc)}
                )

        # Deterministic fallback: term overlap + reciprocal rank alignment
        query_tokens = _tokenize(query)
        if not query_tokens:
            return chunks[:top_n]

        scored: list[tuple[float, RetrievedChunk]] = []
        for chunk in chunks:
            doc_tokens = _tokenize(chunk.content)
            overlap = len(query_tokens.intersection(doc_tokens))
            jaccard = overlap / (len(query_tokens.union(doc_tokens)) or 1.0)
            # Combine initial retrieval score + lexical overlap
            combined = chunk.score * 0.6 + jaccard * 0.4
            chunk.score = float(combined)
            scored.append((combined, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:top_n]]
