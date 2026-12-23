"""
DOCX Document Parser

Extracts text, headings, and tables from Microsoft Word (.docx) documents.
"""

from pathlib import Path
from typing import Any

from docx import Document as DocxReader

from app.core.exceptions import RAGForgeException
from app.rag.parsers.base import BaseParser, ParsedDocument, ParsedPage


class DocxParsingError(RAGForgeException):
    def __init__(self, message: str):
        super().__init__(message=message, error_code="DOCX_PARSING_ERROR", status_code=422)


class DocxParser(BaseParser):
    """Parses Word .docx documents into structured sections and tables."""

    def parse(self, file_path: Path | str) -> ParsedDocument:
        path = Path(file_path).resolve()
        if not path.exists():
            raise DocxParsingError(f"File not found: {path}")

        try:
            doc = DocxReader(str(path))
        except Exception as exc:
            raise DocxParsingError(f"Failed to read DOCX file: {exc}") from exc

        # Extract paragraphs and headings
        full_text_blocks: list[str] = []
        headings: list[str] = []

        for p in doc.paragraphs:
            text = p.text.strip()
            if not text:
                continue

            # Heading styles
            if p.style and p.style.name and p.style.name.startswith("Heading"):
                headings.append(text)
                full_text_blocks.append(f"\n## {text}\n")
            else:
                full_text_blocks.append(text)

        # Extract tables
        tables_data: list[list[list[str]]] = []
        for table in doc.tables:
            table_rows: list[list[str]] = []
            for row in table.rows:
                row_cells = [cell.text.strip() for cell in row.cells]
                if any(row_cells):
                    table_rows.append(row_cells)

            if table_rows:
                tables_data.append(table_rows)
                # Append markdown table representation
                header_line = " | ".join(table_rows[0])
                separator_line = " | ".join(["---"] * len(table_rows[0]))
                body_lines = [" | ".join(row) for row in table_rows[1:]]
                table_md = "\n".join(
                    [f"| {header_line} |", f"| {separator_line} |"]
                    + [f"| {b} |" for b in body_lines]
                )
                full_text_blocks.append(f"\n{table_md}\n")

        full_text = "\n\n".join(full_text_blocks)

        # Split into estimated pages (approx 500 words per page)
        words = full_text.split()
        words_per_page = 500
        total_pages = max(1, (len(words) + words_per_page - 1) // words_per_page)

        pages: list[ParsedPage] = []
        for p_idx in range(total_pages):
            start = p_idx * words_per_page
            end = start + words_per_page
            page_text = " ".join(words[start:end])
            pages.append(
                ParsedPage(
                    page_number=p_idx + 1,
                    text=page_text,
                    headings=headings if p_idx == 0 else [],
                    tables=tables_data if p_idx == 0 else [],
                )
            )

        metadata: dict[str, Any] = {
            "total_pages": total_pages,
            "heading_count": len(headings),
            "table_count": len(tables_data),
        }

        return ParsedDocument(
            filename=path.name,
            file_type="docx",
            pages=pages,
            total_pages=total_pages,
            metadata=metadata,
        )
