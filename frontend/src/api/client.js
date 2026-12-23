/**
 * RAGForge API Client
 * 
 * Reusable HTTP client for communicating with the FastAPI backend.
 * Features:
 * - JWT token persistence in localStorage
 * - Automatic Authorization header injection
 * - Token refresh rotation on 401 responses
 * - Structured error parsing matching FastAPI RAGForgeException schemas
 */

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api/v1';

class ApiClient {
  constructor() {
    this.tokenKey = 'ragforge_access_token';
    this.refreshKey = 'ragforge_refresh_token';
    this.isRefreshing = false;
    this.refreshSubscribers = [];
  }

  getAccessToken() {
    return localStorage.getItem(this.tokenKey);
  }

  getRefreshToken() {
    return localStorage.getItem(this.refreshKey);
  }

  setTokens(accessToken, refreshToken) {
    if (accessToken) {
      localStorage.setItem(this.tokenKey, accessToken);
    }
    if (refreshToken) {
      localStorage.setItem(this.refreshKey, refreshToken);
    }
  }

  clearTokens() {
    localStorage.removeItem(this.tokenKey);
    localStorage.removeItem(this.refreshKey);
  }

  onRefreshed(token) {
    this.refreshSubscribers.forEach((callback) => callback(token));
    this.refreshSubscribers = [];
  }

  addRefreshSubscriber(callback) {
    this.refreshSubscribers.push(callback);
  }

  async refreshToken() {
    const refreshToken = this.getRefreshToken();
    if (!refreshToken) {
      throw new Error('No refresh token available');
    }

    try {
      const response = await fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });

      if (!response.ok) {
        throw new Error('Failed to refresh token');
      }

      const data = await response.json();
      this.setTokens(data.access_token, data.refresh_token);
      return data.access_token;
    } catch (err) {
      this.clearTokens();
      throw err;
    }
  }

  async request(endpoint, options = {}) {
    const url = endpoint.startsWith('http') ? endpoint : `${API_BASE}${endpoint}`;
    const headers = { ...options.headers };
    if (!(options.body instanceof FormData) && !headers['Content-Type']) {
      headers['Content-Type'] = 'application/json';
    }

    const token = this.getAccessToken();
    if (token && !headers.Authorization) {
      headers.Authorization = `Bearer ${token}`;
    }

    let response;
    try {
      response = await fetch(url, { ...options, headers });
    } catch (networkError) {
      const err = new Error(
        'Unable to connect to the backend server. Please verify FastAPI is running.'
      );
      err.code = 'NETWORK_ERROR';
      err.status = 0;
      throw err;
    }

    // Handle 401 Unauthorized with token refresh (except on auth endpoints)
    if (
      response.status === 401 &&
      !endpoint.includes('/auth/login') &&
      !endpoint.includes('/auth/register') &&
      !endpoint.includes('/auth/refresh')
    ) {
      if (!this.isRefreshing) {
        this.isRefreshing = true;
        try {
          const newToken = await this.refreshToken();
          this.isRefreshing = false;
          this.onRefreshed(newToken);

          // Retry original request with new token
          headers.Authorization = `Bearer ${newToken}`;
          response = await fetch(url, { ...options, headers });
        } catch (refreshErr) {
          this.isRefreshing = false;
          this.refreshSubscribers = [];
          // Dispatch custom event so AuthContext can logout cleanly
          window.dispatchEvent(new CustomEvent('ragforge:unauthorized'));
          const err = new Error('Session expired. Please log in again.');
          err.code = 'SESSION_EXPIRED';
          err.status = 401;
          throw err;
        }
      } else {
        // Wait for active refresh to complete, then retry
        const retryWithNewToken = new Promise((resolve) => {
          this.addRefreshSubscriber(async (newToken) => {
            headers.Authorization = `Bearer ${newToken}`;
            const retryRes = await fetch(url, { ...options, headers });
            resolve(retryRes);
          });
        });
        response = await retryWithNewToken;
      }
    }

    // 204 No Content
    if (response.status === 204) {
      return null;
    }

    // Parse JSON or text
    let data;
    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      data = await response.json();
    } else {
      data = await response.text();
    }

    if (!response.ok) {
      const message =
        data?.error?.message ||
        data?.detail?.error?.message ||
        (typeof data?.detail === 'string' ? data.detail : null) ||
        data?.message ||
        `Request failed with status ${response.status}`;
      const code = data?.error?.code || data?.detail?.error?.code || 'API_ERROR';
      const error = new Error(message);
      error.code = code;
      error.status = response.status;
      error.details = data?.error?.details || data?.detail;
      throw error;
    }

    return data;
  }

  get(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: 'GET' });
  }

  post(endpoint, body, options = {}) {
    return this.request(endpoint, {
      ...options,
      method: 'POST',
      body: JSON.stringify(body),
    });
  }

  postForm(endpoint, formData, options = {}) {
    return this.request(endpoint, {
      ...options,
      method: 'POST',
      body: formData,
    });
  }

  patch(endpoint, body, options = {}) {
    return this.request(endpoint, {
      ...options,
      method: 'PATCH',
      body: JSON.stringify(body),
    });
  }

  delete(endpoint, options = {}) {
    return this.request(endpoint, { ...options, method: 'DELETE' });
  }
}

export const apiClient = new ApiClient();
export default apiClient;

