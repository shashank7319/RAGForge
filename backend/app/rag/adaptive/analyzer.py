"""
Query Analyzer for Adaptive RAG Retrieval

Classifies user inquiries by intent, detects exact identifiers and clause references,
identifies comparative/multi-part questions, flags numerical/table queries,
and extracts explicit document/section metadata constraints.
"""

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class QueryIntent(StrEnum):
    """Primary intent categories for RAG query routing."""

    EXACT_MATCH = "exact_match"
    CONCEPTUAL = "conceptual"
    COMPARISON = "comparison"
    NUMERICAL_TABLE = "numerical_table"
    METADATA_TARGETED = "metadata_targeted"
    GENERAL = "general"


@dataclass
class AnalyzedQuery:
    """Structured extraction of query characteristics, intent, and constraints."""

    original_query: str
    clean_query: str
    primary_intent: QueryIntent
    secondary_intents: list[QueryIntent] = field(default_factory=list)
    exact_terms: list[str] = field(default_factory=list)
    identifiers: list[str] = field(default_factory=list)
    is_comparison: bool = False
    is_numerical: bool = False
    sub_queries: list[str] = field(default_factory=list)
    extracted_filename: str | None = None
    extracted_section: str | None = None
    confidence: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_query": self.original_query,
            "clean_query": self.clean_query,
            "primary_intent": self.primary_intent.value,
            "secondary_intents": [i.value for i in self.secondary_intents],
            "exact_terms": self.exact_terms,
            "identifiers": self.identifiers,
            "is_comparison": self.is_comparison,
            "is_numerical": self.is_numerical,
            "sub_queries": self.sub_queries,
            "extracted_filename": self.extracted_filename,
            "extracted_section": self.extracted_section,
            "confidence": self.confidence,
        }


