import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import apiClient from '../api/client';
import authApi from '../api/auth';
import organizationsApi from '../api/organizations';

const AuthContext = createContext(null);

const ACTIVE_ORG_KEY = 'ragforge_active_org_id';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [organizations, setOrganizations] = useState([]);
  const [activeOrg, setActiveOrgState] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const setActiveOrg = useCallback((org) => {
    if (!org) {
      setActiveOrgState(null);
      localStorage.removeItem(ACTIVE_ORG_KEY);
      return;
    }
    setActiveOrgState(org);
    localStorage.setItem(ACTIVE_ORG_KEY, org.id);
  }, []);

  const loadOrganizations = useCallback(async (preferredOrgId = null) => {
    try {
      const orgs = await organizationsApi.list();
      setOrganizations(orgs);

      if (orgs && orgs.length > 0) {
        const storedOrgId = preferredOrgId || localStorage.getItem(ACTIVE_ORG_KEY);
        const match = orgs.find((o) => o.id === storedOrgId);
        if (match) {
          setActiveOrgState(match);
        } else {
          setActiveOrgState(orgs[0]);
          localStorage.setItem(ACTIVE_ORG_KEY, orgs[0].id);
        }
      } else {
        setActiveOrgState(null);
        localStorage.removeItem(ACTIVE_ORG_KEY);
      }
      return orgs;
    } catch (err) {
      console.error('Failed to load organizations', err);
      return [];
    }
  }, []);

  const initAuth = useCallback(async () => {
    const token = apiClient.getAccessToken();
    if (!token) {
      setLoading(false);
      return;
    }

    try {
      const currentUser = await authApi.getMe();
      setUser(currentUser);
      await loadOrganizations(currentUser.default_organization_id);
    } catch (err) {
      console.error('Session initialization failed:', err);
      apiClient.clearTokens();
      setUser(null);
      setActiveOrgState(null);
    } finally {
      setLoading(false);
    }
  }, [loadOrganizations]);

  useEffect(() => {
    initAuth();

    const handleUnauthorized = () => {
      setUser(null);
      setOrganizations([]);
      setActiveOrgState(null);
    };

    window.addEventListener('ragforge:unauthorized', handleUnauthorized);
    return () => {
      window.removeEventListener('ragforge:unauthorized', handleUnauthorized);
    };
  }, [initAuth]);

  const login = async (email, password) => {
    setError(null);
    try {
      const res = await authApi.login(email, password);
      setUser(res.user);
      await loadOrganizations(res.user?.default_organization_id);
      return res;
    } catch (err) {
      setError(err.message || 'Login failed');
      throw err;
    }
  };

  const register = async (data) => {
    setError(null);
    try {
      const res = await authApi.register(data);
      setUser(res.user);
      await loadOrganizations(res.user?.default_organization_id);
      return res;
    } catch (err) {
      setError(err.message || 'Registration failed');
      throw err;
    }
  };

  const logout = async () => {
    try {
      await authApi.logout();
    } catch (err) {
      console.warn('Logout API error:', err);
    } finally {
      apiClient.clearTokens();
      setUser(null);
      setOrganizations([]);
      setActiveOrgState(null);
      localStorage.removeItem(ACTIVE_ORG_KEY);
    }
  };

  const refreshOrganizations = useCallback(async () => {
    return loadOrganizations(activeOrg?.id);
  }, [loadOrganizations, activeOrg]);

  const value = {
    user,
    organizations,
    activeOrg,
    setActiveOrg,
    refreshOrganizations,
    loading,
    error,
    login,
    register,
    logout,
    isAuthenticated: Boolean(user),
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}

export default AuthContext;

