"""
Qdrant Vector Store Adapter

Handles vector indexing, collection setup, and multi-tenant isolated search/storage.
"""

import uuid
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.core.config import settings
from app.core.exceptions import RAGForgeException
from app.core.logging import get_logger
from app.rag.chunking.base import Chunk

logger = get_logger(__name__)

DEFAULT_COLLECTION = "ragforge_chunks"
VECTOR_DIMENSION = 384


class VectorStoreError(RAGForgeException):
    def __init__(self, message: str):
        super().__init__(message=message, error_code="VECTOR_STORE_ERROR", status_code=500)


class QdrantVectorStore:
    """
    Manages vector indexing in Qdrant with enforced tenant isolation via payload filters.
    """

    def __init__(
        self,
        client: QdrantClient | None = None,
        collection_name: str = DEFAULT_COLLECTION,
        vector_dim: int = VECTOR_DIMENSION,
    ):
        self.collection_name = collection_name
        self.vector_dim = vector_dim
        self._client = client

    def get_client(self) -> QdrantClient:
        """Get or initialize the Qdrant client."""
        if self._client is None:
            if settings.app_env == "testing" or settings.qdrant_url == ":memory:":
                self._client = QdrantClient(":memory:")
                return self._client

            try:
                self._client = QdrantClient(
                    url=settings.qdrant_url,
                    api_key=settings.qdrant_api_key,
                    timeout=settings.qdrant_timeout,
                    prefer_grpc=settings.qdrant_prefer_grpc,
                )
                # Test connectivity
                self._client.get_collections()
            except Exception as exc:
                logger.warning(
                    "Could not connect to Qdrant at configured URL; "
                    "falling back to in-memory store for local/test execution",
                    extra={"url": settings.qdrant_url, "error": str(exc)},
                )
                self._client = QdrantClient(":memory:")
        return self._client

    def ensure_collection(self) -> None:
        """Create Qdrant collection and payload indices if they do not exist."""
        client = self.get_client()
        try:
            exists = client.collection_exists(self.collection_name)
            if not exists:
                logger.info(
                    "Creating Qdrant collection",
                    extra={"collection": self.collection_name, "dimension": self.vector_dim},
                )
                client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=qmodels.VectorParams(
                        size=self.vector_dim,
                        distance=qmodels.Distance.COSINE,
                    ),
                )

                # Create payload indexes for fast tenant filtering
                for field_name in ["organization_id", "knowledge_base_id", "document_id"]:
                    client.create_payload_index(
                        collection_name=self.collection_name,
                        field_name=field_name,
                        field_schema=qmodels.PayloadSchemaType.KEYWORD,
                    )
        except Exception as exc:
            logger.error("Failed to ensure collection in Qdrant", extra={"error": str(exc)})
            raise VectorStoreError(f"Qdrant collection configuration failed: {exc}") from exc

    def upsert_chunks(
        self,
        chunks: list[Chunk],
        embeddings: list[list[float]],
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        document_id: str | uuid.UUID,
    ) -> list[str]:
        """
        Store chunk vectors and tenant-isolated metadata into Qdrant.

        Returns:
            list[str]: list of Qdrant point IDs
        """
        if not chunks:
            return []

        self.ensure_collection()
        client = self.get_client()

        org_str = str(organization_id)
        kb_str = str(knowledge_base_id)
        doc_str = str(document_id)

        points: list[qmodels.PointStruct] = []
        point_ids: list[str] = []

        for chunk, embedding in zip(chunks, embeddings, strict=True):
            # Deterministic point ID using UUID
            try:
                point_id = str(uuid.UUID(chunk.chunk_id))
            except (ValueError, AttributeError):
                point_id = str(uuid.uuid4())

            point_ids.append(point_id)

            payload: dict[str, Any] = {
                "organization_id": org_str,
                "knowledge_base_id": kb_str,
                "document_id": doc_str,
                "chunk_id": chunk.chunk_id,
                "chunk_index": chunk.chunk_index,
                "page_number": chunk.page_number,
                "section_heading": chunk.section_heading,
                "content": chunk.content,
                "token_count": chunk.token_count,
                "metadata": chunk.metadata,
            }

            points.append(
                qmodels.PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload,
                )
            )

        try:
            # Batch upsert
            client.upsert(
                collection_name=self.collection_name,
                points=points,
                wait=True,
            )
            logger.info(
                "Indexed chunks into Qdrant",
                extra={
                    "organization_id": org_str,
                    "document_id": doc_str,
                    "chunk_count": len(points),
                },
            )
            return point_ids
        except Exception as exc:
            logger.error("Failed to upsert chunks into Qdrant", extra={"error": str(exc)})
            raise VectorStoreError(f"Qdrant upsert failed: {exc}") from exc

    def delete_document_chunks(
        self,
        organization_id: str | uuid.UUID,
        document_id: str | uuid.UUID,
    ) -> bool:
        """
        Atomically delete all chunks belonging to a document under strict tenant filter.
        """
        self.ensure_collection()
        client = self.get_client()

        org_str = str(organization_id)
        doc_str = str(document_id)

        try:
            client.delete(
                collection_name=self.collection_name,
                points_selector=qmodels.FilterSelector(
                    filter=qmodels.Filter(
                        must=[
                            qmodels.FieldCondition(
                                key="organization_id",
                                match=qmodels.MatchValue(value=org_str),
                            ),
                            qmodels.FieldCondition(
                                key="document_id",
                                match=qmodels.MatchValue(value=doc_str),
                            ),
                        ]
                    )
                ),
                wait=True,
            )
            logger.info(
                "Deleted document chunks from Qdrant",
                extra={"organization_id": org_str, "document_id": doc_str},
            )
            return True
        except Exception as exc:
            logger.error("Failed to delete document chunks from Qdrant", extra={"error": str(exc)})
            return False

    def search_vectors(
        self,
        query_vector: list[float],
        organization_id: str | uuid.UUID,
        knowledge_base_id: str | uuid.UUID,
        limit: int = 10,
        score_threshold: float | None = None,
        document_ids: list[str | uuid.UUID] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Execute dense vector similarity search under strict multi-tenant filtering.
        """
        self.ensure_collection()
        client = self.get_client()

        org_str = str(organization_id)
        kb_str = str(knowledge_base_id)

        must_conditions: list[Any] = [
            qmodels.FieldCondition(
                key="organization_id",
                match=qmodels.MatchValue(value=org_str),
            ),
            qmodels.FieldCondition(
                key="knowledge_base_id",
                match=qmodels.MatchValue(value=kb_str),
            ),
        ]

        if document_ids:
            doc_strs = [str(d) for d in document_ids]
            must_conditions.append(
                qmodels.FieldCondition(
                    key="document_id",
                    match=qmodels.MatchAny(any=doc_strs),
                )
            )

        query_filter = qmodels.Filter(must=must_conditions)

        try:
            float_vector = [float(v) for v in query_vector]
            scored_points = client.search(
                collection_name=self.collection_name,
                query_vector=float_vector,
                query_filter=query_filter,
                limit=limit,
                score_threshold=score_threshold,
                with_payload=True,
            )

            results: list[dict[str, Any]] = []
            for sp in scored_points:
                payload = sp.payload or {}
                results.append(
                    {
                        "point_id": str(sp.id),
                        "score": float(sp.score),
                        "chunk_id": payload.get("chunk_id", str(sp.id)),
                        "content": payload.get("content", ""),
                        "organization_id": payload.get("organization_id", org_str),
                        "knowledge_base_id": payload.get("knowledge_base_id", kb_str),
                        "document_id": payload.get("document_id", ""),
                        "chunk_index": payload.get("chunk_index", 0),
                        "page_number": payload.get("page_number"),
                        "section_heading": payload.get("section_heading"),
                        "token_count": payload.get("token_count", 0),
                        "metadata": payload.get("metadata", {}),
                    }
                )
            return results
        except Exception as exc:
            logger.error("Vector search failed in Qdrant", extra={"error": str(exc)})
            raise VectorStoreError(f"Qdrant vector search failed: {exc}") from exc


# Singleton instance
vector_store = QdrantVectorStore()