class QueryAnalyzer:
    """
    Deterministic rule-based analyzer for fast, zero-latency query classification.
    Avoids expensive LLM calls for intent routing.
    """

    # Clause / section identifiers: "Section 4", "Clause 12.3", "Article 5", "Exhibit B", "Table 3"
    # Matches digits (e.g. 4.2) or single/double letter identifiers (e.g. B, C-1), preventing
    # arbitrary words like "table users" from being falsely parsed as a clause.
    CLAUSE_PATTERN = re.compile(
        r"\b(?:section|sec\.|clause|article|rule|appendix|exhibit|annex|table|part)\s+"
        r"([0-9]+[0-9a-zA-Z\.\-]*|[a-zA-Z]{1,2}(?:\.[0-9]+)?)\b",
        re.IGNORECASE,
    )

    # Formal alphanumeric identifiers: "RFP-2026-09", "ISO-9001", "CONTRACT_V2", "SPEC-4A"
    IDENTIFIER_PATTERN = re.compile(r"\b[A-Z]{2,}[-_][0-9A-Z\-_]+\b")

    # Exact quoted text: "force majeure", "48-month warranty"
    QUOTED_TEXT_PATTERN = re.compile(r'["\']([^"\']{2,})["\']')

    # Explicit document constraints: "in document tender.pdf", "from file rfp.md", "file: specs.pdf"
    DOC_CONSTRAINT_PATTERN = re.compile(
        r"\b(?:in document|in file|from document|from file|document|file|in)\s*(?::|\s)\s*"
        r"([a-zA-Z0-9_\-\.]+\.(?:pdf|docx|txt|md))\b",
        re.IGNORECASE,
    )

    # Explicit section constraints: "in section 4", "under clause 12"
    SECTION_CONSTRAINT_PATTERN = re.compile(
        r"\b(?:in|under)\s+(?:the\s+)?(section\s+[0-9a-zA-Z\.\-]+|clause\s+[0-9a-zA-Z\.\-]+)",
        re.IGNORECASE,
    )

    # Comparative / multi-part query indicators
    COMPARISON_PATTERNS = [
        re.compile(
            r"\b(?:compare|comparison|versus|vs\.?|differ(?:s|ence)?\s+between)\b", re.IGNORECASE
        ),
        re.compile(
            r"\b(?:how does .+ compare to|how do .+ differ from|pros and cons)\b", re.IGNORECASE
        ),
        re.compile(r"\b(?:contrast|on the other hand|as opposed to)\b", re.IGNORECASE),
    ]

    # Numerical, financial, and quantitative indicators
    NUMERICAL_PATTERNS = [
        re.compile(
            r"\b(?:how many|how much|cost|price|budget|fee|total|penalty|amount|sum)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(?:percentage|percent|rate|ratio|threshold|limit|minimum|maximum|cap)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(?:score|points|weight|metric|formula|tabular|data table|pricing table)\b"
            r"|\btable\s+(?:[0-9]+[a-zA-Z]*|[a-zA-Z]{1,2})\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"[$€£¥%]\s*\d+|\b\d+\s*(?:days|months|years|hours|weeks|percent|usd|eur|inr)\b",
            re.IGNORECASE,
        ),
    ]

    # Conceptual and open-ended explanatory indicators
    CONCEPTUAL_PATTERNS = [
        re.compile(
            r"\b(?:explain|describe|overview|philosophy|approach|methodology|concept)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(?:what is the purpose of|summarize|summary|background|principles)\b", re.IGNORECASE
        ),
        re.compile(r"\b(?:what does .+ mean|how does .+ work|in general)\b", re.IGNORECASE),
    ]

    def analyze(self, query: str) -> AnalyzedQuery:
        """Analyze query string and extract intent, identifiers, and constraints."""
        trimmed_query = query.strip()
        if not trimmed_query:
            return AnalyzedQuery(
                original_query="",
                clean_query="",
                primary_intent=QueryIntent.GENERAL,
            )

        exact_terms: list[str] = []
        identifiers: list[str] = []
        secondary_intents: list[QueryIntent] = []

        # 1. Extract quoted terms
        for match in self.QUOTED_TEXT_PATTERN.finditer(trimmed_query):
            exact_terms.append(match.group(1).strip())

        # 2. Extract clause numbers
        for match in self.CLAUSE_PATTERN.finditer(trimmed_query):
            full_clause = match.group(0).strip()
            exact_terms.append(full_clause)

        # 3. Extract formal alphanumeric identifiers
        for match in self.IDENTIFIER_PATTERN.finditer(trimmed_query):
            identifiers.append(match.group(0).strip())

        # 4. Extract explicit metadata constraints (filename and section)
        extracted_filename: str | None = None
        doc_match = self.DOC_CONSTRAINT_PATTERN.search(trimmed_query)
        if doc_match:
            extracted_filename = doc_match.group(1).strip()

        extracted_section: str | None = None
        sec_match = self.SECTION_CONSTRAINT_PATTERN.search(trimmed_query)
        if sec_match:
            extracted_section = sec_match.group(1).strip()

        # Clean query by stripping metadata directives if present
        clean_query = trimmed_query
        if extracted_filename:
            clean_query = self.DOC_CONSTRAINT_PATTERN.sub("", clean_query)
        clean_query = re.sub(r"\s+", " ", clean_query).strip()

        # 5. Check intent patterns
        is_comparison = any(p.search(trimmed_query) for p in self.COMPARISON_PATTERNS)
        is_numerical = any(p.search(trimmed_query) for p in self.NUMERICAL_PATTERNS)
        is_conceptual = any(p.search(trimmed_query) for p in self.CONCEPTUAL_PATTERNS)

        # Classify primary and secondary intents
        primary_intent = QueryIntent.GENERAL

        if extracted_filename:
            primary_intent = QueryIntent.METADATA_TARGETED
            if is_comparison:
                secondary_intents.append(QueryIntent.COMPARISON)
            if is_numerical:
                secondary_intents.append(QueryIntent.NUMERICAL_TABLE)
            if exact_terms or identifiers:
                secondary_intents.append(QueryIntent.EXACT_MATCH)
        elif is_comparison:
            primary_intent = QueryIntent.COMPARISON
            if is_numerical:
                secondary_intents.append(QueryIntent.NUMERICAL_TABLE)
            if exact_terms or identifiers:
                secondary_intents.append(QueryIntent.EXACT_MATCH)
            if is_conceptual:
                secondary_intents.append(QueryIntent.CONCEPTUAL)
        elif is_numerical:
            primary_intent = QueryIntent.NUMERICAL_TABLE
            if exact_terms or identifiers:
                secondary_intents.append(QueryIntent.EXACT_MATCH)
            if is_conceptual:
                secondary_intents.append(QueryIntent.CONCEPTUAL)
        elif exact_terms or identifiers:
            primary_intent = QueryIntent.EXACT_MATCH
            if is_conceptual:
                secondary_intents.append(QueryIntent.CONCEPTUAL)
        elif is_conceptual:
            primary_intent = QueryIntent.CONCEPTUAL

        # Calculate confidence
        confidence = 0.95 if primary_intent != QueryIntent.GENERAL else 0.80

        return AnalyzedQuery(
            original_query=trimmed_query,
            clean_query=clean_query or trimmed_query,
            primary_intent=primary_intent,
            secondary_intents=secondary_intents,
            exact_terms=exact_terms,
            identifiers=identifiers,
            is_comparison=is_comparison,
            is_numerical=is_numerical,
            extracted_filename=extracted_filename,
            extracted_section=extracted_section,
            confidence=confidence,
        )
