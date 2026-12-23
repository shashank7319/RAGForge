# RAGForge Architecture Document

## Overview
RAGForge is a multi-tenant RAG-as-a-Service platform with an internal management dashboard and external APIs. It includes a specialized TenderLens application for government tender analysis.

---

## Proposed Module Structure

```
ragforge/
├── .github/
│   └── workflows/              # CI/CD pipelines
├── apps/
│   ├── api/                    # FastAPI application
│   │   ├── __init__.py
│   │   ├── main.py             # App entry point
│   │   ├── config.py           # Configuration management
│   │   ├── database.py         # Database connection
│   │   ├── auth/
│   │   │   ├── __init__.py
│   │   │   ├── jwt.py          # JWT token handling
│   │   │   ├── dependencies.py # Auth dependencies
│   │   │   └── api_keys.py     # API key management
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── organization.py
│   │   │   ├── knowledge_base.py
│   │   │   ├── document.py
│   │   │   ├── conversation.py
│   │   │   └── api_key.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── organization.py
│   │   │   ├── knowledge_base.py
│   │   │   ├── document.py
│   │   │   ├── conversation.py
│   │   │   └── api_key.py
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   ├── user_repo.py
│   │   │   ├── org_repo.py
│   │   │   ├── kb_repo.py
│   │   │   ├── doc_repo.py
│   │   │   ├── conv_repo.py
│   │   │   └── api_key_repo.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── user_service.py
│   │   │   ├── org_service.py
│   │   │   ├── kb_service.py
│   │   │   ├── document_service.py
│   │   │   ├── conversation_service.py
│   │   │   ├── ingestion_service.py
│   │   │   └── api_key_service.py
│   │   ├── routes/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py
│   │   │   ├── users.py
│   │   │   ├── organizations.py
│   │   │   ├── knowledge_bases.py
│   │   │   ├── documents.py
│   │   │   ├── conversations.py
│   │   │   ├── query.py
│   │   │   └── api_keys.py
│   │   ├── middleware/
│   │   │   ├── __init__.py
│   │   │   └── rate_limiter.py
│   │   └── background/
│   │       ├── __init__.py
│   │       ├── celery_app.py
│   │       └── tasks/
│   │           ├── __init__.py
│   │           └── ingestion_tasks.py
│   │
│   ├── dashboard/              # React + Vite + Tailwind frontend
│   │   ├── package.json
│   │   ├── vite.config.js
│   │   ├── tailwind.config.js
│   │   ├── index.html
│   │   ├── src/
│   │   │   ├── main.jsx
│   │   │   ├── App.jsx
│   │   │   ├── index.css
│   │   │   ├── components/
│   │   │   ├── pages/
│   │   │   ├── hooks/
│   │   │   ├── context/
│   │   │   ├── services/
│   │   │   └── utils/
│   │   └── public/
│   │
│   └── worker/                 # Celery worker (separate process)
│       ├── __init__.py
│       ├── celery_app.py
│       └── tasks/
│           ├── __init__.py
│           ├── ingestion_tasks.py
│           └── evaluation_tasks.py
│
├── ragforge/                   # Core RAG engine (independent library)
│   ├── __init__.py
│   ├── config.py
│   ├── exceptions.py
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── loaders/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── pdf_loader.py
│   │   │   ├── docx_loader.py
│   │   │   └── txt_loader.py
│   │   ├── analyzers/
│   │   │   ├── __init__.py
│   │   │   ├── structure_analyzer.py
│   │   │   └── metadata_extractor.py
│   │   ├── chunkers/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── fixed_chunker.py
│   │   │   ├── semantic_chunker.py
│   │   │   └── adaptive_chunker.py
│   │   ├── embedders/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── bge_embedder.py
│   │   │   └── openai_embedder.py
│   │   ├── indexers/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   └── qdrant_indexer.py
│   │   └── pipeline.py
│   ├── query/
│   │   ├── __init__.py
│   │   ├── analyzer.py
│   │   ├── router.py
│   │   ├── retrievers/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── vector_retriever.py
│   │   │   ├── bm25_retriever.py
│   │   │   ├── hybrid_retriever.py
│   │   │   └── metadata_retriever.py
│   │   ├── rerankers/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   └── cross_encoder_reranker.py
│   │   ├── context_builder.py
│   │   ├── generator.py
│   │   ├── validator.py
│   │   └── pipeline.py
│   ├── evaluation/
│   │   ├── __init__.py
│   │   ├── retrieval_evaluator.py
│   │   ├── answer_evaluator.py
│   │   └── ragas_integration.py
│   └── storage/
│       ├── __init__.py
│       ├── vector_store.py
│       └── file_store.py
│
├── tenderlens/                 # TenderLens specialized module
│   ├── __init__.py
│   ├── config.py
│   ├── analyzers/
│   │   ├── __init__.py
│   │   ├── eligibility_analyzer.py
│   │   ├── compliance_analyzer.py
│   │   ├── criteria_extractor.py
│   │   └── gap_analyzer.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── tender.py
│   │   ├── requirement.py
│   │   └── evidence.py
│   ├── services/
│   │   ├── __init__.py
│   │   └── tender_service.py
│   └── reports/
│       ├── __init__.py
│       └── bid_readiness.py
│
├── tests/
│   ├── unit/
│   │   ├── test_auth.py
│   │   ├── test_ingestion.py
│   │   ├── test_query.py
│   │   ├── test_retrieval.py
│   │   └── test_evaluation.py
│   ├── integration/
│   │   ├── test_api.py
│   │   ├── test_ingestion_flow.py
│   │   └── test_query_flow.py
│   ├── fixtures/
│   └── conftest.py
│
├── scripts/
│   ├── init_db.py
│   ├── create_superuser.py
│   └── seed_data.py
│
├── docker/
│   ├── Dockerfile.api
│   ├── Dockerfile.worker
│   ├── Dockerfile.dashboard
│   ├── docker-compose.yml
│   └── docker-compose.dev.yml
│
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│
├── .env.example
├── pyproject.toml
├── requirements.txt
├── requirements-dev.txt
├── README.md
└── ARCHITECTURE.md
```

