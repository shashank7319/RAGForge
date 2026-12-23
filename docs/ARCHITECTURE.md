# RAGForge System Architecture Specification

## 1. Architectural Philosophy: The Modular Monolith

RAGForge is architected as a high-cohesion, low-coupling **Modular Monolith**. Rather than premature microservice decomposition—which introduces network latency, distributed transaction complexity, and operational overhead—RAGForge encapsulates distinct domain capabilities into clear Python modules with strictly defined interfaces.

```mermaid
flowchart TD
    subgraph Clients["Presentation & Integration Layer"]
        WebUI["React 18 SPA Dashboard<br/>(Vite, TailwindCSS, Lucide)"]
        ExtClient["External Customer Apps & Chatbots<br/>(API Key Authenticated)"]
    end

    subgraph Gateway["API Gateway & Ingress"]
        Nginx["Nginx Reverse Proxy<br/>(Port 80/3000)"]
    end

    subgraph Core["RAGForge Modular Monolith (FastAPI)"]
        Auth["Auth & Multi-Tenancy<br/>(JWT, API Keys, RBAC)"]
        DocService["Document Management<br/>(Upload, Replace, Cascade)"]
        ChatService["Conversations & RAG Chat<br/>(Telemetry, History)"]
        TenderService["TenderLens Domain Engine<br/>(Criteria, Corrigenda, Gaps)"]
        EvalService["Evaluation & Monitoring<br/>(Faithfulness, Latency)"]
        
        subgraph Engine["RAG Core Engine"]
            Router["Intelligent Router & Analyzer"]
            Hybrid["Hybrid Fusion (BM25 + Dense)"]
            Rerank["Cross-Encoder Reranker"]
            Context["Citation Context Builder"]
            LLM["Groq Answer Generator"]
        end
    end

    subgraph Storage["Data & Infrastructure Layer"]
        Postgres[(PostgreSQL 15<br/>Relational & Chunks)]
        Qdrant[(Qdrant Vector DB<br/>Dense Embeddings)]
        Redis[(Redis 7<br/>Cache & Task Broker)]
        FileStore[("Isolated Local File Storage<br/>/data/files/{org_id}/{kb_id}")]
        CeleryWorker["Celery Worker<br/>Async Document Ingestion"]
    end

    WebUI --> Nginx
    Nginx --> Core
    ExtClient --> Core

    Core --> Postgres
    Core --> Qdrant
    Core --> Redis
    Core --> FileStore

    DocService -.->|Dispatch Job| CeleryWorker
    CeleryWorker --> Postgres
    CeleryWorker --> Qdrant
    CeleryWorker --> FileStore

    Engine --> LLM
    LLM -.->|HTTPS / API| GroqCloud["Groq Cloud LLM API"]
```

---

## 2. Multi-Tenant Isolation Architecture

Security in multi-tenant SaaS requires defense-in-depth across every operational tier.

```mermaid
flowchart LR
    subgraph Request["Incoming Request"]
        Req["HTTP Request<br/>(JWT or API-Key)"]
    end

    subgraph Boundary["Enforcement Boundaries"]
        ServerAuth["Server-Side Auth Dependency<br/>(Rejects spoofed org_id with 404)"]
        DBFilter["SQLAlchemy Scoped Filter<br/>WHERE org_id = :tenant_id"]
        VecFilter["Qdrant Payload Filter<br/>FieldCondition('organization_id' == tenant_id)"]
        DiskFilter["File Storage Scoped Path<br/>/data/files/{org_id}/{kb_id}/{uuid}"]
    end

    subgraph Silos["Tenant Data Silos"]
        OrgA[("Tenant A Silo")]
        OrgB[("Tenant B Silo")]
    end

    Req --> ServerAuth
    ServerAuth --> DBFilter
    ServerAuth --> VecFilter
    ServerAuth --> DiskFilter
    
    DBFilter --> OrgA
    VecFilter --> OrgA
    DiskFilter --> OrgA
```

1. **Relational Boundary (PostgreSQL):**  
   Every tenant-scoped table (`knowledge_base`, `document`, `document_chunk`, `chat_session`, `api_key`, `tender`, `tender_evidence`) possesses a mandatory indexed `organization_id` column. Repositories enforce `organization_id` filters on every SELECT, UPDATE, and DELETE query. Attempts to access unauthorized resources return HTTP 404 to prevent tenant enumeration attacks.
2. **Vector Database Boundary (Qdrant):**  
   Every chunk vector stored in Qdrant includes `organization_id` in its payload. All semantic retrieval queries attach a mandatory Qdrant `Filter` with `FieldCondition(key="organization_id", match=MatchValue(value=str(organization_id)))`. Cross-tenant vectors are impossible to retrieve.
