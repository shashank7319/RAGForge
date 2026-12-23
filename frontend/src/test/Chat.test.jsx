import React from 'react';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import chatApi from '../api/chat';
import apiClient from '../api/client';
import ChatInterface from '../components/chat/ChatInterface';

describe('Chat API Client', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('calls correct endpoint when submitting query', async () => {
    const spy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      conversation_id: 'conv-100',
      message: {
        id: 'msg-1',
        role: 'assistant',
        content: 'The warranty period is 48 months [1].',
        citations: [
          {
            source_id: 1,
            document_id: 'doc-1',
            filename: 'avionics.md',
            document_title: 'Avionics RFP',
            page_number: 2,
            section_heading: 'Warranty and Maintenance',
            snippet: 'The vendor shall provide a comprehensive 48-month warranty.',
            score: 0.92,
          },
        ],
        token_count: 85,
        latency_ms: 450,
      },
      has_sufficient_evidence: true,
    });

    const res = await chatApi.query('org-1', 'kb-1', {
      message: 'What is the warranty period?',
      strategy: 'hybrid',
      top_k: 5,
    });

    expect(spy).toHaveBeenCalledWith(
      '/organizations/org-1/knowledge-bases/kb-1/chat',
      expect.objectContaining({
        message: 'What is the warranty period?',
        strategy: 'hybrid',
        top_k: 5,
      })
    );
    expect(res.conversation_id).toBe('conv-100');
    expect(res.message.citations.length).toBe(1);
  });

  it('calls correct endpoint when listing conversations', async () => {
    const spy = vi.spyOn(apiClient, 'get').mockResolvedValue([
      { id: 'conv-1', title: 'Avionics Query', updated_at: new Date().toISOString() },
    ]);

    const res = await chatApi.listConversations('org-1', 'kb-1');
    expect(spy).toHaveBeenCalledWith('/organizations/org-1/knowledge-bases/kb-1/conversations');
    expect(res.length).toBe(1);
    expect(res[0].title).toBe('Avionics Query');
  });

  it('calls correct endpoint when deleting a conversation', async () => {
    const spy = vi.spyOn(apiClient, 'delete').mockResolvedValue({});

    await chatApi.deleteConversation('org-1', 'kb-1', 'conv-1');
    expect(spy).toHaveBeenCalledWith('/organizations/org-1/knowledge-bases/kb-1/conversations/conv-1');
  });
});

describe('ChatInterface Component', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders initial empty state with suggestion pills and inspector', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue([]);

    render(<ChatInterface orgId="org-1" kbId="kb-1" kbName="Defense Procurement" />);

    expect(screen.getByText(/Grounded Assistant/i)).toBeInTheDocument();
    expect(screen.getByText(/Citation Inspector/i)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/Ask a question about indexed documents/i)).toBeInTheDocument();
  });

  it('sends question, renders assistant reply and updates citation inspector on click', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue([]);
    const postSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      conversation_id: 'conv-200',
      message: {
        id: 'msg-1',
        role: 'assistant',
        content: 'Hardware delivery is within 90 calendar days [1].',
        citations: [
          {
            source_id: 1,
            document_id: 'doc-2',
            filename: 'schedule.docx',
            document_title: 'Delivery Schedule',
            page_number: 5,
            section_heading: 'Milestones',
            snippet: 'All hardware must be delivered within 90 calendar days.',
            score: 0.88,
          },
        ],
        token_count: 64,
        latency_ms: 320,
      },
      has_sufficient_evidence: true,
    });

    render(<ChatInterface orgId="org-1" kbId="kb-1" kbName="Defense Procurement" />);

    const input = screen.getByPlaceholderText(/Ask a question about indexed documents/i);
    const sendBtn = screen.getByRole('button', { name: /Send/i });

    fireEvent.change(input, { target: { value: 'What is the hardware delivery schedule?' } });
    fireEvent.click(sendBtn);

    await waitFor(() => {
      expect(screen.getByText(/Hardware delivery is within 90 calendar days/i)).toBeInTheDocument();
    });

    // Verify source card rendered in inspector
    expect(screen.getByText(/Source #1/i)).toBeInTheDocument();
    expect(screen.getByText(/schedule.docx/i)).toBeInTheDocument();
    expect(screen.getByText(/Page 5/i)).toBeInTheDocument();
    expect(screen.getByText(/Milestones/i)).toBeInTheDocument();
  });

  it('displays insufficient evidence alert when knowledge base lacks evidence', async () => {
    vi.spyOn(apiClient, 'get').mockResolvedValue([]);
    vi.spyOn(apiClient, 'post').mockResolvedValue({
      conversation_id: 'conv-300',
      message: {
        id: 'msg-3',
        role: 'assistant',
        content:
          'I do not have sufficient information in the provided documents to answer this question.',
        citations: [],
        token_count: 30,
        latency_ms: 210,
      },
      has_sufficient_evidence: false,
    });

    render(<ChatInterface orgId="org-1" kbId="kb-1" kbName="Empty KB" />);

    const input = screen.getByPlaceholderText(/Ask a question about indexed documents/i);
    const sendBtn = screen.getByRole('button', { name: /Send/i });

    fireEvent.change(input, { target: { value: 'What is the penalty fee?' } });
    fireEvent.click(sendBtn);

    await waitFor(() => {
      expect(
        screen.getByText(/Insufficient verified evidence found in knowledge base/i)
      ).toBeInTheDocument();
    });
  });
});

