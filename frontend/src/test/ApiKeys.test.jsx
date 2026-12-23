import React from 'react';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import { BrowserRouter } from 'react-router-dom';
import apiKeysApi from '../api/apiKeys';
import apiClient from '../api/client';
import ApiKeysPage from '../pages/ApiKeysPage';

const mockAuthContext = {
  user: { id: 'user-1', email: 'admin@acme.com', full_name: 'Admin User' },
  activeOrg: { id: 'org-test-1', name: 'Acme Aerospace', slug: 'acme' },
  isAuthenticated: true,
};

vi.mock('../context/AuthContext', () => ({
  useAuth: () => mockAuthContext,
}));

describe('API Keys API Client', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('calls correct endpoint when listing organization API keys', async () => {
    const spy = vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: [
        {
          id: 'key-123',
          name: 'Web Chatbot',
          prefix: 'rf_live_abcd1234',
          scopes: ['rag:query', 'kb:read'],
          allowed_knowledge_base_ids: null,
          rate_limit_rpm: 60,
          total_requests: 42,
          revoked: false,
          created_at: new Date().toISOString(),
        },
      ],
    });

    const res = await apiKeysApi.listApiKeys('org-1');
    expect(spy).toHaveBeenCalledWith('/organizations/org-1/api-keys');
    expect(res.length).toBe(1);
    expect(res[0].name).toBe('Web Chatbot');
    expect(res[0].prefix).toBe('rf_live_abcd1234');
  });

  it('calls correct endpoint when creating an API key', async () => {
    const spy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: {
        id: 'key-456',
        name: 'CRM Key',
        prefix: 'rf_live_efgh5678',
        raw_key: 'rf_live_efgh5678_secretvalue1234567890',
        scopes: ['rag:query'],
        revoked: false,
      },
    });

    const res = await apiKeysApi.createApiKey('org-1', {
      name: 'CRM Key',
      scopes: ['rag:query'],
      rate_limit_rpm: 30,
    });

    expect(spy).toHaveBeenCalledWith('/organizations/org-1/api-keys', {
      name: 'CRM Key',
      scopes: ['rag:query'],
      rate_limit_rpm: 30,
    });
    expect(res.raw_key).toContain('rf_live_');
  });

  it('calls correct endpoint when revoking and rotating an API key', async () => {
    const delSpy = vi.spyOn(apiClient, 'delete').mockResolvedValue({
      data: { id: 'key-123', revoked: true },
    });
    const rotSpy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      data: { id: 'key-123-new', prefix: 'rf_live_new', raw_key: 'rf_live_new_key' },
    });

    await apiKeysApi.revokeApiKey('org-1', 'key-123');
    expect(delSpy).toHaveBeenCalledWith('/organizations/org-1/api-keys/key-123');

    await apiKeysApi.rotateApiKey('org-1', 'key-123');
    expect(rotSpy).toHaveBeenCalledWith('/organizations/org-1/api-keys/key-123/rotate');
  });
});

describe('ApiKeysPage Component', () => {
  it('renders API keys table and integration guide', async () => {
    vi.spyOn(apiClient, 'get').mockImplementation((url) => {
      if (url.includes('/api-keys')) {
        return Promise.resolve({
          data: [
            {
              id: 'key-abc',
              name: 'Production Website Chatbot',
              prefix: 'rf_live_99887766',
              scopes: ['rag:query', 'kb:read'],
              allowed_knowledge_base_ids: null,
              rate_limit_rpm: 60,
              total_requests: 15,
              last_used_at: new Date().toISOString(),
              revoked: false,
              created_at: new Date().toISOString(),
            },
          ],
        });
      }
      if (url.includes('/knowledge-bases')) {
        return Promise.resolve({
          items: [{ id: 'kb-test-1', name: 'Aerospace Specs' }],
        });
      }
      return Promise.resolve({ data: [] });
    });

    render(
      <BrowserRouter>
        <ApiKeysPage />
      </BrowserRouter>
    );

    // Wait for data load
    await waitFor(() => {
      expect(screen.getByText('External Company API Keys')).toBeInTheDocument();
      expect(screen.getByText('Phase 7 Active')).toBeInTheDocument();
      expect(screen.getByText('Production Website Chatbot')).toBeInTheDocument();
      expect(screen.getByText('rf_live_99887766...')).toBeInTheDocument();
      expect(screen.getByText('External Integration Guide')).toBeInTheDocument();
    });
  });
});
