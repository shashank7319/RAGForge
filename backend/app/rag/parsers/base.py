"""
Base Document Parser Definitions
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ParsedPage:
    """Represents a single parsed page or logical section of a document."""

    page_number: int
    text: str
    headings: list[str] = field(default_factory=list)
    tables: list[list[list[str]]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ParsedDocument:
    """Represents the complete parsed structure of a document."""

    filename: str
    file_type: str
    pages: list[ParsedPage]
    total_pages: int
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def full_text(self) -> str:
        """Concatenate text from all pages."""
        return "\n\n".join(page.text for page in self.pages if page.text)


class BaseParser(ABC):
    """Abstract base class for all file format parsers."""

    @abstractmethod
    def parse(self, file_path: Path | str) -> ParsedDocument:
        """Parse file into structured pages, headings, and metadata."""
        pass
