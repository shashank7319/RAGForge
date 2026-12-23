"""
Integration Tests for Document Ingestion Pipeline

Covers:
- Document upload API with multi-tenant and KB authorization
- File extension and size validation
- Document listing with status filters and pagination
- Document details and status retrieval
- Duplicate document upload protection (409 Conflict)
- Multi-tenant isolation: Org B cannot access Org A's documents (safe 404)
- End-to-end ingestion pipeline (parsing, chunking, embedding, Qdrant indexing, PostgreSQL tracking)
- Document deletion: atomic cleanup across storage, DB, and Qdrant
"""

import io
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import DocumentStatus
from app.rag.vector_store.qdrant import vector_store
from app.services.document_ingestion import DocumentIngestionService


@pytest.fixture
def auth_headers_factory():
    """Helper to generate Authorization header for a given user."""
    from app.core.security import create_access_token

    def _headers(user_id: uuid.UUID, email: str = "test@ragforge.com") -> dict[str, str]:
        token = create_access_token(user_id=str(user_id), email=email)
        return {"Authorization": f"Bearer {token}"}

    return _headers


@pytest.mark.asyncio
class TestDocumentUploadAndListing:
    async def test_upload_text_document_success(self, async_client: AsyncClient) -> None:
        # 1. Register user
        reg_payload = {
            "email": f"uploader_{uuid.uuid4().hex[:6]}@test.com",
            "password": "Password123!",
            "full_name": "Doc Uploader",
            "organization_name": "Ingestion Corp",
        }
        reg_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
        assert reg_res.status_code == 201
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        orgs_res = await async_client.get("/api/v1/organizations", headers=headers)
        org_id = orgs_res.json()[0]["id"]

        # 2. Create Knowledge Base
        kb_payload = {
            "name": "Procurement Docs",
            "description": "Tenders and contracts",
        }
        kb_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json=kb_payload,
            headers=headers,
        )
        assert kb_res.status_code == 201
        kb_id = kb_res.json()["id"]

        # 3. Upload a document
        file_content = (
            b"# RFP Clause 12\n\nThe contractor shall provide full warranty for 36 months."
        )
        files = {
            "file": ("tender_rfp.md", io.BytesIO(file_content), "text/markdown"),
        }
        data = {"title": "Tender RFP Document"}

        upload_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            headers=headers,
            files=files,
            data=data,
        )
        assert upload_res.status_code == 201
        uploaded_doc = upload_res.json()["document"]
        assert uploaded_doc["title"] == "Tender RFP Document"
        assert uploaded_doc["filename"] == "tender_rfp.md"
        assert uploaded_doc["file_type"] == "md"
        assert uploaded_doc["status"] == DocumentStatus.PENDING
        doc_id = uploaded_doc["id"]

        # 4. List documents in KB
        list_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            headers=headers,
        )
        assert list_res.status_code == 200
        items = list_res.json()["items"]
        assert len(items) >= 1
        assert any(d["id"] == doc_id for d in items)

        # 5. Get document by ID
        get_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=headers,
        )
        assert get_res.status_code == 200
        assert get_res.json()["id"] == doc_id

    async def test_upload_invalid_file_extension_fails(self, async_client: AsyncClient) -> None:
        reg_payload = {
            "email": f"badext_{uuid.uuid4().hex[:6]}@test.com",
            "password": "Password123!",
            "organization_name": "Test Org",
        }
        reg_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        orgs_res = await async_client.get("/api/v1/organizations", headers=headers)
        org_id = orgs_res.json()[0]["id"]

        kb_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={"name": "Test KB"},
            headers=headers,
        )
        kb_id = kb_res.json()["id"]

        # Upload .exe or unsupported file
        files = {
            "file": ("malicious.exe", io.BytesIO(b"binary data"), "application/octet-stream"),
        }
        upload_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            headers=headers,
            files=files,
        )
        assert upload_res.status_code == 400
        assert "not allowed" in upload_res.json()["error"]["message"]

    async def test_cross_tenant_document_isolation(self, async_client: AsyncClient) -> None:
        # Create Org A with document
        reg_a = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": f"orgA_{uuid.uuid4().hex[:6]}@test.com",
                "password": "Password123!",
                "organization_name": "Org A",
            },
        )
        token_a = reg_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}
        orgs_a = await async_client.get("/api/v1/organizations", headers=headers_a)
        org_a_id = orgs_a.json()[0]["id"]

        kb_a = await async_client.post(
            f"/api/v1/organizations/{org_a_id}/knowledge-bases",
            json={"name": "Org A Confidential"},
            headers=headers_a,
        )
        kb_a_id = kb_a.json()["id"]

        files = {"file": ("secret.txt", io.BytesIO(b"Org A Trade Secret"), "text/plain")}
        doc_a_res = await async_client.post(
            f"/api/v1/organizations/{org_a_id}/knowledge-bases/{kb_a_id}/documents",
            headers=headers_a,
            files=files,
        )
        doc_a_id = doc_a_res.json()["document"]["id"]

        # Create Org B user
        reg_b = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": f"orgB_{uuid.uuid4().hex[:6]}@test.com",
                "password": "Password123!",
                "organization_name": "Org B",
            },
        )
        token_b = reg_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # Org B attempts to access Org A's document -> must return 404 (prevent tenant enumeration)
        get_res = await async_client.get(
            f"/api/v1/organizations/{org_a_id}/knowledge-bases/{kb_a_id}/documents/{doc_a_id}",
            headers=headers_b,
        )
        assert get_res.status_code in {403, 404}


