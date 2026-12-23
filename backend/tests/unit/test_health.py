"""
Unit tests for RAGForge health schemas and service logic.

Tests that:
  - Health response schemas serialize correctly
  - HealthService component checks return correct structure
  - RAG engine placeholder reports unavailable
  - Celery stub initializes without crashing
"""


class TestHealthSchemas:
    """Test Pydantic health response models."""

    def test_health_response_defaults(self):
        from app.schemas.health import HealthResponse

        resp = HealthResponse(environment="testing")
        assert resp.status == "ok"
        assert resp.service == "ragforge"
        assert resp.version == "0.1.0"
        assert resp.environment == "testing"

    def test_health_component_healthy(self):
        from app.schemas.health import HealthComponent

        comp = HealthComponent(status="healthy", latency_ms=12.5)
        assert comp.status == "healthy"
        assert comp.latency_ms == 12.5
        assert comp.details is None

    def test_health_component_unhealthy_with_details(self):
        from app.schemas.health import HealthComponent

        comp = HealthComponent(
            status="unhealthy",
            details={"error": "Connection refused"},
        )
        assert comp.status == "unhealthy"
        assert comp.details is not None and comp.details["error"] == "Connection refused"

    def test_readiness_response_structure(self):
        from app.schemas.health import HealthComponent, ReadinessResponse

        resp = ReadinessResponse(
            status="ready",
            environment="testing",
            components={"database": HealthComponent(status="healthy")},
            checks_passed=1,
            checks_total=1,
        )
        assert resp.status == "ready"
        assert resp.checks_passed == 1
        assert "database" in resp.components


class TestErrorSchemas:
    """Test common error response schemas."""

    def test_error_response_serializes(self):
        from app.schemas.common import ErrorDetail, ErrorResponse

        err = ErrorResponse(
            error=ErrorDetail(
                code="NOT_FOUND",
                message="Resource not found",
            )
        )
        data = err.model_dump()
        assert data["error"]["code"] == "NOT_FOUND"
        assert data["error"]["message"] == "Resource not found"

    def test_success_response_generic(self):
        from app.schemas.common import SuccessResponse

        resp = SuccessResponse[str](data="hello")
        assert resp.success is True
        assert resp.data == "hello"

    def test_paginated_response_structure(self):
        from app.schemas.common import PaginatedResponse

        resp = PaginatedResponse[str](
            items=["a", "b"],
            total=10,
            page=1,
            page_size=2,
            total_pages=5,
            has_next=True,
            has_previous=False,
        )
        assert resp.total_pages == 5
        assert resp.has_next is True


class TestExceptions:
    """Test custom exception hierarchy."""

    def test_base_exception_to_dict(self):
        from app.core.exceptions import RAGForgeException

        exc = RAGForgeException("Test error", "TEST_CODE", 400)
        d = exc.to_dict()
        assert d["error"]["code"] == "TEST_CODE"
        assert d["error"]["message"] == "Test error"

    def test_not_found_error(self):
        from app.core.exceptions import NotFoundError

        exc = NotFoundError("Document", "doc-123")
        assert exc.status_code == 404
        assert exc.error_code == "NOT_FOUND"
        assert "doc-123" in exc.message

    def test_authentication_error(self):
        from app.core.exceptions import AuthenticationError

        exc = AuthenticationError()
        assert exc.status_code == 401

    def test_rate_limit_includes_retry_after(self):
        from app.core.exceptions import RateLimitExceededError

        exc = RateLimitExceededError(retry_after=30)
        assert exc.details["retry_after"] == 30
        assert exc.status_code == 429


class TestRAGEnginePlaceholder:
    """Test that the RAG engine stub behaves correctly."""

    def test_engine_instantiates(self):
        from app.rag.engine import RAGEngine

        engine = RAGEngine()
        assert engine is not None

    def test_engine_is_available(self):
        from app.rag.engine import RAGEngine

        engine = RAGEngine()
        assert engine.is_available() is True

    def test_get_engine_returns_singleton(self):
        from app.rag.engine import get_engine

        e1 = get_engine()
        e2 = get_engine()
        assert e1 is e2


class TestCeleryStub:
    """Test that the Celery app stub initializes without crashing."""

    def test_celery_app_creation_does_not_raise(self):
        # Should not raise even if broker is unreachable
        from app.workers.celery_app import create_celery_app

        app = create_celery_app()
        # Either returns a Celery app or None (graceful degradation)
        assert app is None or hasattr(app, "conf")
