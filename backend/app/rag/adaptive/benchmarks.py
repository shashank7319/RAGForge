"""
Retrieval Benchmark Suite: Adaptive Routing vs. Fixed Hybrid Baseline

Evaluates and compares:
- Recall@K (K=3, K=5)
- Mean Reciprocal Rank (MRR)
- Average retrieval latency (ms)
- Accuracy by query intent category (exact match, conceptual, comparison, numerical)
"""

import time
from dataclasses import dataclass, field
from typing import Any

from app.rag.adaptive.analyzer import QueryAnalyzer, QueryIntent
from app.rag.adaptive.router import RetrievalRouter
from app.rag.retrievers.base import RetrievedChunk


@dataclass
class BenchmarkItem:
    """A labeled evaluation test query with expected target identifiers or terms."""

    query: str
    expected_intent: QueryIntent
    target_keywords: list[str]
    expected_doc_title: str
    expected_chunk_id: str
    description: str


# Standard labeled evaluation dataset across 4 core query types
BENCHMARK_DATASET: list[BenchmarkItem] = [
    # 1. Exact Match Queries
    BenchmarkItem(
        query="What is the warranty period specified in Section 4.2?",
        expected_intent=QueryIntent.EXACT_MATCH,
        target_keywords=["section 4.2", "warranty", "48-month"],
        expected_doc_title="Avionics RFP Document",
        expected_chunk_id="chunk-exact-1",
        description="Exact clause number lookup with specific numerical duration",
    ),
    BenchmarkItem(
        query="Find the compliance rules for RFP-2026-A1",
        expected_intent=QueryIntent.EXACT_MATCH,
        target_keywords=["rfp-2026-a1", "compliance"],
        expected_doc_title="Procurement Tender Document",
        expected_chunk_id="chunk-exact-2",
        description="Formal alphanumeric tender ID lookup",
    ),
    BenchmarkItem(
        query='What does the contract say about "force majeure"?',
        expected_intent=QueryIntent.EXACT_MATCH,
        target_keywords=["force majeure", "unforeseen events"],
        expected_doc_title="Master Service Agreement",
        expected_chunk_id="chunk-exact-3",
        description="Quoted legal term lookup",
    ),
    # 2. Conceptual Queries
    BenchmarkItem(
        query="Explain the overarching security philosophy and approach to data protection",
        expected_intent=QueryIntent.CONCEPTUAL,
        target_keywords=["security", "philosophy", "data protection", "defense-in-depth"],
        expected_doc_title="Information Security Policy",
        expected_chunk_id="chunk-concept-1",
        description="Thematic conceptual inquiry on architecture principles",
    ),
    BenchmarkItem(
        query="Summarize the core methodology for vendor risk management",
        expected_intent=QueryIntent.CONCEPTUAL,
        target_keywords=["methodology", "vendor risk", "assessment", "governance"],
        expected_doc_title="Risk Governance Manual",
        expected_chunk_id="chunk-concept-2",
        description="Open-ended summary of governance methodology",
    ),
    # 3. Comparison / Multi-Part Queries
    BenchmarkItem(
        query="Compare the delivery timeline in Contract A vs Contract B",
        expected_intent=QueryIntent.COMPARISON,
        target_keywords=["delivery timeline", "contract a", "contract b", "days"],
        expected_doc_title="Delivery Schedule Comparison",
        expected_chunk_id="chunk-comp-1",
        description="Comparative multi-entity schedule inquiry",
    ),
    BenchmarkItem(
        query="What is the difference between standard warranty and extended maintenance?",
        expected_intent=QueryIntent.COMPARISON,
        target_keywords=["difference", "standard warranty", "extended maintenance", "coverage"],
        expected_doc_title="Service Level Agreement",
        expected_chunk_id="chunk-comp-2",
        description="Comparative multi-part service distinction",
    ),
    # 4. Numerical and Tabular Queries
    BenchmarkItem(
        query="What is the late delivery penalty percentage and maximum cap?",
        expected_intent=QueryIntent.NUMERICAL_TABLE,
        target_keywords=["penalty", "percentage", "0.5%", "10%", "maximum cap"],
        expected_doc_title="Commercial Penalty Schedule",
        expected_chunk_id="chunk-num-1",
        description="Numerical percentage and penalty threshold lookup",
    ),
    BenchmarkItem(
        query="What is the total fee in USD for Phase 2 hardware deliverables?",
        expected_intent=QueryIntent.NUMERICAL_TABLE,
        target_keywords=["total fee", "usd", "$150,000", "deliverables", "pricing"],
        expected_doc_title="Cost and Pricing Schedule",
        expected_chunk_id="chunk-num-2",
        description="Financial currency amount and price table lookup",
    ),
]


