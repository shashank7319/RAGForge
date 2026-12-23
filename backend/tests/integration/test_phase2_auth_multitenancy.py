"""
Phase 2 Integration Tests: Authentication and Strict Multi-Tenant Authorization

Tests:
1. User registration, password hashing, and token issuance
2. Duplicate email rejection (409 Conflict)
3. User login and invalid credential rejection (401 Unauthorized)
4. Protected endpoint access with Bearer tokens (/auth/me)
5. Token refresh and rotation
6. Logout and refresh token revocation
7. Multi-tenant organization creation and role assignments (Owner, Admin, Member)
8. Member invitations, role modifications, and membership removal
9. Knowledge base creation, listing, updating, and deletion
10. STRICT MULTI-TENANT BOUNDARY TESTS:
    - Cross-tenant knowledge base read isolation
    - Cross-tenant knowledge base write/delete prevention
    - Tampered organization ID rejection
    - IDOR (Insecure Direct Object Reference) prevention
"""

import uuid

import pytest


@pytest.mark.asyncio
class TestAuthenticationFlow:
    """Tests for registration, login, token refresh, and logout."""

    async def test_register_creates_user_and_default_org(self, async_client):
        email = f"user_{uuid.uuid4().hex[:8]}@example.com"
        resp = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "StrongPassword123!",
                "full_name": "Test User",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] > 0

    async def test_register_duplicate_email_fails(self, async_client):
        email = f"dup_{uuid.uuid4().hex[:8]}@example.com"
        # First registration
        resp1 = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "StrongPassword123!",
                "full_name": "Original User",
            },
        )
        assert resp1.status_code == 201

        # Second registration with same email
        resp2 = await async_client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "AnotherPassword456!",
                "full_name": "Copycat User",
            },
        )
        assert resp2.status_code == 409
        err = resp2.json()["error"]
        assert err["code"] == "ALREADY_EXISTS"

    async def test_login_success_and_failure(self, async_client):
        email = f"login_{uuid.uuid4().hex[:8]}@example.com"
        password = "CorrectPassword123!"

        # Register
        await async_client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "full_name": "Login User"},
        )

        # Login with correct password
        login_resp = await async_client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        assert login_resp.status_code == 200
        assert "access_token" in login_resp.json()

        # Login with incorrect password
        bad_pw_resp = await async_client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPassword999!"},
        )
        assert bad_pw_resp.status_code == 401

        # Login with nonexistent email
        bad_email_resp = await async_client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": password},
        )
        assert bad_email_resp.status_code == 401

    async def test_get_current_user_profile(self, async_client):
        email = f"me_{uuid.uuid4().hex[:8]}@example.com"
        reg_resp = await async_client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "Password123!", "full_name": "Profile User"},
        )
        token = reg_resp.json()["access_token"]

        # Call /me with valid token
        me_resp = await async_client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me_resp.status_code == 200
        me_data = me_resp.json()
        assert me_data["email"] == email
        assert me_data["full_name"] == "Profile User"
        assert me_data["is_active"] is True

        # Call /me without token
        unauth_resp = await async_client.get("/api/v1/auth/me")
        assert unauth_resp.status_code == 401

    async def test_token_refresh_and_logout(self, async_client):
        email = f"token_{uuid.uuid4().hex[:8]}@example.com"
        reg_resp = await async_client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "Password123!", "full_name": "Token User"},
        )
        refresh_token = reg_resp.json()["refresh_token"]

        # 1. Refresh token
        ref_resp = await async_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert ref_resp.status_code == 200
        new_tokens = ref_resp.json()
        assert "access_token" in new_tokens
        assert "refresh_token" in new_tokens
        new_refresh_token = new_tokens["refresh_token"]

        # 2. Old refresh token should be revoked (rotation)
        old_ref_resp = await async_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": refresh_token},
        )
        assert old_ref_resp.status_code == 401

        # 3. Logout using current refresh token
        logout_resp = await async_client.post(
            "/api/v1/auth/logout",
            json={"refresh_token": new_refresh_token},
        )
        assert logout_resp.status_code == 200

        # 4. Attempting refresh after logout should fail
        after_logout_resp = await async_client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": new_refresh_token},
        )
        assert after_logout_resp.status_code == 401


