import apiClient from './client';

export const organizationsApi = {
  async list() {
    return apiClient.get('/organizations');
  },

  async get(orgId) {
    return apiClient.get(`/organizations/${orgId}`);
  },

  async create(data) {
    // data: { name, description }
    return apiClient.post('/organizations', data);
  },

  async update(orgId, data) {
    // data: { name, description }
    return apiClient.patch(`/organizations/${orgId}`, data);
  },

  async listMembers(orgId) {
    return apiClient.get(`/organizations/${orgId}/members`);
  },

  async inviteMember(orgId, data) {
    // data: { email, role }
    return apiClient.post(`/organizations/${orgId}/members`, data);
  },

  async updateMemberRole(orgId, userId, role) {
    return apiClient.patch(`/organizations/${orgId}/members/${userId}`, { role });
  },

  async removeMember(orgId, userId) {
    return apiClient.delete(`/organizations/${orgId}/members/${userId}`);
  },
};

export default organizationsApi;

