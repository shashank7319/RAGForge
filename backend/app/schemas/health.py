"""
RAGForge Health Check Schemas

Pydantic models for health check endpoints.
"""

from typing import Literal

from pydantic import BaseModel, Field


class HealthComponent(BaseModel):
    """Individual health component status."""

    status: Literal["healthy", "degraded", "unhealthy"] = Field(
        ..., description="Component health status"
    )
    details: dict[str, str] | None = Field(default=None, description="Additional component details")
    latency_ms: float | None = Field(default=None, description="Response latency in milliseconds")


class HealthResponse(BaseModel):
    """Basic health check response (liveness probe)."""

    status: Literal["ok"] = Field(default="ok", description="Overall status")
    service: str = Field(default="ragforge", description="Service name")
    version: str = Field(default="0.1.0", description="Service version")
    environment: str = Field(..., description="Deployment environment")


class ReadinessResponse(BaseModel):
    """Readiness check response with component details."""

    status: Literal["ready", "not_ready"] = Field(..., description="Overall readiness status")
    service: str = Field(default="ragforge", description="Service name")
    version: str = Field(default="0.1.0", description="Service version")
    environment: str = Field(..., description="Deployment environment")
    components: dict[str, HealthComponent] = Field(..., description="Individual component health")
    checks_passed: int = Field(..., description="Number of passed checks")
    checks_total: int = Field(..., description="Total number of checks")


class DetailedHealthResponse(BaseModel):
    """Detailed health check response with all component information."""

    status: Literal["healthy", "degraded", "unhealthy"] = Field(
        ..., description="Overall health status"
    )
    service: str = Field(default="ragforge", description="Service name")
    version: str = Field(default="0.1.0", description="Service version")
    environment: str = Field(..., description="Deployment environment")
    uptime_seconds: float = Field(..., description="Application uptime in seconds")
    components: dict[str, HealthComponent] = Field(..., description="Individual component health")
    metadata: dict[str, str] = Field(default_factory=dict, description="Additional metadata")
