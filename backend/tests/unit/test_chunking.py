"""
Unit Tests for Document Chunking Strategies
"""

from app.rag.chunking.factory import get_chunker
from app.rag.chunking.recursive import RecursiveTokenChunker, estimate_tokens
from app.rag.chunking.structure_aware import StructureAwareChunker
from app.rag.parsers.base import ParsedDocument, ParsedPage


class TestRecursiveTokenChunker:
    def test_estimate_tokens(self):
        text = "This is a test sentence with eight words."
        tokens = estimate_tokens(text)
        assert tokens >= 8

    def test_chunking_short_document(self):
        page = ParsedPage(page_number=1, text="Short content that fits in one chunk.")
        doc = ParsedDocument(filename="short.txt", file_type="txt", pages=[page], total_pages=1)

        chunker = RecursiveTokenChunker()
        chunks = chunker.chunk(doc, chunk_size=512, chunk_overlap=50)

        assert len(chunks) == 1
        assert chunks[0].page_number == 1
        assert chunks[0].content == "Short content that fits in one chunk."
        assert chunks[0].chunk_index == 0

    def test_chunking_long_document_splits(self):
        paragraphs = [f"Paragraph {i} has content that makes the length large." for i in range(50)]
        page = ParsedPage(page_number=1, text="\n\n".join(paragraphs))
        doc = ParsedDocument(filename="long.txt", file_type="txt", pages=[page], total_pages=1)

        chunker = RecursiveTokenChunker()
        chunks = chunker.chunk(doc, chunk_size=60, chunk_overlap=10)

        assert len(chunks) > 1
        for i, chunk in enumerate(chunks):
            assert chunk.chunk_index == i
            assert chunk.page_number == 1
            assert chunk.token_count > 0


class TestStructureAwareChunker:
    def test_chunking_preserves_section_headings(self):
        content = (
            "# Eligibility Criteria\n"
            "Contractor must have 5 years experience in enterprise IT.\n\n"
            "# Financial Requirements\n"
            "Annual turnover must exceed $10M USD."
        )
        page = ParsedPage(page_number=1, text=content, headings=["Eligibility Criteria"])
        doc = ParsedDocument(filename="tender.md", file_type="md", pages=[page], total_pages=1)

        chunker = StructureAwareChunker()
        chunks = chunker.chunk(doc, chunk_size=200, chunk_overlap=20)

        assert len(chunks) >= 1
        headings_found = [c.section_heading for c in chunks if c.section_heading]
        assert len(headings_found) > 0


class TestChunkerFactory:
    def test_factory_returns_expected_types(self):
        assert isinstance(get_chunker("recursive"), RecursiveTokenChunker)
        assert isinstance(get_chunker("structure_aware"), StructureAwareChunker)
        assert isinstance(get_chunker("unknown_default"), RecursiveTokenChunker)
