"""
RAGForge Domain Enums
"""

from enum import StrEnum


class Role(StrEnum):
    """Organization membership roles with hierarchical privileges."""

    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"

    @classmethod
    def can_manage_members(cls, role: "Role") -> bool:
        """Owner and Admin can manage members."""
        return role in {cls.OWNER, cls.ADMIN}

    @classmethod
    def can_manage_org(cls, role: "Role") -> bool:
        """Only Owner can manage core organization settings."""
        return role == cls.OWNER


class DocumentStatus(StrEnum):
    """Lifecycle status of an uploaded document during ingestion."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
