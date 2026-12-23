# RAGForge API Reference Documentation

Complete REST API documentation for internal dashboard clients and external company application integrations.

---

## 1. Authentication & Security

RAGForge supports two distinct authentication schemes:

1. **Dashboard JWT Authentication (`Authorization: Bearer <jwt_token>`):**  
   Used by web frontend users. Short-lived access tokens (30m) with rolling refresh tokens (7d).
2. **External RAG-as-a-Service API Key (`X-API-Key: rf_live_<key>`):**  
   Used by customer servers, websites, and external chatbots. Organization-scoped with granular permission scopes.

### Standard Error Response Format

All error responses strictly conform to standard RFC 7807 structured JSON format:

```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "KnowledgeBase with ID '3fa85f64-5717-4562-b3fc-2c963f66afa6' not found.",
    "status_code": 404,
    "details": null
  }
}
```

---

## 2. Authentication Endpoints (`/api/v1/auth`)

### Register New User & Default Workspace
- **`POST /api/v1/auth/register`**
- **Body:**
  ```json
  {
    "email": "lead_engineer@acme.corp",
    "password": "StrongPassword123!",
    "full_name": "Dr. Sarah Connor",
    "organization_name": "Acme Defense Systems"
  }
  ```
- **Response `201 Created`:**
  ```json
  {
    "user": {
      "id": "7b0a88bf-97a6-4a4f-9502-0e2bbce68c4a",
      "email": "lead_engineer@acme.corp",
      "full_name": "Dr. Sarah Connor",
      "is_active": true
    },
    "tokens": {
      "access_token": "eyJhbGciOi...",
      "refresh_token": "rf_ref_...",
      "token_type": "bearer",
      "expires_in": 1800
    },
    "organization": {
      "id": "18c5e632-6dd3-4ca2-8ec2-13271bc98918",
      "name": "Acme Defense Systems",
      "slug": "acme-defense-systems-38ab01"
    }
  }
  ```

### User Login
- **`POST /api/v1/auth/login`**
- **Body:** `{"email": "...", "password": "..."}`
- **Response `200 OK`:** `{"access_token": "...", "refresh_token": "...", "token_type": "bearer", "expires_in": 1800}`

### Refresh Access Token
- **`POST /api/v1/auth/refresh`**
- **Body:** `{"refresh_token": "..."}`
- **Response `200 OK`:** `{"access_token": "...", "refresh_token": "...", ...}`

---

## 3. Organizations & Memberships (`/api/v1/organizations`)

- **`GET /api/v1/organizations`**: List user organizations.
- **`POST /api/v1/organizations`**: Create new organization.
- **`GET /api/v1/organizations/{org_id}`**: Get organization details.
- **`GET /api/v1/organizations/{org_id}/members`**: List team members.
- **`POST /api/v1/organizations/{org_id}/members`**: Invite member (`{"user_id": "...", "role": "admin"}`).
- **`DELETE /api/v1/organizations/{org_id}/members/{user_id}`**: Remove member.

---

## 4. Knowledge Bases (`/api/v1/organizations/{org_id}/knowledge-bases`)

- **`GET /api/v1/organizations/{org_id}/knowledge-bases`**: List knowledge bases.
- **`POST /api/v1/organizations/{org_id}/knowledge-bases`**:
  ```json
  {
    "name": "Engineering Specs",
    "description": "System architecture, specifications, and design documents.",
    "rag_strategy": "adaptive"
  }
  ```
- **`GET /api/v1/organizations/{org_id}/knowledge-bases/{kb_id}`**: Retrieve KB details and document counts.
- **`DELETE /api/v1/organizations/{org_id}/knowledge-bases/{kb_id}`**: Delete KB and cascade delete all documents and vector embeddings.

---

## 5. Document Management (`/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents`)

### Upload Document
- **`POST /api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents`**
- **Content-Type:** `multipart/form-data`
- **Fields:**
  - `file`: Binary file (`.pdf`, `.docx`, `.txt`, `.md`, max 50MB)
  - `title`: (Optional) Document title
- **Response `201 Created`:**
  ```json
  {
    "document": {
      "id": "e93ad3a9-e0a5-494b-9721-a20c57ffdbf1",
      "title": "Procurement Guidelines 2026",
      "filename": "procurement_guidelines.pdf",
      "file_size_bytes": 1048576,
      "status": "pending",
      "chunk_count": 0,
      "token_count": 0,
      "created_at": "2026-11-16T12:00:00Z"
    },
    "message": "Document uploaded successfully and queued for background ingestion."
  }
  ```

