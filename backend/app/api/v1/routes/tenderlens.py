"""
TenderLens API Routes

Endpoints for managing government tender projects, requirement extraction,
corrigenda tracking, company evidence evaluation, and preliminary bid-readiness reporting.
Enforces multi-tenant organization authorization on every operation.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, require_roles
from app.core.database import get_db
from app.models.enums import Role
from app.models.membership import Membership
from app.models.user import User
from app.schemas.tenderlens import (
    BidReadinessReportResponse,
    RequirementMatchResponse,
    TenderCorrigendumCreateRequest,
    TenderCorrigendumResponse,
    TenderCreateRequest,
    TenderDetailResponse,
    TenderEvidenceCreateRequest,
    TenderEvidenceResponse,
    TenderListResponse,
    TenderRequirementResponse,
    TenderResponse,
)
from app.services.tenderlens import TenderLensService

router = APIRouter()


# ---------------------------------------------------------------------------
# Tender Management
# ---------------------------------------------------------------------------


@router.post(
    "/{org_id}/tenders",
    response_model=TenderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Tender Project",
    description="Initializes a new government tender analysis project within the organization.",
)
async def create_tender(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    payload: TenderCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenderResponse:
    service = TenderLensService(db)
    return await service.create_tender(
        organization_id=org_id,
        request=payload,
        user_id=current_user.id,
    )


@router.get(
    "/{org_id}/tenders",
    response_model=TenderListResponse,
    summary="List Organization Tenders",
    description="Returns a paginated list of all tender projects in the organization.",
)
async def list_tenders(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page")] = 20,
    offset: Annotated[int, Query(ge=0, description="Page offset")] = 0,
) -> TenderListResponse:
    service = TenderLensService(db)
    return await service.list_tenders(
        organization_id=org_id,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{org_id}/tenders/{tender_id}",
    response_model=TenderDetailResponse,
    summary="Get Tender Details",
    description=(
        "Retrieves tender details including requirements, corrigenda, evidence, and latest report."
    ),
)
async def get_tender_detail(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenderDetailResponse:
    service = TenderLensService(db)
    return await service.get_tender_detail(
        organization_id=org_id,
        tender_id=tender_id,
    )


@router.delete(
    "/{org_id}/tenders/{tender_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Tender Project",
    description="Deletes a tender project and all associated requirements, evidence, and reports.",
)
async def delete_tender(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    service = TenderLensService(db)
    await service.delete_tender(
        organization_id=org_id,
        tender_id=tender_id,
    )


# ---------------------------------------------------------------------------
# Requirement Extraction
# ---------------------------------------------------------------------------


@router.post(
    "/{org_id}/tenders/{tender_id}/extract-requirements",
    response_model=list[TenderRequirementResponse],
    summary="Extract Requirements from Tender Document",
    description=(
        "Extracts eligibility, technical, financial, experience, and compliance "
        "requirements with traceable clause numbers and confidence scores."
    ),
)
async def extract_requirements(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TenderRequirementResponse]:
    service = TenderLensService(db)
    return await service.extract_requirements(
        organization_id=org_id,
        tender_id=tender_id,
    )


@router.get(
    "/{org_id}/tenders/{tender_id}/requirements",
    response_model=list[TenderRequirementResponse],
    summary="List Tender Requirements",
    description="Returns all extracted requirements for a tender.",
)
async def list_requirements(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TenderRequirementResponse]:
    service = TenderLensService(db)
    return await service.list_requirements(
        organization_id=org_id,
        tender_id=tender_id,
    )


# ---------------------------------------------------------------------------
# Corrigenda Tracking
# ---------------------------------------------------------------------------


@router.post(
    "/{org_id}/tenders/{tender_id}/corrigenda",
    response_model=TenderCorrigendumResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record Corrigendum",
    description="Records a tender corrigendum and updates affected baseline requirements.",
)
async def record_corrigendum(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    payload: TenderCorrigendumCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenderCorrigendumResponse:
    service = TenderLensService(db)
    return await service.record_corrigendum(
        organization_id=org_id,
        tender_id=tender_id,
        request=payload,
    )


@router.get(
    "/{org_id}/tenders/{tender_id}/corrigenda",
    response_model=list[TenderCorrigendumResponse],
    summary="List Corrigenda",
    description="Returns all recorded corrigenda for a tender.",
)
async def list_corrigenda(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TenderCorrigendumResponse]:
    service = TenderLensService(db)
    return await service.list_corrigenda(
        organization_id=org_id,
        tender_id=tender_id,
    )


# ---------------------------------------------------------------------------
# Evidence Documents
# ---------------------------------------------------------------------------


@router.post(
    "/{org_id}/tenders/{tender_id}/evidence",
    response_model=TenderEvidenceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register Company Evidence Document",
    description="Registers an uploaded company document as qualification evidence for a tender.",
)
async def register_evidence(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    payload: TenderEvidenceCreateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TenderEvidenceResponse:
    service = TenderLensService(db)
    return await service.register_evidence(
        organization_id=org_id,
        tender_id=tender_id,
        request=payload,
    )


@router.get(
    "/{org_id}/tenders/{tender_id}/evidence",
    response_model=list[TenderEvidenceResponse],
    summary="List Registered Evidence",
    description="Returns all registered company evidence documents for a tender.",
)
async def list_evidence(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[TenderEvidenceResponse]:
    service = TenderLensService(db)
    return await service.list_evidence(
        organization_id=org_id,
        tender_id=tender_id,
    )


# ---------------------------------------------------------------------------
# Evidence Evaluation & Matching
# ---------------------------------------------------------------------------


@router.post(
    "/{org_id}/tenders/{tender_id}/evaluate",
    response_model=list[RequirementMatchResponse],
    summary="Evaluate Evidence Against Requirements",
    description=(
        "Executes deterministic and RAG-based matching, classifying findings as "
        "supported, unsupported, conflicting, or requiring human review."
    ),
)
async def evaluate_evidence(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[RequirementMatchResponse]:
    service = TenderLensService(db)
    return await service.evaluate_evidence(
        organization_id=org_id,
        tender_id=tender_id,
    )


@router.get(
    "/{org_id}/tenders/{tender_id}/matches",
    response_model=list[RequirementMatchResponse],
    summary="List Requirement Match Findings",
    description=(
        "Returns the match findings comparing tender requirements against company evidence."
    ),
)
async def list_matches(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[RequirementMatchResponse]:
    service = TenderLensService(db)
    return await service.list_matches(
        organization_id=org_id,
        tender_id=tender_id,
    )


# ---------------------------------------------------------------------------
# Bid Readiness Report
# ---------------------------------------------------------------------------


@router.post(
    "/{org_id}/tenders/{tender_id}/report",
    response_model=BidReadinessReportResponse,
    summary="Generate Bid Readiness Report",
    description=(
        "Synthesizes evaluations, critical gaps, and corrigenda into an updated "
        "bid-readiness report."
    ),
)
async def generate_report(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BidReadinessReportResponse:
    service = TenderLensService(db)
    return await service.generate_report(
        organization_id=org_id,
        tender_id=tender_id,
    )


@router.get(
    "/{org_id}/tenders/{tender_id}/report",
    response_model=BidReadinessReportResponse,
    summary="Get Latest Bid Readiness Report",
    description=(
        "Retrieves the latest generated preliminary bid readiness report with legal disclaimer."
    ),
)
async def get_latest_report(
    org_id: Annotated[uuid.UUID, Path(..., description="Organization ID")],
    tender_id: Annotated[uuid.UUID, Path(..., description="Tender ID")],
    current_user: Annotated[User, Depends(get_current_user)],
    membership: Annotated[
        Membership,
        Depends(require_roles([Role.OWNER, Role.ADMIN, Role.MEMBER])),
    ],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> BidReadinessReportResponse:
    service = TenderLensService(db)
    return await service.get_latest_report(
        organization_id=org_id,
        tender_id=tender_id,
    )
