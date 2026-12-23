"""
Plain Text and Markdown Document Parser
"""

from pathlib import Path
from typing import Any

from app.core.exceptions import RAGForgeException
from app.rag.parsers.base import BaseParser, ParsedDocument, ParsedPage


class TextParsingError(RAGForgeException):
    def __init__(self, message: str):
        super().__init__(message=message, error_code="TEXT_PARSING_ERROR", status_code=422)


class TextParser(BaseParser):
    """Parses plain text and Markdown files, extracting structure and headings."""

    def parse(self, file_path: Path | str) -> ParsedDocument:
        path = Path(file_path).resolve()
        if not path.exists():
            raise TextParsingError(f"File not found: {path}")

        try:
            # Try utf-8 first, fallback to latin-1
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                content = path.read_text(encoding="latin-1")
        except Exception as exc:
            raise TextParsingError(f"Failed to read text file: {exc}") from exc

        lines = content.splitlines()
        headings: list[str] = []

        # Detect markdown headings
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("#"):
                headings.append(stripped.lstrip("#").strip())

        # Split into logical sections/pages (500 words per logical page)
        words = content.split()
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
                    headings=[h for h in headings if h in page_text] if headings else [],
                )
            )

        metadata: dict[str, Any] = {
            "total_pages": total_pages,
            "char_count": len(content),
            "word_count": len(words),
            "heading_count": len(headings),
        }

        return ParsedDocument(
            filename=path.name,
            file_type=path.suffix.lstrip(".").lower() or "txt",
            pages=pages,
            total_pages=total_pages,
            metadata=metadata,
        )
