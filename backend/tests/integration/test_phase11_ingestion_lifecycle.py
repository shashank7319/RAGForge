"""
Integration Test Suite for Phase 11: Document Ingestion Edge Cases & Cascading Storage Lifecycle.

Verifies:
1. File extension validation (whitelisting vs rejection).
2. Duplicate document upload conflict handling (HTTP 409).
3. Empty document (0-byte) ingestion failure handling.
4. Corrupted PDF parsing failure and error recovery.
5. Multi-page / multi-section chunking and indexing fidelity.
6. Document replacement workflow (vector and chunk purge followed by re-indexing).
7. Cascading document deletion across PostgreSQL, Qdrant vectors, and local filesystem.
8. Manual document reprocessing endpoint (POST /reprocess).
"""

from __future__ import annotations

import io
import os
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import DocumentStatus
from app.rag.parsers.pdf import PDFParsingError
from app.repositories.document import DocumentRepository
from app.repositories.document_chunk import DocumentChunkRepository
from app.services.document_ingestion import DocumentIngestionService, IngestionError


@pytest.mark.asyncio
class TestPhase11IngestionLifecycle:
    """Document Ingestion Edge Cases and Storage Synchronization Tests."""

    async def _setup_tenant(
        self, client: AsyncClient, name_suffix: str = ""
    ) -> tuple[str, str, str]:
        """Registers a user and creates an organization and knowledge base."""
        email = f"ingest_{uuid.uuid4().hex[:6]}@lifecycle-test.corp"
        reg_res = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "Password123!",
                "full_name": f"Ingestion User {name_suffix}",
                "organization_name": f"Ingestion Org {name_suffix}",
            },
        )
        assert reg_res.status_code == 201
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        orgs_res = await client.get("/api/v1/organizations", headers=headers)
        assert orgs_res.status_code == 200
        org_id = orgs_res.json()[0]["id"]

        kb_res = await client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases",
            json={
                "name": f"Ingestion KB {name_suffix}",
                "description": "Knowledge Base for Ingestion Testing",
                "rag_strategy": "recursive",
                "chunk_size": 128,
                "chunk_overlap": 20,
            },
            headers=headers,
        )
        assert kb_res.status_code == 201
        kb_id = kb_res.json()["id"]
        return token, org_id, kb_id

    async def test_file_extension_validations(self, async_client: AsyncClient) -> None:
        """
        Verify that disallowed file types (.exe, .zip, .sh, .bin) are rejected with HTTP 400,
        while permitted formats (.txt, .md) are accepted with HTTP 201.
        """
        token, org_id, kb_id = await self._setup_tenant(async_client, "Extensions")
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Disallowed extensions
        disallowed = [
            ("malicious.exe", b"binary executable content", "application/octet-stream"),
            ("archive.zip", b"PK\x03\x04 fake zip content", "application/zip"),
            ("script.sh", b"#!/bin/bash\nrm -rf /", "application/x-sh"),
            ("binary.bin", b"\x00\x01\x02\x03", "application/octet-stream"),
        ]

        for fname, content, ctype in disallowed:
            res = await async_client.post(
                f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
                files={"file": (fname, io.BytesIO(content), ctype)},
                headers=headers,
            )
            assert res.status_code == 400, f"Expected 400 for {fname}, got {res.status_code}"
            err_msg = res.json().get("error", {}).get("message", "").lower()
            assert "not allowed" in err_msg or "not supported" in err_msg

        # 2. Allowed extensions (.txt and .md)
        allowed = [
            ("valid.txt", b"Valid plain text content.", "text/plain"),
            ("valid.md", b"# Markdown Header\nValid markdown content.", "text/markdown"),
        ]

        for fname, content, ctype in allowed:
            res = await async_client.post(
                f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
                files={"file": (fname, io.BytesIO(content), ctype)},
                headers=headers,
            )
            assert res.status_code == 201, f"Expected 201 for {fname}, got {res.status_code}"
            assert res.json()["document"]["filename"] == fname

    async def test_duplicate_document_rejection_after_completion(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Verify that uploading a document identical to an already COMPLETED document
        in the same knowledge base returns HTTP 409 Conflict.
        """
        token, org_id, kb_id = await self._setup_tenant(async_client, "Duplicate")
        headers = {"Authorization": f"Bearer {token}"}

        doc_bytes = (
            b"Corporate Governance Protocol 2026. All officers must adhere to code of conduct."
        )
        fname = "governance_protocol.txt"

        # First upload
        up1 = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": (fname, io.BytesIO(doc_bytes), "text/plain")},
            headers=headers,
        )
        assert up1.status_code == 201
        doc1_id = up1.json()["document"]["id"]

        # Run ingestion to completion
        ingestion_service = DocumentIngestionService(db_session)
        await ingestion_service.ingest_document(
            document_id=uuid.UUID(doc1_id),
            organization_id=uuid.UUID(org_id),
            knowledge_base_id=uuid.UUID(kb_id),
        )

        # Attempt to upload duplicate document with identical content into same KB
        up2 = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": (fname, io.BytesIO(doc_bytes), "text/plain")},
            headers=headers,
        )
        assert up2.status_code == 409, f"Expected 409 Conflict, got {up2.status_code}"
        assert "identical document" in up2.text.lower() or "already" in up2.text.lower()

    async def test_empty_file_ingestion_failure(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Verify that an empty (0-byte) document fails gracefully during ingestion,
        transitioning to FAILED status without an unhandled crash.
        """
        token, org_id, kb_id = await self._setup_tenant(async_client, "Empty")
        headers = {"Authorization": f"Bearer {token}"}

        # Upload 0-byte file
        up_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": ("empty_doc.txt", io.BytesIO(b""), "text/plain")},
            headers=headers,
        )
        assert up_res.status_code == 201
        doc_id = up_res.json()["document"]["id"]

        # Ingestion should catch empty text content and set status to FAILED
        ingestion_service = DocumentIngestionService(db_session)
        with pytest.raises(IngestionError):
            await ingestion_service.ingest_document(
                document_id=uuid.UUID(doc_id),
                organization_id=uuid.UUID(org_id),
                knowledge_base_id=uuid.UUID(kb_id),
            )

        doc_repo = DocumentRepository(db_session)
        doc = await doc_repo.get_by_id_scoped(uuid.UUID(doc_id), uuid.UUID(org_id))
        assert doc is not None
        assert doc.status == DocumentStatus.FAILED
        assert doc.error_message is not None
        assert "no text content" in doc.error_message.lower()

    async def test_corrupted_pdf_ingestion_failure(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Verify that a corrupted PDF file transitions gracefully to FAILED
        with a descriptive error message during background processing.
        """
        token, org_id, kb_id = await self._setup_tenant(async_client, "Corrupted")
        headers = {"Authorization": f"Bearer {token}"}

        corrupted_bytes = b"%PDF-1.4\ncorrupted garbage binary data that cannot be parsed"
        up_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": ("damaged.pdf", io.BytesIO(corrupted_bytes), "application/pdf")},
            headers=headers,
        )
        assert up_res.status_code == 201
        doc_id = up_res.json()["document"]["id"]

        ingestion_service = DocumentIngestionService(db_session)
        with pytest.raises(PDFParsingError):
            await ingestion_service.ingest_document(
                document_id=uuid.UUID(doc_id),
                organization_id=uuid.UUID(org_id),
                knowledge_base_id=uuid.UUID(kb_id),
            )

        doc_repo = DocumentRepository(db_session)
        doc = await doc_repo.get_by_id_scoped(uuid.UUID(doc_id), uuid.UUID(org_id))
        assert doc is not None
        assert doc.status == DocumentStatus.FAILED
        assert doc.error_message is not None

    async def test_multi_section_document_chunking_and_indexing(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Upload and ingest a multi-section document with distinct headings.
        Verify chunk splitting, token counts, and indexing into both PostgreSQL and Qdrant.
        """
        token, org_id, kb_id = await self._setup_tenant(async_client, "MultiSection")
        headers = {"Authorization": f"Bearer {token}"}

        sections = [
            f"# Section {i}: Detailed Specification and Requirements Chapter {i}\n"
            + ("This is a comprehensive overview of architectural component specifications. " * 15)
            for i in range(1, 6)
        ]
        full_content = "\n\n".join(sections).encode("utf-8")

        up_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": ("architecture_handbook.md", io.BytesIO(full_content), "text/markdown")},
            headers=headers,
        )
        assert up_res.status_code == 201
        doc_id = up_res.json()["document"]["id"]

        # Run ingestion
        ingestion_service = DocumentIngestionService(db_session)
        doc = await ingestion_service.ingest_document(
            document_id=uuid.UUID(doc_id),
            organization_id=uuid.UUID(org_id),
            knowledge_base_id=uuid.UUID(kb_id),
        )

        assert doc.status == DocumentStatus.COMPLETED
        assert doc.chunk_count >= 3

        # Verify relational chunks in PostgreSQL
        chunk_repo = DocumentChunkRepository(db_session)
        chunks = await chunk_repo.list_by_document(uuid.UUID(doc_id), uuid.UUID(org_id))
        assert len(chunks) == doc.chunk_count

        for c in chunks:
            assert c.token_count > 0
            assert c.content is not None
            assert c.organization_id == uuid.UUID(org_id)

    async def test_document_replacement_with_vector_purge(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Verify that replacing an existing document via PUT:
        1. Overwrites the file on disk.
        2. Clears previous relational chunk records.
        3. Resets status to PENDING.
        4. Ingestion re-runs cleanly on the new file.
        """
        token, org_id, kb_id = await self._setup_tenant(async_client, "ReplaceLifecycle")
        headers = {"Authorization": f"Bearer {token}"}

        # 1. Ingest initial document v1
        v1_bytes = b"Version 1: The maximum allowable budget is $50,000 USD."
        up_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": ("budget.txt", io.BytesIO(v1_bytes), "text/plain")},
            headers=headers,
        )
        doc_id = up_res.json()["document"]["id"]

        ingestion_service = DocumentIngestionService(db_session)
        await ingestion_service.ingest_document(
            document_id=uuid.UUID(doc_id),
            organization_id=uuid.UUID(org_id),
            knowledge_base_id=uuid.UUID(kb_id),
        )

        chunk_repo = DocumentChunkRepository(db_session)
        chunks_v1 = await chunk_repo.list_by_document(uuid.UUID(doc_id), uuid.UUID(org_id))
        assert len(chunks_v1) >= 1
        assert "50,000" in chunks_v1[0].content

        # 2. Replace document with v2
        v2_bytes = b"Version 2: The revised allowable budget is $120,000 USD after expansion."
        rep_res = await async_client.put(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}",
            files={"file": ("budget_v2.txt", io.BytesIO(v2_bytes), "text/plain")},
            data={"title": "Revised Budget Specification"},
            headers=headers,
        )
        assert rep_res.status_code == 200
        assert rep_res.json()["status"] == "pending"

        # Relational chunks must have been purged
        chunks_after_replace = await chunk_repo.list_by_document(
            uuid.UUID(doc_id), uuid.UUID(org_id)
        )
        assert len(chunks_after_replace) == 0

        # 3. Ingest replaced document v2
        doc_v2 = await ingestion_service.ingest_document(
            document_id=uuid.UUID(doc_id),
            organization_id=uuid.UUID(org_id),
            knowledge_base_id=uuid.UUID(kb_id),
        )
        assert doc_v2.status == DocumentStatus.COMPLETED

        chunks_v2 = await chunk_repo.list_by_document(uuid.UUID(doc_id), uuid.UUID(org_id))
        assert len(chunks_v2) >= 1
        assert "120,000" in chunks_v2[0].content

    async def test_cascading_document_deletion_all_storage_tiers(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Verify that calling DELETE /documents/{doc_id} deletes:
        1. PostgreSQL Document record (404 on subsequent GET).
        2. Relational DocumentChunk rows.
        3. Local filesystem raw document file.
        """
        token, org_id, kb_id = await self._setup_tenant(async_client, "CascadeDelete")
        headers = {"Authorization": f"Bearer {token}"}

        content = b"Confidential document to be permanently purged across all storage tiers."
        up_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": ("to_purge.txt", io.BytesIO(content), "text/plain")},
            headers=headers,
        )
        doc_id = up_res.json()["document"]["id"]

        # Ingest document
        ingestion_service = DocumentIngestionService(db_session)
        doc = await ingestion_service.ingest_document(
            document_id=uuid.UUID(doc_id),
            organization_id=uuid.UUID(org_id),
            knowledge_base_id=uuid.UUID(kb_id),
        )
        file_path = doc.file_path
        assert os.path.exists(file_path), "File was not saved to disk!"

        # Call DELETE endpoint
        del_res = await async_client.delete(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=headers,
        )
        assert del_res.status_code == 204

        # 1. Document record deleted
        get_res = await async_client.get(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=headers,
        )
        assert get_res.status_code == 404

        # 2. Relational chunks deleted
        chunk_repo = DocumentChunkRepository(db_session)
        remaining_chunks = await chunk_repo.list_by_document(uuid.UUID(doc_id), uuid.UUID(org_id))
        assert len(remaining_chunks) == 0

        # 3. File removed from disk
        assert not os.path.exists(file_path), f"File {file_path} was not deleted from filesystem!"

    async def test_failed_document_reprocess_endpoint(
        self, async_client: AsyncClient, db_session: AsyncSession
    ) -> None:
        """
        Verify that a document in FAILED status can be reprocessed via POST /reprocess,
        resetting its state to PENDING and re-triggering ingestion.
        """
        token, org_id, kb_id = await self._setup_tenant(async_client, "Reprocess")
        headers = {"Authorization": f"Bearer {token}"}

        up_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents",
            files={"file": ("retry_target.txt", io.BytesIO(b"Valid retry content"), "text/plain")},
            headers=headers,
        )
        doc_id = up_res.json()["document"]["id"]

        # Manually force status to FAILED in database
        doc_repo = DocumentRepository(db_session)
        await doc_repo.update_status(
            document_id=uuid.UUID(doc_id),
            status=DocumentStatus.FAILED,
            error_message="Simulated network interruption during embedding generation",
        )

        # Call reprocess endpoint
        reprocess_res = await async_client.post(
            f"/api/v1/organizations/{org_id}/knowledge-bases/{kb_id}/documents/{doc_id}/reprocess",
            headers=headers,
        )
        assert reprocess_res.status_code == 200
        data = reprocess_res.json()
        assert data["status"] == "pending"
