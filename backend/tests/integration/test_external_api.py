"""
Integration Tests for Phase 7: External RAG-as-a-Service APIs & API Key Management
"""

import io
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limiter import rate_limiter
from app.schemas.api_key import ApiKeyScope


@pytest.mark.asyncio
class TestExternalApiIntegration:
    async def _setup_tenant(
        self,
        client: AsyncClient,
        name: str = "Acme Corp",
    ) -> tuple[str, str, str]:
        """Registers a user and returns (token, org_id, kb_id)."""
        email = f"ext_user_{uuid.uuid4().hex[:6]}@test.com"
        reg_res = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "Password123!", "organization_name": name},
        )
        assert reg_res.status_code == 201
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        orgs_res = await client.get("/api/v1/organizations", headers=headers)
        org_id = orgs_res.json()[0]["id"]

        kb_res = await client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={"name": f"{name} Knowledge Base", "rag_strategy": "adaptive"},
            headers=headers,
        )
        assert kb_res.status_code == 201
        kb_id = kb_res.json()["id"]

        return token, org_id, kb_id

    async def test_api_key_management_lifecycle(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        token, org_id, _ = await self._setup_tenant(async_client, "Lifecycle Org")
        auth_headers = {"Authorization": f"Bearer {token}"}

        # 1. Issue new API Key
        create_payload = {
            "name": "Production Bot Key",
            "scopes": [ApiKeyScope.RAG_QUERY, ApiKeyScope.DOCUMENTS_READ],
            "rate_limit_rpm": 30,
            "rate_limit_rpd": 5000,
            "expires_in_days": 30,
        }
        res = await async_client.post(
            f"/api/v1/organizations/{org_id}/api-keys",
            json=create_payload,
            headers=auth_headers,
        )
        assert res.status_code == 201
        data = res.json()
        assert "raw_key" in data
        assert data["raw_key"].startswith("rf_live_")
        assert data["prefix"].startswith("rf_live_")
        key_id = data["id"]
        raw_key = data["raw_key"]

        # 2. List API Keys (raw secret should NOT be in list response)
        list_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/api-keys",
            headers=auth_headers,
        )
        assert list_res.status_code == 200
        keys_list = list_res.json()
        assert len(keys_list) >= 1
        found = next(k for k in keys_list if k["id"] == key_id)
        assert found["prefix"] == data["prefix"]
        assert "raw_key" not in found
        assert found["revoked"] is False

        # 3. Rotate API Key
        rot_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/api-keys/{key_id}/rotate",
            headers=auth_headers,
        )
        assert rot_res.status_code == 200
        rot_data = rot_res.json()
        assert rot_data["raw_key"] != raw_key
        assert rot_data["prefix"].startswith("rf_live_")

        # 4. Old key should now be revoked and rejected
        pub_res = await async_client.get(
            "/api/v1/public/knowledge-bases",
            headers={"X-API-Key": raw_key},
        )
        assert pub_res.status_code == 401
        assert pub_res.json()["error"]["code"] == "INVALID_API_KEY"

        # 5. Revoke rotated key explicitly
        new_key_id = rot_data["id"]
        rev_res = await async_client.delete(
            f"/api/v1/organizations/{org_id}/api-keys/{new_key_id}",
            headers=auth_headers,
        )
        assert rev_res.status_code == 200
        assert rev_res.json()["revoked"] is True

        # Rotated key should also now fail
        pub_res2 = await async_client.get(
            "/api/v1/public/knowledge-bases",
            headers={"X-API-Key": rot_data["raw_key"]},
        )
        assert pub_res2.status_code == 401

    async def test_external_api_authentication_and_query(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        token, org_id, kb_id = await self._setup_tenant(async_client, "Query Org")
        auth_headers = {"Authorization": f"Bearer {token}"}

        # 1. Ingest sample document into KB
        doc_content = (
            "# Service Level Agreement\n\n"
            "## Section 3: Response Times\n"
            "Critical issues require a response within 15 minutes."
        )
        files = {
            "file": ("sla.md", io.BytesIO(doc_content.encode("utf-8")), "text/markdown"),
        }
        upload_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            headers=auth_headers,
            files=files,
        )
        assert upload_res.status_code == 201

        # 2. Issue API Key with full scopes
        key_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/api-keys",
            json={
                "name": "External App Key",
                "scopes": ApiKeyScope.ALL_SCOPES,
            },
            headers=auth_headers,
        )
        assert key_res.status_code == 201
        raw_key = key_res.json()["raw_key"]

        # 3. Query via X-API-Key header
        query_res = await async_client.post(
            f"/api/v1/public/knowledge-bases/{kb_id}/query",
            json={"message": "What is the critical response time in Section 3?"},
            headers={"X-API-Key": raw_key},
        )
        assert query_res.status_code == 200
        q_data = query_res.json()
        assert "answer" in q_data
        assert "citations" in q_data
        assert q_data["strategy"] == "adaptive"

        # 4. Query via Bearer header
        query_res2 = await async_client.post(
            f"/api/v1/public/knowledge-bases/{kb_id}/query",
            json={"message": "Summarize Section 3 response times"},
            headers={"Authorization": f"Bearer {raw_key}"},
        )
        assert query_res2.status_code == 200

        # 5. Verify audit usage metrics recorded
        stats_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/api-keys/{key_res.json()['id']}/usage",
            headers=auth_headers,
        )
        assert stats_res.status_code == 200
        stats = stats_res.json()
        assert stats["total_requests"] >= 2
        assert stats["successful_requests"] >= 2
        assert len(stats["recent_usages"]) >= 2

    async def test_external_api_cross_tenant_isolation(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        # Create Org A
        token_a, org_a_id, kb_a_id = await self._setup_tenant(async_client, "Org Alpha")
        # Create Org B
        token_b, org_b_id, kb_b_id = await self._setup_tenant(async_client, "Org Beta")

        # Issue API key for Org A
        key_a_res = await async_client.post(
            f"/api/v1/organizations/{org_a_id}/api-keys",
            json={"name": "Org A Key", "scopes": ApiKeyScope.ALL_SCOPES},
            headers={"Authorization": f"Bearer {token_a}"},
        )
        raw_key_a = key_a_res.json()["raw_key"]

        # Org A key attempts to query Org B's knowledge base
        cross_res = await async_client.post(
            f"/api/v1/public/knowledge-bases/{kb_b_id}/query",
            json={"message": "Steal cross-tenant data"},
            headers={"X-API-Key": raw_key_a},
        )
        # Server must return 404 NOT FOUND to prevent leaking tenant existence
        assert cross_res.status_code == 404
        assert cross_res.json()["error"]["code"] == "KNOWLEDGE_BASE_NOT_FOUND"

    async def test_external_api_knowledge_base_whitelist_restriction(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        token, org_id, kb1_id = await self._setup_tenant(async_client, "Multi-KB Org")
        auth_headers = {"Authorization": f"Bearer {token}"}

        # Create second knowledge base in same organization
        kb2_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={"name": "Restricted KB 2"},
            headers=auth_headers,
        )
        assert kb2_res.status_code == 201
        kb2_id = kb2_res.json()["id"]

        # Issue API key restricted ONLY to kb1
        key_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/api-keys",
            json={
                "name": "KB1-Only Key",
                "scopes": ApiKeyScope.ALL_SCOPES,
                "allowed_knowledge_base_ids": [kb1_id],
            },
            headers=auth_headers,
        )
        assert key_res.status_code == 201
        raw_key = key_res.json()["raw_key"]

        # Querying kb1 should succeed
        res1 = await async_client.post(
            f"/api/v1/public/knowledge-bases/{kb1_id}/query",
            json={"message": "Allowed KB query"},
            headers={"X-API-Key": raw_key},
        )
        assert res1.status_code == 200

        # Querying kb2 should be rejected with 403 KB_ACCESS_DENIED
        res2 = await async_client.post(
            f"/api/v1/public/knowledge-bases/{kb2_id}/query",
            json={"message": "Disallowed KB query"},
            headers={"X-API-Key": raw_key},
        )
        assert res2.status_code == 403
        assert res2.json()["error"]["code"] == "KB_ACCESS_DENIED"

    async def test_external_api_scope_enforcement(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        token, org_id, kb_id = await self._setup_tenant(async_client, "Scope Org")

        # Issue key with ONLY documents:read scope (no rag:query scope)
        key_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/api-keys",
            json={
                "name": "Read-Only Key",
                "scopes": [ApiKeyScope.DOCUMENTS_READ],
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        raw_key = key_res.json()["raw_key"]

        # Attempt to query -> should fail with 403 INSUFFICIENT_SCOPE
        q_res = await async_client.post(
            f"/api/v1/public/knowledge-bases/{kb_id}/query",
            json={"message": "Will be denied"},
            headers={"X-API-Key": raw_key},
        )
        assert q_res.status_code == 403
        assert q_res.json()["error"]["code"] == "INSUFFICIENT_SCOPE"

    async def test_external_api_rate_limiting(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        token, org_id, kb_id = await self._setup_tenant(async_client, "Rate Limit Org")

        # Issue key with strict 3 RPM limit
        key_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/api-keys",
            json={
                "name": "Throttled Key",
                "scopes": [ApiKeyScope.KB_READ],
                "rate_limit_rpm": 3,
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        raw_key = key_res.json()["raw_key"]
        key_id = key_res.json()["id"]
        rate_limiter.reset(key_id)

        # 3 requests should succeed
        for _ in range(3):
            r = await async_client.get(
                f"/api/v1/public/knowledge-bases/{kb_id}",
                headers={"X-API-Key": raw_key},
            )
            assert r.status_code == 200

        # 4th request should fail with 429 Too Many Requests
        r4 = await async_client.get(
            f"/api/v1/public/knowledge-bases/{kb_id}",
            headers={"X-API-Key": raw_key},
        )
        assert r4.status_code == 429
        assert "retry-after" in r4.headers or "Retry-After" in r4.headers
        assert r4.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

    async def test_external_document_upload_and_status(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        token, org_id, kb_id = await self._setup_tenant(async_client, "Doc Upload Org")

        # Issue key with documents:write and documents:read
        key_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/api-keys",
            json={
                "name": "Doc Ingest Key",
                "scopes": [ApiKeyScope.DOCUMENTS_WRITE, ApiKeyScope.DOCUMENTS_READ],
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        raw_key = key_res.json()["raw_key"]
        ext_headers = {"X-API-Key": raw_key}

        # 1. Upload document via external API
        files = {
            "file": (
                "external_specs.md",
                io.BytesIO(b"# External Architecture\nAPI-first design."),
                "text/markdown",
            ),
        }
        up_res = await async_client.post(
            f"/api/v1/public/knowledge-bases/{kb_id}/documents",
            headers=ext_headers,
            files=files,
        )
        assert up_res.status_code == 201
        doc_data = up_res.json()
        assert doc_data["filename"] == "external_specs.md"
        doc_id = doc_data["id"]

        # 2. Check document status via external API
        status_res = await async_client.get(
            f"/api/v1/public/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=ext_headers,
        )
        assert status_res.status_code == 200
        assert status_res.json()["id"] == doc_id

        # 3. List documents via external API
        list_res = await async_client.get(
            f"/api/v1/public/knowledge-bases/{kb_id}/documents",
            headers=ext_headers,
        )
        assert list_res.status_code == 200
        assert any(d["id"] == doc_id for d in list_res.json())

        # 4. Delete document via external API
        del_res = await async_client.delete(
            f"/api/v1/public/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=ext_headers,
        )
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True
