"""
Gap Analyzer and Evidence Matcher for TenderLens

Compares extracted tender requirements against company-provided evidence documents.
Classifies findings as supported, unsupported, conflicting, or requiring human review.
Identifies missing evidence, calculates gap severity, and preserves citations.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from app.models.tenderlens import TenderEvidence, TenderRequirement
from app.tenderlens.analyzers.deterministic_evaluator import (
    DeterministicEvaluationResult,
    DeterministicEvaluator,
)


@dataclass
class MatchFinding:
    """Individual requirement-to-evidence match finding."""

    requirement_id: uuid.UUID
    evidence_id: uuid.UUID | None
    status: str  # supported, unsupported, conflicting, requires_human_review
    confidence_score: float
    match_method: str  # deterministic, semantic_rag, hybrid
    matched_text: str | None
    source_citation: dict[str, Any] | None
    evaluation_reasoning: str
    gap_severity: str  # none, critical, moderate, advisory
    missing_evidence_description: str | None
    human_review_reason: str | None


class GapAnalyzer:
    """
    Evaluates tender requirements against company evidence documents.
    """

    @classmethod
    def analyze_requirement(
        cls,
        requirement: TenderRequirement,
        evidence_list: list[TenderEvidence],
        evidence_chunks: list[dict[str, Any]] | None = None,
    ) -> MatchFinding:
        """
        Evaluate a single tender requirement against the available company evidence.
        """
        chunks = evidence_chunks or []

        # Find best candidate evidence document by type or title
        candidate_evidence: TenderEvidence | None = None
        for ev in evidence_list:
            is_fin = requirement.category == "financial" and ev.evidence_type in {
                "financial_statement",
                "general",
            }
            is_exp = requirement.category == "experience" and ev.evidence_type in {
                "experience_certificate",
                "general",
            }
            is_comp = requirement.category == "compliance" and ev.evidence_type in {
                "certification",
                "compliance_undertaking",
            }
            if is_fin or is_exp or is_comp:
                candidate_evidence = ev
                break

        # Fallback to first available evidence document if any
        if not candidate_evidence and evidence_list:
            candidate_evidence = evidence_list[0]

        # Extract combined entities across evidence documents
        merged_entities: dict[str, Any] = {}
        for ev in evidence_list:
            if ev.extracted_entities:
                merged_entities.update(ev.extracted_entities)

        # Detect conflicting evidence across documents
        conflict = cls._check_conflicting_entities(requirement, evidence_list)
        if conflict:
            reason = (
                f"Conflicting evidence detected across company documents for "
                f"requirement '{requirement.title}': {conflict['details']}."
            )
            return MatchFinding(
                requirement_id=requirement.id,
                evidence_id=candidate_evidence.id if candidate_evidence else None,
                status="conflicting",
                confidence_score=0.9,
                match_method="deterministic",
                matched_text=conflict["details"],
                source_citation=conflict["citation"],
                evaluation_reasoning=reason,
                gap_severity="critical" if requirement.mandatory else "moderate",
                missing_evidence_description="Reconciled certified documentation required.",
                human_review_reason="Contradictory values detected across uploaded evidence files.",
            )

        # Deterministic Evaluation
        det_res: DeterministicEvaluationResult = DeterministicEvaluator.evaluate_requirement(
            category=requirement.category,
            title=requirement.title,
            description=requirement.description,
            mandatory=requirement.mandatory,
            required_value=requirement.required_value,
            unit=requirement.unit,
            comparison_operator=requirement.comparison_operator,
            company_entities=merged_entities,
            evidence_text=chunks[0].get("content") if chunks else None,
        )

        citation: dict[str, Any] | None = None
        if candidate_evidence:
            citation = {
                "document_id": str(candidate_evidence.document_id),
                "title": candidate_evidence.title,
                "evidence_type": candidate_evidence.evidence_type,
                "verified": candidate_evidence.verified,
            }

        method = "deterministic" if det_res.status in {"supported", "unsupported"} else "hybrid"
        matched_str = str(det_res.matched_value) if det_res.matched_value is not None else None

        return MatchFinding(
            requirement_id=requirement.id,
            evidence_id=candidate_evidence.id if candidate_evidence else None,
            status=det_res.status,
            confidence_score=det_res.confidence_score,
            match_method=method,
            matched_text=matched_str,
            source_citation=citation,
            evaluation_reasoning=det_res.evaluation_reasoning,
            gap_severity=det_res.gap_severity,
            missing_evidence_description=det_res.missing_evidence_description,
            human_review_reason=det_res.human_review_reason,
        )

    @classmethod
    def _check_conflicting_entities(
        cls,
        req: TenderRequirement,
        evidence_list: list[TenderEvidence],
    ) -> dict[str, Any] | None:
        """
        Check if different evidence documents specify mutually contradictory numbers.
        """
        if req.category != "financial" and "turnover" not in req.title.lower():
            return None

        turnover_reports: list[tuple[str, float]] = []
        for ev in evidence_list:
            if ev.extracted_entities and "annual_turnover" in ev.extracted_entities:
                try:
                    val = float(ev.extracted_entities["annual_turnover"])
                    turnover_reports.append((ev.title, val))
                except (ValueError, TypeError):
                    pass

        # If we have 2+ documents reporting differing turnovers by > 20%
        if len(turnover_reports) >= 2:
            val1 = turnover_reports[0][1]
            val2 = turnover_reports[1][1]
            if abs(val1 - val2) / max(val1, val2) > 0.2:
                doc1 = turnover_reports[0][0]
                doc2 = turnover_reports[1][0]
                diff_text = f"'{doc1}' specifies {val1:,.0f} whereas '{doc2}' specifies {val2:,.0f}"
                return {
                    "details": diff_text,
                    "citation": {"documents": [doc1, doc2]},
                }

        return None
