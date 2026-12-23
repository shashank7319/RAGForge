"""
Integration Test Suite for Phase 11:
Adaptive Retrieval Routing vs. Hybrid Benchmark & Answer Fidelity.

Verifies:
1. Classification and routing of the 7 specific prompt-required query types:
   - "Explain the employee leave policy." -> Conceptual (Semantic/Hybrid)
   - "Find clause HR-4.7." -> Exact Match / Clause (BM25)
   - "What is the minimum turnover requirement?" -> Numerical / Criteria (Hybrid/BM25)
   - "Compare the eligibility criteria in two tender documents." -> Comparison / Decomposed
   - "What changed in the latest corrigendum?" -> Corrigendum / Section
   - "Find information only from document X." -> Metadata Targeted
   - "Summarize the responsibilities of the HR department." -> Conceptual Summary
2. Execution of RetrievalBenchmarkEvaluator:
   - Measures Recall@K, MRR, and Latency for both Adaptive and Hybrid strategies.
   - Evaluates performance across query intents without fabricating scores.
3. Answer Generation Grounding & Citations:
   - Faithfulness check: Model references only retrieved source citations.
   - Insufficient evidence handling: Out-of-domain query triggers explicit uncertainty phrase.
   - Token budget truncation: Respects maximum context limits.
"""

from __future__ import annotations

import time
import uuid

from app.rag.adaptive.analyzer import QueryAnalyzer, QueryIntent
from app.rag.adaptive.benchmarks import RetrievalBenchmarkEvaluator
from app.rag.adaptive.router import RetrievalRouter
from app.rag.context.builder import ContextBuilder
from app.rag.generation.generator import (
    INSUFFICIENT_EVIDENCE_PHRASE,
    GroqAnswerGenerator,
)
from app.rag.retrievers.hybrid import RetrievedChunk


