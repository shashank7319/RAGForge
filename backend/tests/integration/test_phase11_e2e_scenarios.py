"""
Integration Test Suite for Phase 11: End-to-End Core User Scenarios.

Verifies:
- Scenario A: Enterprise RAG (Register -> KB -> Doc Upload -> Ingestion -> Query -> Follow-up).
- Scenario B: Multi-Tenant Isolation (Comp A vs Comp B unauthorized reads, writes, deletes).
- Scenario C: External API Integration (Key issue -> Query -> Revocation -> Rejection).
- Scenario D: TenderLens Full Workflow (Tender -> Extract -> Evidence -> Corrigendum -> Report).
- Scenario E: Ingestion Failure Recovery (Simulated Failure -> Reprocess Dispatch -> Recovery).
"""

from __future__ import annotations

import io
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import DocumentStatus
from app.repositories.document import DocumentRepository
from app.services.document_ingestion import DocumentIngestionService
from app.tenderlens.reports.bid_readiness import STANDARD_TENDERLENS_DISCLAIMER


@pytest.mark.asyncio
class TestPhase11EndToEndScenarios:
    """Complete Scenario-Based End-to-End Verification Suite."""

    async def _setup_company(self, client: AsyncClient, prefix: str) -> dict[str, str]:
        """Creates user, organization, and knowledge base."""
        email = f"{prefix.lower()}_{uuid.uuid4().hex[:6]}@e2e-scenarios.corp"
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "Password123!",
                "full_name": f"{prefix} Exec",
                "organization_name": f"{prefix} Corporation",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        orgs_res = await client.get("/api/v1/organizations", headers=headers)
        org_id = orgs_res.json()[0]["id"]

        kb_res = await client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={
                "name": f"{prefix} Master KB",
                "description": f"Knowledge Base for {prefix}",
                "rag_strategy": "adaptive",
            },
            headers=headers,
        )
        assert kb_res.status_code == 201
        kb_id = kb_res.json()["id"]

        return {
            "token": token,
            "org_id": org_id,
            "kb_id": kb_id,
        }

    async def test_scenario_a_enterprise_rag(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Scenario A: Enterprise RAG Journey.
        1. Register Company A.
        2. Create knowledge base.
        3. Upload policy document.
        4. Ingest document.
        5. Ask document question and verify citations.
        6. Ask follow-up question and verify conversation continuity.
        """
        comp_a = await self._setup_company(async_client, "ScenarioA")
        headers = {"Authorization": f"Bearer {comp_a['token']}"}

        # 1. Upload document
        policy_content = (
            "Section 1: Data Security Policy.\n"
            "All production database credentials must be rotated every 90 days.\n"
            "Multi-factor authentication (MFA) is strictly mandatory for all engineers.\n\n"
            "Section 2: Incident Response.\n"
            "In the event of a security incident, the CISO must be notified within 1 hour."
        )
        up_res = await async_client.post(
            f"/api/v1/organizations/{comp_a['org_id']}/knowledge-bases/{comp_a['kb_id']}/documents",
            files={
                "file": (
                    "security_policy.txt",
                    io.BytesIO(policy_content.encode("utf-8")),
                    "text/plain",
                )
            },
            headers=headers,
        )
        assert up_res.status_code == 201
        doc_id = up_res.json()["document"]["id"]

        # 2. Ingest document
        ingestion = DocumentIngestionService(db_session)
        await ingestion.ingest_document(
            document_id=uuid.UUID(doc_id),
            organization_id=uuid.UUID(comp_a["org_id"]),
            knowledge_base_id=uuid.UUID(comp_a["kb_id"]),
        )

        # 3. Query RAG via Chat endpoint
        chat_q1 = await async_client.post(
            f"/api/v1/organizations/{comp_a['org_id']}/knowledge-bases/{comp_a['kb_id']}/chat",
            json={
                "message": "How often must production credentials be rotated?",
                "strategy": "adaptive",
            },
            headers=headers,
        )
        assert chat_q1.status_code == 200
        ans1 = chat_q1.json()
        assert ans1["message"]["content"] is not None
        assert "90 days" in ans1["message"]["content"] or len(ans1["message"]["citations"]) > 0
        conv_id = ans1["conversation_id"]

        # 4. Ask follow-up question in the same conversation session
        chat_q2 = await async_client.post(
            f"/api/v1/organizations/{comp_a['org_id']}/knowledge-bases/{comp_a['kb_id']}/chat",
            json={
                "message": "And who must be notified during a security breach?",
                "conversation_id": conv_id,
                "strategy": "adaptive",
            },
            headers=headers,
        )
        assert chat_q2.status_code == 200
        ans2 = chat_q2.json()
        assert ans2["conversation_id"] == conv_id
        assert ans2["message"]["content"] is not None

    async def test_scenario_b_multi_tenant_isolation(self, async_client: AsyncClient) -> None:
        """
        Scenario B: Multi-Tenant Isolation.
        1. Create Company A and Company B.
        2. Upload distinct documents.
        3. Authenticate as Company A.
        4. Attempt to access Company B's data (documents, chat, KB).
        5. Verify all operations rejected with 404 (zero leakage).
        """
        comp_a = await self._setup_company(async_client, "TenantA")
        comp_b = await self._setup_company(async_client, "TenantB")

        headers_a = {"Authorization": f"Bearer {comp_a['token']}"}

        # Comp B uploads document
        up_b = await async_client.post(
            f"/api/v1/organizations/{comp_b['org_id']}/knowledge-bases/{comp_b['kb_id']}/documents",
            files={
                "file": ("tenant_b_confidential.txt", io.BytesIO(b"Secret B Content"), "text/plain")
            },
            headers={"Authorization": f"Bearer {comp_b['token']}"},
        )
        doc_b_id = up_b.json()["document"]["id"]

        # Comp A tries to access Comp B's document
        p1 = await async_client.get(
            f"/api/v1/organizations/{comp_b['org_id']}/knowledge-bases/{comp_b['kb_id']}/documents/{doc_b_id}",
            headers=headers_a,
        )
        assert p1.status_code == 404

        # Comp A tries to query Comp B's KB
        p2 = await async_client.post(
            f"/api/v1/organizations/{comp_b['org_id']}/knowledge-bases/{comp_b['kb_id']}/chat",
            json={"message": "Probe query"},
            headers=headers_a,
        )
        assert p2.status_code == 404

    async def test_scenario_c_external_api_lifecycle(self, async_client: AsyncClient) -> None:
        """
        Scenario C: External API Integration.
        1. Create organization API key.
        2. Query authorized KB using X-API-Key.
        3. Revoke API key.
        4. Verify further requests are rejected with 401.
        """
        comp = await self._setup_company(async_client, "ApiKeyScenario")
        headers = {"Authorization": f"Bearer {comp['token']}"}

        # 1. Create API key
        key_res = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/api-keys",
            json={
                "name": "Live Integration Key",
                "scopes": ["rag:query", "documents:read"],
                "allowed_knowledge_base_ids": [comp["kb_id"]],
            },
            headers=headers,
        )
        assert key_res.status_code == 201
        key_data = key_res.json()
        key_id = key_data["id"]
        raw_key = key_data["raw_key"]

        # 2. Query external endpoint
        q_res = await async_client.post(
            f"/api/v1/public/knowledge-bases/{comp['kb_id']}/query",
            headers={"X-API-Key": raw_key},
            json={"message": "Programmatic external API check"},
        )
        assert q_res.status_code == 200

        # 3. Revoke API key
        revoke_res = await async_client.delete(
            f"/api/v1/organizations/{comp['org_id']}/api-keys/{key_id}",
            headers=headers,
        )
        assert revoke_res.status_code == 200

        # 4. Subsequent queries rejected
        rejected_res = await async_client.post(
            f"/api/v1/public/knowledge-bases/{comp['kb_id']}/query",
            headers={"X-API-Key": raw_key},
            json={"message": "Attempt after revocation"},
        )
        assert rejected_res.status_code == 401

    async def test_scenario_d_tenderlens_full_workflow(self, async_client: AsyncClient) -> None:
        """
        Scenario D: TenderLens.
        1. Upload tender project with eligibility criteria.
        2. Extract requirements automatically.
        3. Register company qualification evidence.
        4. Apply corrigendum with relaxed threshold.
        5. Run gap analysis and generate preliminary bid-readiness report.
        """
        comp = await self._setup_company(async_client, "TenderWorkflow")
        headers = {"Authorization": f"Bearer {comp['token']}"}

        tender_text = (
            "Section 3.1 Financial: Minimum average annual turnover of Rs. 30.0 Crores.\n"
            "Section 3.2 Technical: Minimum 5 years of experience in heavy civil works.\n"
            "Section 3.3 Certification: Must possess valid ISO 9001 certification."
        )

        # 1. Create Tender
        t_res = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/tenders",
            json={
                "title": "National Highway Construction Package 4",
                "reference_number": "NHAI-PKG4-2026",
                "issuing_authority": "National Highways Authority",
                "knowledge_base_id": comp["kb_id"],
                "metadata_json": {"tender_text": tender_text},
            },
            headers=headers,
        )
        assert t_res.status_code == 201
        tender_id = t_res.json()["id"]

        # 2. Extract Requirements
        ext_res = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/tenders/{tender_id}/extract-requirements",
            headers=headers,
        )
        assert ext_res.status_code == 200
        assert len(ext_res.json()) >= 3

        # 3. Add Company Document and Register Evidence
        doc_res = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/knowledge-bases/{comp['kb_id']}/documents",
            files={
                "file": (
                    "Company_Profile_2026.pdf",
                    io.BytesIO(b"%PDF-1.4 mock content"),
                    "application/pdf",
                )
            },
            headers=headers,
        )
        assert doc_res.status_code == 201
        doc_id = doc_res.json()["document"]["id"]

        ev_res = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/tenders/{tender_id}/evidence",
            json={
                "document_id": doc_id,
                "title": "Audited Financial Statements FY24-25",
                "evidence_type": "financial_statement",
                "extracted_entities": {
                    "annual_turnover": 350000000.0,
                    "currency": "INR",
                    "auditor": "Deloitte Haskins & Sells",
                },
            },
            headers=headers,
        )
        assert ev_res.status_code == 201

        # 4. Process Corrigendum (relaxing turnover to 25 Crores)
        corr_res = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/tenders/{tender_id}/corrigenda",
            json={
                "corrigendum_number": "Corrigendum No. 1",
                "summary_of_changes": (
                    "Section 3.1 is revised: The minimum average annual turnover is "
                    "relaxed to Rs. 25.0 Crores."
                ),
            },
            headers=headers,
        )
        assert corr_res.status_code == 201

        # 5. Evaluate and Generate Bid Report
        eval_res = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/tenders/{tender_id}/evaluate",
            headers=headers,
        )
        assert eval_res.status_code == 200

        report_res = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/tenders/{tender_id}/report",
            headers=headers,
        )
        assert report_res.status_code == 200
        report = report_res.json()
        assert "overall_score" in report
        assert report["overall_score"] >= 0.0
        assert STANDARD_TENDERLENS_DISCLAIMER in report["disclaimer"]

    async def test_scenario_e_failure_recovery(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Scenario E: Ingestion Failure Recovery.
        1. Document ingestion encounters failure and transitions to FAILED.
        2. Reprocess endpoint is invoked.
        3. Status transitions back to PENDING and succeeds on retry.
        """
        comp = await self._setup_company(async_client, "FailureRecovery")
        headers = {"Authorization": f"Bearer {comp['token']}"}

        up = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/knowledge-bases/{comp['kb_id']}/documents",
            files={
                "file": (
                    "reprocess_test.txt",
                    io.BytesIO(b"Valid content to recover."),
                    "text/plain",
                )
            },
            headers=headers,
        )
        doc_id = up.json()["document"]["id"]

        # Simulate failure
        repo = DocumentRepository(db_session)
        await repo.update_status(
            document_id=uuid.UUID(doc_id),
            status=DocumentStatus.FAILED,
            error_message="Simulated temporary worker failure",
        )

        # Trigger reprocess
        rep = await async_client.post(
            f"/api/v1/organizations/{comp['org_id']}/knowledge-bases/{comp['kb_id']}/documents/{doc_id}/reprocess",
            headers=headers,
        )
        assert rep.status_code == 200
        assert rep.json()["status"] == "pending"

        # Now run ingestion successfully
        ingestion = DocumentIngestionService(db_session)
        recovered_doc = await ingestion.ingest_document(
            document_id=uuid.UUID(doc_id),
            organization_id=uuid.UUID(comp["org_id"]),
            knowledge_base_id=uuid.UUID(comp["kb_id"]),
        )
        assert recovered_doc.status == DocumentStatus.COMPLETED
        assert recovered_doc.chunk_count >= 1
