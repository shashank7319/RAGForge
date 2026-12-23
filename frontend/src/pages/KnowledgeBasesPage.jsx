import React, { useState, useEffect } from 'react';
import { useAuth } from '../context/AuthContext';
import knowledgeBasesApi from '../api/knowledgeBases';
import KbCard from '../components/knowledgeBase/KbCard';
import CreateKbModal from '../components/knowledgeBase/CreateKbModal';
import Button from '../components/common/Button';
import Input from '../components/common/Input';
import EmptyState from '../components/common/EmptyState';
import Spinner from '../components/common/Spinner';
import ErrorAlert from '../components/common/ErrorAlert';
import { Database, Plus, Search, Filter } from 'lucide-react';

export function KnowledgeBasesPage() {
  const { activeOrg } = useAuth();
  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [strategyFilter, setStrategyFilter] = useState('all');
  const [createModalOpen, setCreateModalOpen] = useState(false);

  const loadKbs = async () => {
    if (!activeOrg?.id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await knowledgeBasesApi.list(activeOrg.id);
      const items = Array.isArray(data) ? data : data?.items || [];
      setKnowledgeBases(items);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadKbs();
  }, [activeOrg?.id]);

  const handleCreate = async (newKbData) => {
    await knowledgeBasesApi.create(activeOrg.id, newKbData);
    await loadKbs();
  };

  const handleDelete = async (kbId) => {
    try {
      await knowledgeBasesApi.delete(activeOrg.id, kbId);
      setKnowledgeBases((prev) => prev.filter((k) => k.id !== kbId));
    } catch (err) {
      setError(err);
    }
  };

  const filteredKbs = knowledgeBases.filter((kb) => {
    const matchesSearch =
      kb.name?.toLowerCase().includes(searchQuery.toLowerCase()) ||
      kb.description?.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesStrategy =
      strategyFilter === 'all' ||
      kb.rag_strategy?.toLowerCase() === strategyFilter.toLowerCase();
    return matchesSearch && matchesStrategy;
  });

  return (
    <div className="space-y-6">
      {/* Page Title & Action Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Knowledge Bases
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Create and manage isolated document indexes and retrieval settings for{' '}
            <span className="font-semibold text-slate-700">{activeOrg?.name}</span>.
          </p>
        </div>
        <Button icon={Plus} onClick={() => setCreateModalOpen(true)}>
          New Knowledge Base
        </Button>
      </div>

      {error && <ErrorAlert error={error} onDismiss={() => setError(null)} />}

      {/* Filter and Search Bar */}
      <div className="flex flex-col sm:flex-row items-center gap-3">
        <div className="relative w-full sm:w-80">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
          <input
            type="text"
            placeholder="Search knowledge bases..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-4 py-2 text-sm bg-white rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-100 focus:border-indigo-500"
          />
        </div>

        <div className="flex items-center gap-2 w-full sm:w-auto">
          <Filter className="h-4 w-4 text-slate-400 hidden sm:block" />
          <select
            value={strategyFilter}
            onChange={(e) => setStrategyFilter(e.target.value)}
            className="w-full sm:w-48 py-2 px-3 text-sm bg-white rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-indigo-100 focus:border-indigo-500 text-slate-700"
          >
            <option value="all">All Strategies</option>
            <option value="hybrid">Hybrid</option>
            <option value="adaptive">Adaptive</option>
            <option value="semantic">Semantic</option>
            <option value="bm25">BM25</option>
          </select>
        </div>
      </div>

      {/* Grid or Empty/Loading state */}
      {loading ? (
        <div className="flex h-64 items-center justify-center">
          <Spinner size="lg" className="text-indigo-600" />
        </div>
      ) : filteredKbs.length === 0 ? (
        <EmptyState
          icon={Database}
          title={searchQuery ? 'No matching knowledge bases' : 'No knowledge bases yet'}
          description={
            searchQuery
              ? 'Try adjusting your search terms or filters.'
              : 'Create your first knowledge base to organize documents and configure chunking and retrieval parameters.'
          }
          actionLabel={searchQuery ? 'Clear Search' : 'Create Knowledge Base'}
          actionIcon={searchQuery ? null : Plus}
          onAction={
            searchQuery
              ? () => {
                  setSearchQuery('');
                  setStrategyFilter('all');
                }
              : () => setCreateModalOpen(true)
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredKbs.map((kb) => (
            <KbCard key={kb.id} kb={kb} onDelete={handleDelete} />
          ))}
        </div>
      )}

      {/* Creation Modal */}
      <CreateKbModal
        isOpen={createModalOpen}
        onClose={() => setCreateModalOpen(false)}
        onCreated={handleCreate}
        orgId={activeOrg?.id}
      />
    </div>
  );
}

export default KnowledgeBasesPage;