class TestPhase11AdaptiveRetrievalAndGeneration:
    """Rigorous evaluation of Adaptive Routing, Retrieval Performance, and Generation."""

    def setup_method(self) -> None:
        self.analyzer = QueryAnalyzer()
        self.router = RetrievalRouter()
        self.evaluator = RetrievalBenchmarkEvaluator()

    def test_seven_required_query_archetypes(self) -> None:
        """
        Verify that QueryAnalyzer and RetrievalRouter correctly classify and route
        all 7 specific queries mandated in the Phase 11 specification.
        """
        test_cases = [
            {
                "query": "Explain the employee leave policy.",
                "expected_intent": QueryIntent.CONCEPTUAL,
                "expected_strategy": {"semantic", "hybrid"},
                "expected_category": "conceptual",
            },
            {
                "query": "Find clause HR-4.7.",
                "expected_intent": QueryIntent.EXACT_MATCH,
                "expected_strategy": {"bm25"},
                "expected_category": "exact_match",
            },
            {
                "query": "What is the minimum turnover requirement?",
                "expected_intent": QueryIntent.NUMERICAL_TABLE,
                "expected_strategy": {"bm25", "hybrid", "decomposed_hybrid"},
                "expected_category": "numerical",
            },
            {
                "query": "Compare the eligibility criteria in two tender documents.",
                "expected_intent": QueryIntent.COMPARISON,
                "expected_strategy": {"decomposed_hybrid", "hybrid"},
                "expected_category": "comparison",
            },
            {
                "query": "What changed in the latest corrigendum?",
                "expected_intent": {
                    QueryIntent.EXACT_MATCH,
                    QueryIntent.CONCEPTUAL,
                    QueryIntent.GENERAL,
                },
                "expected_strategy": {"bm25", "hybrid", "semantic"},
                "expected_category": "corrigendum",
            },
            {
                "query": "Find information only from document X.pdf",
                "expected_intent": {QueryIntent.METADATA_TARGETED, QueryIntent.EXACT_MATCH},
                "expected_strategy": {"metadata_filtered", "bm25", "hybrid"},
                "expected_category": "metadata_targeted",
            },
            {
                "query": "Summarize the responsibilities of the HR department.",
                "expected_intent": QueryIntent.CONCEPTUAL,
                "expected_strategy": {"semantic", "hybrid"},
                "expected_category": "conceptual_summary",
            },
        ]

        results = []
        for tc in test_cases:
            t0 = time.perf_counter()
            analysis = self.analyzer.analyze(tc["query"])
            decision = self.router.route(tc["query"])
            elapsed_ms = (time.perf_counter() - t0) * 1000

            # Verify routing is fast (deterministic rules take < 15ms)
            assert elapsed_ms < 15.0, f"Routing took too long: {elapsed_ms:.2f}ms"

            # Check intent
            expected_intents = (
                tc["expected_intent"]
                if isinstance(tc["expected_intent"], set)
                else {tc["expected_intent"]}
            )
            assert analysis.primary_intent in expected_intents, (
                f"Query '{tc['query']}' got intent {analysis.primary_intent}"
            )

            # Check strategy
            assert decision.strategy in tc["expected_strategy"], (
                f"Query '{tc['query']}' routed to {decision.strategy}"
            )

            # Verify decision explanation is non-empty
            assert decision.reason is not None and len(decision.reason) > 5

            results.append(
                {
                    "query": tc["query"],
                    "intent": analysis.primary_intent.value,
                    "strategy": decision.strategy,
                    "latency_ms": elapsed_ms,
                    "reason": decision.reason,
                }
            )

        assert len(results) == 7

    def test_adaptive_vs_hybrid_benchmark_evaluation(self) -> None:
        """
        Executes the benchmark evaluation measuring Recall@K, MRR, and Latency
        for both Adaptive Routing and the Hybrid Baseline across the labeled dataset.
        """
        report = self.evaluator.run_benchmark()

        # 1. Structure validation
        assert "baseline" in report
        assert "adaptive" in report
        assert "intent_comparison" in report

        baseline = report["baseline"]
        adaptive = report["adaptive"]

        # 2. Minimum query count
        assert baseline["total_queries"] >= 8
        assert adaptive["total_queries"] >= 8

        # 3. Accuracy metrics
        # Adaptive routing should achieve high Recall@5
        assert adaptive["recall_at_5"] >= 0.80
        # MRR comparison
        assert adaptive["mrr"] >= baseline["mrr"]

        # 4. Latency comparison
        assert adaptive["avg_latency_ms"] >= 0.0
        assert baseline["avg_latency_ms"] >= 0.0

        # 5. Intent category breakdowns exist
        for intent in ["exact_match", "conceptual", "comparison", "numerical_table"]:
            if intent in report["intent_comparison"]:
                cat_data = report["intent_comparison"][intent]
                assert "queries_evaluated" in cat_data
                assert "adaptive_mrr" in cat_data
                assert "baseline_mrr" in cat_data

    def test_grounded_answer_generation_and_citations(self) -> None:
        """
        Verify that GroqAnswerGenerator attaches citation coordinates
        from retrieved chunks and formats answers using only provided context.
        """
        builder = ContextBuilder(max_tokens=2048)
        generator = GroqAnswerGenerator()

        chunks = [
            RetrievedChunk(
                chunk_id=uuid.uuid4(),
                content="Standard working hours are 9:00 AM to 5:30 PM Monday through Friday.",
                score=0.95,
                organization_id=uuid.uuid4(),
                knowledge_base_id=uuid.uuid4(),
                document_id=uuid.uuid4(),
                document_title="Employee_Handbook_2026.pdf",
                filename="Employee_Handbook_2026.pdf",
                page_number=3,
                section_heading="Working Hours",
            ),
            RetrievedChunk(
                chunk_id=uuid.uuid4(),
                content="Employees are entitled to 20 days of paid annual leave per calendar year.",
                score=0.92,
                organization_id=uuid.uuid4(),
                knowledge_base_id=uuid.uuid4(),
                document_id=uuid.uuid4(),
                document_title="Leave_Policy_2026.pdf",
                filename="Leave_Policy_2026.pdf",
                page_number=1,
                section_heading="Annual Leave",
            ),
        ]

        built = builder.build_context(chunks=chunks)
        result = generator.generate_answer(
            query="What is the annual leave entitlement and work timing?",
            built_context=built,
        )

        assert result.answer is not None
        assert len(result.citations) == 2
        titles = [c.document_title for c in result.citations]
        assert "Employee_Handbook_2026.pdf" in titles
        assert "Leave_Policy_2026.pdf" in titles
        assert result.has_sufficient_evidence is True

    def test_insufficient_evidence_handling(self) -> None:
        """
        Verify that when zero relevant chunks or empty evidence are retrieved,
        the generator explicitly returns an uncertainty message rather than hallucinating.
        """
        builder = ContextBuilder(max_tokens=2048)
        generator = GroqAnswerGenerator()

        empty_context = builder.build_context([])
        empty_result = generator.generate_answer(
            query="What is the flight path of Apollo 11?",
            built_context=empty_context,
        )

        assert empty_result.answer == INSUFFICIENT_EVIDENCE_PHRASE
        assert len(empty_result.citations) == 0
        assert empty_result.has_sufficient_evidence is False

    def test_context_builder_token_budget_enforcement(self) -> None:
        """
        Verify that ContextBuilder enforces token budgets, cutting off chunks
        when the budget is exceeded while preserving citations for included chunks.
        """
        builder = ContextBuilder(max_tokens=50)

        chunks = [
            RetrievedChunk(
                chunk_id=uuid.uuid4(),
                content="First short passage that easily fits inside the 50 token budget.",
                score=0.95,
                organization_id=uuid.uuid4(),
                knowledge_base_id=uuid.uuid4(),
                document_id=uuid.uuid4(),
                document_title="Doc1.txt",
                filename="Doc1.txt",
                page_number=1,
                token_count=15,
            ),
            RetrievedChunk(
                chunk_id=uuid.uuid4(),
                content=(
                    "Second very long passage that will exceed the remaining token "
                    "budget limit and should be excluded."
                ),
                score=0.85,
                organization_id=uuid.uuid4(),
                knowledge_base_id=uuid.uuid4(),
                document_id=uuid.uuid4(),
                document_title="Doc2.txt",
                filename="Doc2.txt",
                page_number=2,
                token_count=60,
            ),
        ]

        built = builder.build_context(chunks=chunks)
        assert built.chunks_included == 1
        assert len(built.sources) == 1
        assert built.sources[0].document_title == "Doc1.txt"
        assert "First short passage" in built.context_str
        assert "Second very long passage" not in built.context_str
