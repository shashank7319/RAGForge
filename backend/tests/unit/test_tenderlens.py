"""
Unit Tests for TenderLens Domain Components

Tests:
- DeterministicEvaluator (financial multipliers, experience years, certifications)
- CriteriaExtractor (clause parsing, category classification, confidence & uncertainty)
- CorrigendumTracker (amendment detection, relaxed/tightened thresholds, date extensions)
- GapAnalyzer (supported, unsupported, conflicting, requires_human_review findings)
- BidReadinessReporter (score computation, critical gaps aggregation, legal disclaimer)
"""

import uuid

from app.models.tenderlens import (
    RequirementMatch,
    Tender,
    TenderEvidence,
    TenderRequirement,
)
from app.tenderlens.analyzers.corrigendum_tracker import CorrigendumTracker
from app.tenderlens.analyzers.criteria_extractor import CriteriaExtractor
from app.tenderlens.analyzers.deterministic_evaluator import DeterministicEvaluator
from app.tenderlens.analyzers.gap_analyzer import GapAnalyzer
from app.tenderlens.reports.bid_readiness import (
    STANDARD_TENDERLENS_DISCLAIMER,
    BidReadinessReporter,
)


class TestDeterministicEvaluator:
    """Tests for pure-Python mathematical, financial, and rule-based evaluation."""

    def test_parse_financial_value_indian_notation(self) -> None:
        assert DeterministicEvaluator.parse_financial_value("Rs. 10 Crores") == 100_000_000.0
        assert DeterministicEvaluator.parse_financial_value("INR 50 Lakhs") == 5_000_000.0
        assert DeterministicEvaluator.parse_financial_value("2.5 Crore") == 25_000_000.0
        assert DeterministicEvaluator.parse_financial_value("₹ 75 Lacs") == 7_500_000.0

    def test_parse_financial_value_international_notation(self) -> None:
        assert DeterministicEvaluator.parse_financial_value("$5.5 Million") == 5_500_000.0
        assert DeterministicEvaluator.parse_financial_value("USD 1 Billion") == 1_000_000_000.0
        assert DeterministicEvaluator.parse_financial_value("150,000,000") == 150_000_000.0

    def test_parse_years_and_count(self) -> None:
        assert DeterministicEvaluator.parse_years_or_count("minimum 5 years") == 5.0
        assert DeterministicEvaluator.parse_years_or_count("at least 3 similar projects") == 3.0
        assert DeterministicEvaluator.parse_years_or_count("10+ yrs") == 10.0

    def test_financial_evaluation_supported(self) -> None:
        res = DeterministicEvaluator.evaluate_requirement(
            category="financial",
            title="Minimum Annual Turnover",
            description="The bidder must have an average annual turnover of at least Rs. 10 Cr.",
            mandatory=True,
            required_value=100_000_000.0,
            unit="INR",
            comparison_operator="gte",
            company_entities={"annual_turnover": 150_000_000.0},
        )
        assert res.status == "supported"
        assert res.confidence_score == 1.0
        assert res.gap_severity == "none"
        assert "surplus" in res.evaluation_reasoning.lower()

    def test_financial_evaluation_unsupported_deficit(self) -> None:
        res = DeterministicEvaluator.evaluate_requirement(
            category="financial",
            title="Minimum Annual Turnover",
            description="The bidder must have an average annual turnover of at least Rs. 10 Cr.",
            mandatory=True,
            required_value=100_000_000.0,
            unit="INR",
            comparison_operator="gte",
            company_entities={"annual_turnover": 60_000_000.0},
        )
        assert res.status == "unsupported"
        assert res.confidence_score == 1.0
        assert res.gap_severity == "critical"
        assert "deficit" in res.evaluation_reasoning.lower()
        assert res.missing_evidence_description is not None

    def test_financial_evaluation_missing_evidence(self) -> None:
        res = DeterministicEvaluator.evaluate_requirement(
            category="financial",
            title="Minimum Annual Turnover",
            description="The bidder must have an average annual turnover of at least Rs. 10 Cr.",
            mandatory=True,
            required_value=100_000_000.0,
            unit="INR",
            comparison_operator="gte",
            company_entities={},
        )
        assert res.status == "unsupported"
        assert res.gap_severity == "critical"
        assert "no financial turnover" in res.evaluation_reasoning.lower()

    def test_experience_evaluation_supported_and_unsupported(self) -> None:
        # Supported case
        res_pass = DeterministicEvaluator.evaluate_requirement(
            category="experience",
            title="Years in Business",
            description="Bidder must have completed at least 5 years of operations.",
            mandatory=True,
            required_value=5.0,
            unit="years",
            comparison_operator="gte",
            company_entities={"years_experience": 8.0},
        )
        assert res_pass.status == "supported"
        assert res_pass.gap_severity == "none"

        # Unsupported case
        res_fail = DeterministicEvaluator.evaluate_requirement(
            category="experience",
            title="Years in Business",
            description="Bidder must have completed at least 5 years of operations.",
            mandatory=True,
            required_value=5.0,
            unit="years",
            comparison_operator="gte",
            company_entities={"years_experience": 2.0},
        )
        assert res_fail.status == "unsupported"
        assert res_fail.gap_severity == "critical"

    def test_certification_evaluation(self) -> None:
        # ISO 9001 Present
        res_iso = DeterministicEvaluator.evaluate_requirement(
            category="compliance",
            title="ISO 9001:2015 Certification",
            description="The bidder shall possess valid ISO 9001 certification.",
            mandatory=True,
            required_value=None,
            unit=None,
            comparison_operator="eq",
            company_entities={"iso_certified": True},
            evidence_text=(
                "The company maintains valid ISO 9001:2015 quality management accreditation."
            ),
        )
        assert res_iso.status == "supported"
        assert res_iso.gap_severity == "none"

        # ISO 27001 Missing
        res_missing = DeterministicEvaluator.evaluate_requirement(
            category="compliance",
            title="ISO 27001 Information Security Certification",
            description="The bidder must have ISO 27001 certification.",
            mandatory=True,
            required_value=None,
            unit=None,
            comparison_operator="eq",
            company_entities={},
            evidence_text="Company holds ISO 9001 only.",
        )
        assert res_missing.status == "unsupported"
        assert res_missing.gap_severity == "critical"


