import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import apiKeysApi from '../api/apiKeys';
import knowledgeBasesApi from '../api/knowledgeBases';
import Card, { CardHeader, CardBody } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import Modal from '../components/common/Modal';
import Input from '../components/common/Input';
import Spinner from '../components/common/Spinner';
import ErrorAlert from '../components/common/ErrorAlert';
import {
  KeyRound,
  Plus,
  ShieldAlert,
  Copy,
  Clock,
  Check,
  RefreshCw,
  Trash2,
  Code,
  Terminal,
  CheckCircle,
  ExternalLink,
} from 'lucide-react';

export function ApiKeysPage() {
  const { activeOrg } = useAuth();
  const [keys, setKeys] = useState([]);
  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Modals state
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [newKeySecret, setNewKeySecret] = useState(null);
  const [copiedKey, setCopiedKey] = useState(false);

  // Create form state
  const [formName, setFormName] = useState('');
  const [formScopes, setFormScopes] = useState([
    'rag:query',
    'documents:read',
    'documents:write',
    'kb:read',
  ]);
  const [kbRestrictionType, setKbRestrictionType] = useState('all');
  const [selectedKbIds, setSelectedKbIds] = useState([]);
  const [formRpm, setFormRpm] = useState(60);
  const [formExpiresInDays, setFormExpiresInDays] = useState(90);
  const [submitting, setSubmitting] = useState(false);

  // Selected code snippet tab
  const [selectedSnippetTab, setSelectedSnippetTab] = useState('curl');
  const [copiedSnippet, setCopiedSnippet] = useState(false);

  useEffect(() => {
    if (activeOrg?.id) {
      loadData();
    }
  }, [activeOrg?.id]);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [keysRes, kbsRes] = await Promise.all([
        apiKeysApi.listApiKeys(activeOrg.id),
        knowledgeBasesApi.list(activeOrg.id),
      ]);
      setKeys(Array.isArray(keysRes) ? keysRes : []);
      setKnowledgeBases(Array.isArray(kbsRes) ? kbsRes : []);
    } catch (err) {
      setError(err?.response?.data?.error?.message || 'Failed to load API keys.');
    } finally {
      setLoading(false);
    }
  };

  const handleCreateSubmit = async (e) => {
    e.preventDefault();
    if (!formName.trim() || submitting) return;

    setSubmitting(true);
    setError(null);
    try {
      const payload = {
        name: formName.trim(),
        scopes: formScopes,
        allowed_knowledge_base_ids:
          kbRestrictionType === 'specific' ? selectedKbIds : null,
        rate_limit_rpm: Number(formRpm),
        expires_in_days: formExpiresInDays ? Number(formExpiresInDays) : null,
      };

      const res = await apiKeysApi.createApiKey(activeOrg.id, payload);
      setIsCreateModalOpen(false);
      setNewKeySecret({
        raw_key: res.raw_key,
        name: res.name,
        prefix: res.prefix,
      });

      // Reset form
      setFormName('');
      setFormScopes(['rag:query', 'documents:read', 'documents:write', 'kb:read']);
      setKbRestrictionType('all');
      setSelectedKbIds([]);
      setFormRpm(60);
      setFormExpiresInDays(90);

      await loadData();
    } catch (err) {
      setError(err?.response?.data?.error?.message || 'Failed to issue API key.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRevoke = async (keyId, keyName) => {
    if (!window.confirm(`Are you sure you want to revoke API key "${keyName}"? External applications using it will be immediately denied.`)) {
      return;
    }
    try {
      await apiKeysApi.revokeApiKey(activeOrg.id, keyId);
      await loadData();
    } catch (err) {
      setError(err?.response?.data?.error?.message || 'Failed to revoke API key.');
    }
  };

  const handleRotate = async (keyId, keyName) => {
    if (!window.confirm(`Rotate secret for "${keyName}"? The previous key secret will be revoked immediately and replaced with a new one.`)) {
      return;
    }
    try {
      const res = await apiKeysApi.rotateApiKey(activeOrg.id, keyId);
      setNewKeySecret({
        raw_key: res.raw_key,
        name: `${keyName} (Rotated)`,
        prefix: res.prefix,
      });
      await loadData();
    } catch (err) {
      setError(err?.response?.data?.error?.message || 'Failed to rotate API key.');
    }
  };

  const toggleScope = (scope) => {
    setFormScopes((prev) =>
      prev.includes(scope) ? prev.filter((s) => s !== scope) : [...prev, scope]
    );
  };

  const toggleKb = (kbId) => {
    setSelectedKbIds((prev) =>
      prev.includes(kbId) ? prev.filter((id) => id !== kbId) : [...prev, kbId]
    );
  };

  const handleCopyRawKey = () => {
    if (!newKeySecret?.raw_key) return;
    navigator.clipboard.writeText(newKeySecret.raw_key);
    setCopiedKey(true);
    setTimeout(() => setCopiedKey(false), 2000);
  };

  const sampleKbId = knowledgeBases[0]?.id || 'YOUR_KB_UUID';
  const sampleApiHost = window.location.origin;

  const codeSnippets = {
    curl: `curl -X POST "${sampleApiHost}/api/v1/public/knowledge-bases/${sampleKbId}/query" \\
  -H "X-API-Key: YOUR_API_KEY_HERE" \\
  -H "Content-Type: application/json" \\
  -d '{
    "message": "What are our warranty and SLA terms?",
    "strategy": "adaptive",
    "top_k": 5
  }'`,

    python: `import requests

url = "${sampleApiHost}/api/v1/public/knowledge-bases/${sampleKbId}/query"
headers = {
    "X-API-Key": "YOUR_API_KEY_HERE",
    "Content-Type": "application/json"
}
payload = {
    "message": "What are our warranty and SLA terms?",
    "strategy": "adaptive",
    "top_k": 5
}

response = requests.post(url, headers=headers, json=payload)
data = response.json()
print("Answer:", data["answer"])
print("Sources cited:", len(data.get("citations", [])))`,

    javascript: `const response = await fetch(
  "${sampleApiHost}/api/v1/public/knowledge-bases/${sampleKbId}/query",
  {
    method: "POST",
    headers: {
      "X-API-Key": "YOUR_API_KEY_HERE",
      "Content-Type": "application/json"
    },
    body: JSON.stringify({
      message: "What are our warranty and SLA terms?",
      strategy: "adaptive",
      top_k: 5
    })
  }
);

const data = await response.json();
console.log("Answer:", data.answer);`,
  };

  const handleCopySnippet = () => {
    navigator.clipboard.writeText(codeSnippets[selectedSnippetTab]);
    setCopiedSnippet(true);
    setTimeout(() => setCopiedSnippet(false), 2000);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              External Company API Keys
            </h1>
            <Badge variant="green" size="xs">
              Phase 7 Active
            </Badge>
          </div>
          <p className="mt-1 text-sm text-slate-500">
            Secure, scoped programmatic access to knowledge bases and RAG pipelines for{' '}
            <span className="font-semibold text-slate-700">{activeOrg?.name}</span>.
          </p>
        </div>
        <Button icon={Plus} onClick={() => setIsCreateModalOpen(true)}>
          Generate New API Key
        </Button>
      </div>

      {error && <ErrorAlert error={error} onDismiss={() => setError(null)} />}

      {/* Security Best Practices Notice */}
      <Card className="p-4 border-indigo-100 bg-indigo-50/40">
        <div className="flex items-start gap-3">
          <ShieldAlert className="h-5 w-5 text-indigo-600 flex-shrink-0 mt-0.5" />
          <div className="text-xs text-indigo-900 leading-relaxed">
            <span className="font-semibold block mb-0.5">RAGForge Enterprise Key Isolation</span>
            External API keys authenticate third-party apps, chatbots, and backend services into your knowledge bases.
            All keys are cryptographically stored as SHA-256 hashes in PostgreSQL and are never visible in plaintext after generation.
            Tenant boundaries are verified server-side on every request.
          </div>
        </div>
      </Card>

      {/* API Keys Table */}
      <Card>
        <CardHeader className="justify-between">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-slate-500" />
            <h3 className="text-sm font-semibold text-slate-900">Active API Keys</h3>
          </div>
          <Badge variant="gray" size="xs">
            {keys.length} {keys.length === 1 ? 'Key' : 'Keys'}
          </Badge>
        </CardHeader>
        <CardBody className="p-0">
          {loading ? (
            <div className="p-12 flex justify-center">
              <Spinner size="md" className="text-indigo-600" />
            </div>
          ) : keys.length === 0 ? (
            <div className="p-12 text-center text-slate-400 text-sm">
              <KeyRound className="h-8 w-8 mx-auto text-slate-300 mb-2" />
              <p className="font-medium text-slate-600">No API keys created yet.</p>
              <p className="text-xs text-slate-400 mt-1">
                Generate an API key to integrate RAGForge with your external website, CRM, or chatbot.
              </p>
              <div className="mt-4">
                <Button size="sm" icon={Plus} onClick={() => setIsCreateModalOpen(true)}>
                  Create First API Key
                </Button>
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-500 border-b border-slate-200/80 font-medium uppercase tracking-wider">
                  <tr>
                    <th className="px-5 py-3">Name & Prefix</th>
                    <th className="px-5 py-3">Scopes</th>
                    <th className="px-5 py-3">KB Access</th>
                    <th className="px-5 py-3">Rate Limit</th>
                    <th className="px-5 py-3">Requests</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700 font-normal">
                  {keys.map((k) => (
                    <tr key={k.id} className="hover:bg-slate-50/70 transition-colors">
                      <td className="px-5 py-4">
                        <div className="font-semibold text-slate-900">{k.name}</div>
                        <div className="font-mono text-[11px] text-slate-400 mt-0.5 flex items-center gap-1">
                          <span>{k.prefix}...</span>
                        </div>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex flex-wrap gap-1 max-w-[200px]">
                          {k.scopes?.map((s) => (
                            <span
                              key={s}
                              className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-slate-100 text-slate-600"
                            >
                              {s}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="px-5 py-4 text-slate-600">
                        {k.allowed_knowledge_base_ids ? (
                          <span className="font-medium text-amber-700 bg-amber-50 px-2 py-0.5 rounded border border-amber-200/60">
                            {k.allowed_knowledge_base_ids.length} Restricted KB(s)
                          </span>
                        ) : (
                          <span className="text-slate-500">All Organization KBs</span>
                        )}
                      </td>
                      <td className="px-5 py-4 font-mono text-slate-600">
                        {k.rate_limit_rpm} rpm
                      </td>
                      <td className="px-5 py-4">
                        <div className="font-semibold text-slate-800">{k.total_requests}</div>
                        <div className="text-[10px] text-slate-400">
                          {k.last_used_at
                            ? `Used ${new Date(k.last_used_at).toLocaleDateString()}`
                            : 'Never used'}
                        </div>
                      </td>
                      <td className="px-5 py-4">
                        {k.revoked ? (
                          <Badge variant="rose" size="xs">
                            Revoked
                          </Badge>
                        ) : (
                          <Badge variant="green" size="xs">
                            Active
                          </Badge>
                        )}
                      </td>
                      <td className="px-5 py-4 text-right">
                        {!k.revoked && (
                          <div className="flex items-center justify-end gap-1.5">
                            <Button
                              size="xs"
                              variant="outline"
                              icon={RefreshCw}
                              onClick={() => handleRotate(k.id, k.name)}
                              title="Rotate key secret"
                            >
                              Rotate
                            </Button>
                            <Button
                              size="xs"
                              variant="danger"
                              icon={Trash2}
                              onClick={() => handleRevoke(k.id, k.name)}
                              title="Revoke key"
                            >
                              Revoke
                            </Button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>

      {/* Integration Code Examples */}
      <Card>
        <CardHeader className="justify-between">
          <div className="flex items-center gap-2">
            <Terminal className="h-4 w-4 text-slate-500" />
            <h3 className="text-sm font-semibold text-slate-900">External Integration Guide</h3>
          </div>
          <div className="flex items-center gap-1.5">
            {['curl', 'python', 'javascript'].map((lang) => (
              <button
                key={lang}
                onClick={() => setSelectedSnippetTab(lang)}
                className={`px-2.5 py-1 text-xs font-medium rounded-lg transition-colors ${
                  selectedSnippetTab === lang
                    ? 'bg-indigo-600 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {lang.toUpperCase()}
              </button>
            ))}
            <Button
              size="xs"
              variant="outline"
              icon={copiedSnippet ? Check : Copy}
              onClick={handleCopySnippet}
            >
              {copiedSnippet ? 'Copied' : 'Copy'}
            </Button>
          </div>
        </CardHeader>
        <CardBody className="p-0">
          <div className="p-4 bg-slate-900 rounded-b-xl overflow-x-auto text-xs font-mono text-slate-200 leading-relaxed">
            <pre>{codeSnippets[selectedSnippetTab]}</pre>
          </div>
        </CardBody>
      </Card>

      {/* 1. Modal: Issue New API Key */}
      <Modal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        title="Generate External API Key"
        maxWidth="max-w-md"
      >
        <form onSubmit={handleCreateSubmit} className="space-y-4 p-6">
          <Input
            label="Key Name"
            placeholder="e.g. Production Web Chatbot"
            value={formName}
            onChange={(e) => setFormName(e.target.value)}
            required
          />

          {/* Scope checkboxes */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Allowed Permission Scopes
            </label>
            <div className="space-y-2 border border-slate-200 rounded-lg p-3 bg-slate-50/50 text-xs">
              {[
                { scope: 'rag:query', label: 'rag:query (Ask questions & generate answers)' },
                { scope: 'documents:read', label: 'documents:read (List documents & check status)' },
                { scope: 'documents:write', label: 'documents:write (Upload & delete documents)' },
                { scope: 'kb:read', label: 'kb:read (List accessible knowledge bases)' },
              ].map(({ scope, label }) => (
                <label key={scope} className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={formScopes.includes(scope)}
                    onChange={() => toggleScope(scope)}
                    className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  <span className="font-mono text-slate-700 text-[11px]">{label}</span>
                </label>
              ))}
            </div>
          </div>

          {/* KB Restriction */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Knowledge Base Access Restrictions
            </label>
            <div className="space-y-2 text-xs">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="radio"
                  name="kb_scope"
                  value="all"
                  checked={kbRestrictionType === 'all'}
                  onChange={() => setKbRestrictionType('all')}
                  className="text-indigo-600 focus:ring-indigo-500"
                />
                <span>All Knowledge Bases in {activeOrg?.name}</span>
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="radio"
                  name="kb_scope"
                  value="specific"
                  checked={kbRestrictionType === 'specific'}
                  onChange={() => setKbRestrictionType('specific')}
                  className="text-indigo-600 focus:ring-indigo-500"
                />
                <span>Restrict to specific Knowledge Bases only</span>
              </label>

              {kbRestrictionType === 'specific' && (
                <div className="mt-2 pl-4 border-l-2 border-indigo-200 space-y-1.5 max-h-32 overflow-y-auto">
                  {knowledgeBases.map((kb) => (
                    <label key={kb.id} className="flex items-center gap-2 cursor-pointer text-[11px]">
                      <input
                        type="checkbox"
                        checked={selectedKbIds.includes(kb.id)}
                        onChange={() => toggleKb(kb.id)}
                        className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                      />
                      <span className="truncate">{kb.name}</span>
                    </label>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Rate Limit and Expiry */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Rate Limit (RPM)
              </label>
              <input
                type="number"
                min="1"
                max="1000"
                value={formRpm}
                onChange={(e) => setFormRpm(e.target.value)}
                className="w-full text-xs rounded-lg border border-slate-200 px-3 py-2 focus:ring-1 focus:ring-indigo-500"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Expiration
              </label>
              <select
                value={formExpiresInDays}
                onChange={(e) => setFormExpiresInDays(e.target.value ? Number(e.target.value) : '')}
                className="w-full text-xs rounded-lg border border-slate-200 px-3 py-2 focus:ring-1 focus:ring-indigo-500"
              >
                <option value={30}>30 Days</option>
                <option value={90}>90 Days</option>
                <option value={180}>180 Days</option>
                <option value={365}>1 Year</option>
                <option value="">Never Expires</option>
              </select>
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-4 border-t border-slate-100">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setIsCreateModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" size="sm" loading={submitting}>
              Issue API Key
            </Button>
          </div>
        </form>
      </Modal>

      {/* 2. Modal: Secret Key Reveal (One-time only!) */}
      <Modal
        isOpen={Boolean(newKeySecret)}
        onClose={() => setNewKeySecret(null)}
        title="API Key Created"
        maxWidth="max-w-lg"
      >
        <div className="p-6 space-y-4">
          <div className="p-4 bg-amber-50 border border-amber-200 rounded-lg flex items-start gap-3">
            <ShieldAlert className="h-5 w-5 text-amber-600 flex-shrink-0 mt-0.5" />
            <div className="text-xs text-amber-900 leading-relaxed">
              <span className="font-bold block text-amber-950">Save this secret key now</span>
              This secret will <strong>never be shown again</strong>. If you lose this key, you will
              need to rotate it or issue a new one.
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Plaintext API Key
            </label>
            <div className="flex items-center gap-2">
              <input
                type="text"
                readOnly
                value={newKeySecret?.raw_key || ''}
                className="w-full font-mono text-xs bg-slate-50 border border-slate-300 rounded-lg px-3 py-2.5 text-slate-900 select-all"
              />
              <Button
                icon={copiedKey ? Check : Copy}
                size="sm"
                onClick={handleCopyRawKey}
                className="flex-shrink-0"
              >
                {copiedKey ? 'Copied' : 'Copy'}
              </Button>
            </div>
          </div>

          <div className="flex justify-end pt-4 border-t border-slate-100">
            <Button size="sm" onClick={() => setNewKeySecret(null)}>
              I Have Saved My Secret Key
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

export default ApiKeysPage;
