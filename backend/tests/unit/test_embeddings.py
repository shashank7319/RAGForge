"""
Unit Tests for Local BGE Embeddings Generator
"""

from app.rag.embeddings.bge import BGEEmbeddingGenerator


class TestBGEEmbeddings:
    def test_embedding_dimension(self):
        generator = BGEEmbeddingGenerator()
        assert generator.dimension == 384

    def test_generate_single_embedding(self):
        generator = BGEEmbeddingGenerator()
        embeddings = generator.generate_embeddings(
            ["This is a test tender clause for vector indexing."]
        )
        assert len(embeddings) == 1
        assert len(embeddings[0]) == 384
        assert isinstance(embeddings[0][0], float)

    def test_generate_batch_embeddings(self):
        generator = BGEEmbeddingGenerator()
        texts = [
            "Contract clause A: delivery within 30 days.",
            "Contract clause B: payment terms net 60.",
            "Eligibility: ISO 9001 certification required.",
        ]
        embeddings = generator.generate_embeddings(texts)
        assert len(embeddings) == 3
        for emb in embeddings:
            assert len(emb) == 384

    def test_generate_empty_list(self):
        generator = BGEEmbeddingGenerator()
        assert generator.generate_embeddings([]) == []
