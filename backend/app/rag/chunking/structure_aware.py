"""
Structure-Aware Document Chunker

Chunks along document structural boundaries (headings, sections, tables) before
applying recursive splitting, maintaining heading context across nested chunks.
"""

import re

from app.rag.chunking.base import BaseChunker, Chunk
from app.rag.chunking.recursive import RecursiveTokenChunker, estimate_tokens
from app.rag.parsers.base import ParsedDocument


class StructureAwareChunker(BaseChunker):
    """
    Structure-aware chunker that identifies logical sections based on headings
    (# Heading in markdown, bold/caps in PDFs, styles in docx).
    Preserves heading hierarchy in chunk metadata.
    """

    def __init__(self):
        self.fallback_chunker = RecursiveTokenChunker()

    def chunk(
        self,
        parsed_doc: ParsedDocument,
        chunk_size: int = 512,
        chunk_overlap: int = 50,
    ) -> list[Chunk]:
        # If document has clear pages with headings, chunk page by page
        # Otherwise fallback to recursive chunker
        chunks: list[Chunk] = []
        chunk_index = 0

        heading_pattern = re.compile(r"^(#{1,6}\s+.+|[A-Z0-9\.\-\s]{3,80}:?$)", re.MULTILINE)

        for page in parsed_doc.pages:
            if not page.text.strip():
                continue

            text = page.text
            # Identify section splits
            sections = heading_pattern.split(text)
            current_heading: str | None = page.headings[0] if page.headings else None

            # Process sections
            buffer = ""
            for item in sections:
                if not item or not item.strip():
                    continue

                stripped = item.strip()
                if heading_pattern.match(stripped):
                    # Flush previous buffer
                    if buffer.strip():
                        sub_chunks = self.fallback_chunker._chunk_text(
                            buffer.strip(), chunk_size, chunk_overlap
                        )
                        for sc in sub_chunks:
                            chunks.append(
                                Chunk(
                                    chunk_index=chunk_index,
                                    content=sc,
                                    token_count=estimate_tokens(sc),
                                    page_number=page.page_number,
                                    section_heading=current_heading,
                                    metadata={"structure": "section"},
                                )
                            )
                            chunk_index += 1
                        buffer = ""
                    current_heading = stripped.lstrip("#").strip()
                else:
                    buffer += "\n" + stripped

            # Flush remaining buffer
            if buffer.strip():
                sub_chunks = self.fallback_chunker._chunk_text(
                    buffer.strip(), chunk_size, chunk_overlap
                )
                for sc in sub_chunks:
                    chunks.append(
                        Chunk(
                            chunk_index=chunk_index,
                            content=sc,
                            token_count=estimate_tokens(sc),
                            page_number=page.page_number,
                            section_heading=current_heading,
                            metadata={"structure": "body"},
                        )
                    )
                    chunk_index += 1

        # Fallback if no structure chunks generated
        if not chunks:
            return self.fallback_chunker.chunk(parsed_doc, chunk_size, chunk_overlap)

        return chunks
