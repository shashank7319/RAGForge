"""
RAGForge FastAPI Application Factory

Creates and configures the FastAPI application with:
- Lifespan management (startup/shutdown)
- CORS middleware
- Global exception handlers
- Versioned API routes (/api/v1)
- Root and /health liveness endpoints
"""

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import settings
from app.core.exceptions import RAGForgeException
from app.core.lifespan import lifespan
from app.core.logging import get_correlation_id, get_logger, set_correlation_id

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Correlation-ID middleware
# ---------------------------------------------------------------------------
class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Attach a correlation ID to every request for end-to-end tracing."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        correlation_id = request.headers.get(settings.log_correlation_id_header)
        if correlation_id:
            set_correlation_id(correlation_id)
        else:
            # Generate one so it propagates through the logger
            correlation_id = get_correlation_id()

        response = await call_next(request)
        response.headers[settings.log_correlation_id_header] = correlation_id
        return response


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------
def create_application() -> FastAPI:
    """Create and configure the FastAPI application."""

    app = FastAPI(
        title="RAGForge API",
        description=(
            "Multi-tenant RAG-as-a-Service platform. "
            "Upload documents, build knowledge bases, and query them with AI."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # -----------------------------------------------------------------------
    # Middleware
    # -----------------------------------------------------------------------
    app.add_middleware(CorrelationIdMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

    # -----------------------------------------------------------------------
    # Exception handlers
    # -----------------------------------------------------------------------
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict) and "error" in exc.detail:
            content = exc.detail
        else:
            content = {
                "error": {
                    "code": "HTTP_ERROR",
                    "message": str(exc.detail),
                }
            }
        return JSONResponse(status_code=exc.status_code, content=content, headers=exc.headers)

    @app.exception_handler(RAGForgeException)
    async def ragforge_exception_handler(request: Request, exc: RAGForgeException) -> JSONResponse:
        logger.warning(
            "Application error",
            extra={
                "error_code": exc.error_code,
                "status_code": exc.status_code,
                "path": str(request.url),
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_dict(),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "Unhandled exception",
            extra={"path": str(request.url), "error": str(exc)},
        )
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "An unexpected error occurred. Please try again later.",
                }
            },
        )

    # -----------------------------------------------------------------------
    # Root liveness endpoint (outside /api/v1 for load-balancer probes)
    # -----------------------------------------------------------------------
    @app.get("/health", tags=["Health"], summary="Liveness probe")
    async def root_health() -> dict[str, str]:
        """
        Basic liveness probe.

        Returns 200 OK if the application process is running.
        Does NOT check downstream dependencies.
        """
        return {
            "status": "ok",
            "service": "ragforge",
            "version": "0.1.0",
            "environment": settings.app_env,
        }

    # -----------------------------------------------------------------------
    # Versioned API routes
    # -----------------------------------------------------------------------
    from app.api.router import api_router  # noqa: E402  (import after app creation)

    app.include_router(api_router)

    logger.info(
        "RAGForge application configured",
        extra={"environment": settings.app_env, "debug": settings.app_debug},
    )

    return app


# ---------------------------------------------------------------------------
# ASGI entry point
# ---------------------------------------------------------------------------
app = create_application()
