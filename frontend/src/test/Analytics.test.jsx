import React from 'react';
import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import evaluationApi from '../api/evaluation';
import knowledgeBasesApi from '../api/knowledgeBases';
import apiClient from '../api/client';
import { AnalyticsPage } from '../pages/AnalyticsPage';

const mockAuthContext = {
  user: { id: 'user-1', email: 'admin@acme.com', full_name: 'Admin User' },
  activeOrg: { id: 'org-test-1', name: 'Acme Aerospace', slug: 'acme' },
  isAuthenticated: true,
};

vi.mock('../context/AuthContext', () => ({
  useAuth: () => mockAuthContext,
}));

describe('Analytics and Evaluation API Client', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('calls correct endpoint when fetching analytics overview', async () => {
    const spy = vi.spyOn(apiClient, 'get').mockResolvedValue({
      total_queries: 128,
      avg_retrieval_latency_ms: 45.2,
      avg_generation_latency_ms: 120.5,
      avg_total_latency_ms: 165.7,
      faithfulness_score: 0.94,
      routing_accuracy: 0.91,
      total_tokens_consumed: 35000,
      strategy_distribution: { hybrid: 60, bm25_exact: 40, semantic: 28 },
      intent_distribution: { exact_match: 40, conceptual: 50, comparison: 38 },
    });

    const res = await evaluationApi.getAnalyticsOverview('org-test-1');
    expect(spy).toHaveBeenCalledWith('/organizations/org-test-1/analytics/overview');
    expect(res.total_queries).toBe(128);
    expect(res.faithfulness_score).toBe(0.94);
  });

  it('calls correct endpoint when listing evaluations', async () => {
    const spy = vi.spyOn(apiClient, 'get').mockResolvedValue({
      items: [
        {
          id: 'run-1',
          run_name: 'Regression Run #1',
          knowledge_base_id: 'kb-1',
          strategy: 'adaptive',
          mean_faithfulness: 0.92,
          total_samples: 12,
          passed_samples: 11,
          failed_samples: 1,
          created_at: new Date().toISOString(),
        },
      ],
      total: 1,
    });

    const res = await evaluationApi.listEvaluations('org-test-1');
    expect(spy).toHaveBeenCalledWith('/organizations/org-test-1/evaluations?limit=50&offset=0');
    expect(res.total).toBe(1);
    expect(res.items[0].run_name).toBe('Regression Run #1');
  });

  it('calls correct endpoint when triggering evaluation run', async () => {
    const spy = vi.spyOn(apiClient, 'post').mockResolvedValue({
      id: 'run-99',
      run_name: 'Benchmark-A',
      mean_faithfulness: 0.95,
    });

    const res = await evaluationApi.triggerEvaluation('org-test-1', 'kb-1', {
      strategy: 'hybrid',
      top_k: 5,
      run_name: 'Benchmark-A',
    });

    expect(spy).toHaveBeenCalledWith(
      '/organizations/org-test-1/knowledge-bases/kb-1/evaluations/run',
      { strategy: 'hybrid', top_k: 5, run_name: 'Benchmark-A' }
    );
    expect(res.id).toBe('run-99');
  });
});

describe('AnalyticsPage Component Rendering', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders telemetry metrics and benchmark runs table from backend API', async () => {
    vi.spyOn(knowledgeBasesApi, 'list').mockResolvedValue([
      { id: 'kb-1', name: 'Engineering Specs' },
    ]);

    vi.spyOn(apiClient, 'get').mockImplementation((url) => {
      if (url.includes('/analytics/overview')) {
        return Promise.resolve({
          total_queries: 250,
          avg_retrieval_latency_ms: 32.4,
          avg_generation_latency_ms: 112.1,
          avg_total_latency_ms: 144.5,
          faithfulness_score: 0.96,
          routing_accuracy: 0.88,
          total_tokens_consumed: 48000,
          strategy_distribution: { adaptive: 150, hybrid: 100 },
          intent_distribution: { conceptual: 120, exact_match: 130 },
        });
      }
      if (url.includes('/evaluations')) {
        return Promise.resolve({
          items: [
            {
              id: 'eval-run-uuid-1',
              name: 'Golden Dataset v1',
              knowledge_base_id: 'kb-1',
              strategy: 'adaptive',
              recall_at_k: 0.95,
              precision_at_k: 0.85,
              mrr: 0.90,
              faithfulness_score: 0.96,
              citation_accuracy_score: 1.0,
              avg_total_latency_ms: 125.0,
              total_queries: 12,
              created_at: new Date().toISOString(),
            },
          ],
          total: 1,
        });
      }
      return Promise.reject(new Error(`Unhandled URL: ${url}`));
    });

    render(<AnalyticsPage />);

    // Header title check
    expect(screen.getByText('Analytics & Evaluation')).toBeInTheDocument();

    // Wait for data load
    await waitFor(() => {
      expect(screen.getByText('Golden Dataset v1')).toBeInTheDocument();
    });

    // Check KPI cards rendered
    expect(screen.getByText('Average Latency')).toBeInTheDocument();
    expect(screen.getByText('Faithfulness')).toBeInTheDocument();
    expect(screen.getByText('Routing Accuracy')).toBeInTheDocument();
    expect(screen.getByText('Total Telemetry')).toBeInTheDocument();
    expect(screen.getByText('250')).toBeInTheDocument();
  });
});
