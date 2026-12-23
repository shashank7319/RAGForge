import React from 'react';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import apiClient from '../api/client';
import { AuthProvider } from '../context/AuthContext';
import { AppRoutes } from '../App';
import LoginPage from '../pages/LoginPage';
import RegisterPage from '../pages/RegisterPage';
import PhaseNotice from '../components/common/PhaseNotice';
import CreateKbModal from '../components/knowledgeBase/CreateKbModal';

describe('RAGForge API Client', () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it('stores and retrieves access and refresh tokens', () => {
    expect(apiClient.getAccessToken()).toBeNull();
    expect(apiClient.getRefreshToken()).toBeNull();

    apiClient.setTokens('mock_access_token_123', 'mock_refresh_token_456');
    expect(apiClient.getAccessToken()).toBe('mock_access_token_123');
    expect(apiClient.getRefreshToken()).toBe('mock_refresh_token_456');

    apiClient.clearTokens();
    expect(apiClient.getAccessToken()).toBeNull();
    expect(apiClient.getRefreshToken()).toBeNull();
  });

  it('correctly parses structured error message from FastAPI format', async () => {
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 400,
      headers: new Headers({ 'content-type': 'application/json' }),
      json: async () => ({
        error: {
          code: 'USER_ALREADY_EXISTS',
          message: 'A user with this email already exists',
        },
      }),
    });

    await expect(apiClient.post('/auth/register', {})).rejects.toThrow(
      'A user with this email already exists'
    );
  });
});

describe('Authentication Pages', () => {
  it('renders login page with form inputs and sign in button', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByRole('heading', { name: /sign in to your account/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument();
  });

  it('renders register page with required fields', () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <RegisterPage />
        </AuthProvider>
      </MemoryRouter>
    );

    expect(screen.getByRole('heading', { name: /create your account/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/full name/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/company \/ workspace name/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /create account/i })).toBeInTheDocument();
  });
});

describe('PhaseNotice Component', () => {
  it('renders planned phase notice with badge and description', () => {
    render(
      <PhaseNotice
        phaseNumber={4}
        phaseTitle="Document Ingestion Pipeline"
        description="Celery worker pipelines and Qdrant vector indexing."
      />
    );

    expect(screen.getByText('Document Ingestion Pipeline')).toBeInTheDocument();
    expect(screen.getByText(/Phase 4 — Planned/i)).toBeInTheDocument();
    expect(screen.getByText(/Celery worker pipelines and Qdrant/i)).toBeInTheDocument();
  });
});

describe('Create Knowledge Base Modal', () => {
  it('renders form inputs and calls onCreated on submit', async () => {
    const handleCreated = vi.fn().mockResolvedValue({});
    const handleClose = vi.fn();

    render(
      <CreateKbModal
        isOpen={true}
        onClose={handleClose}
        onCreated={handleCreated}
        orgId="test-org-123"
      />
    );

    expect(screen.getByText('Create New Knowledge Base')).toBeInTheDocument();

    const nameInput = screen.getByLabelText(/knowledge base name/i);
    fireEvent.change(nameInput, { target: { value: 'Compliance Docs' } });

    const submitBtn = screen.getByRole('button', { name: /create knowledge base/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(handleCreated).toHaveBeenCalledWith(
        expect.objectContaining({
          name: 'Compliance Docs',
          rag_strategy: 'hybrid',
          embedding_model: 'BAAI/bge-small-en-v1.5',
          chunk_size: 512,
          chunk_overlap: 50,
        })
      );
    });
  });
});

describe('Protected Routes', () => {
  it('redirects unauthenticated users to login page when attempting to access /dashboard', async () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /sign in to your account/i })).toBeInTheDocument();
    });
  });
});