class TestCriteriaExtractor:
    """Tests for extracting structured criteria from tender passages."""

    def test_extract_financial_and_experience_criteria(self) -> None:
        sample_passage = (
            "Clause 4.1. Minimum Annual Turnover: The bidder shall have an average turnover "
            "of at least Rs. 15.0 Crores during the last three financial years.\n\n"
            "Clause 4.2. Technical Experience: The bidder must have completed at least 3 "
            "similar works in highway construction during the preceding 5 years."
        )

        reqs = CriteriaExtractor.extract_from_chunk(
            sample_passage,
            chunk_metadata={"page_number": 12, "section": "Eligibility Criteria"},
        )

        assert len(reqs) == 2

        # Financial requirement check
        fin_req = next(r for r in reqs if r.category == "financial")
        assert "4.1" in fin_req.clause_number
        assert fin_req.required_value == 150_000_000.0
        assert fin_req.unit == "INR"
        assert fin_req.mandatory is True
        assert fin_req.source_page == 12

        # Experience requirement check
        exp_req = next(r for r in reqs if r.category == "experience")
        assert "4.2" in exp_req.clause_number
        assert exp_req.required_value == 3.0
        assert exp_req.mandatory is True

    def test_uncertainty_and_ambiguity_scoring(self) -> None:
        ambiguous_clause = (
            "Clause 7.4. Experience may be relaxed approximately up to 2 years at the discretion "
            "of the procurement authority."
        )

        reqs = CriteriaExtractor.extract_from_chunk(
            ambiguous_clause,
            chunk_metadata={"page_number": 5, "section": "Discretionary Terms"},
        )
        assert len(reqs) == 1
        req = reqs[0]
        assert req.confidence_score < 1.0
        assert req.uncertainty_notes is not None
        assert "approximately" in req.uncertainty_notes or "discretion" in req.uncertainty_notes


