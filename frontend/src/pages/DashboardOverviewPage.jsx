import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import knowledgeBasesApi from '../api/knowledgeBases';
import Card, { CardHeader, CardBody } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import Spinner from '../components/common/Spinner';
import CreateKbModal from '../components/knowledgeBase/CreateKbModal';
import PhaseNotice from '../components/common/PhaseNotice';
import {
  Database,
  FileText,
  Layers,
  ShieldCheck,
  Plus,
  ArrowRight,
  Sparkles,
  Server,
  Key,
  Users,
} from 'lucide-react';

export function DashboardOverviewPage() {
  const { activeOrg, user } = useAuth();
  const navigate = useNavigate();

  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [createModalOpen, setCreateModalOpen] = useState(false);

  const loadKbs = async () => {
    if (!activeOrg?.id) return;
    setLoading(true);
    try {
      const data = await knowledgeBasesApi.list(activeOrg.id);
      const items = Array.isArray(data) ? data : data?.items || [];
      setKnowledgeBases(items);
    } catch (err) {
      console.error('Failed to load KBs for dashboard', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadKbs();
  }, [activeOrg?.id]);

  const handleCreated = async (newKbData) => {
    await knowledgeBasesApi.create(activeOrg.id, newKbData);
    await loadKbs();
  };

  const totalDocs = knowledgeBases.reduce((acc, kb) => acc + (kb.document_count || 0), 0);
  const totalChunks = knowledgeBases.reduce((acc, kb) => acc + (kb.total_chunks || 0), 0);

  return (
    <div className="space-y-8">
      {/* Welcome Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200/80 pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Welcome back, {user?.full_name?.split(' ')?.[0] || 'Engineer'}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Active Workspace:{' '}
            <span className="font-semibold text-slate-800">{activeOrg?.name}</span> •{' '}
            Role: <span className="capitalize text-indigo-600 font-semibold">{activeOrg?.role || 'Member'}</span>
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Button
            variant="secondary"
            icon={Users}
            onClick={() => navigate('/settings')}
          >
            Manage Team
          </Button>
          <Button
            variant="primary"
            icon={Plus}
            onClick={() => setCreateModalOpen(true)}
          >
            New Knowledge Base
          </Button>
        </div>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Knowledge Bases
            </span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <Database className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900">
              {loading ? '-' : knowledgeBases.length}
            </span>
            <Badge variant="blue" size="xs">Live DB</Badge>
          </div>
          <p className="mt-1 text-xs text-slate-500">Tenant-isolated collections</p>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Indexed Documents
            </span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
              <FileText className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900">{totalDocs}</span>
            <Badge variant="gray" size="xs">Phase 4 Ingestion</Badge>
          </div>
          <p className="mt-1 text-xs text-slate-500">PDF, docx, tender files</p>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Vector Chunks
            </span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-purple-50 text-purple-600">
              <Layers className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-900">{totalChunks}</span>
            <Badge variant="purple" size="xs">Qdrant Indexed</Badge>
          </div>
          <p className="mt-1 text-xs text-slate-500">BGE-small embeddings</p>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Security Boundary
            </span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-50 text-amber-600">
              <ShieldCheck className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-base font-bold text-slate-900 truncate">Enforced</span>
            <Badge variant="green" size="xs">Server-Side</Badge>
          </div>
          <p className="mt-1 text-xs text-slate-500">All queries org-scoped</p>
        </Card>
      </div>

      {/* Knowledge Bases Quick Section */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-900">Knowledge Bases</h2>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate('/knowledge-bases')}
            icon={ArrowRight}
          >
            View all ({knowledgeBases.length})
          </Button>
        </div>

        {loading ? (
          <div className="flex h-36 items-center justify-center rounded-xl border border-slate-200 bg-white">
            <Spinner className="text-indigo-600" />
          </div>
        ) : knowledgeBases.length === 0 ? (
          <Card className="p-8 text-center bg-slate-50/50 border-dashed">
            <Database className="mx-auto h-8 w-8 text-slate-400 mb-2" />
            <h3 className="text-sm font-semibold text-slate-900">No knowledge bases yet</h3>
            <p className="mt-1 text-xs text-slate-500 max-w-sm mx-auto">
              Create your first knowledge base to organize documents and configure chunking and retrieval parameters.
            </p>
            <div className="mt-4">
              <Button size="sm" icon={Plus} onClick={() => setCreateModalOpen(true)}>
                Create Knowledge Base
              </Button>
            </div>
          </Card>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {knowledgeBases.slice(0, 3).map((kb) => (
              <Card
                key={kb.id}
                hover
                onClick={() => navigate(`/knowledge-bases/${kb.id}`)}
                className="p-5 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-semibold text-slate-900 text-sm">{kb.name}</span>
                    <Badge variant="blue" size="xs">{kb.rag_strategy}</Badge>
                  </div>
                  <p className="text-xs text-slate-500 line-clamp-2">
                    {kb.description || 'No description.'}
                  </p>
                </div>
                <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
                  <span>{kb.document_count || 0} documents</span>
                  <span className="font-mono text-[11px] text-slate-400">
                    chunk: {kb.chunk_size} / overlap: {kb.chunk_overlap}
                  </span>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Platform Roadmap Notice */}
      <div className="space-y-4">
        <h2 className="text-lg font-bold text-slate-900">Engineering Roadmap & Phase Execution</h2>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <PhaseNotice
            phaseNumber={4}
            phaseTitle="Document Ingestion & Background Processing"
            description="Celery worker pipelines, PyMuPDF / PDF parsing, structure-aware semantic chunking, and Qdrant vector indexing."
          />
          <PhaseNotice
            phaseNumber={5}
            phaseTitle="RAG Engine & Hybrid Retrieval"
            description="Dense BGE embeddings + BM25 keyword search, cross-encoder reranking, and grounded Groq LLM answer generation with citations."
          />
        </div>
      </div>

      {/* Modal */}
      <CreateKbModal
        isOpen={createModalOpen}
        onClose={() => setCreateModalOpen(false)}
        onCreated={handleCreated}
        orgId={activeOrg?.id}
      />
    </div>
  );
}

export default DashboardOverviewPage;

