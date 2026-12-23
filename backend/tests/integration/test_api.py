"""
Integration tests for RAGForge API endpoints.

Tests that:
  - GET /health returns 200 with correct shape
  - GET /api/v1/health returns 200 with correct shape
  - GET /api/v1/health/ready returns 200 (components may be unhealthy in CI)
  - GET /api/v1/health/detail returns 200
  - GET /docs returns HTML (Swagger UI)
  - CORS headers are present for allowed origins
  - Unhandled routes return 404
  - Invalid routes return proper error format

NOTE: These tests use ASGI transport — no real server or infrastructure needed.
Lifespan (DB/Redis/Qdrant init) is NOT triggered; components will appear
unhealthy which is expected in a test environment without infrastructure.
"""

import pytest


@pytest.mark.asyncio
class TestRootHealthEndpoint:
    """Tests for GET /health (root-level liveness probe)."""

    async def test_health_returns_200(self, async_client):
        response = await async_client.get("/health")
        assert response.status_code == 200

    async def test_health_returns_ok_status(self, async_client):
        response = await async_client.get("/health")
        data = response.json()
        assert data["status"] == "ok"

    async def test_health_returns_service_name(self, async_client):
        response = await async_client.get("/health")
        data = response.json()
        assert data["service"] == "ragforge"

    async def test_health_returns_version(self, async_client):
        response = await async_client.get("/health")
        data = response.json()
        assert "version" in data

    async def test_health_returns_environment(self, async_client):
        response = await async_client.get("/health")
        data = response.json()
        assert "environment" in data


@pytest.mark.asyncio
class TestVersionedHealthEndpoint:
    """Tests for GET /api/v1/health (versioned liveness probe)."""

    async def test_v1_health_returns_200(self, async_client):
        response = await async_client.get("/api/v1/health")
        assert response.status_code == 200

    async def test_v1_health_returns_ok(self, async_client):
        response = await async_client.get("/api/v1/health")
        assert response.json()["status"] == "ok"


@pytest.mark.asyncio
class TestReadinessEndpoint:
    """Tests for GET /api/v1/health/ready."""

    async def test_ready_returns_200(self, async_client):
        response = await async_client.get("/api/v1/health/ready")
        assert response.status_code == 200

    async def test_ready_has_components(self, async_client):
        response = await async_client.get("/api/v1/health/ready")
        data = response.json()
        assert "components" in data
        assert isinstance(data["components"], dict)

    async def test_ready_has_checks_counts(self, async_client):
        response = await async_client.get("/api/v1/health/ready")
        data = response.json()
        assert "checks_passed" in data
        assert "checks_total" in data

    async def test_ready_status_is_valid_value(self, async_client):
        response = await async_client.get("/api/v1/health/ready")
        data = response.json()
        assert data["status"] in {"ready", "not_ready"}

    async def test_ready_has_expected_components(self, async_client):
        response = await async_client.get("/api/v1/health/ready")
        data = response.json()
        # All three infrastructure components should be reported
        assert "database" in data["components"]
        assert "redis" in data["components"]
        assert "qdrant" in data["components"]


@pytest.mark.asyncio
class TestDetailedHealthEndpoint:
    """Tests for GET /api/v1/health/detail."""

    async def test_detail_returns_200(self, async_client):
        response = await async_client.get("/api/v1/health/detail")
        assert response.status_code == 200

    async def test_detail_has_uptime(self, async_client):
        response = await async_client.get("/api/v1/health/detail")
        data = response.json()
        assert "uptime_seconds" in data
        assert isinstance(data["uptime_seconds"], (int, float))

    async def test_detail_has_components(self, async_client):
        response = await async_client.get("/api/v1/health/detail")
        data = response.json()
        assert "components" in data

    async def test_detail_status_is_valid(self, async_client):
        response = await async_client.get("/api/v1/health/detail")
        data = response.json()
        assert data["status"] in {"healthy", "degraded", "unhealthy"}


@pytest.mark.asyncio
class TestSwaggerDocs:
    """Tests that OpenAPI documentation is accessible."""

    async def test_docs_returns_200(self, async_client):
        response = await async_client.get("/docs")
        assert response.status_code == 200

    async def test_openapi_json_returns_200(self, async_client):
        response = await async_client.get("/openapi.json")
        assert response.status_code == 200

    async def test_openapi_json_is_valid(self, async_client):
        response = await async_client.get("/openapi.json")
        data = response.json()
        assert "openapi" in data
        assert "info" in data
        assert data["info"]["title"] == "RAGForge API"


@pytest.mark.asyncio
class TestNotFoundRoutes:
    """Tests that unknown routes return proper 404 responses."""

    async def test_unknown_route_returns_404(self, async_client):
        response = await async_client.get("/this/does/not/exist")
        assert response.status_code == 404


@pytest.mark.asyncio
class TestCORSHeaders:
    """Tests that CORS headers are returned for allowed origins."""

    async def test_cors_header_for_allowed_origin(self, async_client):
        response = await async_client.get(
            "/health",
            headers={"Origin": "http://localhost:5173"},
        )
        assert response.status_code == 200
        # FastAPI CORS middleware should return the allow-origin header
        assert "access-control-allow-origin" in response.headers

    async def test_cors_preflight(self, async_client):
        response = await async_client.options(
            "/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        # Preflight should succeed (200 or 204)
        assert response.status_code in {200, 204}
