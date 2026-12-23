"""
PDF Document Parser

Extracts text, page numbers, and basic structure from PDF documents using pypdf.
Includes graceful OCR fallback detection when extracted text is insufficient.
"""

from pathlib import Path
from typing import Any

from pypdf import PdfReader

from app.core.exceptions import RAGForgeException
from app.core.logging import get_logger
from app.rag.parsers.base import BaseParser, ParsedDocument, ParsedPage

logger = get_logger(__name__)


class PDFParsingError(RAGForgeException):
    def __init__(self, message: str):
        super().__init__(message=message, error_code="PDF_PARSING_ERROR", status_code=422)


class PDFParser(BaseParser):
    """Parses PDF documents into structured pages and text."""

    def __init__(self, min_chars_per_page: int = 50):
        self.min_chars_per_page = min_chars_per_page

    def parse(self, file_path: Path | str) -> ParsedDocument:
        path = Path(file_path).resolve()
        if not path.exists():
            raise PDFParsingError(f"File not found: {path}")

        try:
            reader = PdfReader(str(path))
        except Exception as exc:
            raise PDFParsingError(f"Failed to read PDF file: {exc}") from exc

        total_pages = len(reader.pages)
        if total_pages == 0:
            raise PDFParsingError("PDF file contains no pages")

        pages: list[ParsedPage] = []
        sparse_page_count = 0

        # Extract document level metadata
        pdf_meta: Any = reader.metadata or {}
        doc_metadata: dict[str, Any] = {
            "title": getattr(pdf_meta, "title", None),
            "author": getattr(pdf_meta, "author", None),
            "creator": getattr(pdf_meta, "creator", None),
            "total_pages": total_pages,
            "ocr_applied": False,
        }

        for idx, page in enumerate(reader.pages):
            page_num = idx + 1
            try:
                page_text = page.extract_text() or ""
            except Exception as page_exc:
                logger.warning(
                    "Error extracting text from page",
                    extra={"page": page_num, "error": str(page_exc)},
                )
                page_text = ""

            cleaned_text = page_text.strip()

            # Check if page text is sparse (scanned page indicator)
            if len(cleaned_text) < self.min_chars_per_page:
                sparse_page_count += 1
                ocr_text = self._attempt_ocr(page, page_num)
                if ocr_text:
                    cleaned_text = ocr_text
                    doc_metadata["ocr_applied"] = True

            # Extract basic heading candidates (lines starting with uppercase/numbers)
            headings: list[str] = []
            for line in cleaned_text.splitlines()[:5]:
                stripped = line.strip()
                if (
                    stripped
                    and len(stripped) < 100
                    and (stripped.isupper() or stripped[0].isdigit())
                ):
                    headings.append(stripped)

            pages.append(
                ParsedPage(
                    page_number=page_num,
                    text=cleaned_text,
                    headings=headings,
                    metadata={"char_count": len(cleaned_text)},
                )
            )

        if sparse_page_count > 0 and not doc_metadata.get("ocr_applied"):
            doc_metadata["ocr_warning"] = (
                f"{sparse_page_count} of {total_pages} pages contain minimal text. "
                "Document may be scanned or image-heavy."
            )

        return ParsedDocument(
            filename=path.name,
            file_type="pdf",
            pages=pages,
            total_pages=total_pages,
            metadata=doc_metadata,
        )

    def _attempt_ocr(self, page: Any, page_num: int) -> str | None:
        """
        Attempts OCR on a sparse page if OCR libraries are present.
        Gracefully returns None with warning if OCR dependencies are unavailable.
        """
        try:
            import pytesseract  # type: ignore[import-untyped,import-not-found]
            from PIL import Image

            # If page contains images, attempt extraction
            if hasattr(page, "images") and page.images:
                ocr_parts: list[str] = []
                for img in page.images:
                    try:
                        import io

                        pil_image = Image.open(io.BytesIO(img.data))
                        text = pytesseract.image_to_string(pil_image)
                        if text and text.strip():
                            ocr_parts.append(text.strip())
                    except Exception:
                        continue
                if ocr_parts:
                    return "\n\n".join(ocr_parts)
        except (ImportError, Exception) as exc:
            logger.debug(
                "OCR not available or failed for page", extra={"page": page_num, "error": str(exc)}
            )
        return None
