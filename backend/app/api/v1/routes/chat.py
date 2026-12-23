"""
RAG Chat and Conversational Question-Answering Routes

Provides endpoints for interactive RAG queries, conversation history, and citation retrieval.
Strictly enforced by server-side multi-tenant and role-based authorization.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_roles
from app.core.database import get_db
from app.models.enums import Role
from app.models.membership import Membership
from app.models.user import User
from app.schemas.chat import (
    ChatQueryRequest,
    ChatQueryResponse,
    ConversationListResponse,
    ConversationResponse,
)
from app.services.chat import ChatService

router = APIRouter()


@router.post(
    "/{org_id}/knowledge-bases/{kb_id}/chat",
    response_model=ChatQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Ask question about knowledge base documents",
    description=(
        "Executes hybrid retrieval (BM25 + Semantic), cross-encoder reranking, "
        "and Groq LLM grounded answer generation with verifiable source citations."
    ),
)
async def chat_query(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_id: Annotated[uuid.UUID, Path(..., description="Knowledge Base ID")],
    request: ChatQueryRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChatQueryResponse:
    service = ChatService(db)
    return await service.execute_query(
        organization_id=org_id,
        knowledge_base_id=kb_id,
        user_id=current_user.id,
        request=request,
    )


@router.get(
    "/{org_id}/knowledge-bases/{kb_id}/conversations",
    response_model=ConversationListResponse,
    status_code=status.HTTP_200_OK,
    summary="List conversations in knowledge base",
)
async def list_conversations(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_id: Annotated[uuid.UUID, Path(..., description="Knowledge Base ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> ConversationListResponse:
    service = ChatService(db)
    return await service.list_conversations(
        organization_id=org_id,
        knowledge_base_id=kb_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{org_id}/knowledge-bases/{kb_id}/conversations/{conversation_id}",
    response_model=ConversationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get conversation history with citations",
)
async def get_conversation(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_id: Annotated[uuid.UUID, Path(..., description="Knowledge Base ID")],
    conversation_id: Annotated[uuid.UUID, Path(..., description="Conversation ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationResponse:
    service = ChatService(db)
    return await service.get_conversation(
        conversation_id=conversation_id,
        organization_id=org_id,
        knowledge_base_id=kb_id,
    )


@router.delete(
    "/{org_id}/knowledge-bases/{kb_id}/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete conversation session",
)
async def delete_conversation(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_id: Annotated[uuid.UUID, Path(..., description="Knowledge Base ID")],
    conversation_id: Annotated[uuid.UUID, Path(..., description="Conversation ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    service = ChatService(db)
    await service.delete_conversation(
        conversation_id=conversation_id,
        organization_id=org_id,
        knowledge_base_id=kb_id,
    )
