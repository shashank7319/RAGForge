# RAGForge — Multi-Tenant RAG-as-a-Service Platform & TenderLens

**RAGForge** is an enterprise-grade, multi-tenant RAG-as-a-Service platform. It transforms complex document collections (PDFs, DOCX, technical specifications, audited financials, policy manuals, and government RFPs) into high-precision, citation-anchored AI knowledge bases.

The platform includes **TenderLens**, a domain-specific intelligence application built on top of RAGForge for government contractors, analyzing RFP requirements, tracking corrigenda, matching company evidence, and generating audit-ready preliminary bid-readiness reports.

---

## 1. Project Phase Completion Matrix

All 10 project phases have been implemented, tested, and verified:

| Phase | Milestone Description | Status | Verification Result |
|---|---|---|---|
| **Phase 1** | Project Foundation & Backend Architecture | ✅ Completed | 54 backend tests passed |
| **Phase 2** | Database, Authentication & Multi-Tenancy | ✅ Completed | 73 backend tests passed |
| **Phase 3** | React Frontend Management Dashboard | ✅ Completed | 24 frontend tests passed |
| **Phase 4** | Document Ingestion & Chunking Pipeline | ✅ Completed | 102 backend tests passed |
| **Phase 5** | Working RAG Engine & Hybrid Retrieval Baseline | ✅ Completed | 125 backend tests passed |
| **Phase 6** | Intelligent Query-Based Adaptive Retrieval | ✅ Completed | 144 backend tests passed |
| **Phase 7** | External RAG-as-a-Service APIs & API Keys | ✅ Completed | 159 backend tests passed |
| **Phase 8** | RAG Evaluation, Reliability & Monitoring | ✅ Completed | 176 backend tests passed |
| **Phase 9** | TenderLens Government Tender Intelligence | ✅ Completed | 189 backend tests passed |
| **Phase 10** | System Hardening & Deployment Readiness | ✅ Completed | 197 backend tests passed + 30 frontend tests |

---

## 2. Quick Start: Single-Command Docker Compose

The simplest way to start the entire platform (PostgreSQL, Redis, Qdrant, FastAPI Backend, Celery Worker, and React Frontend Dashboard) is with Docker Compose:

### Prerequisites
- Docker Engine 24.0+
- Docker Compose v2.20+
- (Optional) Groq API key for evidence-grounded generation

### 1. Clone & Configure Environment
```bash
cp .env.example .env
# Edit .env and supply your JWT_SECRET_KEY and optional GROQ_API_KEY
```

### 2. Launch Entire Platform
```bash
docker compose up -d --build
```

### 3. Verify Application Services
Once started, all services are accessible locally:
- **React Management Dashboard:** `http://localhost:3000`
- **FastAPI Core Backend:** `http://localhost:8000`
- **Interactive OpenAPI Docs:** `http://localhost:8000/docs`
- **Readiness Health Probe:** `http://localhost:8000/api/v1/health/ready`
- **Qdrant Vector DB Console:** `http://localhost:6333/dashboard`

---

## 3. Manual Local Development Setup

### Backend Setup (FastAPI + Python 3.11+)

```bash
cd backend

# Create virtual environment
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt -r requirements-dev.txt

# Start local infrastructure containers
docker compose up -d postgres redis qdrant

# Run database schema migrations
alembic upgrade head

# Start FastAPI application
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Celery Background Worker
```bash
cd backend
celery -A app.workers.celery_app worker --loglevel=info --concurrency=2
```

### Frontend Setup (React 18 + Vite)

```bash
cd frontend

# Install Node dependencies
npm install

# Start Vite development server
npm run dev
# Dashboard opens on http://localhost:5173
```

---

## 4. Key Architectural Highlights

### Strict Multi-Tenant Isolation
- **PostgreSQL:** Every query scopes to `organization_id` using server-side authorization dependencies. Unauthorized access attempts return HTTP 404 to avoid tenant enumeration.
- **Qdrant Vector DB:** All vector points carry tenant payloads, queried exclusively with `organization_id` match filters.
- **File Storage:** Isolated directory paths (`/data/files/{org_id}/{kb_id}/{uuid}`) with path traversal protection.
- **API Keys:** Hashed secret comparison (`rf_live_...`) with organization and knowledge-base scopes.

### Dual-Pipeline RAG Design
- **Document Ingestion:** Multi-format parser (PDF, DOCX, TXT, MD), structural element extraction, adaptive chunking with overlap, BAAI/bge-small 384-dimensional dense embeddings, and BM25 indexing.
- **Adaptive Query Router:** Deterministic query intent classification routing to BM25 (exact/clause queries), dense vectors (conceptual), hybrid RRF (default), query decomposition (comparisons), or metadata-constrained search.
- **Lightweight Cross-Encoder Reranker:** ONNX-backed `ms-marco-MiniLM-L-6-v2` cross-attention reranking.
- **Citation-Anchored Generation:** Groq LLM API synthesis strictly constrained by `<retrieved_evidence>` with `[SOURCE X, Page Y]` citations and explicit uncertainty fallbacks.

### TenderLens: Government Tender Intelligence
- **Clause Extraction:** Extracts technical, financial, experience, and compliance criteria with source page references and uncertainty scores.
- **Deterministic Rule Evaluator:** Pure-Python comparisons supporting Indian numbering (Crores, Lakhs) and international denominations.
- **Corrigenda Tracker:** Tracks amendments, relaxed/tightened thresholds, and timeline extensions, updating requirements while preserving original clause snapshots.
- **Bid-Readiness Reporter:** Audit-ready readiness assessment with compliance scores, critical disqualification gap alerts, and mandatory compliance disclaimers.

---

## 5. Automated Verification & Testing

### Backend Test Suite
```bash
cd backend

# Run all unit tests
pytest tests/unit/ -v

# Run all integration tests (auth, multi-tenancy, RAG, APIs, evaluations, TenderLens, hardening)
pytest tests/integration/ -v

# Run full test suite with coverage
pytest --cov=app tests/
```

### Frontend Test Suite
```bash
cd frontend

# Run Vitest test suites (App, Chat, Documents, ApiKeys, Analytics, TenderLens)
npm test -- --run

# Run production build
npm run build
```

### Code Quality & Static Analysis
```bash
cd backend

# Linting with Ruff
python -m ruff check .

# Static type checking with Mypy
python -m mypy app
```

### Performance & Scalability Benchmark
```bash
python scripts/benchmark_workload.py
```

---

## 6. Comprehensive Documentation Index

- [Architecture Specification](docs/ARCHITECTURE.md) — System design, data flow diagrams, and isolation model.
- [REST API Reference](docs/API_REFERENCE.md) — Complete endpoint schemas, request/response models, and curl examples.
- [Database Operations Runbook](docs/DATABASE_OPERATIONS.md) — Migrations, connection pooling, backup procedures, and disaster recovery.
- [Limitations & Scalability Report](docs/LIMITATIONS_AND_SCALABILITY.md) — Honest analysis of current boundaries, bottlenecks, and enterprise scaling path.
- [Master Phase Progress](PHASE_PROGRESS.md) — Historical milestone tracking across all 10 phases.

---

## 7. License & Compliance Notice

This platform and its generated reports are designed for automated decision-support and research purposes. Automated tender readiness assessments do not constitute legal certification or warranty of award eligibility.
