import apiClient from './client';

export const authApi = {
  async register(data) {
    // data: { email, password, full_name, organization_name }
    const res = await apiClient.post('/auth/register', data);
    apiClient.setTokens(res.access_token, res.refresh_token);
    return res;
  },

  async login(email, password) {
    const res = await apiClient.post('/auth/login', { email, password });
    apiClient.setTokens(res.access_token, res.refresh_token);
    return res;
  },

  async getMe() {
    return apiClient.get('/auth/me');
  },

  async logout() {
    const refreshToken = apiClient.getRefreshToken();
    try {
      if (refreshToken) {
        await apiClient.post('/auth/logout', { refresh_token: refreshToken });
      }
    } finally {
      apiClient.clearTokens();
    }
  },
};

export default authApi;

