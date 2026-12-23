"""
RAGForge Security Module

Handles:
- Password hashing and verification using bcrypt
- JWT token generation and validation using PyJWT
"""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import settings
from app.core.exceptions import InvalidTokenError, TokenExpiredError


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with salt."""
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except Exception:
        return False


def hash_token(token: str) -> str:
    """Compute SHA-256 hash of a token for secure database storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    """
    Generate a cryptographically secure organization API key.

    Returns:
        tuple of (raw_key, prefix, key_hash)
        - raw_key: Full plaintext secret displayed only once at creation
        - prefix: Safe display prefix (e.g. 'rf_live_a1b2c3d4')
        - key_hash: SHA-256 hash stored in PostgreSQL
    """
    prefix = f"rf_live_{secrets.token_hex(4)}"
    secret = secrets.token_urlsafe(32)
    raw_key = f"{prefix}_{secret}"
    key_hash = hash_token(raw_key)
    return raw_key, prefix, key_hash


def create_token(
    subject: str,
    token_type: str,
    expires_delta: timedelta,
    additional_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT token."""
    now = datetime.now(UTC)
    expire = now + expires_delta

    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
        "jti": str(uuid.uuid4()),
    }
    if additional_claims:
        payload.update(additional_claims)

    encoded_jwt = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return encoded_jwt


def create_access_token(
    user_id: str,
    email: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a short-lived access token."""
    delta = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    return create_token(
        subject=user_id,
        token_type="access",
        expires_delta=delta,
        additional_claims={"email": email},
    )


def create_refresh_token(
    user_id: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a longer-lived refresh token."""
    delta = expires_delta or timedelta(days=settings.refresh_token_expire_days)
    return create_token(
        subject=user_id,
        token_type="refresh",
        expires_delta=delta,
    )


def decode_token(token: str) -> dict[str, Any]:
    """
    Decode and validate a JWT token.

    Raises:
        TokenExpiredError: If token has expired
        InvalidTokenError: If token signature or structure is invalid
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        return payload
    except jwt.ExpiredSignatureError as e:
        raise TokenExpiredError("Token has expired") from e
    except jwt.InvalidTokenError as e:
        raise InvalidTokenError("Invalid token") from e
