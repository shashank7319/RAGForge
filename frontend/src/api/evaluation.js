import apiClient from './client';

export const evaluationApi = {
  getAnalyticsOverview: async (orgId) => {
    return apiClient.get(`/organizations/${orgId}/analytics/overview`);
  },

  listEvaluations: async (orgId, kbId = null, limit = 50, offset = 0) => {
    const params = new URLSearchParams({ limit, offset });
    if (kbId) params.append('kb_id', kbId);
    return apiClient.get(`/organizations/${orgId}/evaluations?${params.toString()}`);
  },

  getEvaluationDetail: async (orgId, runId) => {
    return apiClient.get(`/organizations/${orgId}/evaluations/${runId}`);
  },

  triggerEvaluation: async (orgId, kbId, payload) => {
    return apiClient.post(
      `/organizations/${orgId}/knowledge-bases/${kbId}/evaluations/run`,
      payload
    );
  },
};

export default evaluationApi;

