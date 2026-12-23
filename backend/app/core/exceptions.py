"""
RAGForge Custom Exceptions

Defines application-specific exceptions and error codes for consistent error handling.
"""

from typing import Any


class RAGForgeException(Exception):
    """Base exception for all RAGForge application errors."""

    def __init__(
        self,
        message: str,
        error_code: str = "INTERNAL_ERROR",
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        """Convert exception to dictionary for JSON response."""
        error_dict: dict[str, Any] = {
            "code": self.error_code,
            "message": self.message,
        }
        if self.details:
            error_dict["details"] = self.details
        return {"error": error_dict}


# -------------------------------------------------------------------------
# Authentication & Authorization Exceptions
# -------------------------------------------------------------------------
class AuthenticationError(RAGForgeException):
    """Raised when authentication fails."""

    def __init__(
        self, message: str = "Authentication failed", details: dict[str, Any] | None = None
    ):
        super().__init__(message, "AUTHENTICATION_ERROR", 401, details)


class AuthorizationError(RAGForgeException):
    """Raised when authorization fails (insufficient permissions)."""

    def __init__(
        self, message: str = "Insufficient permissions", details: dict[str, Any] | None = None
    ):
        super().__init__(message, "AUTHORIZATION_ERROR", 403, details)


class TokenExpiredError(AuthenticationError):
    """Raised when JWT token has expired."""

    def __init__(self, message: str = "Token has expired", details: dict[str, Any] | None = None):
        super().__init__(message, details)
        self.error_code = "TOKEN_EXPIRED"


class InvalidTokenError(AuthenticationError):
    """Raised when JWT token is invalid."""

    def __init__(self, message: str = "Invalid token", details: dict[str, Any] | None = None):
        super().__init__(message, details)
        self.error_code = "INVALID_TOKEN"


# -------------------------------------------------------------------------
# Validation Exceptions
# -------------------------------------------------------------------------
class ValidationError(RAGForgeException):
    """Raised when request validation fails."""

    def __init__(self, message: str = "Validation failed", details: dict[str, Any] | None = None):
        super().__init__(message, "VALIDATION_ERROR", 422, details)


class InvalidInputError(ValidationError):
    """Raised when input data is invalid."""

    def __init__(self, message: str = "Invalid input", details: dict[str, Any] | None = None):
        super().__init__(message, details)


# -------------------------------------------------------------------------
# Resource Exceptions
# -------------------------------------------------------------------------
class NotFoundError(RAGForgeException):
    """Raised when a resource is not found."""

    def __init__(self, resource: str, identifier: str, details: dict[str, Any] | None = None):
        message = f"{resource} not found: {identifier}"
        super().__init__(message, "NOT_FOUND", 404, details)


class ConflictError(RAGForgeException):
    """Raised when a resource conflict occurs (e.g., duplicate)."""

    def __init__(self, message: str = "Resource conflict", details: dict[str, Any] | None = None):
        super().__init__(message, "CONFLICT", 409, details)


class AlreadyExistsError(ConflictError):
    """Raised when trying to create a resource that already exists."""

    def __init__(self, resource: str, identifier: str, details: dict[str, Any] | None = None):
        message = f"{resource} already exists: {identifier}"
        super().__init__(message, details)
        self.error_code = "ALREADY_EXISTS"


# -------------------------------------------------------------------------
# External Service Exceptions
# -------------------------------------------------------------------------
class ExternalServiceError(RAGForgeException):
    """Raised when an external service call fails."""

    def __init__(
        self,
        service: str,
        message: str = "External service error",
        details: dict[str, Any] | None = None,
    ):
        full_message = f"{service}: {message}"
        super().__init__(full_message, "EXTERNAL_SERVICE_ERROR", 502, details)


class GroqAPIError(ExternalServiceError):
    """Raised when Groq API call fails."""

    def __init__(self, message: str = "Groq API error", details: dict[str, Any] | None = None):
        super().__init__("Groq", message, details)
        self.error_code = "GROQ_API_ERROR"


class QdrantError(ExternalServiceError):
    """Raised when Qdrant vector database operation fails."""

    def __init__(self, message: str = "Qdrant error", details: dict[str, Any] | None = None):
        super().__init__("Qdrant", message, details)
        self.error_code = "QDRANT_ERROR"


class DatabaseError(RAGForgeException):
    """Raised when database operation fails."""

    def __init__(self, message: str = "Database error", details: dict[str, Any] | None = None):
        super().__init__(message, "DATABASE_ERROR", 500, details)


class RedisError(ExternalServiceError):
    """Raised when Redis operation fails."""

    def __init__(self, message: str = "Redis error", details: dict[str, Any] | None = None):
        super().__init__("Redis", message, details)
        self.error_code = "REDIS_ERROR"


# -------------------------------------------------------------------------
# RAG Engine Exceptions
# -------------------------------------------------------------------------
class RAGEngineError(RAGForgeException):
    """Raised when RAG engine operation fails."""

    def __init__(self, message: str = "RAG engine error", details: dict[str, Any] | None = None):
        super().__init__(message, "RAG_ENGINE_ERROR", 500, details)


class IngestionError(RAGEngineError):
    """Raised when document ingestion fails."""

    def __init__(
        self, message: str = "Document ingestion failed", details: dict[str, Any] | None = None
    ):
        super().__init__(message, details)
        self.error_code = "INGESTION_ERROR"


class RetrievalError(RAGEngineError):
    """Raised when document retrieval fails."""

    def __init__(
        self, message: str = "Document retrieval failed", details: dict[str, Any] | None = None
    ):
        super().__init__(message, details)
        self.error_code = "RETRIEVAL_ERROR"


class EmbeddingError(RAGEngineError):
    """Raised when embedding generation fails."""

    def __init__(
        self, message: str = "Embedding generation failed", details: dict[str, Any] | None = None
    ):
        super().__init__(message, details)
        self.error_code = "EMBEDDING_ERROR"


# -------------------------------------------------------------------------
# File Processing Exceptions
# -------------------------------------------------------------------------
class FileProcessingError(RAGForgeException):
    """Raised when file processing fails."""

    def __init__(
        self, message: str = "File processing failed", details: dict[str, Any] | None = None
    ):
        super().__init__(message, "FILE_PROCESSING_ERROR", 500, details)


class FileTooLargeError(FileProcessingError):
    """Raised when uploaded file exceeds size limit."""

    def __init__(self, max_size_mb: int, details: dict[str, Any] | None = None):
        message = f"File size exceeds maximum allowed size of {max_size_mb}MB"
        super().__init__(message, details)
        self.error_code = "FILE_TOO_LARGE"
        self.status_code = 413


class UnsupportedFileTypeError(FileProcessingError):
    """Raised when uploaded file type is not supported."""

    def __init__(self, allowed_types: list, details: dict[str, Any] | None = None):
        message = f"Unsupported file type. Allowed types: {', '.join(allowed_types)}"
        super().__init__(message, details)
        self.error_code = "UNSUPPORTED_FILE_TYPE"
        self.status_code = 415


# -------------------------------------------------------------------------
# Rate Limiting Exceptions
# -------------------------------------------------------------------------
class RateLimitExceededError(RAGForgeException):
    """Raised when rate limit is exceeded."""

    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: int = 60,
        details: dict[str, Any] | None = None,
    ):
        details = details or {}
        details["retry_after"] = retry_after
        super().__init__(message, "RATE_LIMIT_EXCEEDED", 429, details)
