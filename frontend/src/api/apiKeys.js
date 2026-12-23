import apiClient from './client';

export const apiKeysApi = {
  listApiKeys: async (orgId) => {
    const res = await apiClient.get(`/organizations/${orgId}/api-keys`);
    return res.data;
  },

  createApiKey: async (orgId, payload) => {
    const res = await apiClient.post(`/organizations/${orgId}/api-keys`, payload);
    return res.data;
  },

  revokeApiKey: async (orgId, keyId) => {
    const res = await apiClient.delete(`/organizations/${orgId}/api-keys/${keyId}`);
    return res.data;
  },

  rotateApiKey: async (orgId, keyId) => {
    const res = await apiClient.post(`/organizations/${orgId}/api-keys/${keyId}/rotate`);
    return res.data;
  },

  getApiKeyUsage: async (orgId, keyId) => {
    const res = await apiClient.get(`/organizations/${orgId}/api-keys/${keyId}/usage`);
    return res.data;
  },
};

export default apiKeysApi;

