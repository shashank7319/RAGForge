import apiClient from './client';

export const documentsApi = {
  /**
   * List documents in a knowledge base with pagination and optional status filter.
   */
  async list(orgId, kbId, params = {}) {
    const query = new URLSearchParams();
    if (params.status) query.append('status', params.status);
    if (params.limit) query.append('limit', params.limit);
    if (params.offset) query.append('offset', params.offset);
    const queryString = query.toString() ? `?${query.toString()}` : '';
    return apiClient.get(`/organizations/${orgId}/knowledge-bases/${kbId}/documents${queryString}`);
  },

  /**
   * Get document metadata and processing details by ID.
   */
  async get(orgId, kbId, docId) {
    return apiClient.get(`/organizations/${orgId}/knowledge-bases/${kbId}/documents/${docId}`);
  },

  /**
   * Upload a document (.pdf, .docx, .txt, .md) for background parsing and vector indexing.
   */
  async upload(orgId, kbId, file, title = '') {
    const formData = new FormData();
    formData.append('file', file);
    if (title && title.trim()) {
      formData.append('title', title.trim());
    }
    return apiClient.postForm(`/organizations/${orgId}/knowledge-bases/${kbId}/documents`, formData);
  },

  /**
   * Delete a document, its database chunks, vector embeddings, and storage file.
   */
  async delete(orgId, kbId, docId) {
    return apiClient.delete(`/organizations/${orgId}/knowledge-bases/${kbId}/documents/${docId}`);
  },

  /**
   * Trigger reprocessing for a document in failed or stale state.
   */
  async reprocess(orgId, kbId, docId) {
    return apiClient.post(`/organizations/${orgId}/knowledge-bases/${kbId}/documents/${docId}/reprocess`, {});
  },
};

export default documentsApi;