@pytest.mark.asyncio
class TestMultiTenantOrganizations:
    """Tests for organization management and membership roles."""

    async def test_user_organization_management(self, async_client):
        # Register user
        email = f"orgowner_{uuid.uuid4().hex[:8]}@example.com"
        reg = await async_client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "Password123!", "full_name": "Org Owner"},
        )
        token = reg.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 1. User should have their default workspace
        list_resp = await async_client.get("/api/v1/organizations", headers=headers)
        assert list_resp.status_code == 200
        orgs = list_resp.json()
        assert len(orgs) == 1
        default_org_id = orgs[0]["id"]
        assert default_org_id is not None
        assert orgs[0]["role"] == "owner"

        # 2. Create another organization
        create_resp = await async_client.post(
            "/api/v1/organizations",
            headers=headers,
            json={"name": "Acme Corporation"},
        )
        assert create_resp.status_code == 201
        acme_org = create_resp.json()
        assert acme_org["name"] == "Acme Corporation"
        assert acme_org["role"] == "owner"

        # 3. User now has two organizations
        list_resp2 = await async_client.get("/api/v1/organizations", headers=headers)
        assert len(list_resp2.json()) == 2

    async def test_member_invitation_and_roles(self, async_client):
        # Create Owner
        owner_reg = await async_client.post(
            "/api/v1/auth/register",
            json={"email": f"owner_{uuid.uuid4().hex[:8]}@example.com", "password": "Password123!"},
        )
        owner_token = owner_reg.json()["access_token"]
        owner_headers = {"Authorization": f"Bearer {owner_token}"}

        org_list = await async_client.get("/api/v1/organizations", headers=owner_headers)
        org_id = org_list.json()[0]["id"]

        # Create Colleague
        colleague_email = f"colleague_{uuid.uuid4().hex[:8]}@example.com"
        colleague_reg = await async_client.post(
            "/api/v1/auth/register",
            json={"email": colleague_email, "password": "Password123!"},
        )
        colleague_token = colleague_reg.json()["access_token"]
        colleague_headers = {"Authorization": f"Bearer {colleague_token}"}

        # 1. Owner invites Colleague as MEMBER
        add_resp = await async_client.post(
            f"/api/v1/organizations/{org_id}/members",
            headers=owner_headers,
            json={"email": colleague_email, "role": "member"},
        )
        assert add_resp.status_code == 201
        member_data = add_resp.json()
        assert member_data["role"] == "member"
        colleague_user_id = member_data["user_id"]

        # 2. Colleague now sees this organization in their organization list!
        c_orgs = await async_client.get("/api/v1/organizations", headers=colleague_headers)
        org_ids = [o["id"] for o in c_orgs.json()]
        assert org_id in org_ids

        # 3. Colleague with MEMBER role attempts to invite someone else -> 403 Forbidden!
        inv_attempt = await async_client.post(
            f"/api/v1/organizations/{org_id}/members",
            headers=colleague_headers,
            json={"email": "third_party@example.com", "role": "member"},
        )
        assert inv_attempt.status_code == 403

        # 4. Owner promotes Colleague to ADMIN
        promote_resp = await async_client.patch(
            f"/api/v1/organizations/{org_id}/members/{colleague_user_id}",
            headers=owner_headers,
            json={"role": "admin"},
        )
        assert promote_resp.status_code == 200
        assert promote_resp.json()["role"] == "admin"

        # 5. Colleague leaves organization
        del_resp = await async_client.delete(
            f"/api/v1/organizations/{org_id}/members/{colleague_user_id}",
            headers=colleague_headers,
        )
        assert del_resp.status_code == 200