3. **Filesystem Storage Boundary:**  
   Uploaded documents are stored inside `/data/files/{organization_id}/{knowledge_base_id}/{safe_uuid}.{ext}`. Path traversal checks (`self.base_path not in path.parents`) prevent directory escape attacks.
4. **Authentication Boundaries:**  
   - Dashboard users authenticate via JWT tokens containing verified user and organization claims.
   - External applications authenticate via `X-API-Key` headers matching SHA-256 hashed secrets scoped strictly to a single organization.

---

## 3. Dual-Pipeline RAG Design

RAGForge separates **Document Ingestion** from **Real-Time Query Processing**:

### A. Document Ingestion Pipeline

```mermaid
sequenceDiagram
    autonumber
    actor User as Client / User
    participant API as FastAPI Ingestion Endpoint
    participant Store as FileStorageManager
    participant Queue as Celery Queue
    participant Worker as Background Ingestion Worker
    participant Parser as Document Parsers
    participant Chunk as Structure-Aware Chunking
    participant Embed as BAAI/bge-small Embedder
    participant DB as PostgreSQL
    participant Vec as Qdrant Vector Store

    User->>API: Upload Document (PDF/DOCX/TXT/MD)
    API->>Store: Stream file, check extension, calculate SHA-256
    API->>DB: Insert Document record (Status: PENDING)
    API->>Queue: Dispatch ingestion task
    API-->>User: 201 Created (Pending Document)

    Queue->>Worker: Consume ingestion task
    Worker->>DB: Update status to PROCESSING
    Worker->>Store: Read file
    Worker->>Parser: Parse text, tables, and sections
    Worker->>Chunk: Chunk with structural awareness & overlap
    Worker->>Embed: Generate 384-dim dense embeddings
    Worker->>DB: Insert DocumentChunk records
    Worker->>Vec: Upsert vectors with tenant payload filters
    Worker->>DB: Update status to COMPLETED (chunk & token counts)
```

### B. Query Processing & Adaptive Retrieval Pipeline

```mermaid
flowchart TD
    Query["User Query"] --> Analyzer["Query Analyzer<br/>(Intent, Entities, Numbers, Clauses)"]
    Analyzer --> Router["Intelligent Retrieval Router"]

    Router -->|Exact Match / Clause| BM25["BM25 Keyword Engine"]
    Router -->|Conceptual / Exploratory| Semantic["Dense Vector Search (Qdrant)"]
    Router -->|Default Enterprise| Hybrid["Hybrid Search (BM25 + Dense)"]
    Router -->|Comparison / Multi-Part| Decomposer["Query Decomposer (Sub-queries)"]
    Router -->|Explicit Document / Section| MetaFilter["Metadata-Constrained Search"]

    BM25 --> RRF["Reciprocal Rank Fusion (RRF)"]
    Semantic --> RRF
    Hybrid --> RRF
    Decomposer --> RRF
    MetaFilter --> RRF

    RRF --> Reranker["Lightweight Cross-Encoder Reranker<br/>(ms-marco-MiniLM-L-6-v2)"]
    Reranker --> Builder["Context Builder & Token Budgeter<br/>([SOURCE X] Citation Attribution)"]
    Builder --> Generator["Evidence-Grounded Answer Generator<br/>(Groq Cloud LLM / openai/gpt-oss-120b)"]
    Generator --> Evaluator["Faithfulness & Citation Validator"]
    Evaluator --> Result["Grounded Answer + Verifiable Citations"]
```

---

## 4. TenderLens: Domain-Specific Application Layer

TenderLens is built **ON TOP OF** RAGForge, reusing document parsing, embedding, vector storage, and generation while adding procurement-specific intelligence:

1. **Deterministic Rule Checks:** Pure-Python threshold evaluator parses Indian notations (Crores, Lakhs) and international notations to compare turnover, past projects count, and minimum operating experience without LLM hallucinations.
2. **Corrigenda Tracking:** Detects revisions, deadline extensions, and relaxed/tightened thresholds, patching active requirements while preserving immutable pre-amendment snapshots.
3. **Gap Analysis:** Matches company qualification credentials against tender clauses, flagging findings as `supported`, `unsupported`, `conflicting`, or `requires_human_review`.
4. **Bid-Readiness Reporting:** Generates audit-ready readiness reports with weighted compliance scores, critical disqualification gap alerts, unresolved questions for bid managers, and mandatory legal disclaimers.

