import React, { useState, useEffect, useRef } from 'react';
import { useAuth } from '../../context/AuthContext';
import healthApi from '../../api/health';
import organizationsApi from '../../api/organizations';
import Modal from '../common/Modal';
import Input from '../common/Input';
import Button from '../common/Button';
import {
  Menu,
  ChevronDown,
  Building2,
  Plus,
  LogOut,
  User,
  Activity,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react';

export function Header({ setMobileOpen }) {
  const { user, organizations, activeOrg, setActiveOrg, refreshOrganizations, logout } = useAuth();
  const [orgDropdownOpen, setOrgDropdownOpen] = useState(false);
  const [userDropdownOpen, setUserDropdownOpen] = useState(false);
  const [createOrgOpen, setCreateOrgOpen] = useState(false);
  const [newOrgName, setNewOrgName] = useState('');
  const [newOrgDesc, setNewOrgDesc] = useState('');
  const [createLoading, setCreateLoading] = useState(false);
  const [createError, setCreateError] = useState('');
  const [healthStatus, setHealthStatus] = useState('checking');

  const orgRef = useRef(null);
  const userRef = useRef(null);

  // Check backend health periodically
  useEffect(() => {
    let isMounted = true;
    const checkHealth = async () => {
      try {
        const res = await healthApi.getHealth();
        if (isMounted) {
          setHealthStatus(res?.status === 'ok' ? 'healthy' : 'degraded');
        }
      } catch (err) {
        if (isMounted) {
          setHealthStatus('offline');
        }
      }
    };

    checkHealth();
    const interval = setInterval(checkHealth, 30000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  // Close dropdowns when clicking outside
  useEffect(() => {
    const handleClickOutside = (e) => {
      if (orgRef.current && !orgRef.current.contains(e.target)) {
        setOrgDropdownOpen(false);
      }
      if (userRef.current && !userRef.current.contains(e.target)) {
        setUserDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleCreateOrg = async (e) => {
    e.preventDefault();
    if (!newOrgName.trim()) return;
    setCreateLoading(true);
    setCreateError('');
    try {
      const created = await organizationsApi.create({
        name: newOrgName.trim(),
        description: newOrgDesc.trim() || undefined,
      });
      await refreshOrganizations();
      setActiveOrg(created);
      setNewOrgName('');
      setNewOrgDesc('');
      setCreateOrgOpen(false);
    } catch (err) {
      setCreateError(err.message || 'Failed to create organization');
    } finally {
      setCreateLoading(false);
    }
  };

  return (
    <>
      <header className="sticky top-0 z-30 flex h-16 w-full items-center justify-between border-b border-slate-200 bg-white/95 px-4 sm:px-6 backdrop-blur-sm">
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 lg:hidden"
            aria-label="Open sidebar"
          >
            <Menu className="h-5 w-5" />
          </button>

          {/* Organization Switcher Dropdown */}
          <div className="relative" ref={orgRef}>
            <button
              type="button"
              onClick={() => setOrgDropdownOpen(!orgDropdownOpen)}
              className="flex items-center gap-2.5 rounded-lg border border-slate-200 bg-slate-50/80 px-3 py-1.5 text-left text-sm font-medium text-slate-800 hover:bg-slate-100 transition-colors"
            >
              <div className="flex h-6 w-6 items-center justify-center rounded bg-indigo-600 text-white">
                <Building2 className="h-3.5 w-3.5" />
              </div>
              <div className="max-w-[140px] sm:max-w-[200px] truncate">
                <span className="block truncate font-semibold leading-tight">
                  {activeOrg ? activeOrg.name : 'Select Organization'}
                </span>
                {activeOrg?.role && (
                  <span className="text-[10px] text-slate-500 uppercase font-bold tracking-wider">
                    {activeOrg.role}
                  </span>
                )}
              </div>
              <ChevronDown className="h-4 w-4 text-slate-400" />
            </button>

            {orgDropdownOpen && (
              <div className="absolute left-0 mt-2 w-72 rounded-xl border border-slate-200 bg-white p-2 shadow-lg z-50">
                <div className="px-2 py-1.5 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                  Your Organizations
                </div>
                <div className="max-h-60 overflow-y-auto space-y-1 py-1">
                  {organizations.map((org) => {
                    const isSelected = activeOrg?.id === org.id;
                    return (
                      <button
                        key={org.id}
                        type="button"
                        onClick={() => {
                          setActiveOrg(org);
                          setOrgDropdownOpen(false);
                        }}
                        className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm text-left transition-colors ${
                          isSelected
                            ? 'bg-indigo-50 text-indigo-700 font-medium'
                            : 'text-slate-700 hover:bg-slate-50'
                        }`}
                      >
                        <div className="truncate mr-2">
                          <div className="truncate font-medium">{org.name}</div>
                          {org.description && (
                            <div className="truncate text-xs text-slate-400">{org.description}</div>
                          )}
                        </div>
                        {isSelected && (
                          <CheckCircle2 className="h-4 w-4 text-indigo-600 flex-shrink-0" />
                        )}
                      </button>
                    );
                  })}
                </div>
                <div className="border-t border-slate-100 pt-2 mt-1">
                  <button
                    type="button"
                    onClick={() => {
                      setOrgDropdownOpen(false);
                      setCreateOrgOpen(true);
                    }}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-indigo-600 font-medium hover:bg-indigo-50 transition-colors"
                  >
                    <Plus className="h-4 w-4" />
                    <span>Create New Organization</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Right side: Backend Health + User Profile Menu */}
        <div className="flex items-center gap-4">
          {/* Health indicator */}
          <div
            title={`FastAPI Backend: ${healthStatus}`}
            className="hidden sm:flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-600"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                healthStatus === 'healthy'
                  ? 'bg-emerald-500'
                  : healthStatus === 'degraded'
                  ? 'bg-amber-500'
                  : 'bg-rose-500'
              }`}
            />
            <span className="font-mono text-[11px] capitalize">Backend {healthStatus}</span>
          </div>

          {/* User menu */}
          <div className="relative" ref={userRef}>
            <button
              type="button"
              onClick={() => setUserDropdownOpen(!userDropdownOpen)}
              className="flex items-center gap-2 rounded-full border border-slate-200 p-1 pr-3 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-slate-800 text-xs font-semibold text-white">
                {user?.full_name ? user.full_name[0].toUpperCase() : 'U'}
              </div>
              <span className="hidden md:inline-block max-w-[120px] truncate">
                {user?.full_name || user?.email || 'User'}
              </span>
              <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
            </button>

            {userDropdownOpen && (
              <div className="absolute right-0 mt-2 w-56 rounded-xl border border-slate-200 bg-white p-2 shadow-lg z-50">
                <div className="border-b border-slate-100 px-3 py-2">
                  <p className="text-sm font-semibold text-slate-900 truncate">
                    {user?.full_name || 'RAGForge User'}
                  </p>
                  <p className="text-xs text-slate-500 truncate">{user?.email}</p>
                </div>
                <div className="py-1">
                  <button
                    type="button"
                    onClick={() => {
                      setUserDropdownOpen(false);
                      logout();
                    }}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-rose-600 hover:bg-rose-50 transition-colors"
                  >
                    <LogOut className="h-4 w-4" />
                    <span>Log Out</span>
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Create Organization Modal */}
      <Modal
        isOpen={createOrgOpen}
        onClose={() => setCreateOrgOpen(false)}
        title="Create New Organization"
      >
        <form onSubmit={handleCreateOrg} className="space-y-4">
          {createError && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs text-rose-700">
              {createError}
            </div>
          )}
          <Input
            label="Organization Name"
            name="name"
            placeholder="e.g. Acme Corp AI"
            required
            value={newOrgName}
            onChange={(e) => setNewOrgName(e.target.value)}
          />
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">
              Description (Optional)
            </label>
            <textarea
              name="description"
              rows={3}
              placeholder="Brief description of this organization..."
              value={newOrgDesc}
              onChange={(e) => setNewOrgDesc(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setCreateOrgOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" loading={createLoading}>
              Create Workspace
            </Button>
          </div>
        </form>
      </Modal>
    </>
  );
}

export default Header;

