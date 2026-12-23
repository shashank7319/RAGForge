# RAGForge Database Operations & Runbook

This runbook documents relational schema migrations, connection pooling configurations, automated backup procedures, and disaster recovery strategies for RAGForge.

---

## 1. Schema Architecture & Tables

RAGForge utilizes PostgreSQL 15+ as its primary relational store with SQLAlchemy 2.0 async engine and Alembic migrations.

### Core Relational Models (12 Entities)

| Table Name | Model | Purpose | Cascade Rules |
|---|---|---|---|
| `user` | `User` | User accounts, credentials, superuser flags | Self-contained |
| `organization` | `Organization` | Tenant root boundary | Deletes all child entities on remove |
| `membership` | `Membership` | User-to-Organization mapping with `Role` enum | `CASCADE` on User/Org delete |
| `token_blacklist` / `refresh_token` | `RefreshToken` | Hashed refresh tokens & session revocation | `CASCADE` on User delete |
| `knowledge_base` | `KnowledgeBase` | Organization-scoped knowledge base silos | `CASCADE` on Org delete |
| `document` | `Document` | Document metadata, hashes, storage paths, status | `CASCADE` on KB delete |
| `document_chunk` | `DocumentChunk` | Extracted passages, token counts, indexes | `CASCADE` on Document delete |
| `chat_session` / `conversation` | `ChatSession` | Multi-turn conversation sessions | `CASCADE` on KB delete |
| `chat_message` | `ChatMessage` | User queries, assistant replies, telemetry | `CASCADE` on Session delete |
| `api_key` | `ApiKey` | Organization API keys with hashed secrets & scopes | `CASCADE` on Org delete |
| `evaluation_run` | `EvaluationRun` | Recorded benchmark runs and aggregate metrics | `CASCADE` on Org delete |
| `evaluation_item_result` | `EvaluationItemResult` | Query-level evaluation details and claims | `CASCADE` on Run delete |
| `tender` | `Tender` | Government tender projects and metadata | `CASCADE` on Org delete |
| `tender_corrigendum` | `TenderCorrigendum` | Corrigenda addenda and clause modifications | `CASCADE` on Tender delete |
| `tender_requirement` | `TenderRequirement` | Extracted criteria (financial, experience, ISO) | `CASCADE` on Tender delete |
| `tender_evidence` | `TenderEvidence` | Company qualification credentials | `CASCADE` on Tender delete |
| `requirement_match` | `RequirementMatch` | Evaluated compliance findings and citations | `CASCADE` on Tender delete |
| `bid_readiness_report` | `BidReadinessReport` | Readiness reports with scores and disclaimers | `CASCADE` on Tender delete |

---

## 2. Alembic Migration Workflows

Migrations are managed via Alembic in `backend/alembic/`.

### Migration Commands

```bash
# Navigate to backend directory
cd backend

# Apply all pending migrations to latest schema
alembic upgrade head

# Inspect current applied revision
alembic current

# View migration history
alembic history --verbose

# Roll back the single most recent migration
alembic downgrade -1

# Roll back to specific revision
alembic downgrade <revision_id>

# Generate new migration after editing SQLAlchemy models
alembic revision --autogenerate -m "describe_schema_change"
```

### Migration History Reference

1. `001_initial_schema.py`: User, Organization, Membership, KnowledgeBase, RefreshToken.
2. `002_document_tables.py`: Document and DocumentChunk tables.
3. `003_chat_tables.py`: ChatSession and ChatMessage tables.
4. `004_api_key_tables.py`: ApiKey table with hashed secrets, scopes, and rate limits.
5. `005_evaluation_tables.py`: EvaluationRun and EvaluationItemResult benchmark tables.
6. `006_tenderlens_tables.py`: TenderLens government tender intelligence tables.

---

## 3. Connection Pooling & Tuning

PostgreSQL database connections are managed asynchronously via `asyncpg` and SQLAlchemy's `AsyncEngine`.

### Recommended Production Settings (`backend/app/core/config.py`)

