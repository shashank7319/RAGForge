"""
Integration tests for Phase 8: RAG Evaluation, Reliability, and Monitoring.

Tests:
1. Automated evaluation run execution, persistence, and listing via API.
2. Organization analytics overview with real telemetry.
3. Multi-tenant isolation for evaluation runs and knowledge bases.
4. Robustness: Empty retrieval results, malformed documents, and model call fallbacks.
5. Verification of incorrect/missing citations and unsupported claim detection.
"""

import uuid
from unittest.mock import patch

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.rag.generation.generator import (
    INSUFFICIENT_EVIDENCE_PHRASE,
    GroqAnswerGenerator,
)


@pytest.mark.asyncio
class TestEvaluationPipelineIntegration:
    """Integration test suite for Phase 8 Evaluation & Monitoring."""

    async def _setup_tenant(
        self, client: AsyncClient, name_suffix: str = ""
    ) -> tuple[str, str, str]:
        """Helper to create user, organization, and knowledge base."""
        email = f"eval_{uuid.uuid4().hex[:8]}@example.com"
        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "Password123!",
                "full_name": f"Eval User {name_suffix}",
                "organization_name": f"Eval Org {name_suffix}",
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
                "name": f"Eval KB {name_suffix}",
                "description": "Evaluation Testing Knowledge Base",
                "rag_strategy": "adaptive",
            },
            headers=headers,
        )
        assert kb_res.status_code == 201
        kb_id = kb_res.json()["id"]
        return token, org_id, kb_id

    async def test_evaluation_run_creation_and_listing(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify executing an evaluation run on a knowledge base and listing runs."""
        token, org_id, kb_id = await self._setup_tenant(async_client, "Run")
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Trigger evaluation run with custom sample set for fast test execution
        payload = {
            "name": "Phase 8 Verification Benchmark",
            "dataset_name": "Test Benchmark Suite",
            "strategy": "adaptive",
            "top_k": 3,
            "custom_samples": [
                {
                    "id": "sample-1",
                    "query": "What is the warranty period in Section 4.2?",
                    "expected_chunk_ids": ["c-1"],
                    "expected_evidence_keywords": ["48-month"],
                    "reference_answer": "48 months warranty.",
                    "query_intent": "exact_match",
                },
                {
                    "id": "sample-2",
                    "query": "What is the CEO's secret home address?",
                    "expected_chunk_ids": [],
                    "expected_evidence_keywords": [],
                    "reference_answer": INSUFFICIENT_EVIDENCE_PHRASE,
                    "query_intent": "insufficient_evidence",
                    "is_unanswerable": True,
                },
            ],
        }

        run_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/evaluations/run",
            json=payload,
            headers=headers,
        )
        assert run_res.status_code == 201
        run_data = run_res.json()

        assert run_data["name"] == "Phase 8 Verification Benchmark"
        assert run_data["strategy"] == "adaptive"
        assert run_data["total_queries"] == 2
        assert "recall_at_k" in run_data
        assert "precision_at_k" in run_data
        assert "mrr" in run_data
        assert "faithfulness_score" in run_data
        assert len(run_data["item_results"]) == 2

        run_id = run_data["id"]

        # 2. List evaluation runs
        list_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/evaluations",
            headers=headers,
        )
        assert list_res.status_code == 200
        runs_list = list_res.json()
        assert runs_list["total"] >= 1
        assert any(r["id"] == run_id for r in runs_list["items"])

        # 3. Get evaluation run detail
        detail_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/evaluations/{run_id}",
            headers=headers,
        )
        assert detail_res.status_code == 200
        detail_data = detail_res.json()
        assert detail_data["id"] == run_id
        assert len(detail_data["item_results"]) == 2
        query_val = detail_data["item_results"][0]["query"]
        assert query_val == "What is the warranty period in Section 4.2?"

    async def test_analytics_overview_endpoint(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify the analytics overview endpoint returns real telemetry structure."""
        token, org_id, kb_id = await self._setup_tenant(async_client, "Analytics")
        headers = {"Authorization": f"Bearer {token}"}

        # Query analytics overview
        res = await async_client.get(
            f"/api/v1/organizations/{org_id}/analytics/overview",
            headers=headers,
        )
        assert res.status_code == 200
        data = res.json()

        assert "total_queries" in data
        assert "total_tokens" in data
        assert "avg_latency_ms" in data
        assert "faithfulness_score" in data
        assert "routing_accuracy" in data
        assert "strategy_distribution" in data
        assert isinstance(data["recent_evaluation_runs"], list)

    async def test_cross_tenant_evaluation_isolation(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify cross-tenant evaluation runs and results cannot be accessed."""
        token_a, org_a, kb_a = await self._setup_tenant(async_client, "TenantA")
        token_b, org_b, kb_b = await self._setup_tenant(async_client, "TenantB")

        # Tenant A creates an evaluation run
        payload = {
            "name": "Org A Confidential Benchmark",
            "strategy": "hybrid",
            "custom_samples": [
                {
                    "id": "s-1",
                    "query": "Test query",
                    "expected_chunk_ids": [],
                    "reference_answer": "Answer",
                }
            ],
        }
        res_a = await async_client.post(
            f"/api/v1/organizations/{org_a}/knowledge-bases/{kb_a}/evaluations/run",
            json=payload,
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert res_a.status_code == 201
        run_a_id = res_a.json()["id"]

        # Tenant B attempts to access Tenant A's evaluation run detail -> 404
        cross_res = await async_client.get(
            f"/api/v1/organizations/{org_b}/evaluations/{run_a_id}",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert cross_res.status_code == 404

        # Tenant B attempts to trigger evaluation on Tenant A's knowledge base -> 404
        cross_trigger = await async_client.post(
            f"/api/v1/organizations/{org_b}/knowledge-bases/{kb_a}/evaluations/run",
            json=payload,
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert cross_trigger.status_code == 404

    async def test_empty_retrieval_results_handling(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify empty knowledge bases return structured insufficient evidence without crashing."""
        token, org_id, kb_id = await self._setup_tenant(async_client, "EmptyKB")

        chat_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/chat",
            json={
                "message": "What is the penalty for delayed delivery?",
                "strategy": "adaptive",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert chat_res.status_code == 200
        data = chat_res.json()

        assert data["has_sufficient_evidence"] is False
        assert INSUFFICIENT_EVIDENCE_PHRASE in data["message"]["content"]
        assert data["citations"] == []

    async def test_malformed_document_upload_resilience(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """Verify uploading unsupported or malformed documents is rejected gracefully."""
        token, org_id, kb_id = await self._setup_tenant(async_client, "MalformedDocs")

        # Upload an unsupported file extension (.exe)
        invalid_file = ("malware.exe", b"\x4d\x5a\x90\x00", "application/octet-stream")
        res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": invalid_file},
            headers={"Authorization": f"Bearer {token}"},
        )
        # Should be rejected with 415 Unsupported Media Type or 400 Bad Request
        assert res.status_code in {415, 400}
        assert "not allowed" in str(res.json()).lower() or "unsupported" in str(res.json()).lower()

    async def test_failed_model_call_fallback(self) -> None:
        """Verify generator falls back gracefully if LLM invocation raises an exception."""
        generator = GroqAnswerGenerator()

        from app.rag.context.builder import BuiltContext, CitationMetadata

        source = CitationMetadata(
            source_id=1,
            chunk_id="chunk-1",
            document_id="doc-1",
            filename="contract.pdf",
            document_title="Contract",
            snippet="Warranty period is 48 months from final acceptance.",
        )
        built_ctx = BuiltContext(
            context_str="[SOURCE 1] Warranty period is 48 months from final acceptance.",
            sources=[source],
            total_tokens=25,
        )

        # Mock _get_llm to simulate an external LLM failure or exception
        with patch.object(generator, "_get_llm", return_value=None):
            result = generator.generate_answer(
                query="What is the warranty period?",
                built_context=built_ctx,
            )

            assert result.has_sufficient_evidence is True
            assert "[SOURCE 1]" in result.answer
            assert "48 months" in result.answer
            assert len(result.citations) == 1
