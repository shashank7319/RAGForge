import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import knowledgeBasesApi from '../api/knowledgeBases';
import Card, { CardHeader, CardBody } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import Spinner from '../components/common/Spinner';
import ErrorAlert from '../components/common/ErrorAlert';
import Input from '../components/common/Input';
import PhaseNotice from '../components/common/PhaseNotice';
import DocumentManager from '../components/documents/DocumentManager';
import ChatInterface from '../components/chat/ChatInterface';
import {
  Database,
  ArrowLeft,
  FileText,
  Layers,
  Cpu,
  Settings,
  MessageSquare,
  Upload,
  Search,
  CheckCircle2,
} from 'lucide-react';

export function KnowledgeBaseDetailPage() {
  const { id: kbId } = useParams();
  const { activeOrg } = useAuth();
  const navigate = useNavigate();

  const [kb, setKb] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');

  // Edit state
  const [editName, setEditName] = useState('');
  const [editDesc, setEditDesc] = useState('');
  const [editStrategy, setEditStrategy] = useState('hybrid');
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  useEffect(() => {
    const loadKb = async () => {
      if (!activeOrg?.id || !kbId) return;
      setLoading(true);
      setError(null);
      try {
        const data = await knowledgeBasesApi.get(activeOrg.id, kbId);
        setKb(data);
        setEditName(data.name);
        setEditDesc(data.description || '');
        setEditStrategy(data.rag_strategy || 'hybrid');
      } catch (err) {
        setError(err);
      } finally {
        setLoading(false);
      }
    };

    loadKb();
  }, [activeOrg?.id, kbId]);

  const handleUpdate = async (e) => {
    e.preventDefault();
    if (!editName.trim()) return;
    setSaving(true);
    setSaveSuccess(false);
    try {
      const updated = await knowledgeBasesApi.update(activeOrg.id, kbId, {
        name: editName.trim(),
        description: editDesc.trim() || undefined,
        rag_strategy: editStrategy,
      });
      setKb(updated);
      setSaveSuccess(true);
      setTimeout(() => setSaveSuccess(false), 3000);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="flex h-96 items-center justify-center">
        <Spinner size="lg" className="text-indigo-600" />
      </div>
    );
  }

  if (error || !kb) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" icon={ArrowLeft} onClick={() => navigate('/knowledge-bases')}>
          Back to Knowledge Bases
        </Button>
        <ErrorAlert error={error || 'Knowledge base not found.'} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Top Navigation & Header */}
      <div>
        <Button
          variant="ghost"
          size="sm"
          icon={ArrowLeft}
          onClick={() => navigate('/knowledge-bases')}
          className="mb-3 text-slate-500 hover:text-slate-800"
        >
          Back to Knowledge Bases
        </Button>

        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-md shadow-indigo-500/20">
              <Database className="h-6 w-6" />
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <h1 className="text-2xl font-bold tracking-tight text-slate-900">
                  {kb.name}
                </h1>
                <Badge variant="blue">{kb.rag_strategy}</Badge>
              </div>
              <p className="text-xs text-slate-500 font-mono mt-0.5">
                ID: {kb.id} • Created {new Date(kb.created_at).toLocaleDateString()}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <Card className="p-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Documents
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {kb.document_count || 0}
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5">Phase 4 Ingestion</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Indexed Chunks
          </div>
          <div className="mt-2 text-2xl font-bold text-slate-900">
            {kb.total_chunks || 0}
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5">Vector Chunks</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Chunk Size / Overlap
          </div>
          <div className="mt-2 text-xl font-bold text-slate-900 font-mono">
            {kb.chunk_size} / {kb.chunk_overlap}
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5">Tokens</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Embedding Model
          </div>
          <div className="mt-2 text-sm font-bold text-slate-900 truncate font-mono">
            {kb.embedding_model?.split('/')?.[1] || kb.embedding_model}
          </div>
          <div className="text-[11px] text-slate-400 mt-0.5">Dense Vectors</div>
        </Card>
      </div>

      {/* Tabs */}
      <div className="border-b border-slate-200">
        <nav className="flex space-x-8">
          {[
            { id: 'overview', name: 'Configuration & Overview', icon: Settings },
            { id: 'documents', name: 'Documents', icon: FileText },
            { id: 'query', name: 'Interactive Query (Phase 5)', icon: MessageSquare },
          ].map((tab) => {
            const Icon = tab.icon;
            const isCurrent = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 border-b-2 py-3 px-1 text-sm font-medium transition-colors ${
                  isCurrent
                    ? 'border-indigo-600 text-indigo-600'
                    : 'border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{tab.name}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Tab 1: Overview & Configuration Form */}
      {activeTab === 'overview' && (
        <Card className="p-6">
          <h3 className="text-base font-semibold text-slate-900 mb-4">
            Knowledge Base Settings
          </h3>
          <form onSubmit={handleUpdate} className="space-y-4 max-w-xl">
            {saveSuccess && (
              <div className="flex items-center gap-2 rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <span>Knowledge base updated successfully!</span>
              </div>
            )}

            <Input
              label="Knowledge Base Name"
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              required
            />

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">
                Description
              </label>
              <textarea
                rows={3}
                value={editDesc}
                onChange={(e) => setEditDesc(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">
                RAG Retrieval Strategy
              </label>
              <select
                value={editStrategy}
                onChange={(e) => setEditStrategy(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              >
                <option value="hybrid">Hybrid (BM25 + Semantic - Default)</option>
                <option value="semantic">Semantic Only (Dense Vectors)</option>
                <option value="bm25">BM25 Only (Exact Keyword)</option>
                <option value="adaptive">Adaptive Routing (Dynamic)</option>
              </select>
            </div>

            <div className="pt-2">
              <Button type="submit" loading={saving}>
                Save Changes
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Tab 2: Documents Ingestion Live Workbench */}
      {activeTab === 'documents' && (
        <DocumentManager
          orgId={activeOrg?.id}
          fixedKbId={kb.id}
          title={`Documents in ${kb.name}`}
        />
      )}

      {/* Tab 3: Interactive RAG Query Workbench */}
      {activeTab === 'query' && (
        <ChatInterface
          orgId={activeOrg?.id}
          kbId={kb.id}
          kbName={kb.name}
        />
      )}
    </div>
  );
}

export default KnowledgeBaseDetailPage;

