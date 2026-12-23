"""
TenderLens Service Layer

Orchestrates government tender analysis on top of the RAGForge core engine.
Manages tender projects, requirement extraction, corrigenda tracking,
company evidence matching, and preliminary bid-readiness reporting.
Enforces multi-tenant authorization server-side.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError
from app.core.logging import get_logger
from app.rag.engine import RAGEngine, get_engine
from app.repositories.document import DocumentRepository
from app.repositories.document_chunk import DocumentChunkRepository
from app.repositories.knowledge_base import KnowledgeBaseRepository
from app.repositories.tenderlens import TenderLensRepository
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
from app.tenderlens.analyzers.corrigendum_tracker import CorrigendumTracker
from app.tenderlens.analyzers.criteria_extractor import CriteriaExtractor
from app.tenderlens.analyzers.deterministic_evaluator import DeterministicEvaluator
from app.tenderlens.analyzers.gap_analyzer import GapAnalyzer
from app.tenderlens.reports.bid_readiness import BidReadinessReporter

logger = get_logger(__name__)


class TenderLensService:
    """Service orchestrating domain-specific TenderLens workflows."""

    def __init__(self, db: AsyncSession, engine: RAGEngine | None = None):
        self.db = db
        self.repo = TenderLensRepository(db)
        self.kb_repo = KnowledgeBaseRepository(db)
        self.doc_repo = DocumentRepository(db)
        self.chunk_repo = DocumentChunkRepository(db)
        self.engine = engine or get_engine()

    # -----------------------------------------------------------------------
    # Tender Project Lifecycle
    # -----------------------------------------------------------------------

    async def create_tender(
        self,
        organization_id: uuid.UUID,
        request: TenderCreateRequest,
        user_id: uuid.UUID | None = None,
    ) -> TenderResponse:
        """
        Create a new tender project. If no knowledge base is specified,
        automatically provisions a dedicated knowledge base for this tender.
        """
        kb_id = request.knowledge_base_id
        if not kb_id:
            # Auto-provision dedicated KnowledgeBase for this tender
            kb = await self.kb_repo.create(
                organization_id=organization_id,
                name=f"[Tender] {request.reference_number}",
                description=f"Dedicated TenderLens workspace for: {request.title}",
                created_by_user_id=user_id,
            )
            kb_id = kb.id
        else:
            # Verify specified KB belongs to this organization
            existing_kb = await self.kb_repo.get_by_id_scoped(kb_id, organization_id)
            if not existing_kb:
                raise NotFoundError("Knowledge Base", str(kb_id))

        tender = await self.repo.create_tender(
            organization_id=organization_id,
            knowledge_base_id=kb_id,
            title=request.title,
            reference_number=request.reference_number,
            issuing_authority=request.issuing_authority,
            category=request.category,
            tender_document_id=request.tender_document_id,
            submission_deadline=request.submission_deadline,
            estimated_value=request.estimated_value,
            currency=request.currency,
            summary=request.summary,
            metadata_json=request.metadata_json,
            created_by_user_id=user_id,
        )

        logger.info(
            "Created TenderLens project %s for org %s",
            str(tender.id),
            str(organization_id),
        )
        return TenderResponse.model_validate(tender)

    async def get_tender_detail(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> TenderDetailResponse:
        """Get full tender details including requirements, corrigenda, evidence, and report."""
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))

        latest_report = await self.repo.get_latest_report(tender_id)

        req_responses = [TenderRequirementResponse.model_validate(r) for r in tender.requirements]
        corr_responses = [TenderCorrigendumResponse.model_validate(c) for c in tender.corrigenda]
        ev_responses = [TenderEvidenceResponse.model_validate(e) for e in tender.evidence_documents]
        report_resp = (
            BidReadinessReportResponse.model_validate(latest_report) if latest_report else None
        )

        return TenderDetailResponse(
            id=tender.id,
            organization_id=tender.organization_id,
            created_by_user_id=tender.created_by_user_id,
            knowledge_base_id=tender.knowledge_base_id,
            tender_document_id=tender.tender_document_id,
            title=tender.title,
            reference_number=tender.reference_number,
            issuing_authority=tender.issuing_authority,
            category=tender.category,
            submission_deadline=tender.submission_deadline,
            estimated_value=tender.estimated_value,
            currency=tender.currency,
            status=tender.status,
            summary=tender.summary,
            metadata_json=tender.metadata_json,
            created_at=tender.created_at,
            updated_at=tender.updated_at,
            requirements=req_responses,
            corrigenda=corr_responses,
            evidence_documents=ev_responses,
            latest_report=report_resp,
        )

    async def list_tenders(
        self,
        organization_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> TenderListResponse:
        """List tenders for an organization."""
        items, total = await self.repo.list_tenders_scoped(organization_id, limit, offset)
        return TenderListResponse(
            items=[TenderResponse.model_validate(t) for t in items],
            total=total,
        )

    async def delete_tender(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> None:
        """Delete tender project."""
        deleted = await self.repo.delete_tender_scoped(organization_id, tender_id)
        if not deleted:
            raise NotFoundError("Tender", str(tender_id))

    # -----------------------------------------------------------------------
    # Requirement Extraction
    # -----------------------------------------------------------------------

    async def extract_requirements(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> list[TenderRequirementResponse]:
        """
        Extract structured requirements from the tender document chunks.
        Reuses RAGForge document chunks from the attached knowledge base.
        """
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))

        # Fetch chunks for the tender document if doc ID is set
        chunks = []
        if tender.tender_document_id:
            chunks = list(
                await self.chunk_repo.list_by_document(tender.tender_document_id, organization_id)
            )

        all_extracted = []
        if chunks:
            for ch in chunks:
                reqs = CriteriaExtractor.extract_from_chunk(
                    text=ch.content,
                    chunk_metadata={
                        "page_number": ch.page_number,
                        "section": ch.section_heading,
                        "document_id": str(ch.document_id),
                    },
                )
                for req in reqs:
                    all_extracted.append(
                        {
                            "category": req.category,
                            "clause_number": req.clause_number,
                            "title": req.title,
                            "description": req.description,
                            "mandatory": req.mandatory,
                            "required_value": req.required_value,
                            "unit": req.unit,
                            "comparison_operator": req.comparison_operator,
                            "source_page": req.source_page,
                            "source_section": req.source_section,
                            "source_clause_text": req.source_clause_text,
                            "confidence_score": req.confidence_score,
                            "uncertainty_notes": req.uncertainty_notes,
                        }
                    )

        # If no chunks were indexed yet, fallback to metadata text
        if not all_extracted and tender.metadata_json and "tender_text" in tender.metadata_json:
            fallback_reqs = CriteriaExtractor.extract_from_chunk(
                text=tender.metadata_json["tender_text"],
                chunk_metadata={"page_number": 1, "section": "Tender Document"},
            )
            for req in fallback_reqs:
                all_extracted.append(
                    {
                        "category": req.category,
                        "clause_number": req.clause_number,
                        "title": req.title,
                        "description": req.description,
                        "mandatory": req.mandatory,
                        "required_value": req.required_value,
                        "unit": req.unit,
                        "comparison_operator": req.comparison_operator,
                        "source_page": req.source_page,
                        "source_section": req.source_section,
                        "source_clause_text": req.source_clause_text,
                        "confidence_score": req.confidence_score,
                        "uncertainty_notes": req.uncertainty_notes,
                    }
                )

        saved_reqs = await self.repo.add_requirements_batch(tender_id, all_extracted)
        await self.repo.update_tender_status(tender_id, status="extracted")

        logger.info(
            "Extracted %d requirements for tender %s",
            len(saved_reqs),
            str(tender_id),
        )
        return [TenderRequirementResponse.model_validate(r) for r in saved_reqs]

    async def list_requirements(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> list[TenderRequirementResponse]:
        """List extracted requirements for a tender."""
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))
        reqs = await self.repo.list_requirements(tender_id)
        return [TenderRequirementResponse.model_validate(r) for r in reqs]

    # -----------------------------------------------------------------------
    # Corrigenda Tracking
    # -----------------------------------------------------------------------

    async def record_corrigendum(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
        request: TenderCorrigendumCreateRequest,
    ) -> TenderCorrigendumResponse:
        """
        Record a corrigendum and analyze impact against existing extracted requirements.
        """
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))

        baseline_reqs = await self.repo.list_requirements(tender_id)

        # Detect changes against baseline requirements
        changes = CorrigendumTracker.analyze_corrigendum_text(
            corrigendum_text=request.summary_of_changes,
            baseline_requirements=baseline_reqs,
        )

        changes_payload = [
            {
                "clause_number": c.clause_number,
                "requirement_title": c.requirement_title,
                "change_type": c.change_type,
                "old_value": c.old_value,
                "new_value": c.new_value,
                "impact_summary": c.impact_summary,
            }
            for c in changes
        ]

        # Save corrigendum
        corr = await self.repo.add_corrigendum(
            tender_id=tender_id,
            corrigendum_number=request.corrigendum_number,
            summary_of_changes=request.summary_of_changes,
            document_id=request.document_id,
            issue_date=request.issue_date,
            changes_json=changes_payload or request.changes_json,
        )

        # Apply changes to requirement models
        if changes:
            CorrigendumTracker.apply_changes_to_requirements(
                changes=changes,
                requirements=baseline_reqs,
                corrigendum_id=corr.id,
            )
            await self.db.commit()

        logger.info(
            "Recorded tender corrigendum %s for tender %s",
            corr.corrigendum_number,
            str(tender_id),
        )
        return TenderCorrigendumResponse.model_validate(corr)

    async def list_corrigenda(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> list[TenderCorrigendumResponse]:
        """List corrigenda for a tender."""
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))
        corrs = await self.repo.list_corrigenda(tender_id)
        return [TenderCorrigendumResponse.model_validate(c) for c in corrs]

    # -----------------------------------------------------------------------
    # Company Evidence Registration
    # -----------------------------------------------------------------------

    async def register_evidence(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
        request: TenderEvidenceCreateRequest,
    ) -> TenderEvidenceResponse:
        """
        Register a company document as evidence for a tender.
        Automatically parses entities (turnover, experience, certifications) if not provided.
        """
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))

        # Verify document exists in organization
        doc = await self.doc_repo.get_by_id_scoped(request.document_id, organization_id)
        if not doc:
            raise NotFoundError("Document", str(request.document_id))

        entities = request.extracted_entities or {}

        # If entities not manually provided, parse from document chunks
        if not entities:
            doc_chunks = list(
                await self.chunk_repo.list_by_document(request.document_id, organization_id)
            )
            combined_text = " ".join(ch.content for ch in doc_chunks[:5])

            is_fin = (
                request.evidence_type == "financial_statement"
                or "financial" in request.title.lower()
            )
            is_exp = (
                request.evidence_type == "experience_certificate"
                or "experience" in request.title.lower()
            )

            if is_fin:
                val = DeterministicEvaluator.parse_financial_value(combined_text)
                if val:
                    entities["annual_turnover"] = val
            elif is_exp:
                val = DeterministicEvaluator.parse_years_or_count(combined_text)
                if val:
                    entities["years_experience"] = val
            elif "iso" in request.title.lower():
                entities["iso_certified"] = True

        evidence = await self.repo.add_evidence(
            tender_id=tender_id,
            organization_id=organization_id,
            document_id=request.document_id,
            title=request.title,
            evidence_type=request.evidence_type,
            extracted_entities=entities or None,
        )

        return TenderEvidenceResponse.model_validate(evidence)

    async def list_evidence(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> list[TenderEvidenceResponse]:
        """List evidence documents registered for a tender."""
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))
        evs = await self.repo.list_evidence(tender_id)
        return [TenderEvidenceResponse.model_validate(e) for e in evs]

    # -----------------------------------------------------------------------
    # Evidence Evaluation & Matching
    # -----------------------------------------------------------------------

    async def evaluate_evidence(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> list[RequirementMatchResponse]:
        """
        Evaluate uploaded company evidence against all extracted tender requirements.
        Classifies findings into: supported, unsupported, conflicting, requires_human_review.
        """
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))

        requirements = await self.repo.list_requirements(tender_id)
        if not requirements:
            raise ValidationError(
                "No requirements found to evaluate. Run requirement extraction first."
            )

        evidence_list = await self.repo.list_evidence(tender_id)

        match_records: list[dict[str, Any]] = []

        for req in requirements:
            finding = GapAnalyzer.analyze_requirement(
                requirement=req,
                evidence_list=evidence_list,
            )
            match_records.append(
                {
                    "requirement_id": finding.requirement_id,
                    "evidence_id": finding.evidence_id,
                    "status": finding.status,
                    "confidence_score": finding.confidence_score,
                    "match_method": finding.match_method,
                    "matched_text": finding.matched_text,
                    "source_citation": finding.source_citation,
                    "evaluation_reasoning": finding.evaluation_reasoning,
                    "gap_severity": finding.gap_severity,
                    "missing_evidence_description": finding.missing_evidence_description,
                    "human_review_reason": finding.human_review_reason,
                }
            )

        saved_matches = await self.repo.save_matches_batch(tender_id, match_records)

        # Automatically compile and save the bid readiness report
        corrigenda = await self.repo.list_corrigenda(tender_id)
        report_data = BidReadinessReporter.generate_report(
            tender=tender,
            requirements=requirements,
            matches=saved_matches,
            corrigenda=corrigenda,
        )
        await self.repo.save_report(
            tender_id=tender_id,
            overall_score=report_data.overall_score,
            total_requirements=report_data.total_requirements,
            supported_count=report_data.supported_count,
            unsupported_count=report_data.unsupported_count,
            conflicting_count=report_data.conflicting_count,
            requires_human_review_count=report_data.requires_human_review_count,
            critical_gaps=report_data.critical_gaps,
            corrigenda_impact_summary=report_data.corrigenda_impact_summary,
            unresolved_questions=report_data.unresolved_questions,
            disclaimer=report_data.disclaimer,
        )

        await self.repo.update_tender_status(tender_id, status="analyzed")

        logger.info(
            "Evaluated tender evidence for %s, readiness score: %f",
            str(tender_id),
            report_data.overall_score,
        )
        return [RequirementMatchResponse.model_validate(m) for m in saved_matches]

    async def list_matches(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> list[RequirementMatchResponse]:
        """List match results for a tender."""
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))
        matches = await self.repo.list_matches(tender_id)
        return [RequirementMatchResponse.model_validate(m) for m in matches]

    # -----------------------------------------------------------------------
    # Bid Readiness Report Generation
    # -----------------------------------------------------------------------

    async def generate_report(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> BidReadinessReportResponse:
        """
        Synthesize requirement evaluations, corrigenda, and evidence findings
        into an updated bid-readiness report.
        """
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))

        requirements = await self.repo.list_requirements(tender_id)
        matches = await self.repo.list_matches(tender_id)
        corrigenda = await self.repo.list_corrigenda(tender_id)

        report_data = BidReadinessReporter.generate_report(
            tender=tender,
            requirements=requirements,
            matches=matches,
            corrigenda=corrigenda,
        )

        saved_report = await self.repo.save_report(
            tender_id=tender_id,
            overall_score=report_data.overall_score,
            total_requirements=report_data.total_requirements,
            supported_count=report_data.supported_count,
            unsupported_count=report_data.unsupported_count,
            conflicting_count=report_data.conflicting_count,
            requires_human_review_count=report_data.requires_human_review_count,
            critical_gaps=report_data.critical_gaps,
            corrigenda_impact_summary=report_data.corrigenda_impact_summary,
            unresolved_questions=report_data.unresolved_questions,
            disclaimer=report_data.disclaimer,
        )

        return BidReadinessReportResponse.model_validate(saved_report)

    async def get_latest_report(
        self,
        organization_id: uuid.UUID,
        tender_id: uuid.UUID,
    ) -> BidReadinessReportResponse:
        """Get latest bid readiness report for a tender."""
        tender = await self.repo.get_tender_scoped(organization_id, tender_id)
        if not tender:
            raise NotFoundError("Tender", str(tender_id))

        report = await self.repo.get_latest_report(tender_id)
        if not report:
            # Generate on the fly if not already generated
            return await self.generate_report(organization_id, tender_id)

        return BidReadinessReportResponse.model_validate(report)