```ini
DATABASE_POOL_SIZE=20          # Base persistent connection pool size
DATABASE_MAX_OVERFLOW=30       # Maximum burst connections allowed
DATABASE_POOL_TIMEOUT=30       # Seconds to wait before raising pool timeout error
DATABASE_POOL_RECYCLE=1800     # Recycle connections every 30 minutes to prevent idle drops
```

### PostgreSQL Server Configuration (`postgresql.conf`)

```ini
max_connections = 150
shared_buffers = 2GB
effective_cache_size = 6GB
maintenance_work_mem = 512MB
checkpoint_completion_target = 0.9
wal_buffers = 16MB
default_statistics_target = 100
random_page_cost = 1.1
work_mem = 16MB
```

---

## 4. Backup Procedures

RAGForge persistence spans three storage layers:
1. **PostgreSQL** (metadata, relational state, text chunks, evaluations)
2. **Qdrant** (dense vector embeddings)
3. **Local/S3 Storage** (raw uploaded PDFs and documents)

### A. PostgreSQL Logical Backup (`pg_dump`)

Run automated daily snapshots using compressed directory format:

```bash
# Automated Daily Backup Script
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_DIR="/var/backups/ragforge/postgres"
mkdir -p "$BACKUP_DIR"

# Backup with pg_dump custom format (-Fc enables parallel restore)
pg_dump -h localhost -U ragforge -d ragforge -Fc -f "$BACKUP_DIR/ragforge_${TIMESTAMP}.dump"

# Retain last 14 daily backups, delete older
find "$BACKUP_DIR" -type f -name "*.dump" -mtime +14 -delete
```

### B. Qdrant Vector Collection Snapshot

Trigger Qdrant's snapshot API to capture all dense vector indexes:

```bash
# Create Snapshot for collection 'ragforge_chunks'
curl -X POST "http://localhost:6333/collections/ragforge_chunks/snapshots"

# Download latest snapshot archive
SNAPSHOT_NAME=$(curl -s "http://localhost:6333/collections/ragforge_chunks/snapshots" | jq -r '.[-1].name')
curl -o "/var/backups/ragforge/qdrant/${SNAPSHOT_NAME}" \
     "http://localhost:6333/collections/ragforge_chunks/snapshots/${SNAPSHOT_NAME}"
```

### C. File Storage Snapshot

```bash
# Archive document storage directory
tar -czf "/var/backups/ragforge/files/files_${TIMESTAMP}.tar.gz" -C /app/data/files .
```

---

## 5. Disaster Recovery & Restore Runbook

In the event of total server outage or database corruption, execute the following restoration sequence:

### Step 1: Provision Clean Infrastructure
Ensure PostgreSQL 15, Redis 7, and Qdrant v1.9 services are running.

### Step 2: Restore PostgreSQL Database
```bash
# Drop corrupt database if existing and recreate clean DB
dropdb -h localhost -U ragforge ragforge --if-exists
createdb -h localhost -U ragforge ragforge

# Restore from latest .dump file
pg_restore -h localhost -U ragforge -d ragforge --clean --if-exists -v "/var/backups/ragforge/postgres/ragforge_latest.dump"

# Verify tables and row counts
psql -h localhost -U ragforge -d ragforge -c "SELECT count(*) FROM organization; SELECT count(*) FROM document;"
```

### Step 3: Restore Qdrant Collections
```bash
# Restore Qdrant collection from snapshot file
curl -X POST "http://localhost:6333/collections/ragforge_chunks/snapshots/upload" \
     -H "Content-Type:multipart/form-data" \
     -F "snapshot=@/var/backups/ragforge/qdrant/ragforge_chunks_latest.snapshot"
```

*Note: If Qdrant snapshots are missing, Qdrant can be 100% regenerated from PostgreSQL `document_chunk` records by re-running the background embedding task.*

### Step 4: Restore Document Files
```bash
tar -xzf "/var/backups/ragforge/files/files_latest.tar.gz" -C /app/data/files/
```

### Step 5: Verification & Readiness Probe
```bash
curl -sf http://localhost:8000/api/v1/health/ready | jq .
```
Verify `status: "ready"` and all components report `healthy`.