---

## Technical Risks & Unresolved Decisions

### High Risk
1. **Groq API Quotas & Model Availability**: The specification mentions `openai/gpt-oss-120b` on Groq, but Groq's free tier has strict rate limits. Production will need a paid plan or fallback models.
2. **Qdrant Multi-tenancy**: Need to decide between:
   - Single collection with `org_id` filter (simpler, but all data in one collection)
   - Per-organization collections (better isolation, more collections to manage)
   - Per-knowledge-base collections (finest granularity)
3. **Embedding Model Choice**: BGE-small-en-v1.5 is specified as baseline, but may need hosted embeddings for production scale.
4. **Celery + Redis on Windows**: Development on Windows requires WSL2 or Docker for proper Celery/Redis support.

### Medium Risk
5. **Document Processing Pipeline Idempotency**: Retry logic for failed ingestion steps needs careful design to avoid duplicate chunks.
6. **TenderLens Legal Disclaimer**: Must ensure UI/UX clearly communicates "preliminary analysis, not legal advice".
7. **Query Analyzer Complexity**: Adaptive routing is a differentiator but adds complexity. Start with deterministic rules, then evaluate against hybrid baseline.
8. **Cross-encoder Reranking Latency**: Cross-encoders add ~50-200ms per query. Need to benchmark and potentially cache.

### Low Risk
9. **Frontend Auth State Management**: JWT refresh token handling in React needs careful implementation.
10. **File Storage Backend**: Local filesystem for dev, S3-compatible for production. Abstract behind interface.

---

## Phase-Wise Implementation Plan

### Phase 0: Foundation & Infrastructure (Week 1)
**Goal**: Project scaffolding, database, configuration, basic auth

