"""
RAGForge Core Module

Core functionality including configuration, exceptions, logging, and lifespan management.
"""

from app.core.config import Settings, get_settings, settings
from app.core.exceptions import (
    AlreadyExistsError,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    DatabaseError,
    EmbeddingError,
    ExternalServiceError,
    FileProcessingError,
    FileTooLargeError,
    GroqAPIError,
    IngestionError,
    InvalidInputError,
    InvalidTokenError,
    NotFoundError,
    QdrantError,
    RAGEngineError,
    RAGForgeException,
    RateLimitExceededError,
    RedisError,
    RetrievalError,
    TokenExpiredError,
    UnsupportedFileTypeError,
    ValidationError,
)
from app.core.lifespan import (
    get_celery_app,
    get_db_session_factory,
    get_qdrant_client,
    get_redis_client,
    lifespan,
)
from app.core.logging import (
    LoggingMixin,
    clear_correlation_id,
    get_correlation_id,
    get_logger,
    set_correlation_id,
    setup_logging,
)

__all__ = [
    # Config
    "Settings",
    "get_settings",
    "settings",
    # Exceptions
    "RAGForgeException",
    "AuthenticationError",
    "AuthorizationError",
    "TokenExpiredError",
    "InvalidTokenError",
    "ValidationError",
    "InvalidInputError",
    "NotFoundError",
    "ConflictError",
    "AlreadyExistsError",
    "ExternalServiceError",
    "GroqAPIError",
    "QdrantError",
    "DatabaseError",
    "RedisError",
    "RAGEngineError",
    "IngestionError",
    "RetrievalError",
    "EmbeddingError",
    "FileProcessingError",
    "FileTooLargeError",
    "UnsupportedFileTypeError",
    "RateLimitExceededError",
    # Logging
    "setup_logging",
    "get_logger",
    "get_correlation_id",
    "set_correlation_id",
    "clear_correlation_id",
    "LoggingMixin",
    # Lifespan
    "lifespan",
    "get_db_session_factory",
    "get_redis_client",
    "get_qdrant_client",
    "get_celery_app",
]