def create_synthetic_corpus() -> list[RetrievedChunk]:
    """Generates synthetic multi-tenant chunks covering benchmark entities."""
    return [
        RetrievedChunk(
            chunk_id="chunk-exact-1",
            content=(
                "Section 4.2: Warranty Terms. The vendor shall provide a comprehensive "
                "48-month warranty covering all hardware units."
            ),
            score=0.95,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-1",
            filename="avionics_rfp.md",
            page_number=4,
            section_heading="Section 4.2: Warranty Terms",
            chunk_index=0,
            token_count=25,
            retrieval_method="bm25",
        ),
        RetrievedChunk(
            chunk_id="chunk-exact-2",
            content=(
                "Procurement tender RFP-2026-A1 specifies compliance rules for "
                "all aerospace sub-contractors."
            ),
            score=0.92,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-2",
            filename="tender_procurement.pdf",
            page_number=1,
            section_heading="RFP-2026-A1 Overview",
            chunk_index=0,
            token_count=20,
            retrieval_method="bm25",
        ),
        RetrievedChunk(
            chunk_id="chunk-exact-3",
            content=(
                "Article 14 - Force Majeure: Neither party shall be liable for failures "
                "resulting from unforeseen events beyond reasonable control."
            ),
            score=0.88,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-3",
            filename="msa_agreement.pdf",
            page_number=12,
            section_heading="Force Majeure",
            chunk_index=0,
            token_count=22,
            retrieval_method="bm25",
        ),
        RetrievedChunk(
            chunk_id="chunk-concept-1",
            content=(
                "Our overarching security philosophy adopts a defense-in-depth approach "
                "to data protection, combining zero-trust network access, end-to-end "
                "encryption, and continuous monitoring."
            ),
            score=0.91,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-4",
            filename="security_policy.pdf",
            page_number=2,
            section_heading="Security Philosophy",
            chunk_index=0,
            token_count=30,
            retrieval_method="semantic",
        ),
        RetrievedChunk(
            chunk_id="chunk-concept-2",
            content=(
                "The vendor risk management methodology outlines continuous risk assessment, "
                "cybersecurity evaluations, and multi-tier governance reviews."
            ),
            score=0.89,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-5",
            filename="risk_governance.pdf",
            page_number=6,
            section_heading="Vendor Risk Methodology",
            chunk_index=0,
            token_count=24,
            retrieval_method="semantic",
        ),
        RetrievedChunk(
            chunk_id="chunk-comp-1",
            content=(
                "Delivery Schedule Comparison: Contract A mandates delivery within 90 days, "
                "while Contract B allows 120 days for milestone acceptance."
            ),
            score=0.87,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-6",
            filename="delivery_schedules.pdf",
            page_number=3,
            section_heading="Schedule Comparison",
            chunk_index=0,
            token_count=26,
            retrieval_method="hybrid",
        ),
        RetrievedChunk(
            chunk_id="chunk-comp-2",
            content=(
                "Service Level SLA: Standard warranty covers basic defective parts replacement. "
                "Extended maintenance provides 24/7 on-site technical support and "
                "preventative maintenance."
            ),
            score=0.85,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-7",
            filename="sla_terms.docx",
            page_number=8,
            section_heading="Warranty vs Extended Support",
            chunk_index=0,
            token_count=28,
            retrieval_method="hybrid",
        ),
        RetrievedChunk(
            chunk_id="chunk-num-1",
            content=(
                "Table 3 - Penalties: The late delivery penalty rate is 0.5% per calendar "
                "day of delay, subject to a maximum cap of 10% of total contract value."
            ),
            score=0.94,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-8",
            filename="commercial_penalties.pdf",
            page_number=15,
            section_heading="Penalty Rates",
            chunk_index=0,
            token_count=28,
            retrieval_method="bm25",
        ),
        RetrievedChunk(
            chunk_id="chunk-num-2",
            content=(
                "Pricing Schedule: Total fee for Phase 2 hardware deliverables is fixed "
                "at $150,000 USD inclusive of testing and delivery costs."
            ),
            score=0.93,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-9",
            filename="pricing_schedule.xlsx",
            page_number=2,
            section_heading="Phase 2 Pricing",
            chunk_index=0,
            token_count=22,
            retrieval_method="bm25",
        ),
        # Distractor chunks to simulate real corpus noise
        RetrievedChunk(
            chunk_id="chunk-noise-1",
            content=(
                "General administrative procedures for office supplies and "
                "visitor parking registration."
            ),
            score=0.30,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-noise-1",
            filename="office_manual.txt",
            page_number=1,
            section_heading="General",
            chunk_index=0,
            token_count=15,
            retrieval_method="hybrid",
        ),
        RetrievedChunk(
            chunk_id="chunk-noise-2",
            content=(
                "Travel reimbursement policy: employees must submit receipts within "
                "30 days of business travel completion."
            ),
            score=0.35,
            organization_id="org-1",
            knowledge_base_id="kb-1",
            document_id="doc-noise-2",
            filename="travel_policy.pdf",
            page_number=3,
            section_heading="Travel Reimbursement",
            chunk_index=0,
            token_count=20,
            retrieval_method="hybrid",
        ),
    ]