**Deliverables**:
- [ ] Project structure with all directories
- [ ] `pyproject.toml` with all dependencies
- [ ] PostgreSQL + Qdrant + Redis via Docker Compose
- [ ] Alembic migrations for core models (User, Organization, Membership)
- [ ] Configuration management (Pydantic Settings)
- [ ] JWT authentication (access + refresh tokens)
- [ ] Basic FastAPI app with health checks
- [ ] User registration, login, password hashing
- [ ] Unit tests for auth

**Dependencies**: None

---

### Phase 1: Core Data Models & Multi-Tenancy (Week 2)
**Goal**: Knowledge bases, documents, conversations with org isolation

**Deliverables**:
- [ ] Alembic migrations for KB, Document, Conversation, Message models
- [ ] Repository layer with org-scoped queries
- [ ] Service layer for KB/Document/Conversation CRUD
- [ ] API routes for KB management
- [ ] API routes for document management (metadata only, no upload yet)
- [ ] API routes for conversations
- [ ] Authorization dependencies (org membership checks)
- [ ] Integration tests for multi-tenant isolation

**Dependencies**: Phase 0

---

### Phase 2: Document Ingestion Pipeline (Week 3-4)
**Goal**: End-to-end document processing with background jobs

**Deliverables**:
- [ ] File upload API (multipart, size limits, validation)
- [ ] File storage abstraction (local + S3 interface)
- [ ] Document loaders (PDF, DOCX, TXT)
- [ ] Structure analyzer (headings, tables, sections)
- [ ] Metadata extractor (title, author, dates, page count)
- [ ] Chunking strategies (fixed, semantic, adaptive)
- [ ] BGE-small-en-v1.5 embedder (local, CPU)
- [ ] Qdrant indexer with org/KB filtering
- [ ] Celery tasks for ingestion pipeline
- [ ] Ingestion status tracking (pending, processing, completed, failed)
- [ ] Retry logic with exponential backoff
- [ ] Idempotent re-indexing on document update
- [ ] Integration tests for full ingestion flow

**Dependencies**: Phase 1

---

### Phase 3: Query Engine - Baseline Hybrid Retrieval (Week 5)
**Goal**: Reliable hybrid search (vector + BM25) with reranking

**Deliverables**:
- [ ] Vector retriever (Qdrant)
- [ ] BM25 retriever (keyword search)
- [ ] Hybrid retriever (RRF or weighted combination)
- [ ] Metadata-filtered retriever
- [ ] Cross-encoder reranker (lightweight model)
- [ ] Context builder with citation preservation
- [ ] Groq LLM integration (configurable model)
- [ ] Answer generator with citations
- [ ] Basic query API endpoint
- [ ] Retrieval evaluation framework (Ragas + custom)
- [ ] Unit tests for each retriever
- [ ] Integration tests for query flow

**Dependencies**: Phase 2

---

### Phase 4: Adaptive Query Routing (Week 6)
**Goal**: Query analyzer + retrieval router (differentiator feature)

**Deliverables**:
- [ ] Query analyzer (identifier, conceptual, comparison, numeric, constrained)
- [ ] Deterministic retrieval router (rules-based initially)
- [ ] Routing decision logging for observability
- [ ] A/B testing framework (hybrid vs adaptive)
- [ ] Evaluation harness comparing strategies
- [ ] Configuration for routing rules
- [ ] Tests for query classification accuracy

**Dependencies**: Phase 3

---

### Phase 5: Internal Dashboard (Week 7-8)
**Goal**: React dashboard for all management features

**Deliverables**:
- [ ] Vite + React + Tailwind setup
- [ ] Auth pages (login, register, password reset)
- [ ] Organization switching
- [ ] Knowledge base list/create/edit/delete
- [ ] Document upload with progress tracking
- [ ] Document list with processing status
- [ ] Chat interface with conversation history
- [ ] Source citation display
- [ ] Usage analytics page
- [ ] API key management (create, revoke, rotate)
- [ ] Responsive design
- [ ] E2E tests (Playwright)

