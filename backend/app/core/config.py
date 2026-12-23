"""
RAGForge Backend Configuration

Uses Pydantic Settings for environment-based configuration management.
All settings can be overridden via environment variables or .env file.
"""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # -------------------------------------------------------------------------
    # Application
    # -------------------------------------------------------------------------
    app_env: str = Field(
        default="development", description="Environment: development, staging, production"
    )
    app_host: str = Field(default="0.0.0.0", description="Host to bind the server")
    app_port: int = Field(default=8000, description="Port to bind the server")
    app_debug: bool = Field(default=True, description="Enable debug mode")

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    # -------------------------------------------------------------------------
    # Security & Authentication
    # -------------------------------------------------------------------------
    jwt_secret_key: str = Field(
        default="your-super-secret-key-change-in-production-min-32-chars",
        description="Secret key for JWT signing (min 32 chars)",
        min_length=32,
    )
    jwt_algorithm: str = Field(default="HS256", description="JWT signing algorithm")
    access_token_expire_minutes: int = Field(
        default=30, description="Access token expiry in minutes"
    )
    refresh_token_expire_days: int = Field(default=7, description="Refresh token expiry in days")

    # -------------------------------------------------------------------------
    # Database (PostgreSQL)
    # -------------------------------------------------------------------------
    database_url: str = Field(
        default="postgresql+asyncpg://ragforge:ragforge@localhost:5432/ragforge",
        description="Async database URL",
    )
    database_url_sync: str = Field(
        default="postgresql://ragforge:ragforge@localhost:5432/ragforge",
        description="Sync database URL for Alembic",
    )
    database_pool_size: int = Field(default=10, description="Connection pool size")
    database_max_overflow: int = Field(default=20, description="Max overflow connections")
    database_pool_timeout: int = Field(default=30, description="Pool timeout in seconds")
    database_pool_recycle: int = Field(default=3600, description="Pool recycle in seconds")

    # -------------------------------------------------------------------------
    # Redis
    # -------------------------------------------------------------------------
    redis_url: str = Field(default="redis://localhost:6379/0", description="Redis URL")
    redis_max_connections: int = Field(default=50, description="Max Redis connections")
    redis_socket_timeout: int = Field(default=5, description="Socket timeout in seconds")
    redis_socket_connect_timeout: int = Field(
        default=5, description="Socket connect timeout in seconds"
    )

    # Celery
    celery_broker_url: str = Field(
        default="redis://localhost:6379/1", description="Celery broker URL"
    )
    celery_result_backend: str = Field(
        default="redis://localhost:6379/2", description="Celery result backend URL"
    )

    # -------------------------------------------------------------------------
    # Qdrant Vector Database
    # -------------------------------------------------------------------------
    qdrant_url: str = Field(default="http://localhost:6333", description="Qdrant URL")
    qdrant_api_key: str | None = Field(default=None, description="Qdrant API key (optional)")
    qdrant_prefer_grpc: bool = Field(default=False, description="Prefer gRPC over HTTP")
    qdrant_timeout: int = Field(default=30, description="Qdrant request timeout in seconds")

    # -------------------------------------------------------------------------
    # Groq LLM
    # -------------------------------------------------------------------------
    groq_api_key: str = Field(default="", description="Groq API key")
    groq_model: str = Field(default="openai/gpt-oss-120b", description="Groq model name")
    groq_timeout: int = Field(default=60, description="Groq request timeout in seconds")
    groq_max_retries: int = Field(default=3, description="Max retries for Groq API")

    # -------------------------------------------------------------------------
    # Embedding Model
    # -------------------------------------------------------------------------
    embedding_model: str = Field(
        default="BAAI/bge-small-en-v1.5", description="Embedding model name"
    )
    embedding_device: str = Field(default="cpu", description="Device: cpu or cuda")
    embedding_batch_size: int = Field(default=32, description="Batch size for embeddings")
    embedding_max_length: int = Field(default=512, description="Max token length for embeddings")

    # -------------------------------------------------------------------------
    # File Storage
    # -------------------------------------------------------------------------
    file_storage_type: str = Field(default="local", description="Storage type: local or s3")
    file_storage_path: str = Field(default="./data/files", description="Local file storage path")
    file_max_size_mb: int = Field(default=50, description="Max file size in MB")
    file_allowed_extensions: list[str] | str = Field(
        default=["pdf", "docx", "txt", "md"],
        description="Allowed file extensions",
    )

    # S3
    aws_s3_bucket: str | None = Field(default=None, description="S3 bucket name")
    aws_s3_region: str = Field(default="us-east-1", description="S3 region")
    aws_access_key_id: str | None = Field(default=None, description="AWS access key")
    aws_secret_access_key: str | None = Field(default=None, description="AWS secret key")
    aws_s3_endpoint_url: str | None = Field(default=None, description="S3-compatible endpoint URL")

    @field_validator("file_allowed_extensions", mode="before")
    @classmethod
    def parse_allowed_extensions(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [ext.strip().lower() for ext in v.split(",")]
        return [ext.lower() for ext in v]

    # -------------------------------------------------------------------------
    # CORS
    # -------------------------------------------------------------------------
    cors_allow_origins: list[str] | str = Field(
        default=["http://localhost:5173", "http://localhost:3000"],
        description="Allowed CORS origins",
    )
    cors_allow_credentials: bool = Field(default=True, description="Allow credentials in CORS")
    cors_allow_methods: list[str] | str = Field(
        default=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        description="Allowed CORS methods",
    )
    cors_allow_headers: list[str] | str = Field(
        default=["Authorization", "Content-Type", "X-Request-ID"],
        description="Allowed CORS headers",
    )

    @field_validator(
        "cors_allow_origins", "cors_allow_methods", "cors_allow_headers", mode="before"
    )
    @classmethod
    def parse_csv_list(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            return [item.strip() for item in v.split(",")]
        return v

    # -------------------------------------------------------------------------
    # Logging
    # -------------------------------------------------------------------------
    log_level: str = Field(default="INFO", description="Log level: DEBUG, INFO, WARNING, ERROR")
    log_format: str = Field(default="json", description="Log format: json or console")
    log_correlation_id_header: str = Field(
        default="X-Request-ID", description="Correlation ID header name"
    )

    # -------------------------------------------------------------------------
    # Rate Limiting
    # -------------------------------------------------------------------------
    rate_limit_enabled: bool = Field(default=True, description="Enable rate limiting")
    rate_limit_requests: int = Field(default=100, description="Requests per window")
    rate_limit_window_seconds: int = Field(default=60, description="Rate limit window in seconds")

    # -------------------------------------------------------------------------
    # RAG Engine
    # -------------------------------------------------------------------------
    rag_chunk_size: int = Field(default=512, description="Default chunk size for documents")
    rag_chunk_overlap: int = Field(default=50, description="Chunk overlap size")
    rag_top_k: int = Field(default=10, description="Number of documents to retrieve")
    rag_rerank_top_k: int = Field(default=5, description="Number of documents after reranking")
    rag_similarity_threshold: float = Field(
        default=0.7, description="Similarity threshold for retrieval"
    )
    rag_hybrid_alpha: float = Field(
        default=0.5, description="Hybrid search weight (0=BM25, 1=vector)"
    )

    # -------------------------------------------------------------------------
    # Monitoring
    # -------------------------------------------------------------------------
    enable_metrics: bool = Field(default=True, description="Enable Prometheus metrics")
    metrics_port: int = Field(default=9090, description="Metrics port")
    sentry_dsn: str | None = Field(default=None, description="Sentry DSN for error tracking")


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Export settings instance for easy import
settings = get_settings()
