"""
RAGForge Enterprise Workload & Scalability Benchmark Suite

Tests retrieval performance, reranking latency, and context assembly across a
realistic 100-chunk multi-document enterprise collection.
Measures:
1. Inverted index construction throughput
2. BM25 keyword matching latency
3. Cross-encoder reranking latency
4. Adaptive intent routing latency
5. Context assembly and token budget compliance latency
6. End-to-end multi-intent query pipeline throughput
"""

import os
import sys
import time
from typing import Any

# Ensure backend root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from rank_bm25 import BM25Okapi

from app.rag.adaptive.router import RetrievalRouter
from app.rag.context.builder import ContextBuilder
from app.rag.generation.generator import GroqAnswerGenerator
from app.rag.reranking.cross_encoder import LightweightCrossEncoderReranker
from app.rag.retrievers.base import RetrievedChunk
from app.rag.retrievers.bm25 import _tokenize


def generate_benchmark_collection() -> list[dict[str, Any]]:
    """Generates a synthetic enterprise collection of 100 chunks across 4 domains."""
    chunks: list[dict[str, Any]] = []

    # Domain 1: Enterprise Security & Compliance Policies (25 chunks)
    for i in range(1, 26):
        chunks.append({
            "id": f"chunk-sec-{i:03d}",
            "text": (
                f"Section {i}.0 Enterprise Security Policy: All employee workstations must "
                f"enforce disk encryption using AES-256 and undergo compliance audits every "
                f"{i * 30} days. Clause {i}.4 specifies mandatory multi-factor authentication "
                f"using hardware security tokens. Failure to adhere results in immediate badge revocation."
            ),
            "document_title": "Enterprise Security Policy 2026",
            "section": f"Section {i}.0",
            "clause": f"Clause {i}.4",
            "page": i // 3 + 1,
            "category": "security_policy",
        })

    # Domain 2: Cloud Infrastructure & Technical Specifications (25 chunks)
    for i in range(1, 26):
        chunks.append({
            "id": f"chunk-tech-{i:03d}",
            "text": (
                f"Specification {i}.0 Microservices Architecture: Service tier {i} handles "
                f"inbound traffic via envoy proxies with a maximum p99 latency threshold of "
                f"{15 + i * 2}ms. Cross-service RPC calls utilize gRPC with TLS 1.3 mutual auth. "
                f"Horizontal pod autoscalers trigger when CPU utilization exceeds {60 + (i % 20)}%."
            ),
            "document_title": "Cloud Infrastructure Architecture",
            "section": f"Specification {i}.0",
            "clause": f"Service Tier {i}",
            "page": i // 3 + 1,
            "category": "technical_spec",
        })

    # Domain 3: Audited Financial Statements (25 chunks)
    for i in range(1, 26):
        turnover = 10 + i * 5
        ebitda = round(turnover * 0.18, 2)
        chunks.append({
            "id": f"chunk-fin-{i:03d}",
            "text": (
                f"Note {i}.0 Financial Performance FY 2024-25: Operating turnover reached "
                f"Rs. {turnover:.1f} Crores with an adjusted EBITDA of Rs. {ebitda:.2f} Crores. "
                f"Capital expenditure for fiscal year stood at Rs. {turnover * 0.12:.2f} Crores. "
                f"Working capital ratio remained stable at 1.{i % 9 + 1}x."
            ),
            "document_title": "Audited Annual Financial Report",
            "section": f"Note {i}.0",
            "page": i // 3 + 1,
            "category": "financial_report",
        })

    # Domain 4: Government Tender & Corrigenda Requirements (25 chunks)
    for i in range(1, 26):
        chunks.append({
            "id": f"chunk-tender-{i:03d}",
            "text": (
                f"Clause {i}.1 Mandatory Eligibility Criteria: Bidder must demonstrate prior "
                f"experience of executing at least {i % 5 + 1} similar highway intelligent transport "
                f"system projects within the last 5 years. ISO 9001:2015 certification is mandatory. "
                f"Minimum average annual financial turnover must not be less than Rs. {i * 10} Crores."
            ),
            "document_title": "NHAI Expressway RFP Tender",
            "section": f"Clause {i}.1",
            "page": i // 3 + 1,
            "category": "tender_requirements",
        })

    return chunks


