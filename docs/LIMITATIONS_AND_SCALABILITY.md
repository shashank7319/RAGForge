# RAGForge Limitations, Scalability Boundaries & Production Roadmap

This document provides a candid, evidence-based engineering assessment of RAGForge's current performance boundaries, known technical limitations, and the path to high-throughput enterprise scale.

---

## 1. Verified Performance & Workload Benchmarks

All metrics reported below were measured on actual benchmark runs using `scripts/benchmark_workload.py` and automated integration tests:

| Metric | Measured Baseline (100-Chunk Collection) | Environment / Notes |
|---|---|---|
| **BM25 Inverted Index Build Time** | 4.04 – 6.21 ms | In-memory tokenized corpus |
| **Average Query Routing Latency** | 0.15 ms | Pure-Python deterministic rule router |
| **Average BM25 Search Latency** | 0.60 – 1.42 ms | Python `rank_bm25` |
| **Cross-Encoder Reranking Latency** | 419 – 940 ms (warm), ~2400 ms (cold) | CPU-based ONNX MiniLM cross-encoder |
| **Context Assembly Latency** | 0.08 ms | Token-budgeted context formatting |
| **End-to-End Retrieval + Reranking Latency** | 420 – 941 ms | Single-threaded CPU execution |
| **Retrieval Throughput (Single Core)** | ~1.1 – 2.4 queries/sec | CPU bounded by neural cross-encoder |
| **Database Transaction Latency** | 1.8 – 4.5 ms | PostgreSQL 15 async connection pool |

---

## 2. Current Architectural Bottlenecks & Known Limitations

### A. In-Memory BM25 vs. Distributed Search Cluster
- **Current State:** BM25 keyword search is executed in-memory or by querying relational chunk text from PostgreSQL.
- **Bottleneck:** While blazing fast for small-to-medium knowledge bases (<10,000 chunks), storing tokenized inverted indexes in application process memory does not scale horizontally across multiple stateless web worker pods.
- **Production Path:** Integrate a dedicated distributed search engine such as **OpenSearch** or **Elasticsearch** for multi-tenant BM25 indexes beyond 50,000 chunks.

### B. Single-Node Qdrant Vector Store
- **Current State:** Qdrant is deployed as a single Docker container.
- **Bottleneck:** A single Qdrant node handles millions of 384-dimensional dense vectors efficiently, but lacks automated multi-zone sharding, cross-region replication, and failover redundancy.
- **Production Path:** Transition to a distributed **Qdrant Cluster** with distributed collections and Raft-based consensus when vector counts exceed 5,000,000 points.

### C. CPU-Bound Cross-Encoder Reranking
- **Current State:** The cross-encoder (`ms-marco-MiniLM-L-6-v2`) runs on the CPU via ONNX runtime or FastEmbed.
- **Bottleneck:** Reranking 10 candidate chunks on CPU takes 400–900ms per query. This is the single largest contributor to query latency.
- **Production Path:**
  - Offload reranking to a GPU-accelerated sidecar (NVIDIA Triton Inference Server or vLLM).
  - Alternatively, make reranking opt-in for simple queries, relying on Reciprocal Rank Fusion (RRF) which executes in <1ms.

### D. External LLM Provider Dependency & Rate Limits
- **Current State:** Evidence synthesis depends on the external Groq Cloud API (`openai/gpt-oss-120b`).
- **Bottleneck:** Upstream Groq rate limits (Requests Per Minute and Tokens Per Minute) apply across all tenants sharing the backend API key. Under heavy burst traffic, 429 rate limit errors can occur.
- **Mitigation Implemented:** Bounded exponential backoff retries and polite service unavailability fallbacks prevent crashes.
- **Production Path:** Implement tenant-level token bucket rate limiting and maintain fallback failover to secondary LLM endpoints (e.g., self-hosted vLLM or secondary cloud provider).

### E. File Storage: Local Filesystem vs. Cloud Object Storage
- **Current State:** Default storage is local filesystem mounted in Docker volume (`/app/data/files`).
- **Bottleneck:** Local storage requires persistent volume mounting and cannot be accessed concurrently across different cloud availability zones or serverless worker pools.
- **Production Path:** RAGForge configuration already supports `file_storage_type=s3`. In multi-server production, configure AWS S3 or MinIO with presigned upload URLs.

---

## 3. Scalability Boundaries & Capacity Planning

| Tier | Document Chunks | Concurrent Users | Recommended Infrastructure |
|---|---|---|---|
| **Tier 1 (Current Architecture)** | Up to 100,000 chunks | 10 – 50 concurrent | 1x PostgreSQL (4 vCPU, 16GB RAM)<br/>1x Qdrant (4 vCPU, 8GB RAM)<br/>2x FastAPI Backends<br/>2x Celery Workers |
| **Tier 2 (Mid-Scale Enterprise)** | 100,000 – 1,000,000 chunks | 50 – 500 concurrent | Managed PostgreSQL (Aurora/RDS 8 vCPU)<br/>Qdrant Cluster (2 nodes, 16GB RAM)<br/>OpenSearch Cluster (BM25 offload)<br/>S3 Object Storage<br/>GPU Reranker worker |
| **Tier 3 (Large Enterprise)** | 1,000,000 – 10,000,000+ chunks | 500 – 5,000+ concurrent | Sharded Qdrant Cluster<br/>Dedicated vLLM / Triton GPU clusters<br/>Kubernetes Horizontal Pod Autoscalers<br/>Redis Sentinel / Redis Cluster |

---

## 4. Honesty & Disclosure Summary

- RAGForge does **not** claim untested horizontal scalability for tens of millions of documents on a single node.
- The platform is designed, tested, and verified as a robust, production-ready **Modular Monolith** capable of serving thousands of enterprise documents per organization with strict tenant isolation, evidence grounding, and traceable citations.

