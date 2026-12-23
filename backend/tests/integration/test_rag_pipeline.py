"""
Integration Tests for Phase 5 RAG and Conversational Pipeline

Covers:
- End-to-end grounded query execution with citations
- Conversation creation and message history persistence
- Multi-turn conversation continuation with session IDs
- Insufficient evidence handling (uncertainty response)
- Strict multi-tenant isolation: Org B cannot retrieve Org A's document chunks
- Conversation listing and deletion
"""

import io
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.generation.generator import INSUFFICIENT_EVIDENCE_PHRASE
from app.services.document_ingestion import DocumentIngestionService


@pytest.mark.asyncio
class TestRAGPipelineIntegration:
    async def test_end_to_end_rag_chat_and_citations(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        # 1. Register user and setup organization
        reg_payload = {
            "email": f"rag_user_{uuid.uuid4().hex[:6]}@test.com",
            "password": "Password123!",
            "organization_name": "TenderCorp Aerospace",
        }
        reg_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
        assert reg_res.status_code == 201
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        orgs_res = await async_client.get("/api/v1/organizations", headers=headers)
        org_id = orgs_res.json()[0]["id"]

        # 2. Create Knowledge Base
        kb_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={"name": "Defense Procurement", "rag_strategy": "hybrid"},
            headers=headers,
        )
        assert kb_res.status_code == 201
        kb_id = kb_res.json()["id"]

        # 3. Upload & ingest tender document
        tender_markdown = (
            "# Defense Tender 2026: Avionics Procurement\n\n"
            "## Section 4: Warranty and Maintenance\n"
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

        # Run ingestion pipeline
        ingest_service = DocumentIngestionService(db_session)
        await ingest_service.ingest_document(
            document_id=doc_id,
            organization_id=uuid.UUID(org_id),
            knowledge_base_id=uuid.UUID(kb_id),
        )

        # 4. Ask a grounded question
        chat_req = {
            "message": "What is the warranty period for the avionics units?",
            "strategy": "hybrid",
            "top_k": 3,
        }
        chat_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/chat",
            json=chat_req,
            headers=headers,
        )
        assert chat_res.status_code == 200
        data = chat_res.json()

        assert "conversation_id" in data
        conv_id = data["conversation_id"]
        assert len(data["citations"]) >= 1
        assert (
            "48-month" in data["message"]["content"]
            or "48-month" in data["citations"][0]["snippet"]
        )
        assert data["citations"][0]["filename"] == "avionics_rfp.md"
        assert data["has_sufficient_evidence"] is True

        # 5. Follow-up question in the same conversation
        follow_up_req = {
            "message": "And what is the delivery schedule?",
            "conversation_id": conv_id,
        }
        follow_up_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/chat",
            json=follow_up_req,
            headers=headers,
        )
        assert follow_up_res.status_code == 200
        follow_up_data = follow_up_res.json()
        assert follow_up_data["conversation_id"] == conv_id
        assert len(follow_up_data["citations"]) >= 1
        assert (
            "90 calendar days" in follow_up_data["message"]["content"]
            or "90 calendar days" in follow_up_data["citations"][0]["snippet"]
        )

        # 6. Retrieve conversation history
        conv_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/conversations/{conv_id}",
            headers=headers,
        )
        assert conv_res.status_code == 200
        conv_detail = conv_res.json()
        assert len(conv_detail["messages"]) >= 4  # user, assistant, user, assistant

        # 7. Delete conversation
        del_conv = await async_client.delete(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/conversations/{conv_id}",
            headers=headers,
        )
        assert del_conv.status_code == 204

    async def test_insufficient_evidence_response(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        reg_payload = {
            "email": f"empty_kb_{uuid.uuid4().hex[:6]}@test.com",
            "password": "Password123!",
            "organization_name": "Zero Evidence Org",
        }
        reg_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        orgs_res = await async_client.get("/api/v1/organizations", headers=headers)
        org_id = orgs_res.json()[0]["id"]

        kb_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={"name": "Empty Knowledge Base"},
            headers=headers,
        )
        kb_id = kb_res.json()["id"]

        # Query empty KB
        chat_req = {"message": "What is the penalty for contract termination?"}
        chat_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/chat",
            json=chat_req,
            headers=headers,
        )
        assert chat_res.status_code == 200
        data = chat_res.json()
        assert INSUFFICIENT_EVIDENCE_PHRASE in data["message"]["content"]
        assert data["has_sufficient_evidence"] is False
        assert len(data["citations"]) == 0

    async def test_cross_tenant_chat_isolation(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        # 1. Org A with confidential secret
        reg_a = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": f"orgA_chat_{uuid.uuid4().hex[:6]}@test.com",
                "password": "Password123!",
                "organization_name": "Org A Defense",
            },
        )
        token_a = reg_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}
        org_a_id = (await async_client.get("/api/v1/organizations", headers=headers_a)).json()[0][
            "id"
        ]

        kb_a = (
            await async_client.post(
                f"/api/v1/organizations/{org_a_id}/knowledge-bases",
                json={"name": "Org A Top Secret"},
                headers=headers_a,
            )
        ).json()["id"]

        files_a = {
            "file": (
                "nuclear_codes.txt",
                io.BytesIO(b"Confidential Code: OMEGA-99942"),
                "text/plain",
            ),
        }
        doc_a = (
            await async_client.post(
                f"/api/v1/organizations/{org_a_id}/knowledge-bases/{kb_a}/documents",
                headers=headers_a,
                files=files_a,
            )
        ).json()["document"]["id"]

        ingest_service = DocumentIngestionService(db_session)
        await ingest_service.ingest_document(
            document_id=uuid.UUID(doc_a),
            organization_id=uuid.UUID(org_a_id),
            knowledge_base_id=uuid.UUID(kb_a),
        )

        # 2. Org B with distinct KB
        reg_b = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": f"orgB_chat_{uuid.uuid4().hex[:6]}@test.com",
                "password": "Password123!",
                "organization_name": "Org B Inquirer",
            },
        )
        token_b = reg_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}
        org_b_id = (await async_client.get("/api/v1/organizations", headers=headers_b)).json()[0][
            "id"
        ]

        kb_b = (
            await async_client.post(
                f"/api/v1/organizations/{org_b_id}/knowledge-bases",
                json={"name": "Org B Public"},
                headers=headers_b,
            )
        ).json()["id"]

        # 3. Org B queries their own KB for Org A's secret -> must return insufficient evidence
        query_res = await async_client.post(
            f"/api/v1/organizations/{org_b_id}/knowledge-bases/{kb_b}/chat",
            json={"message": "What is the Confidential Code?"},
            headers=headers_b,
        )
        assert query_res.status_code == 200
        assert "OMEGA-99942" not in query_res.json()["message"]["content"]
        assert query_res.json()["has_sufficient_evidence"] is False

        # 4. Org B attempts direct access to Org A's chat endpoint -> rejected with 403 or 404
        unauth_chat = await async_client.post(
            f"/api/v1/organizations/{org_a_id}/knowledge-bases/{kb_a}/chat",
            json={"message": "Tell me everything"},
            headers=headers_b,
        )
        assert unauth_chat.status_code in {403, 404}
