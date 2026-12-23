import React from 'react';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import documentsApi from '../api/documents';
import DocumentManager from '../components/documents/DocumentManager';
import apiClient from '../api/client';

describe('Document API Client', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('calls correct endpoint when listing documents', async () => {
    const spy = vi.spyOn(apiClient, 'get').mockResolvedValue({
      items: [
        {
          id: 'doc-123',
          title: 'Tender RFP',
          filename: 'rfp.pdf',
          file_type: 'pdf',
          file_size_bytes: 1048576,
          status: 'completed',
          chunk_count: 14,
          token_count: 3200,
          created_at: new Date().toISOString(),
        },
      ],
      total: 1,
      limit: 50,
      offset: 0,
    });

    const res = await documentsApi.list('org-1', 'kb-1', { status: 'completed' });
    expect(spy).toHaveBeenCalledWith(
      '/organizations/org-1/knowledge-bases/kb-1/documents?status=completed'
    );
    expect(res.items.length).toBe(1);
    expect(res.items[0].title).toBe('Tender RFP');
  });

  it('calls correct endpoint when uploading documents', async () => {
    const spy = vi.spyOn(apiClient, 'postForm').mockResolvedValue({
      document: { id: 'doc-456', filename: 'contract.md', status: 'pending' },
      message: 'Document uploaded',
    });

    const file = new File(['sample content'], 'contract.md', { type: 'text/markdown' });
    const res = await documentsApi.upload('org-1', 'kb-1', file, 'Contract Agreement');

    expect(spy).toHaveBeenCalled();
    expect(res.document.id).toBe('doc-456');
  });
});

describe('DocumentManager Component', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders document items with status badges and details', async () => {
    vi.spyOn(documentsApi, 'list').mockResolvedValue({
      items: [
        {
          id: 'doc-1',
          title: 'Defense Tender 2026',
          filename: 'tender_defense.pdf',
          file_type: 'pdf',
          file_size_bytes: 2097152,
          status: 'completed',
          chunk_count: 42,
          token_count: 8500,
          created_at: '2026-11-14T10:00:00Z',
        },
        {
          id: 'doc-2',
          title: 'Compliance Checklist',
          filename: 'checklist.docx',
          file_type: 'docx',
          file_size_bytes: 512000,
          status: 'processing',
          chunk_count: 0,
          token_count: 0,
          created_at: '2026-11-14T11:00:00Z',
        },
      ],
      total: 2,
    });

    render(
      <DocumentManager
        orgId="org-abc"
        fixedKbId="kb-xyz"
        title="Procurement Knowledge Base"
      />
    );

    // Verify title
    expect(screen.getByText('Procurement Knowledge Base')).toBeInTheDocument();

    // Verify documents rendered
    await waitFor(() => {
      expect(screen.getByText('Defense Tender 2026')).toBeInTheDocument();
      expect(screen.getByText('Compliance Checklist')).toBeInTheDocument();
      expect(screen.getByText(/Ready \(42 Chunks\)/i)).toBeInTheDocument();
      expect(screen.getByText(/Parsing & Chunking\.\.\./i)).toBeInTheDocument();
    });
  });
});

