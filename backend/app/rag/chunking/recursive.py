"""
Recursive Token Chunker

Implements a reliable recursive baseline that splits text along natural boundaries
(paragraphs, sentences, clauses) while strictly preserving page references and headings.
"""

from app.rag.chunking.base import BaseChunker, Chunk
from app.rag.parsers.base import ParsedDocument


def estimate_tokens(text: str) -> int:
    """Fast estimation of token count (~4 characters per token on average)."""
    if not text:
        return 0
    words = len(text.split())
    char_estimate = len(text) // 4
    return max(words, char_estimate)


class RecursiveTokenChunker(BaseChunker):
    """
    Splits document pages recursively:
    1. Paragraphs (double newlines)
    2. Sentences (single newlines / periods)
    3. Words (spaces)
    Respects chunk_size and chunk_overlap, tagging each chunk with its source page.
    """

    def __init__(self, separators: list[str] | None = None):
        self.separators = separators or ["\n\n", "\n", ". ", "; ", ", ", " "]

    def chunk(
        self,
        parsed_doc: ParsedDocument,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ) -> list[Chunk]:
        chunks: list[Chunk] = []
        chunk_index = 0
        current_heading: str | None = None

        for page in parsed_doc.pages:
            if not page.text.strip():
                continue

            # Update heading if page introduces new headings
            if page.headings:
                current_heading = page.headings[0]

            page_chunks = self._chunk_text(
                text=page.text,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )

            for text_chunk in page_chunks:
                # Check if chunk starts with a heading candidate
                first_line = text_chunk.splitlines()[0].strip() if text_chunk else ""
                if first_line.startswith("#") or (len(first_line) < 80 and first_line.isupper()):
                    current_heading = first_line.lstrip("#").strip()

                chunk = Chunk(
                    chunk_index=chunk_index,
                    content=text_chunk,
                    token_count=estimate_tokens(text_chunk),
                    page_number=page.page_number,
                    section_heading=current_heading,
                    metadata={
                        "filename": parsed_doc.filename,
                        "file_type": parsed_doc.file_type,
                        "page_number": page.page_number,
                    },
                )
                chunks.append(chunk)
                chunk_index += 1

        return chunks

    def _chunk_text(
        self,
        text: str,
        chunk_size: int,
        chunk_overlap: int,
    ) -> list[str]:
        """Recursively split text within target token/character limits."""
        # Convert target tokens to target characters (~4 chars per token)
        target_char_size = chunk_size * 4
        overlap_chars = chunk_overlap * 4

        if len(text) <= target_char_size:
            return [text.strip()] if text.strip() else []

        splits = self._split_text_with_separators(text, self.separators, target_char_size)
        return self._merge_splits(splits, target_char_size, overlap_chars)

    def _split_text_with_separators(
        self, text: str, separators: list[str], max_size: int
    ) -> list[str]:
        final_chunks: list[str] = []
        separator = separators[-1]
        new_separators: list[str] = []

        for i, sep in enumerate(separators):
            if sep == "":
                separator = ""
                break
            if sep in text:
                separator = sep
                new_separators = separators[i + 1 :]
                break

        splits = text.split(separator) if separator else list(text)

        for s in splits:
            if not s:
                continue
            if len(s) <= max_size:
                final_chunks.append(s)
            elif new_separators:
                final_chunks.extend(self._split_text_with_separators(s, new_separators, max_size))
            else:
                final_chunks.append(s)

        return final_chunks

    def _merge_splits(self, splits: list[str], max_size: int, overlap: int) -> list[str]:
        merged: list[str] = []
        current: list[str] = []
        current_len = 0

        for s in splits:
            s_len = len(s)
            if current_len + s_len > max_size and current:
                doc = " ".join(current).strip()
                if doc:
                    merged.append(doc)
                # Keep overlap from the end of current
                while current and current_len > overlap:
                    removed = current.pop(0)
                    current_len -= len(removed) + 1

            current.append(s)
            current_len += s_len + 1

        if current:
            doc = " ".join(current).strip()
            if doc:
                merged.append(doc)

        return merged
