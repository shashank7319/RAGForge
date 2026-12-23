import apiClient from './client';

export const chatApi = {
  /**
   * Ask an evidence-grounded question against documents in a knowledge base.
   *
   * @param {string} orgId - Organization UUID
   * @param {string} kbId - Knowledge base UUID
   * @param {Object} payload - { query, conversation_id?, strategy?, top_k? }
   */
  async query(orgId, kbId, payload) {
    const body = {
      message: payload.message || payload.query,
      conversation_id: payload.conversation_id || payload.conversationId || undefined,
      strategy: payload.strategy || 'hybrid',
      top_k: payload.top_k || payload.topK || 5,
      document_ids: payload.document_ids || payload.documentIds || undefined,
    };
    return apiClient.post(
      `/organizations/${orgId}/knowledge-bases/${kbId}/chat`,
      body
    );
  },

  /**
   * List past conversation sessions for a knowledge base.
   *
   * @param {string} orgId - Organization UUID
   * @param {string} kbId - Knowledge base UUID
   * @param {Object} [params] - Optional pagination: { limit, offset }
   */
  async listConversations(orgId, kbId, params = {}) {
    const query = new URLSearchParams();
    if (params.limit) query.append('limit', params.limit);
    if (params.offset) query.append('offset', params.offset);
    const queryString = query.toString() ? `?${query.toString()}` : '';
    return apiClient.get(
      `/organizations/${orgId}/knowledge-bases/${kbId}/conversations${queryString}`
    );
  },

  /**
   * Fetch full conversation message history with citations.
   *
   * @param {string} orgId - Organization UUID
   * @param {string} kbId - Knowledge base UUID
   * @param {string} conversationId - Conversation UUID
   */
  async getConversation(orgId, kbId, conversationId) {
    return apiClient.get(
      `/organizations/${orgId}/knowledge-bases/${kbId}/conversations/${conversationId}`
    );
  },

  /**
   * Delete a conversation session and all its messages.
   *
   * @param {string} orgId - Organization UUID
   * @param {string} kbId - Knowledge base UUID
   * @param {string} conversationId - Conversation UUID
   */
  async deleteConversation(orgId, kbId, conversationId) {
    return apiClient.delete(
      `/organizations/${orgId}/knowledge-bases/${kbId}/conversations/${conversationId}`
    );
  },
};

export default chatApi;
