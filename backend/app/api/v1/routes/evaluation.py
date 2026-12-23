"""
Evaluation & Telemetry Analytics API Routes

Endpoints for triggering evaluation benchmark runs, inspecting metrics & unsupported claims,
and viewing real organization telemetry analytics.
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
from app.schemas.evaluation import (
    AnalyticsOverviewResponse,
    EvaluationRunDetailResponse,
    EvaluationRunListResponse,
    EvaluationRunTriggerRequest,
)
from app.services.evaluation import EvaluationService

router = APIRouter()


@router.post(
    "/{org_id}/knowledge-bases/{kb_id}/evaluations/run",
    response_model=EvaluationRunDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Trigger evaluation run on a knowledge base",
    description=(
        "Executes a multi-query benchmark measuring Recall@K, Precision@K, MRR, "
        "answer faithfulness, citation validity, and latency breakdowns."
    ),
)
async def trigger_evaluation_run(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    kb_id: Annotated[uuid.UUID, Path(..., description="Knowledge Base ID")],
    payload: EvaluationRunTriggerRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EvaluationRunDetailResponse:
    service = EvaluationService(db)
    return await service.execute_evaluation_run(
        organization_id=org_id,
        knowledge_base_id=kb_id,
        request=payload,
        user_id=current_user.id,
    )


@router.get(
    "/{org_id}/evaluations",
    response_model=EvaluationRunListResponse,
    status_code=status.HTTP_200_OK,
    summary="List past evaluation runs",
)
async def list_evaluation_runs(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    kb_id: Annotated[uuid.UUID | None, Query(description="Filter by knowledge base ID")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EvaluationRunListResponse:
    service = EvaluationService(db)
    return await service.list_runs(
        organization_id=org_id,
        knowledge_base_id=kb_id,
        skip=offset,
        limit=limit,
    )


@router.get(
    "/{org_id}/evaluations/{run_id}",
    response_model=EvaluationRunDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get evaluation run details with sample query breakdown",
)
async def get_evaluation_run(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    run_id: Annotated[uuid.UUID, Path(..., description="Evaluation Run ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EvaluationRunDetailResponse:
    service = EvaluationService(db)
    return await service.get_run_detail(
        organization_id=org_id,
        run_id=run_id,
    )


@router.get(
    "/{org_id}/analytics/overview",
    response_model=AnalyticsOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get organization telemetry and quality overview",
    description="Returns aggregate real telemetry without fake or hardcoded values.",
)
async def get_analytics_overview(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AnalyticsOverviewResponse:
    service = EvaluationService(db)
    return await service.get_analytics_overview(organization_id=org_id)