class TestCorrigendumTracker:
    """Tests for identifying tender amendments and modifying requirements."""

    def test_corrigendum_relaxed_financial_threshold(self) -> None:
        baseline_req = TenderRequirement(
            id=uuid.uuid4(),
            tender_id=uuid.uuid4(),
            category="financial",
            clause_number="Clause 4.1",
            title="Annual Financial Turnover",
            description="Bidder must have average annual turnover of Rs. 10.0 Crores.",
            mandatory=True,
            required_value=100_000_000.0,
            unit="INR",
        )

        corrigendum_text = (
            "Corrigendum No. 1:\n"
            "Clause 4.1 is hereby amended and shall be read as: The minimum average annual "
            "turnover is revised to Rs. 7.0 Crores instead of Rs. 10.0 Crores."
        )

        changes = CorrigendumTracker.analyze_corrigendum_text(
            corrigendum_text=corrigendum_text,
            baseline_requirements=[baseline_req],
        )

        assert len(changes) == 1
        change = changes[0]
        assert change.clause_number == "Clause 4.1"
        assert change.change_type == "relaxed"
        assert change.old_value == 100_000_000.0
        assert change.new_value == 70_000_000.0

        # Apply changes
        updated_reqs = CorrigendumTracker.apply_changes_to_requirements(
            changes=changes,
            requirements=[baseline_req],
            corrigendum_id=uuid.uuid4(),
        )
        assert updated_reqs[0].is_modified_by_corrigendum is True
        assert updated_reqs[0].required_value == 70_000_000.0
        assert updated_reqs[0].original_text is not None


class TestGapAnalyzer:
    """Tests for matching requirements against evidence and detecting conflicts."""

    def test_conflicting_evidence_detection(self) -> None:
        req = TenderRequirement(
            id=uuid.uuid4(),
            tender_id=uuid.uuid4(),
            category="financial",
            clause_number="Clause 3.2",
            title="Financial Turnover",
            description="Minimum 10 Cr annual turnover.",
            mandatory=True,
            required_value=100_000_000.0,
        )

        ev1 = TenderEvidence(
            id=uuid.uuid4(),
            tender_id=req.tender_id,
            organization_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            title="Audit Report 2024.pdf",
            evidence_type="financial_statement",
            extracted_entities={"annual_turnover": 120_000_000.0},
        )
        ev2 = TenderEvidence(
            id=uuid.uuid4(),
            tender_id=req.tender_id,
            organization_id=ev1.organization_id,
            document_id=uuid.uuid4(),
            title="Bank Reference Letter.pdf",
            evidence_type="financial_statement",
            extracted_entities={"annual_turnover": 40_000_000.0},  # Discrepancy > 20%
        )

        finding = GapAnalyzer.analyze_requirement(
            requirement=req,
            evidence_list=[ev1, ev2],
        )

        assert finding.status == "conflicting"
        assert finding.gap_severity == "critical"
        assert "conflicting evidence detected" in finding.evaluation_reasoning.lower()


class TestBidReadinessReporter:
    """Tests for synthesizing evaluations into a final preliminary report."""

    def test_bid_readiness_score_and_disclaimer(self) -> None:
        tender = Tender(
            id=uuid.uuid4(),
            organization_id=uuid.uuid4(),
            knowledge_base_id=uuid.uuid4(),
            title="Highway Expansion EPC",
            reference_number="NHAI-2026-001",
            issuing_authority="National Highways Authority",
        )

        req1 = TenderRequirement(
            id=uuid.uuid4(),
            tender_id=tender.id,
            category="financial",
            clause_number="4.1",
            title="Turnover",
            description="10 Cr",
            mandatory=True,
        )
        req2 = TenderRequirement(
            id=uuid.uuid4(),
            tender_id=tender.id,
            category="experience",
            clause_number="4.2",
            title="Experience",
            description="5 years",
            mandatory=True,
        )

        match1 = RequirementMatch(
            id=uuid.uuid4(),
            tender_id=tender.id,
            requirement_id=req1.id,
            status="supported",
            confidence_score=1.0,
            evaluation_reasoning="Turnover satisfied.",
            gap_severity="none",
        )
        match2 = RequirementMatch(
            id=uuid.uuid4(),
            tender_id=tender.id,
            requirement_id=req2.id,
            status="unsupported",
            confidence_score=1.0,
            evaluation_reasoning="Only 2 years experience.",
            gap_severity="critical",
            missing_evidence_description="3 additional years of certificates.",
        )

        report = BidReadinessReporter.generate_report(
            tender=tender,
            requirements=[req1, req2],
            matches=[match1, match2],
        )

        # 1 supported out of 2 total -> 50.0%
        assert report.overall_score == 50.0
        assert report.total_requirements == 2
        assert report.supported_count == 1
        assert report.unsupported_count == 1
        assert len(report.critical_gaps) == 1
        assert report.critical_gaps[0]["clause"] == "4.2"
        # Strict legal disclaimer verification
        assert report.disclaimer == STANDARD_TENDERLENS_DISCLAIMER
        assert "preliminary automated analysis" in report.disclaimer.lower()
        assert "does not constitute legal certification" in report.disclaimer.lower()
