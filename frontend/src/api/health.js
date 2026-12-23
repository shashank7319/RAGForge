import apiClient from './client';

export const healthApi = {
  async getHealth() {
    return apiClient.get('/health');
  },

  async getReadiness() {
    return apiClient.get('/health/ready');
  },

  async getDetail() {
    return apiClient.get('/health/detail');
  },
};

export default healthApi;

