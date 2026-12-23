import apiClient from './client';

export const knowledgeBasesApi = {
  async list(orgId) {
    const res = await apiClient.get(`/organizations/${orgId}/knowledge-bases`);
    return Array.isArray(res) ? res : res?.items || [];
  },

  async get(orgId, kbId) {
    return apiClient.get(`/organizations/${orgId}/knowledge-bases/${kbId}`);
  },

  async create(orgId, data) {
    // data: { name, description, embedding_model, chunk_size, chunk_overlap, rag_strategy }
    return apiClient.post(`/organizations/${orgId}/knowledge-bases`, data);
  },

  async update(orgId, kbId, data) {
    // data: { name, description, rag_strategy }
    return apiClient.patch(`/organizations/${orgId}/knowledge-bases/${kbId}`, data);
  },

  async delete(orgId, kbId) {
    return apiClient.delete(`/organizations/${orgId}/knowledge-bases/${kbId}`);
  },
};

export default knowledgeBasesApi;

