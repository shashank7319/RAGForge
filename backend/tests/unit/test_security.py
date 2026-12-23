"""
Unit tests for security, password hashing, and JWT tokens (app/core/security.py)
"""

from datetime import timedelta

import pytest

from app.core.exceptions import InvalidTokenError, TokenExpiredError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    create_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)


class TestPasswordHashing:
    """Test bcrypt password hashing and verification."""

    def test_hash_password_produces_bcrypt_hash(self):
        pw = "SuperSecretPassword123!"
        hashed = hash_password(pw)
        assert hashed.startswith("$2b$")
        assert hashed != pw

    def test_verify_password_correct(self):
        pw = "MyPassw0rd#Secure"
        hashed = hash_password(pw)
        assert verify_password(pw, hashed) is True

    def test_verify_password_incorrect(self):
        pw = "MyPassw0rd#Secure"
        hashed = hash_password(pw)
        assert verify_password("WrongPassword!", hashed) is False

    def test_verify_password_empty(self):
        hashed = hash_password("ValidPassword123")
        assert verify_password("", hashed) is False


class TestTokenHashing:
    """Test SHA-256 token hashing for database storage."""

    def test_hash_token_sha256(self):
        token = "some-random-jwt-token-string"
        hashed = hash_token(token)
        assert len(hashed) == 64
        # Same input produces same hash
        assert hash_token(token) == hashed


class TestJWTTokens:
    """Test JWT token creation, claims, and decoding."""

    def test_create_access_token_claims(self):
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        email = "test@example.com"
        token = create_access_token(user_id=user_id, email=email)
        assert isinstance(token, str)

        payload = decode_token(token)
        assert payload["sub"] == user_id
        assert payload["email"] == email
        assert payload["type"] == "access"
        assert "exp" in payload
        assert "iat" in payload
        assert "jti" in payload

    def test_create_refresh_token_claims(self):
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        token = create_refresh_token(user_id=user_id)
        assert isinstance(token, str)

        payload = decode_token(token)
        assert payload["sub"] == user_id
        assert payload["type"] == "refresh"
        assert "email" not in payload

    def test_expired_token_raises_token_expired_error(self):
        # Create token that expired 10 seconds ago
        token = create_token(
            subject="user-123",
            token_type="access",
            expires_delta=timedelta(seconds=-10),
        )
        with pytest.raises(TokenExpiredError):
            decode_token(token)

    def test_tampered_token_raises_invalid_token_error(self):
        token = create_access_token("user-123", "a@b.com")
        # Tamper with the signature
        tampered = token[:-5] + "XXXXX"
        with pytest.raises(InvalidTokenError):
            decode_token(tampered)

    def test_garbage_token_raises_invalid_token_error(self):
        with pytest.raises(InvalidTokenError):
            decode_token("not-a-real-token.at-all")
