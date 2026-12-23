"""
Chat and RAG Query Service

Coordinates chat sessions, message persistence, follow-up history aggregation,
and RAG engine execution under strict tenant isolation.
"""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.models.conversation import Conversation
from app.rag.engine import RAGEngine, RAGQueryResult, get_engine
from app.repositories.conversation import ConversationRepository
from app.repositories.knowledge_base import KnowledgeBaseRepository
from app.schemas.chat import (
    ChatMessageResponse,
    ChatQueryRequest,
    ChatQueryResponse,
    CitationResponse,
    ConversationListResponse,
    ConversationResponse,
)

logger = get_logger(__name__)


class ChatService:
    def __init__(
        self,
        session: AsyncSession,
        engine: RAGEngine | None = None,
    ):
        self.session = session
        self.conv_repo = ConversationRepository(session)
        self.kb_repo = KnowledgeBaseRepository(session)
        self.engine = engine or get_engine()

    async def execute_query(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        user_id: uuid.UUID | None,
        request: ChatQueryRequest,
    ) -> ChatQueryResponse:
        """
        Execute an end-to-end grounded query against a knowledge base.
        """
        # 1. Enforce KB existence within organization boundary
        kb = await self.kb_repo.get_by_id_scoped(knowledge_base_id, organization_id)
        if not kb:
            raise NotFoundError("KnowledgeBase", str(knowledge_base_id))

        # 2. Resolve or create conversation session
        conversation: Conversation | None = None
        history: list[dict[str, str]] = []

        if request.conversation_id:
            conversation = await self.conv_repo.get_with_messages(
                conversation_id=request.conversation_id,
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
            )
            if not conversation:
                raise NotFoundError("Conversation", str(request.conversation_id))

            # Build history from existing messages
            for msg in conversation.messages:
                history.append({"role": msg.role, "content": msg.content})
        else:
            # Create new conversation with title derived from question
            title = request.message.strip()
            if len(title) > 60:
                title = title[:57] + "..."
            conversation = await self.conv_repo.create_conversation(
                organization_id=organization_id,
                knowledge_base_id=knowledge_base_id,
                user_id=user_id,
                title=title,
            )

        # 3. Record user message in database
        await self.conv_repo.add_message(
            conversation_id=conversation.id,
            role="user",
            content=request.message.strip(),
        )

        # 4. Prepare filters
        filters: dict[str, Any] = {}
        if request.document_ids:
            filters["document_ids"] = [str(d) for d in request.document_ids]

        strategy = request.strategy or getattr(kb, "rag_strategy", "hybrid") or "hybrid"

        # 5. Execute RAG query through independent engine
        rag_result: RAGQueryResult = await self.engine.query(
            query=request.message.strip(),
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            strategy=strategy,
            conversation_history=history,
            top_k=request.top_k,
            filters=filters,
        )

        # 6. Record assistant answer with citation metadata
        raw_citations = [c.to_dict() for c in rag_result.citations]
        assistant_msg = await self.conv_repo.add_message(
            conversation_id=conversation.id,
            role="assistant",
            content=rag_result.answer,
            citations=raw_citations,
            token_count=rag_result.token_count,
            latency_ms=rag_result.latency_ms,
        )

        # 7. Format Pydantic response
        citation_responses = [
            CitationResponse(
                source_id=c.source_id,
                document_id=c.document_id,
                filename=c.filename,
                document_title=c.document_title,
                page_number=c.page_number,
                section_heading=c.section_heading,
                snippet=c.snippet,
                score=c.score,
            )
            for c in rag_result.citations
        ]

        message_response = ChatMessageResponse(
            id=assistant_msg.id,
            role=assistant_msg.role,
            content=assistant_msg.content,
            citations=citation_responses,
            token_count=assistant_msg.token_count,
            latency_ms=assistant_msg.latency_ms,
            created_at=assistant_msg.created_at,
        )

        return ChatQueryResponse(
            conversation_id=conversation.id,
            message=message_response,
            citations=citation_responses,
            strategy_used=rag_result.strategy_used,
            latency_ms=rag_result.latency_ms,
            retrieval_latency_ms=rag_result.retrieval_latency_ms,
            generation_latency_ms=rag_result.generation_latency_ms,
            has_sufficient_evidence=rag_result.has_sufficient_evidence,
            routing_decision=rag_result.routing_decision,
        )

    async def list_conversations(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> ConversationListResponse:
        kb = await self.kb_repo.get_by_id_scoped(knowledge_base_id, organization_id)
        if not kb:
            raise NotFoundError("KnowledgeBase", str(knowledge_base_id))

        convs: Sequence[Conversation] = await self.conv_repo.list_by_knowledge_base(
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            limit=limit,
            offset=offset,
        )

        items = [
            ConversationResponse(
                id=c.id,
                organization_id=c.organization_id,
                knowledge_base_id=c.knowledge_base_id,
                title=c.title,
                created_at=c.created_at,
                updated_at=c.updated_at,
                messages=[
                    ChatMessageResponse(
                        id=m.id,
                        role=m.role,
                        content=m.content,
                        citations=[
                            CitationResponse.model_validate(cit) for cit in (m.citations or [])
                        ]
                        if m.citations
                        else None,
                        token_count=m.token_count,
                        latency_ms=m.latency_ms,
                        created_at=m.created_at,
                    )
                    for m in c.messages
                ],
            )
            for c in convs
        ]

        return ConversationListResponse(items=items, total=len(items))

    async def get_conversation(
        self,
        conversation_id: uuid.UUID,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
    ) -> ConversationResponse:
        kb = await self.kb_repo.get_by_id_scoped(knowledge_base_id, organization_id)
        if not kb:
            raise NotFoundError("KnowledgeBase", str(knowledge_base_id))

        c = await self.conv_repo.get_with_messages(
            conversation_id=conversation_id,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
        )
        if not c:
            raise NotFoundError("Conversation", str(conversation_id))

        return ConversationResponse(
            id=c.id,
            organization_id=c.organization_id,
            knowledge_base_id=c.knowledge_base_id,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
            messages=[
                ChatMessageResponse(
                    id=m.id,
                    role=m.role,
                    content=m.content,
                    citations=[CitationResponse.model_validate(cit) for cit in (m.citations or [])]
                    if m.citations
                    else None,
                    token_count=m.token_count,
                    latency_ms=m.latency_ms,
                    created_at=m.created_at,
                )
                for m in c.messages
            ],
        )

    async def delete_conversation(
        self,
        conversation_id: uuid.UUID,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
    ) -> bool:
        kb = await self.kb_repo.get_by_id_scoped(knowledge_base_id, organization_id)
        if not kb:
            raise NotFoundError("KnowledgeBase", str(knowledge_base_id))

        deleted = await self.conv_repo.delete_conversation(
            conversation_id=conversation_id,
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
        )
        if not deleted:
            raise NotFoundError("Conversation", str(conversation_id))
        return True
