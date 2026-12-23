"""
Unit Tests for Document Parsers (PDF, DOCX, TXT, MD)
"""

from pathlib import Path

import pytest

from app.rag.parsers.docx import DocxParser
from app.rag.parsers.factory import UnsupportedFileTypeError, get_parser_for_file
from app.rag.parsers.pdf import PDFParser
from app.rag.parsers.text import TextParser


class TestTextParser:
    def test_parse_plain_text(self, tmp_path: Path) -> None:
        file_path = tmp_path / "sample.txt"
        file_path.write_text("This is a simple text document.\nIt has two lines.", encoding="utf-8")

        parser = TextParser()
        doc = parser.parse(file_path)

        assert doc.filename == "sample.txt"
        assert doc.file_type == "txt"
        assert doc.total_pages == 1
        assert "This is a simple text document." in doc.full_text

    def test_parse_markdown_headings(self, tmp_path: Path) -> None:
        file_path = tmp_path / "guide.md"
        content = "# Introduction\n\nWelcome to RAGForge.\n\n## Architecture\n\nModular monolith."
        file_path.write_text(content, encoding="utf-8")

        parser = TextParser()
        doc = parser.parse(file_path)

        assert doc.filename == "guide.md"
        assert doc.file_type == "md"
        assert doc.metadata.get("heading_count", 0) >= 1
        assert any("Introduction" in h for h in doc.pages[0].headings)
        assert "Welcome to RAGForge" in doc.full_text


class TestDocxParser:
    def test_parse_docx_file(self, tmp_path: Path) -> None:
        import docx

        file_path = tmp_path / "tender.docx"
        doc_obj = docx.Document()
        doc_obj.add_heading("Section 1: Scope of Work", level=1)
        doc_obj.add_paragraph("The contractor shall deliver high-performance RAG capabilities.")

        # Add table
        table = doc_obj.add_table(rows=2, cols=2)
        table.rows[0].cells[0].text = "Item"
        table.rows[0].cells[1].text = "Quantity"
        table.rows[1].cells[0].text = "Server"
        table.rows[1].cells[1].text = "5"
        doc_obj.save(str(file_path))

        parser = DocxParser()
        doc = parser.parse(file_path)

        assert doc.filename == "tender.docx"
        assert doc.file_type == "docx"
        assert "Section 1: Scope of Work" in doc.full_text
        assert "Server" in doc.full_text


class TestPDFParser:
    def test_parse_synthetic_pdf(self, tmp_path: Path) -> None:

        from pypdf import PdfWriter

        file_path = tmp_path / "test.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        with open(file_path, "wb") as f:
            writer.write(f)

        parser = PDFParser(min_chars_per_page=10)
        doc = parser.parse(file_path)

        assert doc.filename == "test.pdf"
        assert doc.file_type == "pdf"
        assert doc.total_pages == 1


class TestParserFactory:
    def test_selects_correct_parser(self):
        assert isinstance(get_parser_for_file("doc.pdf"), PDFParser)
        assert isinstance(get_parser_for_file("doc.docx"), DocxParser)
        assert isinstance(get_parser_for_file("doc.txt"), TextParser)
        assert isinstance(get_parser_for_file("doc.md"), TextParser)

    def test_unsupported_file_type_raises(self):
        with pytest.raises(UnsupportedFileTypeError):
            get_parser_for_file("spreadsheet.xlsx")
