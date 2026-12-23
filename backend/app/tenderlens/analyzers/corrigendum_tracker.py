"""
Corrigendum Tracker for TenderLens

Tracks, parses, and applies tender corrigenda / addenda.
Identifies changes in deadlines, turnover thresholds, experience criteria,
and technical specifications, updating requirements and recording traceable histories.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.models.tenderlens import TenderRequirement
from app.tenderlens.analyzers.deterministic_evaluator import DeterministicEvaluator


@dataclass
class CorrigendumChange:
    """Detailed record of a specific change introduced by a corrigendum."""

    clause_number: str
    requirement_title: str
    change_type: str  # relaxed, tightened, extended, clarified, replaced
    original_text: str | None
    new_text: str
    old_value: float | None = None
    new_value: float | None = None
    impact_summary: str = ""


class CorrigendumTracker:
    """
    Analyzes corrigendum text against a list of baseline requirements.
    Detects clause amendments and computes impact.
    """

    CLAUSE_REF_REGEX = re.compile(
        r"(?:clause|section|item|para|article|reference)?\s*(\d+(?:\.\d+)*(?:\([a-z0-9]+\))?)",
        re.IGNORECASE,
    )

    DATE_EXTENSION_REGEX = re.compile(
        r"(?:submission deadline|due date|last date|bid submission)\s*"
        r"(?:is extended|extended to|amended to)\s*([a-zA-Z0-9,\s\-:]+)",
        re.IGNORECASE,
    )

    @classmethod
    def analyze_corrigendum_text(
        cls,
        corrigendum_text: str,
        baseline_requirements: list[TenderRequirement],
    ) -> list[CorrigendumChange]:
        """
        Compare corrigendum text against baseline requirements to identify modifications.
        """
        changes: list[CorrigendumChange] = []
        split_pat = r"(?:\r?\n\s*\r?\n|(?<=\n)(?=(?:clause|section|item|para)\s+\d+))"
        paragraphs = [
            p.strip()
            for p in re.split(split_pat, corrigendum_text, flags=re.IGNORECASE)
            if len(p.strip()) > 15
        ]

        for para in paragraphs:
            para_lower = para.lower()

            # Check if this paragraph mentions an amendment or substitution
            keywords = [
                "amended",
                "amendment",
                "modified",
                "substituted",
                "read as",
                "extended",
                "revised",
                "shall be replaced",
            ]
            if not any(w in para_lower for w in keywords):
                continue

            # Look for clause reference
            clause_match = cls.CLAUSE_REF_REGEX.search(para[:60])
            clause_ref = clause_match.group(1) if clause_match else None

            # Find matching baseline requirement
            target_req: TenderRequirement | None = None
            if clause_ref:
                for req in baseline_requirements:
                    if clause_ref in req.clause_number or req.clause_number in clause_ref:
                        target_req = req
                        break

            # If no direct clause match, match by semantic topic
            if not target_req:
                if "turnover" in para_lower:
                    for req in baseline_requirements:
                        if req.category == "financial" or "turnover" in req.title.lower():
                            target_req = req
                            break
                elif "experience" in para_lower:
                    for req in baseline_requirements:
                        if req.category == "experience" or "experience" in req.title.lower():
                            target_req = req
                            break

            if target_req:
                change = cls._create_corrigendum_change(para, target_req)
                changes.append(change)

        return changes

    @classmethod
    def _create_corrigendum_change(
        cls,
        amendment_text: str,
        req: TenderRequirement,
    ) -> CorrigendumChange:
        """Analyze difference between original requirement and amendment paragraph."""
        old_val = req.required_value
        new_val: float | None = None
        change_type = "clarified"

        if req.category == "financial" or "turnover" in req.title.lower():
            new_val = DeterministicEvaluator.parse_financial_value(amendment_text)
            if new_val is not None and old_val is not None:
                if new_val < old_val:
                    change_type = "relaxed"
                elif new_val > old_val:
                    change_type = "tightened"
        elif req.category == "experience" or "experience" in req.title.lower():
            new_val = DeterministicEvaluator.parse_years_or_count(amendment_text)
            if new_val is not None and old_val is not None:
                if new_val < old_val:
                    change_type = "relaxed"
                elif new_val > old_val:
                    change_type = "tightened"
        elif "extend" in amendment_text.lower():
            change_type = "extended"

        impact = (
            f"Requirement '{req.title}' {change_type}: "
            f"Value changed from {old_val or 'N/A'} to {new_val or 'revised text'}."
        )

        return CorrigendumChange(
            clause_number=req.clause_number,
            requirement_title=req.title,
            change_type=change_type,
            original_text=req.description,
            new_text=amendment_text.strip(),
            old_value=old_val,
            new_value=new_val,
            impact_summary=impact,
        )

    @classmethod
    def apply_changes_to_requirements(
        cls,
        changes: list[CorrigendumChange],
        requirements: list[TenderRequirement],
        corrigendum_id: Any,
    ) -> list[TenderRequirement]:
        """
        Apply identified corrigendum changes to the requirements list.
        """
        for change in changes:
            for req in requirements:
                matched_clause = req.clause_number == change.clause_number
                matched_title = req.title == change.requirement_title
                if matched_clause or matched_title:
                    req.is_modified_by_corrigendum = True
                    req.original_text = change.original_text or req.description
                    req.description = change.new_text
                    if change.new_value is not None:
                        req.required_value = change.new_value
                    req.corrigendum_id = corrigendum_id
                    break
        return requirements