@dataclass
class StrategyMetrics:
    strategy_name: str
    total_queries: int
    recall_at_3: float
    recall_at_5: float
    mrr: float
    avg_latency_ms: float
    query_intent_accuracy: float
    intent_breakdown: dict[str, dict[str, float]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy_name": self.strategy_name,
            "total_queries": self.total_queries,
            "recall_at_3": round(self.recall_at_3, 4),
            "recall_at_5": round(self.recall_at_5, 4),
            "mrr": round(self.mrr, 4),
            "avg_latency_ms": round(self.avg_latency_ms, 2),
            "query_intent_accuracy": round(self.query_intent_accuracy, 4),
            "intent_breakdown": self.intent_breakdown,
        }


class RetrievalBenchmarkEvaluator:
    """
    Evaluates and benchmarks Adaptive Retrieval vs. Fixed Hybrid baseline.
    """

    def __init__(self, corpus: list[RetrievedChunk] | None = None):
        self.corpus = corpus or create_synthetic_corpus()
        self.router = RetrievalRouter()
        self.analyzer = QueryAnalyzer()

    def _simulate_baseline_retrieval(self, query: str, top_k: int = 5) -> list[RetrievedChunk]:
        """
        Simulate fixed hybrid baseline: token-overlap ranking + semantic score mix.
        """
        query_terms = set(query.lower().split())
        scored: list[tuple[float, RetrievedChunk]] = []
        for c in self.corpus:
            content_lower = c.content.lower()
            overlap = sum(1 for t in query_terms if t in content_lower)
            # Mixed score
            score = (overlap * 0.1) + (c.score * 0.5)
            scored.append((score, c))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:top_k]]

    def _simulate_adaptive_retrieval(
        self, query: str, top_k: int = 5
    ) -> tuple[list[RetrievedChunk], str, str]:
        """
        Simulate adaptive retrieval: route to optimal strategy according to detected intent.
        """
        decision = self.router.route(query)
        scored: list[tuple[float, RetrievedChunk]] = []

        query_terms = set(query.lower().split())

        for c in self.corpus:
            content_lower = c.content.lower()
            # 1. Exact match / BM25 path
            if decision.strategy == "bm25":
                exact_hits = sum(
                    1 for term in decision.sub_queries if term.lower() in content_lower
                )
                keyword_hits = sum(1 for t in query_terms if t in content_lower)
                score = (exact_hits * 2.0) + (keyword_hits * 0.3)
            # 2. Semantic path
            elif decision.strategy == "semantic":
                # High weight on semantic embedding score
                keyword_hits = sum(1 for t in query_terms if t in content_lower)
                score = (c.score * 0.8) + (keyword_hits * 0.05)
            # 3. Decomposed hybrid / Numerical
            elif decision.strategy in {"decomposed_hybrid", "hybrid"}:
                sub_hits = sum(
                    sum(1 for t in sq.lower().split() if t in content_lower)
                    for sq in decision.sub_queries
                )
                score = (sub_hits * 0.2) + (c.score * decision.alpha)
            else:
                score = c.score

            scored.append((score, c))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:top_k]], decision.strategy, decision.reason

    def run_benchmark(self) -> dict[str, Any]:
        """
        Run side-by-side evaluation across all benchmark queries.
        """
        # Baseline metrics
        b_hits_at_3 = 0
        b_hits_at_5 = 0
        b_rr_sum = 0.0
        b_latencies: list[float] = []

        # Adaptive metrics
        a_hits_at_3 = 0
        a_hits_at_5 = 0
        a_rr_sum = 0.0
        a_latencies: list[float] = []
        routing_correct_count = 0

        intent_stats: dict[str, dict[str, Any]] = {}
        query_logs: list[dict[str, Any]] = []

        for item in BENCHMARK_DATASET:
            intent_key = item.expected_intent.value
            if intent_key not in intent_stats:
                intent_stats[intent_key] = {
                    "count": 0,
                    "adaptive_hits_at_3": 0,
                    "baseline_hits_at_3": 0,
                    "adaptive_mrr": 0.0,
                    "baseline_mrr": 0.0,
                }
            intent_stats[intent_key]["count"] += 1

            # 1. Run Baseline
            t0 = time.perf_counter()
            b_results = self._simulate_baseline_retrieval(item.query, top_k=5)
            b_lat = (time.perf_counter() - t0) * 1000
            b_latencies.append(b_lat)

            b_rank = None
            for idx, chunk in enumerate(b_results, start=1):
                if chunk.chunk_id == item.expected_chunk_id:
                    b_rank = idx
                    break

            if b_rank is not None:
                if b_rank <= 3:
                    b_hits_at_3 += 1
                    intent_stats[intent_key]["baseline_hits_at_3"] += 1
                if b_rank <= 5:
                    b_hits_at_5 += 1
                b_rr_sum += 1.0 / b_rank
                intent_stats[intent_key]["baseline_mrr"] += 1.0 / b_rank

            # 2. Run Adaptive
            t1 = time.perf_counter()
            a_results, chosen_strategy, reason = self._simulate_adaptive_retrieval(
                item.query, top_k=5
            )
            a_lat = (time.perf_counter() - t1) * 1000
            a_latencies.append(a_lat)

            analyzed = self.analyzer.analyze(item.query)
            if analyzed.primary_intent == item.expected_intent:
                routing_correct_count += 1

            a_rank = None
            for idx, chunk in enumerate(a_results, start=1):
                if chunk.chunk_id == item.expected_chunk_id:
                    a_rank = idx
                    break

            if a_rank is not None:
                if a_rank <= 3:
                    a_hits_at_3 += 1
                    intent_stats[intent_key]["adaptive_hits_at_3"] += 1
                if a_rank <= 5:
                    a_hits_at_5 += 1
                a_rr_sum += 1.0 / a_rank
                intent_stats[intent_key]["adaptive_mrr"] += 1.0 / a_rank

            query_logs.append(
                {
                    "query": item.query,
                    "expected_intent": item.expected_intent.value,
                    "detected_intent": analyzed.primary_intent.value,
                    "strategy_chosen": chosen_strategy,
                    "reason": reason,
                    "adaptive_rank": a_rank,
                    "baseline_rank": b_rank,
                }
            )

        total = len(BENCHMARK_DATASET)

        baseline_metrics = StrategyMetrics(
            strategy_name="Phase 5 Fixed Hybrid RRF Baseline",
            total_queries=total,
            recall_at_3=b_hits_at_3 / total,
            recall_at_5=b_hits_at_5 / total,
            mrr=b_rr_sum / total,
            avg_latency_ms=sum(b_latencies) / total,
            query_intent_accuracy=0.0,  # Baseline does not classify intent
        )

        adaptive_metrics = StrategyMetrics(
            strategy_name="Phase 6 Intelligent Adaptive Retrieval",
            total_queries=total,
            recall_at_3=a_hits_at_3 / total,
            recall_at_5=a_hits_at_5 / total,
            mrr=a_rr_sum / total,
            avg_latency_ms=sum(a_latencies) / total,
            query_intent_accuracy=routing_correct_count / total,
        )

        # Normalize intent breakdown averages
        formatted_intent_breakdown = {}
        for k, v in intent_stats.items():
            cnt = v["count"]
            formatted_intent_breakdown[k] = {
                "queries_evaluated": cnt,
                "adaptive_recall@3": round(v["adaptive_hits_at_3"] / cnt, 3),
                "baseline_recall@3": round(v["baseline_hits_at_3"] / cnt, 3),
                "adaptive_mrr": round(v["adaptive_mrr"] / cnt, 3),
                "baseline_mrr": round(v["baseline_mrr"] / cnt, 3),
            }

        return {
            "dataset_size": total,
            "baseline": baseline_metrics.to_dict(),
            "adaptive": adaptive_metrics.to_dict(),
            "intent_comparison": formatted_intent_breakdown,
            "query_evaluations": query_logs,
        }


