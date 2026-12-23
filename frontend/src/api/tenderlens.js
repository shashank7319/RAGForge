import apiClient from './client';

export const tenderlensApi = {
  listTenders: async (orgId, limit = 50, offset = 0) => {
    return apiClient.get(`/organizations/${orgId}/tenders?limit=${limit}&offset=${offset}`);
  },

  getTender: async (orgId, tenderId) => {
    return apiClient.get(`/organizations/${orgId}/tenders/${tenderId}`);
  },

  createTender: async (orgId, data) => {
    return apiClient.post(`/organizations/${orgId}/tenders`, data);
  },

  deleteTender: async (orgId, tenderId) => {
    return apiClient.delete(`/organizations/${orgId}/tenders/${tenderId}`);
  },

  extractRequirements: async (orgId, tenderId) => {
    return apiClient.post(`/organizations/${orgId}/tenders/${tenderId}/extract-requirements`);
  },

  listRequirements: async (orgId, tenderId) => {
    return apiClient.get(`/organizations/${orgId}/tenders/${tenderId}/requirements`);
  },

  recordCorrigendum: async (orgId, tenderId, data) => {
    return apiClient.post(`/organizations/${orgId}/tenders/${tenderId}/corrigenda`, data);
  },

  listCorrigenda: async (orgId, tenderId) => {
    return apiClient.get(`/organizations/${orgId}/tenders/${tenderId}/corrigenda`);
  },

  registerEvidence: async (orgId, tenderId, data) => {
    return apiClient.post(`/organizations/${orgId}/tenders/${tenderId}/evidence`, data);
  },

  listEvidence: async (orgId, tenderId) => {
    return apiClient.get(`/organizations/${orgId}/tenders/${tenderId}/evidence`);
  },

  evaluateEvidence: async (orgId, tenderId) => {
    return apiClient.post(`/organizations/${orgId}/tenders/${tenderId}/evaluate`);
  },

  listMatches: async (orgId, tenderId) => {
    return apiClient.get(`/organizations/${orgId}/tenders/${tenderId}/matches`);
  },

  generateReport: async (orgId, tenderId) => {
    return apiClient.post(`/organizations/${orgId}/tenders/${tenderId}/report`);
  },

  getLatestReport: async (orgId, tenderId) => {
    return apiClient.get(`/organizations/${orgId}/tenders/${tenderId}/report`);
  },
};

export default tenderlensApi;

