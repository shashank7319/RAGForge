"""
KnowledgeBase Database Model

Organization-scoped collection of documents and search configurations.
"""

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.document import Document
    from app.models.organization import Organization


class KnowledgeBase(BaseModel):
    """
    KnowledgeBase entity strictly scoped to an organization.
    Cross-organization queries are impossible at the database layer.
    """

    organization_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("organization.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("user.id", ondelete="SET NULL"),
        nullable=True,
    )

    embedding_model: Mapped[str] = mapped_column(
        String(100),
        default="BAAI/bge-small-en-v1.5",
        nullable=False,
    )
    rag_strategy: Mapped[str] = mapped_column(
        String(50),
        default="hybrid",
        nullable=False,
    )
    chunk_size: Mapped[int] = mapped_column(
        Integer,
        default=512,
        nullable=False,
    )
    chunk_overlap: Mapped[int] = mapped_column(
        Integer,
        default=50,
        nullable=False,
    )

    # Relationships
    organization: Mapped["Organization"] = relationship(
        "Organization",
        back_populates="knowledge_bases",
    )
    documents: Mapped[list["Document"]] = relationship(
        "Document",
        back_populates="knowledge_base",
        cascade="all, delete-orphan",
    )
