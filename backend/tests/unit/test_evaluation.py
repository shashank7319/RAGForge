"""
Unit tests for RAGForge Evaluation Metrics, Datasets, and Citations Validation.
"""

from app.rag.evaluation.dataset import STANDARD_EVALUATION_DATASET
from app.rag.evaluation.metrics import (
    compute_faithfulness,
    compute_mrr,
    compute_precision_at_k,
    compute_recall_at_k,
    extract_claims,
    validate_citations,
)


class TestRetrievalMetrics:
    """Test Recall@K, Precision@K, and MRR calculations."""

    def test_recall_at_k(self):
        expected = ["c-1", "c-2"]
        # Both in top 5
        retrieved_1 = ["c-1", "c-3", "c-2", "c-4", "c-5"]
        assert compute_recall_at_k(retrieved_1, expected, k=5) == 1.0

        # Only one in top 3
        assert compute_recall_at_k(retrieved_1, expected, k=2) == 0.5

        # None retrieved
        assert compute_recall_at_k(["c-8", "c-9"], expected, k=5) == 0.0

        # Unanswerable query (no expected chunks) -> Recall is 1.0
        assert compute_recall_at_k(["c-1"], [], k=5) == 1.0

    def test_precision_at_k(self):
        expected = ["c-1", "c-2"]
        retrieved = ["c-1", "c-2", "c-3", "c-4", "c-5"]
        # 2 out of 5 relevant
        assert compute_precision_at_k(retrieved, expected, k=5) == 0.4
        # 2 out of 2 relevant
        assert compute_precision_at_k(retrieved, expected, k=2) == 1.0

    def test_mrr(self):
        expected = ["c-target"]
        # First position -> MRR = 1.0
        assert compute_mrr(["c-target", "c-other"], expected) == 1.0
        # Second position -> MRR = 0.5
        assert compute_mrr(["c-distractor", "c-target"], expected) == 0.5
        # Third position -> MRR = 0.3333
        assert compute_mrr(["c-1", "c-2", "c-target"], expected) == 0.3333
        # Not found -> MRR = 0.0
        assert compute_mrr(["c-1", "c-2", "c-3"], expected) == 0.0
        # Empty expected -> MRR = 1.0
        assert compute_mrr(["c-1"], []) == 1.0


class TestClaimFaithfulness:
    """Test answer faithfulness and unsupported assertion detection."""

    def test_faithful_claims_supported_by_context(self):
        context = [
            "The vendor shall provide a comprehensive 48-month warranty covering all hardware.",
            "Delivery must occur within 90 calendar days from formal contract award.",
        ]
        answer = "Under the agreement, hardware is protected by a 48-month warranty [SOURCE 1]."
        score, unsupported = compute_faithfulness(answer, context)

        assert score == 1.0
        assert len(unsupported) == 0

    def test_unsupported_hallucinated_claim_detected(self):
        context = [
            "The vendor shall provide a comprehensive 48-month warranty covering all hardware.",
        ]
        answer = (
            "Hardware is covered under a 48-month warranty [SOURCE 1]. "
            "Additionally, the vendor provides free monthly trips to Mars for all executives."
        )
        score, unsupported = compute_faithfulness(answer, context)

        assert score < 1.0
        assert len(unsupported) >= 1
        assert any("mars" in u.lower() for u in unsupported)

    def test_uncertainty_phrase_is_faithful(self):
        context = []
        answer = (
            "I do not have sufficient information in the provided documents "
            "to answer this question."
        )
        score, unsupported = compute_faithfulness(answer, context)

        assert score == 1.0
        assert len(unsupported) == 0

    def test_extract_claims(self):
        text = (
            "Standard warranty covers defects for 48 months [SOURCE 1]. "
            "All hardware is delivered within 90 days [2]."
        )
        claims = extract_claims(text)
        assert len(claims) == 2
        assert "48 months" in claims[0]
        assert "[SOURCE 1]" not in claims[0]


class TestCitationValidation:
    """Test citation coordinates, reference checking, and tenant boundary verification."""

    def test_valid_citations_all_pass(self):
        answer = (
            "The warranty period is 48 months [SOURCE 1] and delivery takes 90 days [SOURCE 2]."
        )
        citations = [
            {
                "source_id": 1,
                "document_id": "doc-1",
                "organization_id": "org-1",
                "knowledge_base_id": "kb-1",
                "snippet": "48 months warranty on hardware defects",
            },
            {
                "source_id": 2,
                "document_id": "doc-2",
                "organization_id": "org-1",
                "knowledge_base_id": "kb-1",
                "snippet": "Delivery within 90 days from award",
            },
        ]
        score, errors = validate_citations(
            answer=answer,
            citations=citations,
            tenant_org_id="org-1",
            tenant_kb_id="kb-1",
        )
        assert score == 1.0
        assert len(errors) == 0

    def test_invalid_citation_index_detected(self):
        answer = "Warranty is 48 months [SOURCE 99]."
        citations = [
            {
                "source_id": 1,
                "document_id": "doc-1",
                "organization_id": "org-1",
                "knowledge_base_id": "kb-1",
                "snippet": "48 months warranty on hardware defects",
            }
        ]
        score, errors = validate_citations(
            answer=answer,
            citations=citations,
            tenant_org_id="org-1",
            tenant_kb_id="kb-1",
        )
        assert score == 0.0
        assert len(errors) == 1
        assert "does not exist" in errors[0]

    def test_tenant_isolation_citation_violation(self):
        answer = "Confidential pricing is 500k [SOURCE 1]."
        citations = [
            {
                "source_id": 1,
                "document_id": "foreign-doc",
                "organization_id": "foreign-org-99",  # Cross-tenant document leak!
                "knowledge_base_id": "kb-1",
                "snippet": "Pricing is 500k",
            }
        ]
        score, errors = validate_citations(
            answer=answer,
            citations=citations,
            tenant_org_id="org-1",
            tenant_kb_id="kb-1",
        )
        assert score == 0.0
        assert len(errors) == 1
        assert "foreign organization" in errors[0]

    def test_empty_snippet_citation_error(self):
        answer = "Warranty is 48 months [1]."
        citations = [
            {
                "source_id": 1,
                "document_id": "doc-1",
                "organization_id": "org-1",
                "knowledge_base_id": "kb-1",
                "snippet": "",  # Empty snippet!
            }
        ]
        score, errors = validate_citations(
            answer=answer,
            citations=citations,
            tenant_org_id="org-1",
            tenant_kb_id="kb-1",
        )
        assert score == 0.0
        assert any("empty or invalid" in e for e in errors)


class TestEvaluationDataset:
    """Test standard evaluation benchmark dataset integrity."""

    def test_standard_dataset_covers_all_query_intents(self):
        intents = {s.query_intent for s in STANDARD_EVALUATION_DATASET}
        assert "exact_match" in intents
        assert "conceptual" in intents
        assert "comparison" in intents
        assert "numerical_table" in intents
        assert "insufficient_evidence" in intents

    def test_unanswerable_samples_properly_flagged(self):
        unanswerable = [s for s in STANDARD_EVALUATION_DATASET if s.is_unanswerable]
        assert len(unanswerable) >= 2
        for s in unanswerable:
            assert s.expected_chunk_ids == []
            assert "sufficient" in s.reference_answer.lower()
