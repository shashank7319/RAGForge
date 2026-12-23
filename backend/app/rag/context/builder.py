"""
Context Builder for Evidence Grounding

Assembles retrieved passages into a structured, injection-resistant context block
while strictly respecting token budgets and tracking citation coordinates.
"""

from dataclasses import dataclass, field
from typing import Any

from app.rag.retrievers.base import RetrievedChunk


@dataclass
class CitationMetadata:
    """Citation coordinates linking model answers back to original document locations."""

    source_id: int
    chunk_id: str
    document_id: str
    filename: str
    document_title: str
    page_number: int | None = None
    section_heading: str | None = None
    snippet: str = ""
    score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "filename": self.filename,
            "document_title": self.document_title,
            "page_number": self.page_number,
            "section_heading": self.section_heading,
            "snippet": self.snippet,
            "score": self.score,
        }


@dataclass
class BuiltContext:
    """Result of context assembly for prompt injection."""

    context_str: str
    sources: list[CitationMetadata] = field(default_factory=list)
    total_tokens: int = 0
    chunks_included: int = 0


def _estimate_tokens(text: str) -> int:
    """Approximate token count (1 token ~= 4 characters / 0.75 words)."""
    return max(1, len(text) // 4)


def _sanitize_untrusted_content(text: str) -> str:
    """
    Defend against prompt injection in retrieved document text.
    Neutralizes attempts to escape context delimiters or override system directives.
    """
    sanitized = text.replace("</retrieved_evidence>", "[ESCAPED_TAG]")
    sanitized = sanitized.replace("<retrieved_evidence>", "[ESCAPED_TAG]")
    return sanitized.strip()


class ContextBuilder:
    """
    Constructs an evidence context block respecting a maximum token budget.
    """

    def __init__(self, max_tokens: int = 2048):
        self.max_tokens = max_tokens

    def build_context(self, chunks: list[RetrievedChunk]) -> BuiltContext:
        if not chunks:
            return BuiltContext(
                context_str="NO_DOCUMENTS_RETRIEVED",
                sources=[],
                total_tokens=0,
                chunks_included=0,
            )

        context_parts: list[str] = []
        sources: list[CitationMetadata] = []
        budget_remaining = self.max_tokens

        context_parts.append("<retrieved_evidence>")

        for idx, chunk in enumerate(chunks, start=1):
            chunk_tokens = chunk.token_count or _estimate_tokens(chunk.content)
            if chunk_tokens > budget_remaining and sources:
                # Token budget reached; stop including further chunks
                break

            doc_title = (
                chunk.document_title
                or chunk.metadata.get("title")
                or chunk.filename
                or "Unknown Document"
            )
            filename = chunk.filename or chunk.metadata.get("original_filename") or "document"

            # Build source header
            meta_parts: list[str] = [f'Document: "{filename}"']
            if chunk.page_number is not None:
                meta_parts.append(f"Page: {chunk.page_number}")
            if chunk.section_heading:
                meta_parts.append(f'Section: "{chunk.section_heading}"')

            header = f"[SOURCE {idx}] " + ", ".join(meta_parts)
            clean_content = _sanitize_untrusted_content(chunk.content)

            part_text = f"{header}\nEvidence:\n{clean_content}\n---"
            context_parts.append(part_text)

            # Snippet: first 500 chars
            snippet = clean_content[:500] + ("..." if len(clean_content) > 500 else "")

            sources.append(
                CitationMetadata(
                    source_id=idx,
                    chunk_id=chunk.chunk_id,
                    document_id=chunk.document_id,
                    filename=filename,
                    document_title=doc_title,
                    page_number=chunk.page_number,
                    section_heading=chunk.section_heading,
                    snippet=snippet,
                    score=chunk.score,
                )
            )

            budget_remaining -= chunk_tokens

        context_parts.append("</retrieved_evidence>")
        final_context = "\n\n".join(context_parts)
        total_tokens = _estimate_tokens(final_context)

        return BuiltContext(
            context_str=final_context,
            sources=sources,
            total_tokens=total_tokens,
            chunks_included=len(sources),
        )
