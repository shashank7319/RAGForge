"""
Authentication and Identity Service
"""

import re
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    AlreadyExistsError,
    AuthenticationError,
    InvalidTokenError,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.enums import Role
from app.models.organization import Organization
from app.models.user import User
from app.repositories.membership import MembershipRepository
from app.repositories.organization import OrganizationRepository
from app.repositories.token import RefreshTokenRepository
from app.repositories.user import UserRepository
from app.schemas.user import TokenResponse, UserCreate


class AuthService:
    """Service handling user registration, authentication, and session tokens."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)
        self.org_repo = OrganizationRepository(session)
        self.member_repo = MembershipRepository(session)
        self.token_repo = RefreshTokenRepository(session)

    def _slugify(self, text: str) -> str:
        """Generate a clean URL-friendly slug."""
        text = text.lower().strip()
        text = re.sub(r"[^\w\s-]", "", text)
        text = re.sub(r"[\s_-]+", "-", text)
        return text.strip("-")

    async def register(self, user_in: UserCreate) -> tuple[User, TokenResponse, Organization]:
        """
        Register a new user, create their default organization, and assign Owner role.
        """
        existing = await self.user_repo.get_by_email(user_in.email)
        if existing:
            raise AlreadyExistsError("User", user_in.email)

        # 1. Create User
        hashed_pw = hash_password(user_in.password)
        user = await self.user_repo.create(
            email=user_in.email.lower().strip(),
            hashed_password=hashed_pw,
            full_name=user_in.full_name,
            is_active=True,
        )

        # 2. Create Default Organization for the User
        base_name = user_in.full_name or user_in.email.split("@")[0].capitalize()
        org_name = f"{base_name}'s Workspace"
        base_slug = self._slugify(base_name) or "workspace"
        unique_slug = f"{base_slug}-{uuid.uuid4().hex[:6]}"

        org = await self.org_repo.create(
            name=org_name,
            slug=unique_slug,
        )

        # 3. Assign User as OWNER of their default organization
        await self.member_repo.create(
            user_id=user.id,
            organization_id=org.id,
            role=Role.OWNER,
        )

        # 4. Generate JWT tokens
        tokens = await self._generate_token_pair(user)

        return user, tokens, org

    async def authenticate(self, email: str, password: str) -> tuple[User, TokenResponse]:
        """Verify user credentials and issue token pair."""
        user = await self.user_repo.get_by_email(email)
        if not user or not verify_password(password, user.hashed_password):
            raise AuthenticationError("Invalid email or password")

        if not user.is_active:
            raise AuthenticationError("Account is inactive")

        tokens = await self._generate_token_pair(user)
        return user, tokens

    async def refresh_token(self, refresh_token_str: str) -> TokenResponse:
        """
        Validate and rotate refresh token.
        Issues a new access token and a new refresh token.
        """
        payload = decode_token(refresh_token_str)
        if payload.get("type") != "refresh":
            raise InvalidTokenError("Invalid token type")

        user_id_str = payload.get("sub")
        if not user_id_str:
            raise InvalidTokenError("Missing token subject")

        user_id = uuid.UUID(user_id_str)
        t_hash = hash_token(refresh_token_str)
        token_record = await self.token_repo.get_by_hash(t_hash)

        if not token_record or token_record.revoked:
            raise AuthenticationError("Refresh token has been revoked or is invalid")

        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)

        if expires_at < datetime.now(UTC):
            raise AuthenticationError("Refresh token has expired")

        user = await self.user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise AuthenticationError("User not found or inactive")

        # Rotate refresh token: revoke current one and generate new pair
        token_record.revoked = True
        await self.session.flush()

        return await self._generate_token_pair(user)

    async def logout(self, refresh_token_str: str) -> None:
        """Revoke a refresh token on user logout."""
        try:
            t_hash = hash_token(refresh_token_str)
            await self.token_repo.revoke(t_hash)
        except Exception:
            # Idempotent logout
            pass

    async def _generate_token_pair(self, user: User) -> TokenResponse:
        """Generate, persist, and return an access/refresh token pair."""
        access_token = create_access_token(str(user.id), user.email)
        refresh_token = create_refresh_token(str(user.id))

        t_hash = hash_token(refresh_token)
        expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)

        await self.token_repo.create(
            user_id=user.id,
            token_hash=t_hash,
            expires_at=expires_at,
            revoked=False,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.access_token_expire_minutes * 60,
        )
