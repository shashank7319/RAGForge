import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import organizationsApi from '../api/organizations';
import Card, { CardHeader, CardBody } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import Input from '../components/common/Input';
import Modal from '../components/common/Modal';
import Spinner from '../components/common/Spinner';
import ErrorAlert from '../components/common/ErrorAlert';
import {
  Users,
  Building2,
  UserPlus,
  Shield,
  Trash2,
  CheckCircle2,
} from 'lucide-react';

export function OrganizationSettingsPage() {
  const { activeOrg, user, refreshOrganizations } = useAuth();
  const [members, setMembers] = useState([]);
  const [loadingMembers, setLoadingMembers] = useState(true);
  const [memberError, setMemberError] = useState(null);

  // Edit org profile
  const [orgName, setOrgName] = useState(activeOrg?.name || '');
  const [orgDesc, setOrgDesc] = useState(activeOrg?.description || '');
  const [savingOrg, setSavingOrg] = useState(false);
  const [orgSaveSuccess, setOrgSaveSuccess] = useState(false);
  const [orgError, setOrgError] = useState(null);

  // Invite modal
  const [inviteModalOpen, setInviteModalOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState('member');
  const [inviting, setInviting] = useState(false);
  const [inviteError, setInviteError] = useState(null);

  const isOwnerOrAdmin = activeOrg?.role === 'owner' || activeOrg?.role === 'admin';

  useEffect(() => {
    if (activeOrg) {
      setOrgName(activeOrg.name);
      setOrgDesc(activeOrg.description || '');
    }
  }, [activeOrg]);

  const loadMembers = async () => {
    if (!activeOrg?.id) return;
    setLoadingMembers(true);
    setMemberError(null);
    try {
      const data = await organizationsApi.listMembers(activeOrg.id);
      setMembers(data || []);
    } catch (err) {
      setMemberError(err);
    } finally {
      setLoadingMembers(false);
    }
  };

  useEffect(() => {
    loadMembers();
  }, [activeOrg?.id]);

  const handleUpdateOrg = async (e) => {
    e.preventDefault();
    if (!orgName.trim()) return;
    setSavingOrg(true);
    setOrgError(null);
    setOrgSaveSuccess(false);
    try {
      await organizationsApi.update(activeOrg.id, {
        name: orgName.trim(),
        description: orgDesc.trim() || undefined,
      });
      await refreshOrganizations();
      setOrgSaveSuccess(true);
      setTimeout(() => setOrgSaveSuccess(false), 3000);
    } catch (err) {
      setOrgError(err);
    } finally {
      setSavingOrg(false);
    }
  };

  const handleInvite = async (e) => {
    e.preventDefault();
    if (!inviteEmail.trim()) return;
    setInviting(true);
    setInviteError(null);
    try {
      await organizationsApi.inviteMember(activeOrg.id, {
        email: inviteEmail.trim(),
        role: inviteRole,
      });
      await loadMembers();
      setInviteEmail('');
      setInviteModalOpen(false);
    } catch (err) {
      setInviteError(err);
    } finally {
      setInviting(false);
    }
  };

  const handleRoleChange = async (userId, newRole) => {
    try {
      await organizationsApi.updateMemberRole(activeOrg.id, userId, newRole);
      await loadMembers();
    } catch (err) {
      setMemberError(err);
    }
  };

  const handleRemoveMember = async (userId, memberEmail) => {
    if (!window.confirm(`Remove member "${memberEmail}" from ${activeOrg.name}?`)) {
      return;
    }
    try {
      await organizationsApi.removeMember(activeOrg.id, userId);
      setMembers((prev) => prev.filter((m) => m.user_id !== userId));
    } catch (err) {
      setMemberError(err);
    }
  };

  return (
    <div className="space-y-8 max-w-4xl">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Organization Settings & Team
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Manage workspace settings, member permissions, and access roles for{' '}
          <span className="font-semibold text-slate-800">{activeOrg?.name}</span>.
        </p>
      </div>

      {/* Organization Profile */}
      <Card className="p-6">
        <div className="flex items-center gap-2 mb-4">
          <Building2 className="h-5 w-5 text-indigo-600" />
          <h2 className="text-base font-semibold text-slate-900">
            Workspace Profile
          </h2>
        </div>

        {orgError && <ErrorAlert error={orgError} onDismiss={() => setOrgError(null)} className="mb-4" />}
        {orgSaveSuccess && (
          <div className="mb-4 flex items-center gap-2 rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            <span>Workspace profile updated successfully!</span>
          </div>
        )}

        <form onSubmit={handleUpdateOrg} className="space-y-4">
          <Input
            label="Organization Name"
            value={orgName}
            onChange={(e) => setOrgName(e.target.value)}
            disabled={!isOwnerOrAdmin}
            required
          />

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">
              Description
            </label>
            <textarea
              rows={2}
              value={orgDesc}
              onChange={(e) => setOrgDesc(e.target.value)}
              disabled={!isOwnerOrAdmin}
              className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100 disabled:bg-slate-50 disabled:text-slate-500"
            />
          </div>

          <div className="flex items-center justify-between pt-2">
            <span className="text-xs text-slate-500">
              Workspace ID: <code className="font-mono text-slate-700">{activeOrg?.id}</code>
            </span>
            {isOwnerOrAdmin && (
              <Button type="submit" loading={savingOrg}>
                Save Changes
              </Button>
            )}
          </div>
        </form>
      </Card>

      {/* Team Members */}
      <Card>
        <CardHeader className="justify-between">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-indigo-600" />
            <h2 className="text-base font-semibold text-slate-900">
              Team Members ({members.length})
            </h2>
          </div>
          {isOwnerOrAdmin && (
            <Button
              size="sm"
              icon={UserPlus}
              onClick={() => setInviteModalOpen(true)}
            >
              Add Member
            </Button>
          )}
        </CardHeader>

        {memberError && (
          <div className="p-4 border-b border-slate-100">
            <ErrorAlert error={memberError} onDismiss={() => setMemberError(null)} />
          </div>
        )}

        <CardBody className="p-0">
          {loadingMembers ? (
            <div className="flex h-36 items-center justify-center">
              <Spinner className="text-indigo-600" />
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {members.map((member) => {
                const isCurrentUser = member.user_id === user?.id;
                return (
                  <div
                    key={member.user_id}
                    className="flex flex-col sm:flex-row sm:items-center justify-between p-4 gap-3"
                  >
                    <div className="flex items-center gap-3">
                      <div className="flex h-9 w-9 items-center justify-center rounded-full bg-slate-800 text-sm font-semibold text-white">
                        {member.full_name ? member.full_name[0].toUpperCase() : 'U'}
                      </div>
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-slate-900 text-sm">
                            {member.full_name || 'Member'}
                          </span>
                          {isCurrentUser && (
                            <Badge variant="blue" size="xs">You</Badge>
                          )}
                        </div>
                        <span className="text-xs text-slate-500">{member.email}</span>
                      </div>
                    </div>

                    <div className="flex items-center gap-3 self-end sm:self-auto">
                      {isOwnerOrAdmin && !isCurrentUser ? (
                        <select
                          value={member.role}
                          onChange={(e) => handleRoleChange(member.user_id, e.target.value)}
                          className="rounded-lg border border-slate-300 py-1 px-2.5 text-xs font-medium text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
                        >
                          <option value="member">Member</option>
                          <option value="admin">Admin</option>
                          <option value="owner">Owner</option>
                        </select>
                      ) : (
                        <Badge
                          variant={
                            member.role === 'owner'
                              ? 'purple'
                              : member.role === 'admin'
                              ? 'blue'
                              : 'gray'
                          }
                        >
                          {member.role}
                        </Badge>
                      )}

                      {isOwnerOrAdmin && !isCurrentUser && (
                        <button
                          type="button"
                          onClick={() => handleRemoveMember(member.user_id, member.email)}
                          className="p-1 text-slate-400 hover:text-rose-600 rounded transition-colors"
                          title="Remove Member"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </CardBody>
      </Card>

      {/* Invite Member Modal */}
      <Modal
        isOpen={inviteModalOpen}
        onClose={() => setInviteModalOpen(false)}
        title="Add Team Member"
      >
        <form onSubmit={handleInvite} className="space-y-4">
          {inviteError && (
            <ErrorAlert error={inviteError} onDismiss={() => setInviteError(null)} />
          )}

          <Input
            label="User Email Address"
            type="email"
            placeholder="colleague@company.com"
            value={inviteEmail}
            onChange={(e) => setInviteEmail(e.target.value)}
            required
            helperText="The user must already be registered in RAGForge."
          />

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">
              Workspace Role
            </label>
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
            >
              <option value="member">Member (Read & Query Knowledge Bases)</option>
              <option value="admin">Admin (Manage Knowledge Bases & Members)</option>
              <option value="owner">Owner (Full Workspace Control)</option>
            </select>
          </div>

          <div className="flex justify-end gap-2.5 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setInviteModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" loading={inviting}>
              Add to Workspace
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export default OrganizationSettingsPage;

