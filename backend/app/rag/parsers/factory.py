"""
Document Parser Factory
"""

from pathlib import Path

from app.core.exceptions import RAGForgeException
from app.rag.parsers.base import BaseParser
from app.rag.parsers.docx import DocxParser
from app.rag.parsers.pdf import PDFParser
from app.rag.parsers.text import TextParser


class UnsupportedFileTypeError(RAGForgeException):
    def __init__(self, extension: str):
        super().__init__(
            message=f"Unsupported file extension: '{extension}'. Supported: pdf, docx, txt, md",
            error_code="UNSUPPORTED_FILE_TYPE",
            status_code=400,
        )


def get_parser_for_file(file_path: Path | str) -> BaseParser:
    """Return appropriate parser instance based on file extension."""
    suffix = Path(file_path).suffix.lstrip(".").lower()

    if suffix == "pdf":
        return PDFParser()
    elif suffix == "docx":
        return DocxParser()
    elif suffix in {"txt", "md"}:
        return TextParser()
    else:
        raise UnsupportedFileTypeError(suffix)