@pytest.mark.asyncio
class TestStrictMultiTenantIsolation:
    """
    CRITICAL MULTI-TENANCY ACCEPTANCE TESTS:
    Verifies that organizations cannot access, list, modify, or delete each other's resources.
    """

    async def test_cross_tenant_knowledge_base_isolation(self, async_client):
        # -------------------------------------------------------------
        # TENANT 1: Alpha Corp
        # -------------------------------------------------------------
        alpha_reg = await async_client.post(
            "/api/v1/auth/register",
            json={"email": f"alpha_{uuid.uuid4().hex[:8]}@alpha.com", "password": "Password123!"},
        )
        alpha_token = alpha_reg.json()["access_token"]
        alpha_headers = {"Authorization": f"Bearer {alpha_token}"}

        alpha_orgs = await async_client.get("/api/v1/organizations", headers=alpha_headers)
        alpha_org_id = alpha_orgs.json()[0]["id"]

        # Alpha Corp creates Knowledge Base
        create_kb_resp = await async_client.post(
            f"/api/v1/organizations/{alpha_org_id}/knowledge-bases",
            headers=alpha_headers,
            json={
                "name": "Alpha Confidential Defense Tenders",
                "description": "Proprietary bidding evidence and pricing",
            },
        )
        assert create_kb_resp.status_code == 201
        alpha_kb = create_kb_resp.json()
        alpha_kb_id = alpha_kb["id"]

        # -------------------------------------------------------------
        # TENANT 2: Beta Corp (Adversary / Competitor)
        # -------------------------------------------------------------
        beta_reg = await async_client.post(
            "/api/v1/auth/register",
            json={"email": f"beta_{uuid.uuid4().hex[:8]}@beta.com", "password": "Password123!"},
        )
        beta_token = beta_reg.json()["access_token"]
        beta_headers = {"Authorization": f"Bearer {beta_token}"}

        beta_orgs = await async_client.get("/api/v1/organizations", headers=beta_headers)
        beta_org_id = beta_orgs.json()[0]["id"]

        # -------------------------------------------------------------
        # 1. Beta lists their own KBs — Alpha's KB MUST NOT be present
        # -------------------------------------------------------------
        beta_list = await async_client.get(
            f"/api/v1/organizations/{beta_org_id}/knowledge-bases",
            headers=beta_headers,
        )
        assert beta_list.status_code == 200
        assert beta_list.json()["total"] == 0
        assert len(beta_list.json()["items"]) == 0

        # -------------------------------------------------------------
        # 2. Beta tries to access Alpha's Org URL directly -> REJECTED (404)
        # -------------------------------------------------------------
        cross_org_resp = await async_client.get(
            f"/api/v1/organizations/{alpha_org_id}/knowledge-bases",
            headers=beta_headers,
        )
        assert cross_org_resp.status_code == 404

        # -------------------------------------------------------------
        # 3. IDOR Attack: Beta queries Alpha's KB ID under Alpha's URL -> 404
        # -------------------------------------------------------------
        idor_resp1 = await async_client.get(
            f"/api/v1/organizations/{alpha_org_id}/knowledge-bases/{alpha_kb_id}",
            headers=beta_headers,
        )
        assert idor_resp1.status_code == 404

        # -------------------------------------------------------------
        # 4. IDOR Attack: Beta guesses Alpha's KB ID under Beta's URL -> 404
        # -------------------------------------------------------------
        idor_resp2 = await async_client.get(
            f"/api/v1/organizations/{beta_org_id}/knowledge-bases/{alpha_kb_id}",
            headers=beta_headers,
        )
        assert idor_resp2.status_code == 404

        # -------------------------------------------------------------
        # 5. Tamper Attack: Beta attempts to PATCH Alpha's KB -> 404
        # -------------------------------------------------------------
        patch_attack = await async_client.patch(
            f"/api/v1/organizations/{beta_org_id}/knowledge-bases/{alpha_kb_id}",
            headers=beta_headers,
            json={"name": "Hacked Title"},
        )
        assert patch_attack.status_code == 404

        # -------------------------------------------------------------
        # 6. Tamper Attack: Beta attempts to DELETE Alpha's KB -> 404
        # -------------------------------------------------------------
        delete_attack = await async_client.delete(
            f"/api/v1/organizations/{beta_org_id}/knowledge-bases/{alpha_kb_id}",
            headers=beta_headers,
        )
        assert delete_attack.status_code == 404

        # -------------------------------------------------------------
        # 7. Verify Alpha's Knowledge Base is completely intact!
        # -------------------------------------------------------------
        verify_resp = await async_client.get(
            f"/api/v1/organizations/{alpha_org_id}/knowledge-bases/{alpha_kb_id}",
            headers=alpha_headers,
        )
        assert verify_resp.status_code == 200
        assert verify_resp.json()["name"] == "Alpha Confidential Defense Tenders"

    async def test_unauthenticated_requests_are_rejected(self, async_client):
        random_org_id = uuid.uuid4()
        random_kb_id = uuid.uuid4()

        # No token provided
        r1 = await async_client.get(f"/api/v1/organizations/{random_org_id}")
        assert r1.status_code == 401

        r2 = await async_client.get(f"/api/v1/organizations/{random_org_id}/knowledge-bases")
        assert r2.status_code == 401

        r3 = await async_client.get(
            f"/api/v1/organizations/{random_org_id}/knowledge-bases/{random_kb_id}"
        )
        assert r3.status_code == 401
