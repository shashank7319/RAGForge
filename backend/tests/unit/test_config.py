"""
Unit tests for RAGForge configuration (app/core/config.py).

Tests that:
  - Settings load correctly from environment variables
  - Defaults are applied correctly
  - CSV list parsing works (CORS, file extensions)
  - Property methods (is_development, is_production) work
  - Settings is cached (lru_cache)
"""

import os
from unittest.mock import patch

import pytest


class TestSettingsDefaults:
    """Test that default values are applied correctly."""

    def test_app_env_default(self, test_settings):
        # conftest sets APP_ENV=testing
        assert test_settings.app_env == "testing"

    def test_app_port_default(self, test_settings):
        assert test_settings.app_port == 8000

    def test_jwt_algorithm_default(self, test_settings):
        assert test_settings.jwt_algorithm == "HS256"

    def test_log_level_default(self, test_settings):
        # conftest sets LOG_LEVEL=WARNING
        assert test_settings.log_level == "WARNING"

    def test_rag_chunk_size_default(self, test_settings):
        assert test_settings.rag_chunk_size == 512

    def test_rag_hybrid_alpha_default(self, test_settings):
        assert test_settings.rag_hybrid_alpha == 0.5

    def test_groq_model_default(self, test_settings):
        assert test_settings.groq_model == "openai/gpt-oss-120b"

    def test_embedding_model_default(self, test_settings):
        assert test_settings.embedding_model == "BAAI/bge-small-en-v1.5"

    def test_embedding_device_default(self, test_settings):
        assert test_settings.embedding_device == "cpu"


class TestSettingsProperties:
    """Test Settings property methods."""

    def test_is_development_true(self):
        from app.core.config import Settings

        with patch.dict(os.environ, {"APP_ENV": "development", "JWT_SECRET_KEY": "a" * 32}):
            s = Settings()
            assert s.is_development is True
            assert s.is_production is False

    def test_is_production_true(self):
        from app.core.config import Settings

        with patch.dict(os.environ, {"APP_ENV": "production", "JWT_SECRET_KEY": "a" * 32}):
            s = Settings()
            assert s.is_production is True
            assert s.is_development is False

    def test_staging_is_neither(self):
        from app.core.config import Settings

        with patch.dict(os.environ, {"APP_ENV": "staging", "JWT_SECRET_KEY": "a" * 32}):
            s = Settings()
            assert s.is_development is False
            assert s.is_production is False


class TestCsvListParsing:
    """Test that comma-separated string env vars are parsed to lists."""

    def test_cors_origins_parsed(self):
        from app.core.config import Settings

        with patch.dict(
            os.environ,
            {
                "CORS_ALLOW_ORIGINS": "http://localhost:3000,https://app.example.com",
                "JWT_SECRET_KEY": "a" * 32,
            },
        ):
            s = Settings()
            assert isinstance(s.cors_allow_origins, list)
            assert "http://localhost:3000" in s.cors_allow_origins
            assert "https://app.example.com" in s.cors_allow_origins

    def test_file_extensions_parsed(self):
        from app.core.config import Settings

        with patch.dict(
            os.environ,
            {
                "FILE_ALLOWED_EXTENSIONS": "pdf,docx,txt",
                "JWT_SECRET_KEY": "a" * 32,
            },
        ):
            s = Settings()
            assert isinstance(s.file_allowed_extensions, list)
            assert "pdf" in s.file_allowed_extensions
            assert "docx" in s.file_allowed_extensions

    def test_file_extensions_lowercased(self):
        from app.core.config import Settings

        with patch.dict(
            os.environ,
            {
                "FILE_ALLOWED_EXTENSIONS": "PDF,DOCX",
                "JWT_SECRET_KEY": "a" * 32,
            },
        ):
            s = Settings()
            assert "pdf" in s.file_allowed_extensions
            assert "PDF" not in s.file_allowed_extensions


class TestSettingsCaching:
    """Test that get_settings() returns a cached instance."""

    def test_get_settings_is_cached(self):
        from app.core.config import get_settings

        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2


class TestJwtSecretValidation:
    """Test JWT secret key minimum length enforcement."""

    def test_short_jwt_secret_raises(self):
        import pydantic

        from app.core.config import Settings

        with pytest.raises((pydantic.ValidationError, ValueError)):
            Settings(jwt_secret_key="short")