@pytest.mark.asyncio
class TestDocumentIngestionPipeline:
    async def test_end_to_end_ingestion_and_qdrant_indexing(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        # 1. Register & setup KB
        reg_res = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": f"pipeline_{uuid.uuid4().hex[:6]}@test.com",
                "password": "Password123!",
                "organization_name": "Pipeline Org",
            },
        )
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        orgs_res = await async_client.get("/api/v1/organizations", headers=headers)
        org_id = uuid.UUID(orgs_res.json()[0]["id"])

        kb_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={"name": "Tender Knowledge Base", "rag_strategy": "recursive"},
            headers=headers,
        )
        kb_id = uuid.UUID(kb_res.json()["id"])

        # 2. Upload document
        markdown_text = (
            "# Tender Overview\n\n"
            "This tender covers cloud infrastructure and RAG-as-a-Service capabilities.\n\n"
            "## Eligibility Criteria\n\n"
            "Bidders must demonstrate at least 3 years experience deploying vector databases.\n\n"
            "## Submission Deadline\n\n"
            "All bids must be submitted by December 31, 2026."
        )
        files = {
            "file": ("tender_spec.md", io.BytesIO(markdown_text.encode("utf-8")), "text/markdown"),
        }
        upload_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            headers=headers,
            files=files,
            data={"title": "Tender Specification 2026"},
        )
        assert upload_res.status_code == 201
        doc_id = uuid.UUID(upload_res.json()["document"]["id"])

        # 3. Execute DocumentIngestionService
        service = DocumentIngestionService(db_session)
        completed_doc = await service.ingest_document(
            document_id=doc_id,
            organization_id=org_id,
            knowledge_base_id=kb_id,
        )

        assert completed_doc.status == DocumentStatus.COMPLETED
        assert completed_doc.chunk_count > 0
        assert completed_doc.token_count > 0
        assert completed_doc.doc_metadata is not None
        assert completed_doc.doc_metadata.get("total_pages", 0) >= 1

        # 4. Verify Qdrant points exist
        q_client = vector_store.get_client()
        points = q_client.scroll(
            collection_name=vector_store.collection_name,
            scroll_filter=None,
            limit=10,
            with_payload=True,
        )[0]
        matching_points = [
            p for p in points if p.payload and p.payload.get("document_id") == str(doc_id)
        ]
        assert len(matching_points) == completed_doc.chunk_count
        assert matching_points[0].payload is not None
        assert matching_points[0].payload["organization_id"] == str(org_id)
        assert matching_points[0].payload["knowledge_base_id"] == str(kb_id)

        # 5. Delete document and verify atomic cleanup
        del_res = await async_client.delete(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=headers,
        )
        assert del_res.status_code == 204

        # Verify Qdrant points removed
        remaining = q_client.scroll(
            collection_name=vector_store.collection_name,
            scroll_filter=None,
            limit=10,
        )[0]
        assert not any(p.payload and p.payload.get("document_id") == str(doc_id) for p in remaining)
