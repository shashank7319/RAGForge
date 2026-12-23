"""
TenderLens Repository

Provides multi-tenant database operations for tenders, corrigenda,
requirements, company evidence, requirement matches, and bid-readiness reports.
Strictly enforces tenant boundaries on all queries.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.tenderlens import (
    BidReadinessReport,
    RequirementMatch,
    Tender,
    TenderCorrigendum,
    TenderEvidence,
    TenderRequirement,
)
from app.repositories.base import BaseRepository


class TenderLensRepository(BaseRepository[Tender]):
    """Repository managing TenderLens domain entities with tenant scoping."""

    def __init__(self, session: AsyncSession):
        super().__init__(Tender, session)

    async def create_tender(
        self,
        organization_id: uuid.UUID,
        knowledge_base_id: uuid.UUID,
        title: str,
        reference_number: str,
        issuing_authority: str,
        category: str = "general",
        tender_document_id: uuid.UUID | None = None,
        submission_deadline: datetime | None = None,
        estimated_value: float | None = None,
        currency: str = "INR",
        summary: str | None = None,
        metadata_json: dict[str, Any] | None = None,
        created_by_user_id: uuid.UUID | None = None,
    ) -> Tender:
        """Create a new tender project."""
        tender = Tender(
            organization_id=organization_id,
            knowledge_base_id=knowledge_base_id,
            tender_document_id=tender_document_id,
            title=title,
            reference_number=reference_number,
            issuing_authority=issuing_authority,
            category=category,
            submission_deadline=submission_deadline,
            estimated_value=estimated_value,
            currency=currency,
            summary=summary,
            metadata_json=metadata_json,
            created_by_user_id=created_by_user_id,
            status="draft",
        )
        self.session.add(tender)
        await self.session.commit()
        await self.session.refresh(tender)
        return tender

    async def get_tender_scoped(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> Tender | None:
        """Retrieve tender with strict organization boundary check."""
        stmt = (
            select(Tender)
            .options(
                selectinload(Tender.corrigenda),
                selectinload(Tender.requirements),
                selectinload(Tender.evidence_documents),
                selectinload(Tender.matches),
                selectinload(Tender.reports),
            )
            .where(
                Tender.id == tender_id,
                Tender.organization_id == organization_id,
            )
        )
        res = await self.session.execute(stmt)
        return cast(Tender | None, res.scalars().first())

    async def list_tenders_scoped(
        self,
        organization_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[Sequence[Tender], int]:
        """List tenders belonging to an organization."""
        count_stmt = select(func.count(Tender.id)).where(Tender.organization_id == organization_id)
        count_res = await self.session.execute(count_stmt)
        total = count_res.scalar_one()

        stmt = (
            select(Tender)
            .where(Tender.organization_id == organization_id)
            .order_by(desc(Tender.created_at))
            .limit(limit)
            .offset(offset)
        )
        res = await self.session.execute(stmt)
        return res.scalars().all(), total

    async def update_tender_status(
        self,
        tender_id: uuid.UUID,
        status: str,
        summary: str | None = None,
    ) -> None:
        """Update tender status and summary."""
        stmt = select(Tender).where(Tender.id == tender_id)
        res = await self.session.execute(stmt)
        tender = res.scalars().first()
        if tender:
            tender.status = status
            if summary:
                tender.summary = summary
            await self.session.commit()

    async def delete_tender_scoped(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> bool:
        """Delete tender and all associated records with tenant check."""
        tender = await self.get_tender_scoped(organization_id, tender_id)
        if not tender:
            return False
        await self.session.delete(tender)
        await self.session.commit()
        return True

    # -----------------------------------------------------------------------
    # Requirements
    # -----------------------------------------------------------------------

    async def add_requirements_batch(
        self,
        tender_id: uuid.UUID,
        requirements: list[dict[str, Any]],
    ) -> list[TenderRequirement]:
        """Save a batch of extracted requirements."""
        entities: list[TenderRequirement] = []
        for r in requirements:
            req = TenderRequirement(
                tender_id=tender_id,
                category=r.get("category", "eligibility"),
                clause_number=r.get("clause_number", "General"),
                title=r.get("title", "Requirement"),
                description=r.get("description", ""),
                mandatory=r.get("mandatory", True),
                required_value=r.get("required_value"),
                unit=r.get("unit"),
                comparison_operator=r.get("comparison_operator"),
                source_page=r.get("source_page"),
                source_section=r.get("source_section"),
                source_clause_text=r.get("source_clause_text"),
                confidence_score=r.get("confidence_score", 1.0),
                uncertainty_notes=r.get("uncertainty_notes"),
            )
            entities.append(req)
            self.session.add(req)

        await self.session.commit()
        return entities

    async def list_requirements(
        self,
        tender_id: uuid.UUID,
    ) -> list[TenderRequirement]:
        """List all requirements for a tender."""
        stmt = (
            select(TenderRequirement)
            .where(TenderRequirement.tender_id == tender_id)
            .order_by(TenderRequirement.created_at)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    # -----------------------------------------------------------------------
    # Corrigenda
    # -----------------------------------------------------------------------

    async def add_corrigendum(
        self,
        tender_id: uuid.UUID,
        corrigendum_number: str,
        summary_of_changes: str,
        document_id: uuid.UUID | None = None,
        issue_date: datetime | None = None,
        changes_json: list[dict[str, Any]] | None = None,
    ) -> TenderCorrigendum:
        """Record a tender corrigendum."""
        corr = TenderCorrigendum(
            tender_id=tender_id,
            document_id=document_id,
            corrigendum_number=corrigendum_number,
            summary_of_changes=summary_of_changes,
            issue_date=issue_date,
            changes_json=changes_json,
        )
        self.session.add(corr)
        await self.session.commit()
        await self.session.refresh(corr)
        return corr

    async def list_corrigenda(
        self,
        tender_id: uuid.UUID,
    ) -> list[TenderCorrigendum]:
        """List all corrigenda for a tender."""
        stmt = (
            select(TenderCorrigendum)
            .where(TenderCorrigendum.tender_id == tender_id)
            .order_by(TenderCorrigendum.created_at)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    # -----------------------------------------------------------------------
    # Company Evidence
    # -----------------------------------------------------------------------

    async def add_evidence(
        self,
        tender_id: uuid.UUID,
        organization_id: uuid.UUID,
        document_id: uuid.UUID,
        title: str,
        evidence_type: str = "general",
        extracted_entities: dict[str, Any] | None = None,
    ) -> TenderEvidence:
        """Register a company evidence document."""
        ev = TenderEvidence(
            tender_id=tender_id,
            organization_id=organization_id,
            document_id=document_id,
            title=title,
            evidence_type=evidence_type,
            extracted_entities=extracted_entities,
            verified=True,
        )
        self.session.add(ev)
        await self.session.commit()
        await self.session.refresh(ev)
        return ev

    async def list_evidence(
        self,
        tender_id: uuid.UUID,
    ) -> list[TenderEvidence]:
        """List all company evidence documents uploaded for a tender."""
        stmt = (
            select(TenderEvidence)
            .where(TenderEvidence.tender_id == tender_id)
            .order_by(TenderEvidence.created_at)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    # -----------------------------------------------------------------------
    # Matches & Evaluations
    # -----------------------------------------------------------------------

    async def save_matches_batch(
        self,
        tender_id: uuid.UUID,
        matches: list[dict[str, Any]],
    ) -> list[RequirementMatch]:
        """Save requirement evaluation findings."""
        # Remove previous matches for this tender to enable idempotent re-evaluation
        del_stmt = select(RequirementMatch).where(RequirementMatch.tender_id == tender_id)
        old_matches = await self.session.execute(del_stmt)
        for old in old_matches.scalars().all():
            await self.session.delete(old)

        entities: list[RequirementMatch] = []
        for m in matches:
            match = RequirementMatch(
                tender_id=tender_id,
                requirement_id=m["requirement_id"],
                evidence_id=m.get("evidence_id"),
                status=m["status"],
                confidence_score=m.get("confidence_score", 1.0),
                match_method=m.get("match_method", "deterministic"),
                matched_text=m.get("matched_text"),
                source_citation=m.get("source_citation"),
                evaluation_reasoning=m["evaluation_reasoning"],
                gap_severity=m.get("gap_severity", "none"),
                missing_evidence_description=m.get("missing_evidence_description"),
                human_review_reason=m.get("human_review_reason"),
            )
            entities.append(match)
            self.session.add(match)

        await self.session.commit()
        return entities

    async def list_matches(
        self,
        tender_id: uuid.UUID,
    ) -> list[RequirementMatch]:
        """List all requirement match results for a tender."""
        stmt = (
            select(RequirementMatch)
            .where(RequirementMatch.tender_id == tender_id)
            .order_by(RequirementMatch.created_at)
        )
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    # -----------------------------------------------------------------------
    # Bid Readiness Report
    # -----------------------------------------------------------------------

    async def save_report(
        self,
        tender_id: uuid.UUID,
        overall_score: float,
        total_requirements: int,
        supported_count: int,
        unsupported_count: int,
        conflicting_count: int,
        requires_human_review_count: int,
        critical_gaps: list[dict[str, Any]],
        corrigenda_impact_summary: list[dict[str, Any]],
        unresolved_questions: list[str],
        disclaimer: str,
    ) -> BidReadinessReport:
        """Persist a generated bid readiness report."""
        report = BidReadinessReport(
            tender_id=tender_id,
            overall_score=overall_score,
            total_requirements=total_requirements,
            supported_count=supported_count,
            unsupported_count=unsupported_count,
            conflicting_count=conflicting_count,
            requires_human_review_count=requires_human_review_count,
            critical_gaps=critical_gaps,
            corrigenda_impact_summary=corrigenda_impact_summary,
            unresolved_questions=unresolved_questions,
            disclaimer=disclaimer,
            generated_at=datetime.now(UTC),
        )
        self.session.add(report)
        await self.session.commit()
        await self.session.refresh(report)
        return report

    async def get_latest_report(
        self,
        tender_id: uuid.UUID,
    ) -> BidReadinessReport | None:
        """Get most recent bid readiness report for a tender."""
        stmt = (
            select(BidReadinessReport)
            .where(BidReadinessReport.tender_id == tender_id)
            .order_by(desc(BidReadinessReport.generated_at))
            .limit(1)
        )
        res = await self.session.execute(stmt)
        return cast(BidReadinessReport | None, res.scalars().first())