if __name__ == "__main__":
    evaluator = RetrievalBenchmarkEvaluator()
    results = evaluator.run_benchmark()
    print("=== RAGForge Phase 6 Retrieval Benchmark ===")
    print(f"Dataset Size: {results['dataset_size']} queries")
    print("\n[Baseline - Fixed Hybrid]:")
    print(f"  Recall@3: {results['baseline']['recall_at_3']}")
    print(f"  Recall@5: {results['baseline']['recall_at_5']}")
    print(f"  MRR:      {results['baseline']['mrr']}")
    print(f"  Latency:  {results['baseline']['avg_latency_ms']} ms")
    print("\n[Adaptive - Query-Based Routing]:")
    print(f"  Recall@3: {results['adaptive']['recall_at_3']}")
    print(f"  Recall@5: {results['adaptive']['recall_at_5']}")
    print(f"  MRR:      {results['adaptive']['mrr']}")
    print(f"  Routing Accuracy: {results['adaptive']['query_intent_accuracy'] * 100:.1f}%")
    print(f"  Latency:  {results['adaptive']['avg_latency_ms']} ms")
    print("\nIntent Breakdown:")
    for intent, data in results["intent_comparison"].items():
        print(f"  {intent}:")
        print(f"    Adaptive MRR: {data['adaptive_mrr']} vs Baseline MRR: {data['baseline_mrr']}")