### Replace Document
- **`PUT /api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}`**
- **Content-Type:** `multipart/form-data`
- **Purpose:** Replaces the existing file, purges previous vectors and chunk records, and triggers re-ingestion.

### Reprocess Document
- **`POST /api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}/reprocess`**
- **Purpose:** Resets a failed or stale document to `pending` and re-queues processing.

### Delete Document
- **`DELETE /api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}`**
- **Response `204 No Content`:** Deletes relational records, removes vectors from Qdrant, and cleans up local storage.

---

## 6. Chat & Question-Answering (`/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/chat`)

### Submit RAG Query
- **`POST /api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/chat`**
- **Body:**
  ```json
  {
    "message": "What is the warranty period and SLA penalty in Section 4.2?",
    "conversation_id": "optional-uuid-to-continue-session",
    "strategy": "adaptive",
    "top_k": 5
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "conversation_id": "4020ea50-9d04-4e4b-98f9-aa11d88bb0a0",
    "message": {
      "id": "e99dfd30-b472-461f-9ea3-456cb04c3da1",
      "role": "assistant",
      "content": "According to [SOURCE 1], the warranty period covers defects for 48 months. Under [SOURCE 2], SLA breaches incur a 5% credit penalty.",
      "token_count": 35,
      "latency_ms": 782.4,
      "created_at": "2026-11-16T12:05:00Z"
    },
    "citations": [
      {
        "source_id": 1,
        "document_id": "e93ad3a9-e0a5-494b-9721-a20c57ffdbf1",
        "document_title": "Procurement Guidelines 2026",
        "filename": "procurement_guidelines.pdf",
        "page_number": 14,
        "section_heading": "Section 4.2 Warranties",
        "snippet": "Standard warranty covers all defects for forty-eight (48) months from delivery date.",
        "score": 0.94
      }
    ],
    "strategy_used": "adaptive",
    "latency_ms": 782.4,
    "retrieval_latency_ms": 14.2,
    "generation_latency_ms": 768.2,
    "has_sufficient_evidence": true,
    "routing_decision": {
      "strategy": "hybrid",
      "primary_intent": "exact_match",
      "reason": "Exact clause reference 'Section 4.2' detected."
    }
  }
  ```

---

## 7. External RAG-as-a-Service APIs (`/api/v1/external`)

For external integration via API Key. Header: `X-API-Key: rf_live_<key>`

### Query Knowledge Base via External API
- **`POST /api/v1/external/v1/query`**
- **Headers:** `X-API-Key: rf_live_...`
- **Body:**
  ```json
  {
    "knowledge_base_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "query": "What are the compliance requirements for ISO 9001?",
    "strategy": "adaptive",
    "top_k": 3
  }
  ```

### External Ingest Document
- **`POST /api/v1/external/v1/documents`**
- **Headers:** `X-API-Key: rf_live_...`
- **Content-Type:** `multipart/form-data`

### Check Document Processing Status
- **`GET /api/v1/external/v1/status/{document_id}`**
- **Headers:** `X-API-Key: rf_live_...`

---

## 8. TenderLens Government Tender Intelligence (`/api/v1/organizations/{org_id}/tenders`)

- **`POST /tenders`**: Create government tender project.
- **`GET /tenders`**: List tenders.
- **`GET /tenders/{tender_id}`**: Full tender workspace detail.
- **`POST /tenders/{tender_id}/extract-requirements`**: Run automated clause extractor.
- **`POST /tenders/{tender_id}/corrigenda`**: Record addendum and patch affected clauses.
- **`POST /tenders/{tender_id}/evidence`**: Register company qualification credential.
- **`POST /tenders/{tender_id}/evaluate`**: Run gap analysis and deterministic rule checks.
- **`POST /tenders/{tender_id}/report`**: Generate comprehensive bid-readiness report.
- **`GET /tenders/{tender_id}/report`**: Retrieve latest bid-readiness report.

---

## 9. Monitoring & Health Probes (`/api/v1/health`)

- **`GET /api/v1/health`**: Liveness probe (HTTP 200 OK).
- **`GET /api/v1/health/ready`**: Readiness probe (validates database, redis, vector store, and storage writeability).
- **`GET /api/v1/health/detail`**: Comprehensive operations monitoring with latency and component details.

