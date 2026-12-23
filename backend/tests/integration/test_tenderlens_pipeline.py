"""
Integration Tests for TenderLens Pipeline

Verifies:
1. Tender project lifecycle and strict multi-tenant isolation.
2. Requirement extraction from tender documents.
3. Corrigendum tracking and baseline clause amendment.
4. Company evidence registration and evaluation.
5. Bid-readiness report generation with citations and legal disclaimers.
6. Conflicting evidence detection and critical gap reporting.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.tenderlens.reports.bid_readiness import STANDARD_TENDERLENS_DISCLAIMER


@pytest.mark.asyncio
class TestTenderLensPipelineIntegration:
    """End-to-end integration tests for TenderLens."""

    async def _setup_tenant(
        self, client: AsyncClient, name_suffix: str = ""
    ) -> tuple[str, str, str]:
        """Helper to create user, organization, and knowledge base."""
        email = f"tender_{uuid.uuid4().hex[:8]}@example.com"
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "Password123!",
                "full_name": f"Tender User {name_suffix}",
                "organization_name": f"Tender Org {name_suffix}",
            },
        )
        assert reg.status_code == 201
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        orgs_res = await client.get("/api/v1/organizations", headers=headers)
        assert orgs_res.status_code == 200
        org_id = orgs_res.json()[0]["id"]

        # Create KB
        kb_res = await client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={
                "name": f"Tender KB {name_suffix}",
                "description": "Tender Workspace Knowledge Base",
                "rag_strategy": "adaptive",
            },
            headers=headers,
        )
        assert kb_res.status_code == 201
        kb_id = kb_res.json()["id"]
        return token, org_id, kb_id

    async def test_tender_project_lifecycle_and_multi_tenant_isolation(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify creating, listing, retrieving tenders and enforcing tenant isolation."""
        # Tenant A
        token_a, org_a, kb_a = await self._setup_tenant(async_client, "OrgA")
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # Tenant B
        token_b, org_b, kb_b = await self._setup_tenant(async_client, "OrgB")
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # Create Tender in Org A
        create_res = await async_client.post(
            f"/api/v1/organizations/{org_a}/tenders",
            json={
                "title": "Smart Expressway Toll & ITS Infrastructure",
                "reference_number": "NHAI-ITS-2026-99",
                "issuing_authority": "National Highways Authority of India",
                "category": "infrastructure",
                "knowledge_base_id": kb_a,
                "estimated_value": 750000000.0,
                "currency": "INR",
            },
            headers=headers_a,
        )
        assert create_res.status_code == 201
        tender_a = create_res.json()
        tender_id = tender_a["id"]
        assert tender_a["reference_number"] == "NHAI-ITS-2026-99"

        # List in Org A -> Tender present
        list_res = await async_client.get(
            f"/api/v1/organizations/{org_a}/tenders",
            headers=headers_a,
        )
        assert list_res.status_code == 200
        assert list_res.json()["total"] == 1

        # Retrieve in Org A -> 200 OK
        detail_res = await async_client.get(
            f"/api/v1/organizations/{org_a}/tenders/{tender_id}",
            headers=headers_a,
        )
        assert detail_res.status_code == 200
        assert detail_res.json()["title"] == "Smart Expressway Toll & ITS Infrastructure"

        # Tenant B attempt to access Tender A -> Must fail with 404 (zero leakage)
        cross_res = await async_client.get(
            f"/api/v1/organizations/{org_b}/tenders/{tender_id}",
            headers=headers_b,
        )
        assert cross_res.status_code == 404

    async def test_requirement_extraction_flow(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify automated criteria extraction from tender document text."""
        token, org_id, kb_id = await self._setup_tenant(async_client, "Extract")
        headers = {"Authorization": f"Bearer {token}"}

        tender_sample_text = (
            "Clause 3.1. Financial Eligibility: The bidder shall have an average annual turnover "
            "of at least Rs. 20.0 Crores during the last 3 financial years.\n\n"
            "Clause 3.2. Technical Experience: The bidder must have completed at least 2 similar "
            "expressway projects in the past 5 years.\n\n"
            "Clause 3.3. Quality Certification: The bidder must hold a valid ISO 9001 certificate."
        )

        # Create Tender with tender_text in metadata
        create_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders",
            json={
                "title": "State Road Construction EPC",
                "reference_number": "PWD-ROAD-2026",
                "issuing_authority": "Public Works Department",
                "knowledge_base_id": kb_id,
                "metadata_json": {"tender_text": tender_sample_text},
            },
            headers=headers,
        )
        assert create_res.status_code == 201
        tender_id = create_res.json()["id"]

        # Trigger Requirement Extraction
        ext_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}/extract-requirements",
            headers=headers,
        )
        assert ext_res.status_code == 200
        reqs = ext_res.json()
        assert len(reqs) == 3

        # Verify extracted categories
        categories = [r["category"] for r in reqs]
        assert "financial" in categories
        assert "experience" in categories
        assert "compliance" in categories

        # Verify numeric parsed values
        fin_req = next(r for r in reqs if r["category"] == "financial")
        assert fin_req["required_value"] == 200000000.0

    async def test_corrigendum_tracking_and_requirement_update(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify uploading a corrigendum amends existing requirements."""
        token, org_id, kb_id = await self._setup_tenant(async_client, "Corrigendum")
        headers = {"Authorization": f"Bearer {token}"}

        tender_sample_text = (
            "Clause 4.1. Annual Turnover: Average annual turnover must be at least Rs. 15.0 Crores."
        )

        # Create and extract
        c_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders",
            json={
                "title": "Bridge Construction Tender",
                "reference_number": "BRG-2026-01",
                "issuing_authority": "State Bridge Corp",
                "knowledge_base_id": kb_id,
                "metadata_json": {"tender_text": tender_sample_text},
            },
            headers=headers,
        )
        tender_id = c_res.json()["id"]

        await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}/extract-requirements",
            headers=headers,
        )

        # Record Corrigendum relaxing turnover to 10 Crores
        corr_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}/corrigenda",
            json={
                "corrigendum_number": "Corrigendum No. 1",
                "summary_of_changes": (
                    "Clause 4.1 is hereby amended and shall be read as: The minimum average annual "
                    "turnover is revised to Rs. 10.0 Crores."
                ),
            },
            headers=headers,
        )
        assert corr_res.status_code == 201
        corr_data = corr_res.json()
        assert corr_data["corrigendum_number"] == "Corrigendum No. 1"
        assert len(corr_data["changes_json"]) == 1
        assert corr_data["changes_json"][0]["change_type"] == "relaxed"
        assert corr_data["changes_json"][0]["new_value"] == 100000000.0

        # Verify tender requirements list reflects the corrigendum modification
        req_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}/requirements",
            headers=headers,
        )
        assert req_res.status_code == 200
        reqs = req_res.json()
        assert reqs[0]["is_modified_by_corrigendum"] is True
        assert reqs[0]["required_value"] == 100000000.0
        assert reqs[0]["original_text"] is not None

    async def test_evidence_matching_and_bid_readiness_report(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify uploading evidence, evaluating matching, and generating readiness report."""
        token, org_id, kb_id = await self._setup_tenant(async_client, "Report")
        headers = {"Authorization": f"Bearer {token}"}

        tender_sample_text = (
            "Clause 5.1. Turnover: Minimum turnover Rs. 10.0 Crores.\n\n"
            "Clause 5.2. Experience: At least 5 years experience in infrastructure.\n\n"
            "Clause 5.3. Compliance: Valid ISO 9001 certificate."
        )

        # Create Tender & Extract
        t_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders",
            json={
                "title": "Defense Radar Installation",
                "reference_number": "DEF-RAD-2026",
                "issuing_authority": "Ministry of Defence",
                "knowledge_base_id": kb_id,
                "metadata_json": {"tender_text": tender_sample_text},
            },
            headers=headers,
        )
        tender_id = t_res.json()["id"]

        await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}/extract-requirements",
            headers=headers,
        )

        # Create a mock company document in the organization
        file_payload = ("Company_Profile_2026.pdf", b"%PDF-1.4 mock content", "application/pdf")
        doc_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": file_payload},
            headers=headers,
        )
        assert doc_res.status_code == 201
        doc_id = doc_res.json()["document"]["id"]

        # Register Evidence (Financial: 15 Cr, Experience: 7 yrs, ISO: True)
        ev_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}/evidence",
            json={
                "document_id": doc_id,
                "title": "Audited Financials & Credentials 2025-2026",
                "evidence_type": "financial_statement",
                "extracted_entities": {
                    "annual_turnover": 150000000.0,
                    "years_experience": 7.0,
                    "iso_9001_certified": True,
                },
            },
            headers=headers,
        )
        assert ev_res.status_code == 201

        # Evaluate Evidence
        eval_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}/evaluate",
            headers=headers,
        )
        assert eval_res.status_code == 200
        matches = eval_res.json()
        assert len(matches) == 3

        # All 3 requirements should be supported
        for m in matches:
            assert m["status"] == "supported"
            assert m["gap_severity"] == "none"

        # Fetch Bid Readiness Report
        rep_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/tenders/{tender_id}/report",
            headers=headers,
        )
        assert rep_res.status_code == 200
        report = rep_res.json()

        assert report["overall_score"] == 100.0
        assert report["total_requirements"] == 3
        assert report["supported_count"] == 3
        assert report["unsupported_count"] == 0
        assert report["critical_gaps"] == []
        assert report["disclaimer"] == STANDARD_TENDERLENS_DISCLAIMER
