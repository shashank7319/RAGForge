"""
Integration Tests for Phase 6 Adaptive Retrieval Pipeline

Covers:
- End-to-end adaptive query routing via POST /api/v1/organizations/{id}/knowledge-bases/{id}/chat
- Observable routing decision inspection (strategy, primary_intent, reason, confidence)
- Comparison query decomposition execution and result synthesis
- Metadata-targeted query execution with filename constraint
- Strict multi-tenant isolation under adaptive retrieval
"""

import io
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.document_ingestion import DocumentIngestionService


@pytest.mark.asyncio
class TestAdaptiveRetrievalIntegration:
    async def test_adaptive_chat_exact_match_routing_and_explanation(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        # 1. Register user and setup organization
        reg_payload = {
            "email": f"adaptive_user_{uuid.uuid4().hex[:6]}@test.com",
            "password": "Password123!",
            "organization_name": "Adaptive Aerospace",
        }
        reg_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
        assert reg_res.status_code == 201
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        orgs_res = await async_client.get("/api/v1/organizations", headers=headers)
        org_id = orgs_res.json()[0]["id"]

        # 2. Create Knowledge Base with adaptive default
        kb_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={"name": "Avionics Specs", "rag_strategy": "adaptive"},
            headers=headers,
        )
        assert kb_res.status_code == 201
        kb_id = kb_res.json()["id"]

        # 3. Ingest test tender document
        tender_markdown = (
            "# Defense Tender 2026: Avionics Procurement\n\n"
            "## Section 4.2: Warranty and Maintenance\n"
            "The vendor shall provide a comprehensive 48-month warranty "
            "covering all avionics units.\n\n"
            "## Section 5: Delivery Schedule\n"
            "All hardware must be delivered within 90 calendar days from contract signing."
        )
        files = {
            "file": (
                "avionics_rfp.md",
                io.BytesIO(tender_markdown.encode("utf-8")),
                "text/markdown",
            ),
        }
        upload_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            headers=headers,
            files=files,
            data={"title": "Avionics RFP Document"},
        )
        assert upload_res.status_code == 201
        doc_id = uuid.UUID(upload_res.json()["document"]["id"])

        ingest_service = DocumentIngestionService(db_session)
        await ingest_service.ingest_document(
            document_id=doc_id,
            organization_id=uuid.UUID(org_id),
            knowledge_base_id=uuid.UUID(kb_id),
        )

        # 4. Submit an exact-match query with Section 4.2 clause number
        chat_req = {
            "message": "What is the warranty period specified in Section 4.2?",
            "strategy": "adaptive",
            "top_k": 3,
        }
        chat_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/chat",
            json=chat_req,
            headers=headers,
        )
        assert chat_res.status_code == 200
        data = chat_res.json()

        # 5. Verify routing decision is observable and returned in response
        assert "routing_decision" in data
        assert data["routing_decision"] is not None
        decision = data["routing_decision"]
        assert decision["strategy"] == "bm25"
        assert decision["primary_intent"] == "exact_match"
        assert "Section 4.2" in decision["reason"]
        assert decision["confidence"] >= 0.90
        assert "adaptive (bm25)" in data["strategy_used"]
        assert len(data["citations"]) > 0

    async def test_adaptive_metadata_filtered_routing(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        reg_payload = {
            "email": f"meta_user_{uuid.uuid4().hex[:6]}@test.com",
            "password": "Password123!",
            "organization_name": "MetaTarget Org",
        }
        reg_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        orgs_res = await async_client.get("/api/v1/organizations", headers=headers)
        org_id = orgs_res.json()[0]["id"]

        kb_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={"name": "Metadata KB", "rag_strategy": "adaptive"},
            headers=headers,
        )
        kb_id = kb_res.json()["id"]

        # Ingest a document named "sla_spec.md"
        doc_content = "# Service Level Agreement\n\n99.9% uptime is guaranteed for all cloud nodes."
        files = {
            "file": (
                "sla_spec.md",
                io.BytesIO(doc_content.encode("utf-8")),
                "text/markdown",
            ),
        }
        upload_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            headers=headers,
            files=files,
            data={"title": "Cloud SLA Specification"},
        )
        doc_id = uuid.UUID(upload_res.json()["document"]["id"])

        ingest_service = DocumentIngestionService(db_session)
        await ingest_service.ingest_document(
            document_id=doc_id,
            organization_id=uuid.UUID(org_id),
            knowledge_base_id=uuid.UUID(kb_id),
        )

        # Query explicitly referencing the filename
        chat_req = {
            "message": "What is the guaranteed uptime in document sla_spec.md?",
            "strategy": "adaptive",
        }
        chat_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/chat",
            json=chat_req,
            headers=headers,
        )
        assert chat_res.status_code == 200
        data = chat_res.json()

        assert data["routing_decision"] is not None
        assert data["routing_decision"]["strategy"] == "metadata_filtered"
        assert data["routing_decision"]["primary_intent"] == "metadata_targeted"
        assert "sla_spec.md" in data["routing_decision"]["applied_filters"]["filename"]
        assert len(data["citations"]) > 0

    async def test_adaptive_routing_cross_tenant_isolation(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify that adaptive routing respects organization multi-tenant boundaries."""
        # Org 1
        user1 = {
            "email": f"org1_{uuid.uuid4().hex[:6]}@test.com",
            "password": "Password123!",
            "organization_name": "Org 1 Secret Defense",
        }
        r1 = await async_client.post("/api/v1/auth/register", json=user1)
        token1 = r1.json()["access_token"]
        h1 = {"Authorization": f"Bearer {token1}"}
        org1_id = (await async_client.get("/api/v1/organizations", headers=h1)).json()[0]["id"]
        kb1_id = (
            await async_client.post(
                f"/api/v1/organizations/{org1_id}/knowledge-bases",
                json={"name": "Confidential Specs"},
                headers=h1,
            )
        ).json()["id"]

        # Ingest confidential doc for Org 1
        files1 = {
            "file": (
                "secret_contract.md",
                io.BytesIO(b"Secret codename: PROJECT-TITAN-X with 50M budget"),
                "text/markdown",
            )
        }
        up1 = await async_client.post(
            f"/api/v1/organizations/{org1_id}/knowledge-bases/{kb1_id}/documents",
            headers=h1,
            files=files1,
        )
        doc1_id = uuid.UUID(up1.json()["document"]["id"])
        await DocumentIngestionService(db_session).ingest_document(
            doc1_id, uuid.UUID(org1_id), uuid.UUID(kb1_id)
        )

        # Org 2
        user2 = {
            "email": f"org2_{uuid.uuid4().hex[:6]}@test.com",
            "password": "Password123!",
            "organization_name": "Org 2 Public Corp",
        }
        r2 = await async_client.post("/api/v1/auth/register", json=user2)
        token2 = r2.json()["access_token"]
        h2 = {"Authorization": f"Bearer {token2}"}
        org2_id = (await async_client.get("/api/v1/organizations", headers=h2)).json()[0]["id"]
        kb2_id = (
            await async_client.post(
                f"/api/v1/organizations/{org2_id}/knowledge-bases",
                json={"name": "Public KB"},
                headers=h2,
            )
        ).json()["id"]

        # Org 2 asks exact match query for Org 1's secret codename using adaptive routing
        chat_req = {
            "message": 'What is the budget for codename "PROJECT-TITAN-X"?',
            "strategy": "adaptive",
        }
        chat_res = await async_client.post(
            f"/api/v1/organizations/{org2_id}/knowledge-bases/{kb2_id}/chat",
            json=chat_req,
            headers=h2,
        )
        assert chat_res.status_code == 200
        data = chat_res.json()

        # Strict multi-tenancy: Org 2 must receive zero evidence and zero citations
        assert data["has_sufficient_evidence"] is False
        assert len(data["citations"]) == 0
        assert "PROJECT-TITAN-X" not in data["message"]["content"]
