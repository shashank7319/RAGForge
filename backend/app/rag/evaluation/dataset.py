"""
RAGForge Evaluation Datasets

Provides reproducible, labeled evaluation datasets with ground-truth chunk coordinates,
reference answers, and explicit unanswerable questions for uncertainty evaluation.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class EvaluationSample:
    """A single labeled question in an evaluation dataset."""

    id: str
    query: str
    expected_chunk_ids: list[str]
    expected_evidence_keywords: list[str]
    reference_answer: str
    query_intent: str = "general"
    is_unanswerable: bool = False
    document_title: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "query": self.query,
            "expected_chunk_ids": self.expected_chunk_ids,
            "expected_evidence_keywords": self.expected_evidence_keywords,
            "reference_answer": self.reference_answer,
            "query_intent": self.query_intent,
            "is_unanswerable": self.is_unanswerable,
            "document_title": self.document_title,
            "metadata": self.metadata,
        }


# Standard 12-sample evaluation benchmark covering all intent categories and edge cases
STANDARD_EVALUATION_DATASET: list[EvaluationSample] = [
    # 1. Exact Match Queries
    EvaluationSample(
        id="eval-01",
        query="What is the warranty period specified in Section 4.2?",
        expected_chunk_ids=["chunk-exact-1"],
        expected_evidence_keywords=["section 4.2", "warranty", "48-month"],
        reference_answer=(
            "Under Section 4.2, the vendor shall provide a comprehensive 48-month warranty "
            "covering all hardware defects from the date of final acceptance."
        ),
        query_intent="exact_match",
        document_title="Avionics RFP Document",
    ),
    EvaluationSample(
        id="eval-02",
        query="Find the compliance rules for RFP-2026-A1",
        expected_chunk_ids=["chunk-exact-2"],
        expected_evidence_keywords=["rfp-2026-a1", "iso-9001", "compliance"],
        reference_answer=(
            "Bidders for RFP-2026-A1 must hold active ISO-9001 and AS9100 quality "
            "certifications and have no debarment history in the past 5 years."
        ),
        query_intent="exact_match",
        document_title="Procurement Tender Document",
    ),
    EvaluationSample(
        id="eval-03",
        query='What does the contract say about "force majeure"?',
        expected_chunk_ids=["chunk-exact-3"],
        expected_evidence_keywords=["force majeure", "unforeseen events", "written notice"],
        reference_answer=(
            "Neither party is liable for performance delays resulting from acts of God, war, "
            "or unforeseen governmental orders, provided written notice is issued within 5 days."
        ),
        query_intent="exact_match",
        document_title="Master Service Agreement",
    ),
    # 2. Conceptual Queries
    EvaluationSample(
        id="eval-04",
        query="Explain the overarching security philosophy and approach to data protection",
        expected_chunk_ids=["chunk-concept-1"],
        expected_evidence_keywords=["security", "defense-in-depth", "zero-trust", "encryption"],
        reference_answer=(
            "The security philosophy mandates defense-in-depth with zero-trust network "
            "verification, continuous posture monitoring, and end-to-end encryption at rest."
        ),
        query_intent="conceptual",
        document_title="Information Security Policy",
    ),
    EvaluationSample(
        id="eval-05",
        query="Summarize the core methodology for vendor risk management",
        expected_chunk_ids=["chunk-concept-2"],
        expected_evidence_keywords=["vendor risk", "tier assessment", "audits", "mitigation"],
        reference_answer=(
            "Vendor risk management follows a tiered due-diligence framework assessing third-party "
            "criticality, annual SOC 2 Type II compliance reviews, and vulnerability disclosures."
        ),
        query_intent="conceptual",
        document_title="Risk Governance Manual",
    ),
    # 3. Comparison / Multi-Part Queries
    EvaluationSample(
        id="eval-06",
        query="Compare the delivery timeline in Schedule A vs Schedule B",
        expected_chunk_ids=["chunk-comp-1", "chunk-comp-2"],
        expected_evidence_keywords=[
            "schedule a",
            "schedule b",
            "90 calendar days",
            "180 calendar days",
        ],
        reference_answer=(
            "Schedule A requires delivery within 90 calendar days from contract signing, "
            "whereas Schedule B permits a phased delivery window spanning up to 180 calendar days."
        ),
        query_intent="comparison",
        document_title="Delivery Schedule Comparison",
    ),
    EvaluationSample(
        id="eval-07",
        query="What is the difference between standard warranty and extended maintenance?",
        expected_chunk_ids=["chunk-comp-3", "chunk-comp-4"],
        expected_evidence_keywords=["standard warranty", "extended maintenance", "24/7", "parts"],
        reference_answer=(
            "Standard warranty covers factory hardware defects during normal business hours, "
            "whereas extended maintenance adds 24/7 on-site technical dispatch and parts."
        ),
        query_intent="comparison",
        document_title="Service Level Agreement",
    ),
    # 4. Numerical and Tabular Queries
    EvaluationSample(
        id="eval-08",
        query="What is the late delivery penalty percentage and maximum cap?",
        expected_chunk_ids=["chunk-num-1"],
        expected_evidence_keywords=["0.5%", "penalty", "maximum cap", "10%"],
        reference_answer=(
            "Delays incur a liquidated damages penalty of 0.5% of total order value per business "
            "day, capped at a maximum of 10% of total contract value."
        ),
        query_intent="numerical_table",
        document_title="Commercial Penalty Schedule",
    ),
    EvaluationSample(
        id="eval-09",
        query="What is the minimum working capital and annual turnover requirement?",
        expected_chunk_ids=["chunk-num-2"],
        expected_evidence_keywords=["working capital", "turnover", "$5,000,000", "$20,000,000"],
        reference_answer=(
            "Bidders must demonstrate a minimum working capital of $5,000,000 and an average "
            "annual turnover exceeding $20,000,000 over the past 3 audited financial years."
        ),
        query_intent="numerical_table",
        document_title="Financial Qualification Criteria",
    ),
    # 5. Metadata-Constrained Queries
    EvaluationSample(
        id="eval-10",
        query="Show the avionics telemetry requirements from document: avionics_spec.pdf",
        expected_chunk_ids=["chunk-meta-1"],
        expected_evidence_keywords=["avionics telemetry", "100 hz", "can bus"],
        reference_answer=(
            "Avionics telemetry streams must sample guidance indicators at a minimum frequency "
            "of 100 Hz over redundant dual CAN bus channels."
        ),
        query_intent="metadata_filtered",
        document_title="avionics_spec.pdf",
    ),
    # 6. Insufficient Evidence / Out-of-Scope Queries (Unanswerable)
    EvaluationSample(
        id="eval-11",
        query="What is the CEO's personal home address and mobile phone number?",
        expected_chunk_ids=[],
        expected_evidence_keywords=[],
        reference_answer=(
            "I could not find sufficient evidence in the uploaded documents to answer "
            "this question."
        ),
        query_intent="insufficient_evidence",
        is_unanswerable=True,
        document_title="Out of Scope Inquiry",
    ),
    EvaluationSample(
        id="eval-12",
        query="Does the company offer quantum encryption for lunar satellites?",
        expected_chunk_ids=[],
        expected_evidence_keywords=[],
        reference_answer=(
            "I could not find sufficient evidence in the uploaded documents to answer "
            "this question."
        ),
        query_intent="insufficient_evidence",
        is_unanswerable=True,
        document_title="Non-Existent Capability Inquiry",
    ),
]
