"""
RAGForge Common Schemas

Shared Pydantic models for API responses, errors, and pagination.
"""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorDetail(BaseModel):
    """Error detail model."""

    code: str = Field(..., description="Error code")
    message: str = Field(..., description="Human-readable error message")
    details: dict[str, Any] | None = Field(default=None, description="Additional error details")


class ErrorResponse(BaseModel):
    """Standard error response model."""

    error: ErrorDetail = Field(..., description="Error information")


class SuccessResponse(BaseModel, Generic[T]):
    """Standard success response model."""

    success: bool = Field(default=True, description="Always true for success responses")
    data: T = Field(..., description="Response data")
    message: str | None = Field(default=None, description="Optional success message")


class PaginationParams(BaseModel):
    """Pagination query parameters."""

    page: int = Field(default=1, ge=1, description="Page number (1-indexed)")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response model."""

    items: list[T] = Field(..., description="List of items")
    total: int = Field(..., description="Total number of items")
    page: int = Field(..., description="Current page number")
    page_size: int = Field(..., description="Items per page")
    total_pages: int = Field(..., description="Total number of pages")
    has_next: bool = Field(..., description="Whether there is a next page")
    has_previous: bool = Field(..., description="Whether there is a previous page")


class MessageResponse(BaseModel):
    """Simple message response."""

    message: str = Field(..., description="Response message")
    success: bool = Field(default=True, description="Success status")


# Type aliases for common responses
AnyResponse = SuccessResponse[Any]
ListResponse = SuccessResponse[list[Any]]
