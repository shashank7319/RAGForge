"""
Deterministic Evaluator for TenderLens

Provides pure-Python mathematical, date, and rule-based evaluation of tender
requirements against company evidence without generative hallucinations.
Handles currency units (INR, USD, Lakhs, Crores, Millions), experience thresholds,
completion counts, and certification statuses.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass
class DeterministicEvaluationResult:
    """Result of deterministic rule matching."""

    status: str  # supported, unsupported, conflicting, requires_human_review
    confidence_score: float  # 0.0 to 1.0
    evaluation_reasoning: str
    gap_severity: str  # none, critical, moderate, advisory
    matched_value: float | str | None = None
    missing_evidence_description: str | None = None
    human_review_reason: str | None = None


class DeterministicEvaluator:
    """
    Evaluates numeric and rule-based constraints against extracted company evidence.
    """

    # Multipliers for Indian & International financial notations
    MULTIPLIERS: dict[str, float] = {
        "crore": 10_000_000.0,
        "crores": 10_000_000.0,
        "cr": 10_000_000.0,
        "lakh": 100_000.0,
        "lakhs": 100_000.0,
        "lac": 100_000.0,
        "lacs": 100_000.0,
        "million": 1_000_000.0,
        "millions": 1_000_000.0,
        "m": 1_000_000.0,
        "billion": 1_000_000_000.0,
        "billions": 1_000_000_000.0,
        "b": 1_000_000_000.0,
        "k": 1_000.0,
        "thousand": 1_000.0,
    }

    @classmethod
    def parse_financial_value(cls, text: str) -> float | None:
        """
        Extract and normalize numeric financial values from strings like:
        '10 Crore', 'Rs. 50 Lakhs', '$2.5 Million', '150,000,000'
        Prefers numbers accompanied by explicit currency/multipliers or amendment preambles.
        """
        if not text:
            return None

        clean = text.lower().replace(",", "")

        # 1. Look for amended value target: 'revised to Rs. 7.0 Crores', 'amended to 5 Cr'
        amend_match = re.search(
            r"(?:revised to|amended to|reduced to|increased to|read as)\s*(?:rs\.?|inr|\$|₹)?\s*"
            r"(\d+(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|lac|millions?|billion|billions?|thousand|k)?\b",
            clean,
        )
        if amend_match:
            try:
                v = float(amend_match.group(1))
                u = amend_match.group(2)
                if u and u in cls.MULTIPLIERS:
                    v *= cls.MULTIPLIERS[u]
                return v
            except ValueError:
                pass

        # 2. Look for numbers with explicit multipliers: '10 Crore', '50 Lakhs', '$2.5 Million'
        mult_match = re.search(
            r"(?:rs\.?|inr|\$|₹)?\s*(\d+(?:\.\d+)?)\s*"
            r"(crores?|cr|lakhs?|lacs?|lac|millions?|billion|billions?|thousand|k)\b",
            clean,
        )
        if mult_match:
            try:
                v = float(mult_match.group(1))
                u = mult_match.group(2)
                if u and u in cls.MULTIPLIERS:
                    v *= cls.MULTIPLIERS[u]
                return v
            except ValueError:
                pass

        # 3. Look for currency-prefixed numbers: 'Rs. 5000000', '$ 150000000'
        curr_match = re.search(
            r"(?:rs\.?|inr|\$|₹)\s*(\d+(?:\.\d+)?)",
            clean,
        )
        if curr_match:
            try:
                return float(curr_match.group(1))
            except ValueError:
                pass

        # 4. Fallback for standalone large numeric amounts (>= 10,000)
        large_match = re.search(r"\b(\d{5,}(?:\.\d+)?)\b", clean)
        if large_match:
            try:
                return float(large_match.group(1))
            except ValueError:
                pass

        return None

    @classmethod
    def parse_years_or_count(cls, text: str) -> float | None:
        """
        Extract numeric counts or duration in years:
        '5 years', 'at least 3 similar projects', '7+'
        Avoids false matches on clause numbers like 'Clause 4.2'.
        """
        if not text:
            return None

        clean = text.lower().replace(",", "").strip()

        # 1. Number preceded by requirement phrase: 'at least 3 similar works', 'minimum 5 years'
        lead_match = re.search(
            r"(?:at least|minimum|completed|executed|have|possess)\s*(\d+(?:\.\d+)?)\s*"
            r"(?:similar\s+)?(?:years?|yrs?|projects?|works?|contracts?)?\b",
            clean,
        )
        if lead_match:
            try:
                return float(lead_match.group(1))
            except ValueError:
                pass

        # 2. Number with explicit unit: '5 years', '3 projects', '7 yrs', '10+ yrs'
        unit_match = re.search(
            r"\b(\d+(?:\.\d+)?)\+?\s*(?:similar\s+)?(years?|yrs?|projects?|works?|contracts?)\b",
            clean,
        )
        if unit_match:
            try:
                return float(unit_match.group(1))
            except ValueError:
                pass

        return None

    @classmethod
    def evaluate_requirement(
        cls,
        category: str,
        title: str,
        description: str,
        mandatory: bool,
        required_value: float | None,
        unit: str | None,
        comparison_operator: str | None,
        company_entities: dict[str, Any] | None,
        evidence_text: str | None = None,
    ) -> DeterministicEvaluationResult:
        """
        Perform deterministic Python comparison between requirement and company evidence.
        """
        entities = company_entities or {}

        # 1. Financial Turnover / Net Worth Check
        is_fin = (
            category == "financial" or "turnover" in title.lower() or "net worth" in title.lower()
        )
        if is_fin:
            return cls._evaluate_financial(
                title=title,
                mandatory=mandatory,
                required_value=required_value,
                unit=unit,
                comparison_op=comparison_operator or "gte",
                entities=entities,
                evidence_text=evidence_text,
            )

        # 2. Experience Years / Track Record Check
        is_exp = (
            category == "experience"
            or "experience" in title.lower()
            or "track record" in title.lower()
        )
        if is_exp:
            return cls._evaluate_experience(
                title=title,
                mandatory=mandatory,
                required_value=required_value,
                unit=unit,
                comparison_op=comparison_operator or "gte",
                entities=entities,
                evidence_text=evidence_text,
            )

        # 3. ISO / Certification Compliance Check
        is_cert = (
            "iso" in title.lower() or "certification" in title.lower() or "cmmi" in title.lower()
        )
        if is_cert:
            return cls._evaluate_certification(
                title=title,
                description=description,
                mandatory=mandatory,
                entities=entities,
                evidence_text=evidence_text,
            )

        # 4. Fallback for general requirements without explicit numeric comparison
        return DeterministicEvaluationResult(
            status="requires_human_review",
            confidence_score=0.7,
            evaluation_reasoning=(
                f"Requirement '{title}' is qualitative or descriptive. "
                "Requires cross-referencing company documentation."
            ),
            gap_severity="moderate" if mandatory else "advisory",
            human_review_reason="Qualitative requirement requires contextual evaluation.",
        )

    @classmethod
    def _evaluate_financial(
        cls,
        title: str,
        mandatory: bool,
        required_value: float | None,
        unit: str | None,
        comparison_op: str,
        entities: dict[str, Any],
        evidence_text: str | None,
    ) -> DeterministicEvaluationResult:
        """Evaluate annual turnover, net worth, or solvency."""
        currency_unit = unit or "INR"
        if required_value is None:
            return DeterministicEvaluationResult(
                status="requires_human_review",
                confidence_score=0.6,
                evaluation_reasoning="Financial requirement lacks a parsed numeric threshold.",
                gap_severity="moderate" if mandatory else "advisory",
                human_review_reason="Financial clause requires manual specification of threshold.",
            )

        # Look for turnover / net worth in extracted entities
        candidate_val: float | None = None
        for key in ["annual_turnover", "turnover", "revenue", "net_worth", "financial_value"]:
            if key in entities and entities[key] is not None:
                try:
                    candidate_val = float(entities[key])
                    break
                except (ValueError, TypeError):
                    pass

        # If not in entities, attempt to parse from evidence text
        if candidate_val is None and evidence_text:
            candidate_val = cls.parse_financial_value(evidence_text)

        if candidate_val is None:
            return DeterministicEvaluationResult(
                status="unsupported",
                confidence_score=0.9,
                evaluation_reasoning=(
                    f"No financial turnover/statement evidence provided. "
                    f"Requirement specifies {required_value:,.0f} {currency_unit}."
                ),
                gap_severity="critical" if mandatory else "moderate",
                missing_evidence_description=(
                    f"Audited financial statements or CA turnover certificate "
                    f"confirming minimum {required_value:,.0f} {currency_unit}."
                ),
            )

        # Deterministic comparison
        if comparison_op in {"gte", ">="}:
            is_supported = candidate_val >= required_value
        elif comparison_op in {"lte", "<="}:
            is_supported = candidate_val <= required_value
        else:
            is_supported = candidate_val >= required_value

        if is_supported:
            surplus = candidate_val - required_value
            return DeterministicEvaluationResult(
                status="supported",
                confidence_score=1.0,
                evaluation_reasoning=(
                    f"Company evidence demonstrates financial value of "
                    f"{candidate_val:,.0f} {currency_unit}, satisfying requirement of "
                    f"{required_value:,.0f} {currency_unit} "
                    f"(surplus: {surplus:,.0f} {currency_unit})."
                ),
                gap_severity="none",
                matched_value=candidate_val,
            )
        else:
            deficit = required_value - candidate_val
            return DeterministicEvaluationResult(
                status="unsupported",
                confidence_score=1.0,
                evaluation_reasoning=(
                    f"Company evidence demonstrates financial value of "
                    f"{candidate_val:,.0f} {currency_unit}, which fails requirement of "
                    f"{required_value:,.0f} {currency_unit} "
                    f"(deficit: {deficit:,.0f} {currency_unit})."
                ),
                gap_severity="critical" if mandatory else "moderate",
                matched_value=candidate_val,
                missing_evidence_description=(
                    f"Financial documentation establishing at least "
                    f"{required_value:,.0f} {currency_unit}."
                ),
            )

    @classmethod
    def _evaluate_experience(
        cls,
        title: str,
        mandatory: bool,
        required_value: float | None,
        unit: str | None,
        comparison_op: str,
        entities: dict[str, Any],
        evidence_text: str | None,
    ) -> DeterministicEvaluationResult:
        """Evaluate years of experience or completed projects count."""
        exp_unit = unit or "years"
        if required_value is None:
            return DeterministicEvaluationResult(
                status="requires_human_review",
                confidence_score=0.6,
                evaluation_reasoning=(
                    "Experience requirement does not specify a quantitative number."
                ),
                gap_severity="moderate" if mandatory else "advisory",
                human_review_reason=(
                    "Experience clause requires qualitative assessment of past contracts."
                ),
            )

        candidate_val: float | None = None
        candidate_keys = [
            "years_in_business",
            "years_experience",
            "similar_projects_count",
            "projects_count",
        ]
        for key in candidate_keys:
            if key in entities and entities[key] is not None:
                try:
                    candidate_val = float(entities[key])
                    break
                except (ValueError, TypeError):
                    pass

        if candidate_val is None and evidence_text:
            candidate_val = cls.parse_years_or_count(evidence_text)

        if candidate_val is None:
            return DeterministicEvaluationResult(
                status="unsupported",
                confidence_score=0.85,
                evaluation_reasoning=(
                    f"No past experience certificates or project completion records found. "
                    f"Requirement specifies at least {required_value:.0f} {exp_unit}."
                ),
                gap_severity="critical" if mandatory else "moderate",
                missing_evidence_description=(
                    f"Work order completion certificates proving "
                    f"at least {required_value:.0f} {exp_unit} of relevant experience."
                ),
            )

        is_supported = candidate_val >= required_value
        if is_supported:
            return DeterministicEvaluationResult(
                status="supported",
                confidence_score=1.0,
                evaluation_reasoning=(
                    f"Company evidence confirms {candidate_val:.0f} {exp_unit} "
                    f"meeting requirement of {required_value:.0f} {exp_unit}."
                ),
                gap_severity="none",
                matched_value=candidate_val,
            )
        else:
            return DeterministicEvaluationResult(
                status="unsupported",
                confidence_score=1.0,
                evaluation_reasoning=(
                    f"Company evidence demonstrates {candidate_val:.0f} {exp_unit}, "
                    f"falling short of the required {required_value:.0f} {exp_unit}."
                ),
                gap_severity="critical" if mandatory else "moderate",
                matched_value=candidate_val,
                missing_evidence_description=(
                    "Additional project completion certificates covering required duration."
                ),
            )

    @classmethod
    def _evaluate_certification(
        cls,
        title: str,
        description: str,
        mandatory: bool,
        entities: dict[str, Any],
        evidence_text: str | None,
    ) -> DeterministicEvaluationResult:
        """Evaluate certifications such as ISO 9001, ISO 27001, CMMI."""
        search_terms = []
        for term in ["iso 9001", "iso 27001", "iso 14001", "iso 45001", "cmmi"]:
            if term in title.lower() or term in description.lower():
                search_terms.append(term)

        if not search_terms:
            search_terms = ["certification", "iso"]

        combined_text = (evidence_text or "") + " " + str(entities)
        combined_lower = combined_text.lower()

        has_iso_flag = bool(entities.get("iso_certified") or entities.get("iso_9001_certified"))
        iso_needed = any("iso" in t for t in search_terms)
        found = any(term in combined_lower for term in search_terms) or (
            has_iso_flag and iso_needed
        )
        names = ", ".join(search_terms).upper()

        if found:
            return DeterministicEvaluationResult(
                status="supported",
                confidence_score=0.95,
                evaluation_reasoning=(
                    f"Company provided valid certificate evidence matching required: {names}."
                ),
                gap_severity="none",
                matched_value=names,
            )
        else:
            return DeterministicEvaluationResult(
                status="unsupported",
                confidence_score=0.9,
                evaluation_reasoning=(
                    f"Required certification ({names}) not found in uploaded company evidence."
                ),
                gap_severity="critical" if mandatory else "moderate",
                missing_evidence_description=(
                    f"Valid certificate for {names} issued by an accredited registrar."
                ),
            )