**Dependencies**: Phase 1 (API), Phase 3 (Query API)

---

### Phase 6: External RAG-as-a-Service APIs (Week 9)
**Goal**: Company API keys for external integration

**Deliverables**:
- [ ] API key model (hashed storage, prefix for identification)
- [ ] API key CRUD (dashboard + API)
- [ ] API key authentication middleware
- [ ] Rate limiting per API key
- [ ] Request/usage logging
- [ ] Document ingestion API (external)
- [ ] Question-answering API (external)
- [ ] KB access restrictions per API key
- [ ] API documentation (OpenAPI/Swagger)
- [ ] Integration tests for external API flow

**Dependencies**: Phase 1, Phase 2, Phase 3

---

### Phase 7: TenderLens - Government Tender Analysis (Week 10-11)
**Goal**: Specialized tender analysis on top of RAGForge

**Deliverables**:
- [ ] Tender document upload (separate type)
- [ ] Eligibility criteria extractor
- [ ] Compliance requirement extractor
- [ ] Technical/financial/experience criteria analyzer
- [ ] Company document comparison (gap analysis)
- [ ] Missing/conflicting/insufficient evidence detection
- [ ] Corrigenda tracking
- [ ] Bid-readiness report generator with citations
- [ ] Deterministic validation logic (not LLM-based)
- [ ] Legal disclaimer UI
- [ ] Tests with sample tender documents

**Dependencies**: Phase 2, Phase 3, Phase 4

---

### Phase 8: Evaluation, Observability & Production Hardening (Week 12)
**Goal**: Production readiness

**Deliverables**:
- [ ] Comprehensive evaluation suite (retrieval + generation)
- [ ] Structured logging (JSON, correlation IDs)
- [ ] Metrics endpoint (Prometheus)
- [ ] Health checks (database, Qdrant, Redis, Groq)
- [ ] Docker production configs
- [ ] CI/CD pipeline (GitHub Actions)
- [ ] Database backup/restore procedures
- [ ] Security audit (auth, authorization, secrets)
- [ ] Load testing
- [ ] Documentation (API, deployment, architecture)

**Dependencies**: All previous phases

---

## Environment Variables Required

```bash
# Database
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/ragforge
DATABASE_URL_SYNC=postgresql://user:pass@localhost:5432/ragforge

# Qdrant
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=  # optional

# Redis
REDIS_URL=redis://localhost:6379/0

# Groq
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b  # configurable

# Embedding
EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
EMBEDDING_DEVICE=cpu  # or cuda

# JWT
JWT_SECRET_KEY=your_super_secret_key_min_32_chars
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# File Storage
FILE_STORAGE_TYPE=local  # or s3
FILE_STORAGE_PATH=./data/files
AWS_S3_BUCKET=  # if S3
AWS_S3_REGION=  # if S3
AWS_ACCESS_KEY_ID=  # if S3
AWS_SECRET_ACCESS_KEY=  # if S3

# Celery
CELERY_BROKER_URL=redis://localhost:6379/1
CELERY_RESULT_BACKEND=redis://localhost:6379/2

# App
APP_ENV=development  # development, staging, production
APP_HOST=0.0.0.0
APP_PORT=8000
FRONTEND_URL=http://localhost:5173

# Rate Limiting
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW_SECONDS=60
```

---

## Next Steps

1. **Review this architecture** - Confirm module structure and phase breakdown
2. **Approve Phase 0** - Begin implementation with project scaffolding
3. **Set up development environment** - Docker Compose, Python venv, Node.js

---

## Commands to Run (After Phase 0)

```bash
# Start infrastructure
docker-compose -f docker/docker-compose.dev.yml up -d

# Run migrations
alembic upgrade head

# Start API server
uvicorn apps.api.main:app --reload --host 0.0.0.0 --port 8000

# Start Celery worker (separate terminal)
celery -A apps.worker.celery_app worker --loglevel=info

# Start dashboard (separate terminal)
cd apps/dashboard && npm run dev
```