def run_benchmark():
    """Runs repeatable benchmark measuring retrieval latency and throughput."""
    print("=" * 75)
    print("  RAGForge Enterprise Workload & System Hardening Benchmark")
    print("=" * 75)

    # 1. Dataset Generation
    t0 = time.perf_counter()
    raw_chunks = generate_benchmark_collection()
    corpus_prep_ms = (time.perf_counter() - t0) * 1000
    print(f"[*] Prepared benchmark corpus: {len(raw_chunks)} chunks across 4 enterprise domains ({corpus_prep_ms:.2f}ms)")

    # 2. Build In-Memory BM25 Index
    t0 = time.perf_counter()
    tokenized_corpus = [_tokenize(c["text"]) for c in raw_chunks]
    bm25 = BM25Okapi(tokenized_corpus)
    bm25_index_ms = (time.perf_counter() - t0) * 1000
    print(f"[*] Built BM25 inverted index: {len(raw_chunks)} documents in {bm25_index_ms:.2f}ms")

    # 3. Initialize Pipeline Modules
    router = RetrievalRouter()
    reranker = LightweightCrossEncoderReranker()
    context_builder = ContextBuilder(max_tokens=2048)
    generator = GroqAnswerGenerator()

    # 4. Multi-Intent Benchmark Queries
    benchmark_queries = [
        {"intent": "exact_match", "query": "Clause 4.4 hardware security tokens AES-256"},
        {"intent": "exact_match", "query": "ISO 9001:2015 certification mandatory requirement"},
        {"intent": "conceptual", "query": "What are the compliance rules regarding employee workstation disk encryption?"},
        {"intent": "conceptual", "query": "How are horizontal pod autoscalers and CPU utilization thresholds configured?"},
        {"intent": "numerical", "query": "What was the operating turnover in Note 5.0 in Crores?"},
        {"intent": "numerical", "query": "Minimum average annual financial turnover threshold for highway projects"},
        {"intent": "comparison", "query": "Compare operating turnover and EBITDA across Note 1.0 and Note 5.0"},
        {"intent": "metadata_filter", "query": "Section 10.0 Enterprise Security Policy compliance audit schedule"},
    ]

    print(f"\n[*] Executing {len(benchmark_queries)} multi-intent queries through the RAG pipeline...")
    print("-" * 75)
    header = f"{'Query Intent':<16} | {'Route Strategy':<15} | {'Routing':<8} | {'BM25':<8} | {'Rerank':<8} | {'Context':<8} | {'Total':<8}"
    print(header)
    print("-" * 75)

    routing_latencies: list[float] = []
    bm25_latencies: list[float] = []
    rerank_latencies: list[float] = []
    context_latencies: list[float] = []
    total_latencies: list[float] = []

    for item in benchmark_queries:
        q = item["query"]
        intent = item["intent"]
        t_start = time.perf_counter()

        # Step A: Adaptive Routing
        t_route_0 = time.perf_counter()
        decision = router.route(q)
        t_route = (time.perf_counter() - t_route_0) * 1000
        routing_latencies.append(t_route)

        # Step B: BM25 Candidate Retrieval
        t_bm25_0 = time.perf_counter()
        q_tokens = _tokenize(q)
        scores = bm25.get_scores(q_tokens)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:10]

        candidates: list[RetrievedChunk] = []
        for idx in top_indices:
            c = raw_chunks[idx]
            candidates.append(
                RetrievedChunk(
                    chunk_id=c["id"],
                    content=c["text"],
                    score=float(scores[idx]),
                    organization_id="org-bench-01",
                    knowledge_base_id="kb-bench-01",
                    document_id="doc-bench-01",
                    document_title=c["document_title"],
                    filename="benchmark_report.pdf",
                    page_number=c["page"],
                    section_heading=c["section"],
                    retrieval_method="bm25",
                )
            )
        t_bm25 = (time.perf_counter() - t_bm25_0) * 1000
        bm25_latencies.append(t_bm25)

        # Step C: Lightweight Cross-Encoder Reranking
        t_rerank_0 = time.perf_counter()
        reranked_chunks = reranker.rerank(q, candidates, top_n=5)
        t_rerank = (time.perf_counter() - t_rerank_0) * 1000
        rerank_latencies.append(t_rerank)

        # Step D: Context Construction & Citation Budgeting
        t_ctx_0 = time.perf_counter()
        built_ctx = context_builder.build_context(reranked_chunks)
        t_ctx = (time.perf_counter() - t_ctx_0) * 1000
        context_latencies.append(t_ctx)

        # Step E: Answer Synthesis (Deterministic fallback in benchmark environment)
        gen_result = generator.generate_answer(q, built_ctx)

        t_total = (time.perf_counter() - t_start) * 1000
        total_latencies.append(t_total)

        print(
            f"{intent:<16} | {decision.strategy:<15} | {t_route:6.2f}ms | "
            f"{t_bm25:6.2f}ms | {t_rerank:6.2f}ms | {t_ctx:6.2f}ms | {t_total:6.2f}ms"
        )

    # 5. Summary Statistics
    avg_route = sum(routing_latencies) / len(routing_latencies)
    avg_bm25 = sum(bm25_latencies) / len(bm25_latencies)
    avg_rerank = sum(rerank_latencies) / len(rerank_latencies)
    avg_ctx = sum(context_latencies) / len(context_latencies)
    avg_total = sum(total_latencies) / len(total_latencies)

    print("-" * 75)
    print("  Benchmark Summary Metrics:")
    print(f"  • Total Chunks in Collection:          {len(raw_chunks)}")
    print(f"  • Inverted Index Creation Time:        {bm25_index_ms:.2f} ms")
    print(f"  • Average Query Routing Latency:       {avg_route:.2f} ms")
    print(f"  • Average BM25 Search Latency:         {avg_bm25:.2f} ms")
    print(f"  • Average Cross-Encoder Rerank Latency: {avg_rerank:.2f} ms")
    print(f"  • Average Context Assembly Latency:    {avg_ctx:.2f} ms")
    print(f"  • Average End-to-End Latency:          {avg_total:.2f} ms")
    print(f"  • Estimated Query Throughput:          ~{1000 / avg_total:.1f} queries/sec (single thread)")
    print("=" * 75)


if __name__ == "__main__":
    run_benchmark()
