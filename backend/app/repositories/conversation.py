"""
Conversation and Message Repository

Handles database operations for chat sessions and evidence-grounded messages.
Strictly enforced by organization and knowledge base multi-tenant boundaries.
"""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import delete, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.conversation import Conversation
from app.models.message import Message
from app.repositories.base import BaseRepository


class ConversationRepository(BaseRepository[Conversation]):
    def __init__(self, session: AsyncSession):
        super().__init__(Conversation, session)

    async def create_conversation(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        user_id: uuid.UUID | None,
        title: str = "New Conversation",
    ) -> Conversation:
        conversation = Conversation(
            id=uuid.uuid4(),
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            user_id=user_id,
            title=title[:255],
        )
        self.session.add(conversation)
        await self.session.commit()
        await self.session.refresh(conversation)
        return conversation

    async def get_with_messages(
        self,
        conversation_id: uuid.UUID,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
    ) -> Conversation | None:
        """Fetch conversation with eager-loaded messages in chronological order."""
        stmt = (
            select(Conversation)
            .where(
                Conversation.id == conversation_id,
                Conversation.organization_id == organization_id,
                Conversation.knowledge_base_id == knowledge_base_id,
            )
            .options(selectinload(Conversation.messages))
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_knowledge_base(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> Sequence[Conversation]:
        stmt = (
            select(Conversation)
            .where(
                Conversation.organization_id == organization_id,
                Conversation.knowledge_base_id == knowledge_base_id,
            )
            .options(selectinload(Conversation.messages))
            .order_by(desc(Conversation.updated_at))
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def delete_conversation(
        self,
        conversation_id: uuid.UUID,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
    ) -> bool:
        stmt = delete(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.organization_id == organization_id,
            Conversation.knowledge_base_id == knowledge_base_id,
        )
        result = await self.session.execute(stmt)
        await self.session.commit()
        return getattr(result, "rowcount", 0) > 0

    async def add_message(
        self,
        conversation_id: uuid.UUID,
        role: str,
        content: str,
        citations: list[dict[str, Any]] | None = None,
        token_count: int = 0,
        latency_ms: float | None = None,
    ) -> Message:
        message = Message(
            id=uuid.uuid4(),
            conversation_id=conversation_id,
            role=role,
            content=content,
            citations=citations,
            token_count=token_count,
            latency_ms=latency_ms,
        )
        self.session.add(message)
        await self.session.commit()
        await self.session.refresh(message)
        return message
