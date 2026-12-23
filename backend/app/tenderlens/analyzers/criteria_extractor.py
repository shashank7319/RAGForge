"""
Criteria and Requirement Extractor for TenderLens

Extracts structured eligibility, technical, financial, experience, and compliance
requirements from tender document chunks or full text.
Preserves source clauses, page references, and extraction confidence/uncertainty.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.tenderlens.analyzers.deterministic_evaluator import DeterministicEvaluator


@dataclass
class ExtractedRequirement:
    """Structured representation of an extracted tender requirement."""

    category: str  # eligibility, technical, financial, experience, compliance
    clause_number: str
    title: str
    description: str
    mandatory: bool = True
    required_value: float | None = None
    unit: str | None = None
    comparison_operator: str | None = None
    source_page: int | None = None
    source_section: str | None = None
    source_clause_text: str | None = None
    confidence_score: float = 1.0
    uncertainty_notes: str | None = None


class CriteriaExtractor:
    """
    Analyzes tender document passages to extract structured criteria.
    Combines rule-based regex section parsing with deterministic numeric extraction.
    """

    # Clause identification patterns
    CLAUSE_PATTERN = re.compile(
        r"(?:clause|section|item|para|article)?\s*(\d+(?:\.\d+)*(?:\([a-z0-9]+\))?)",
        re.IGNORECASE,
    )

    # Category keyword indicators
    CATEGORY_INDICATORS: dict[str, list[str]] = {
        "financial": [
            "turnover",
            "net worth",
            "financial standing",
            "balance sheet",
            "solvency",
            "crore",
            "lakh",
            "working capital",
            "bank guarantee",
            "emd",
            "earnest money",
        ],
        "experience": [
            "experience",
            "past experience",
            "years of experience",
            "track record",
            "completed works",
            "similar contracts",
            "executed projects",
            "prior work",
            "years in business",
        ],
        "technical": [
            "technical capability",
            "specifications",
            "equipment",
            "machinery",
            "key personnel",
            "software",
            "system architecture",
            "methodology",
            "performance criteria",
        ],
        "compliance": [
            "iso",
            "certification",
            "undertaking",
            "statutory",
            "pf registration",
            "esi",
            "gstin",
            "pan card",
            "blacklisting",
            "non-debarment",
            "labor license",
        ],
        "eligibility": [
            "eligibility criteria",
            "qualifying requirements",
            "minimum eligibility",
            "bidder eligibility",
            "incorporation",
            "joint venture",
            "consortium",
        ],
    }

    # Indicators of optional/non-mandatory requirements
    OPTIONAL_INDICATORS = [
        "desirable",
        "preferable",
        "preferred",
        "optional",
        "may also provide",
        "good to have",
        "advantageous",
    ]

    # Indicators of ambiguity / OCR uncertainty
    AMBIGUITY_INDICATORS = [
        "approximately",
        "at the discretion of",
        "subject to change",
        "as per prevailing norms",
        "may be relaxed",
        "to be decided",
    ]

    @classmethod
    def detect_category(cls, text: str) -> str:
        """Classify clause text into standard tender category."""
        text_lower = text.lower()
        scores: dict[str, int] = dict.fromkeys(cls.CATEGORY_INDICATORS, 0)

        for cat, keywords in cls.CATEGORY_INDICATORS.items():
            for kw in keywords:
                if kw in text_lower:
                    scores[cat] += 1

        best_cat = max(scores, key=lambda k: scores[k])
        if scores[best_cat] > 0:
            return best_cat
        return "eligibility"

    @classmethod
    def extract_from_chunk(
        cls,
        text: str,
        chunk_metadata: dict[str, Any] | None = None,
    ) -> list[ExtractedRequirement]:
        """
        Extract requirements from an individual chunk or passage.
        """
        metadata = chunk_metadata or {}
        page_num = metadata.get("page_number") or metadata.get("page")
        section = metadata.get("section") or metadata.get("heading") or "General Specifications"

        # Split chunk into candidate clause paragraphs on blank lines or clause headers
        split_pattern = r"(?:\r?\n\s*\r?\n|(?<=\n)(?=(?:clause|section|item|para)\s+\d+))"
        paragraphs = [
            p.strip()
            for p in re.split(split_pattern, text, flags=re.IGNORECASE)
            if len(p.strip()) > 20
        ]
        results: list[ExtractedRequirement] = []

        for p in paragraphs:
            req = cls._parse_candidate_paragraph(p, page_num, section)
            if req:
                results.append(req)

        return results

    @classmethod
    def _parse_candidate_paragraph(
        cls,
        paragraph: str,
        page_num: int | None,
        section: str | None,
    ) -> ExtractedRequirement | None:
        """Parse a candidate paragraph into an ExtractedRequirement."""
        p_lower = paragraph.lower()

        # Check if this paragraph contains requirement keywords
        kw_found = any(kw in p_lower for kws in cls.CATEGORY_INDICATORS.values() for kw in kws)
        term_found = any(
            t in p_lower for t in ["shall", "must", "required to", "minimum", "at least"]
        )

        if not (kw_found or term_found):
            return None

        # 1. Clause Number
        clause_match = cls.CLAUSE_PATTERN.search(paragraph[:50])
        clause_no = clause_match.group(0).strip() if clause_match else "General Clause"

        # 2. Category
        category = cls.detect_category(paragraph)

        # 3. Mandatory vs Optional
        mandatory = not any(ind in p_lower for ind in cls.OPTIONAL_INDICATORS)

        # 4. Numeric Threshold & Units
        req_val: float | None = None
        unit: str | None = None
        op: str | None = None

        if category == "financial" or "turnover" in p_lower:
            req_val = DeterministicEvaluator.parse_financial_value(paragraph)
            if req_val is not None:
                has_inr = any(s in p_lower for s in ["rs", "inr", "crore", "lakh", "₹"])
                unit = "INR" if has_inr else "USD"
                op = "gte"
        elif category == "experience" or "experience" in p_lower:
            req_val = DeterministicEvaluator.parse_years_or_count(paragraph)
            if req_val is not None:
                unit = "years" if "year" in p_lower else "projects"
                op = "gte"

        # 5. Title generation
        first_line = paragraph.split("\n")[0].strip()
        if len(first_line) > 10:
            title = first_line[:120]
        else:
            title = f"{category.capitalize()} Requirement ({clause_no})"

        # 6. Confidence & Uncertainty Scoring
        confidence = 1.0
        uncertainty_reasons: list[str] = []

        for amb in cls.AMBIGUITY_INDICATORS:
            if amb in p_lower:
                confidence -= 0.15
                uncertainty_reasons.append(f"Ambiguous clause phrasing: '{amb}'")

        if "ocr" in str(page_num).lower():
            confidence -= 0.1
            uncertainty_reasons.append("Scanned/OCR source document")

        confidence = max(0.4, min(1.0, confidence))
        uncertainty_notes = "; ".join(uncertainty_reasons) if uncertainty_reasons else None

        return ExtractedRequirement(
            category=category,
            clause_number=clause_no,
            title=title,
            description=paragraph.strip(),
            mandatory=mandatory,
            required_value=req_val,
            unit=unit,
            comparison_operator=op,
            source_page=page_num,
            source_section=section,
            source_clause_text=paragraph[:300].strip(),
            confidence_score=round(confidence, 2),
            uncertainty_notes=uncertainty_notes,
        )
