# Phase 1 Implementation Plan: RAGForge Project Foundation

## Overview
Set up the complete project foundation with FastAPI backend, project structure, configuration, health checks, logging, error handling, Docker, and tests. No authentication, RAG, or frontend yet.

---

## Final Folder Structure (Phase 1)

```
RAG_1/
├── .github/
│   └── workflows/
│       └── ci.yml                    # GitHub Actions CI (basic)
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI app factory
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py             # Pydantic Settings config
│   │   │   ├── exceptions.py         # Custom exceptions
│   │   │   ├── logging.py            # Structured logging config
│   │   │   └── lifespan.py           # Startup/shutdown handlers
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── router.py             # Main API router (/api/v1)
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── health.py         # Health check endpoint
│   │   │       └── routes/           # Future route modules
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── health.py             # Health response schema
│   │   │   └── common.py             # Common schemas (ErrorResponse, etc.)
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── base.py               # SQLAlchemy base model
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   └── health.py             # Health check service
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   └── base.py               # Base repository class
│   │   ├── rag/
│   │   │   ├── __init__.py
│   │   │   └── engine.py             # RAG engine placeholder (importable)
│   │   └── workers/
│   │       ├── __init__.py
│   │       └── celery_app.py         # Celery app placeholder
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── conftest.py               # Pytest fixtures
│   │   ├── unit/
│   │   │   ├── __init__.py
│   │   │   ├── test_config.py        # Config tests
│   │   │   └── test_health.py        # Health endpoint tests
│   │   └── integration/
│   │       ├── __init__.py
│   │       └── test_api.py           # API integration tests
│   ├── alembic/
│   │   ├── env.py                    # Alembic environment
│   │   ├── script.py.mako
│   │   └── versions/
│   ├── requirements.txt              # Production dependencies
│   ├── requirements-dev.txt          # Development dependencies
│   ├── pyproject.toml                # Project metadata & tool config
│   ├── .env.example                  # Environment variable template
│   ├── Dockerfile                    # Backend Dockerfile
│   └── docker-compose.yml            # Development Docker Compose
├── frontend/
│   ├── package.json                  # Will be created in Phase 5
│   └── .gitkeep                      # Placeholder
├── docs/
│   └── .gitkeep                      # Documentation placeholder
├── scripts/
│   └── .gitkeep                      # Utility scripts placeholder
├── PROJECT_CONTEXT.md                # Master context (already exists)
├── PHASE_PROGRESS.md                 # Progress tracker (already exists)
├── ARCHITECTURE.md                   # Architecture doc (already exists)
├── PHASE1_PLAN.md                    # This file
└── README.md                         # Project README
```

---

## Dependencies (Verified Compatible Versions)

### Production (`requirements.txt`)
```
fastapi==0.111.0
uvicorn[standard]==0.30.1
pydantic==2.7.4
pydantic-settings==2.3.3
python-dotenv==1.0.1
sqlalchemy==2.0.30
alembic==1.12.1
asyncpg==0.29.0
python-json-logger==2.0.7
httpx==0.27.0
redis==5.0.1
celery==5.3.6
```

### Development (`requirements-dev.txt`)
```
pytest==8.2.2
pytest-asyncio==0.23.3
pytest-cov==5.0.0
pytest-mock==3.14.0
httpx==0.27.0
ruff==0.4.8
mypy==1.10.0
pre-commit==3.7.1
```

---

## Implementation Steps

### Step 1: Create Directory Structure
Create all directories and `__init__.py` files.

### Step 2: Create Configuration Files
- `pyproject.toml` - Project metadata, tool config (ruff, mypy, pytest)
- `backend/requirements.txt` - Production deps
- `backend/requirements-dev.txt` - Dev deps
- `backend/.env.example` - Environment template

### Step 3: Core Configuration (`backend/app/core/config.py`)
- Pydantic Settings with environment-based config
- Database, Redis, Qdrant, Groq, JWT, CORS settings
- Validation and defaults

### Step 4: Exception Handling (`backend/app/core/exceptions.py`)
- Custom exception classes
- Exception handlers for consistent error responses

### Step 5: Logging (`backend/app/core/logging.py`)
- Structured JSON logging with python-json-logger
- Correlation ID support
- Log levels from config

### Step 6: Lifespan (`backend/app/core/lifespan.py`)
- Startup: database connections, logging init
- Shutdown: cleanup connections

### Step 7: Main App (`backend/app/main.py`)
- FastAPI app factory
- CORS middleware
- Exception handlers registration
- Router inclusion (/api/v1)
- Health check endpoint at root level too

### Step 8: API Router (`backend/app/api/router.py`)
- Versioned router prefix `/api/v1`
- Include health routes

### Step 9: Health Endpoint (`backend/app/api/v1/health.py`)
- GET `/health` - liveness probe
- GET `/health/ready` - readiness probe (DB, Redis, Qdrant)
- Response schemas

### Step 10: Schemas (`backend/app/schemas/`)
- Health response models
- Common error response model

### Step 11: Models Base (`backend/app/models/base.py`)
- SQLAlchemy declarative base
- Common mixins (timestamp, UUID)

### Step 12: Services & Repositories (Placeholder)
- Base classes for future use
- Health service for readiness checks

### Step 13: RAG Engine Placeholder (`backend/app/rag/engine.py`)
- Importable module stub (no functionality yet)
- Clear documentation it's a placeholder

### Step 14: Celery Placeholder (`backend/app/workers/celery_app.py`)
- Celery app stub for future workers

### Step 15: Docker Configuration
- `backend/Dockerfile` - Multi-stage build
- `backend/docker-compose.yml` - PostgreSQL, Redis, Qdrant, backend

### Step 16: Tests
- `conftest.py` - Async client fixture, test settings
- Unit tests for config loading
- Integration tests for health endpoints

### Step 17: CI/CD (Basic)
- GitHub Actions workflow for lint, type-check, test

### Step 18: README
- Project overview
- Quick start commands
- Environment setup

---

## Commands to Run After Implementation

```bash
# 1. Install dependencies
cd backend && pip install -r requirements.txt -r requirements-dev.txt

# 2. Start infrastructure
docker-compose up -d

# 3. Run tests
pytest -v

# 4. Start development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# 5. Verify health endpoints
curl http://localhost:8000/health
curl http://localhost:8000/health/ready
curl http://localhost:8000/api/v1/health

# 6. View Swagger docs
open http://localhost:8000/docs
```

---

## Acceptance Criteria Verification

| Criterion | Test |
|-----------|------|
| FastAPI starts successfully | `uvicorn app.main:app --reload` runs without errors |
| `/health` works | `GET /health` returns 200 with `{"status": "ok"}` |
| Swagger documentation loads | `GET /docs` returns HTML page |
| Configuration loads correctly | Tests verify settings from `.env` |
| Basic tests pass | `pytest -v` shows all tests passing |

---

## Known Limitations (Phase 1)
- No database models yet (Phase 2)
- No authentication (Phase 2)
- No RAG engine implementation (Phase 3+)
- No frontend (Phase 5)
- Celery worker not functional (placeholder only)
- Qdrant/Redis health checks will fail until infrastructure runs