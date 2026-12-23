import React, { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import knowledgeBasesApi from '../api/knowledgeBases';
import ChatInterface from '../components/chat/ChatInterface';
import Button from '../components/common/Button';
import Spinner from '../components/common/Spinner';
import { Database, Plus, MessageSquare } from 'lucide-react';

export function ChatPage() {
  const { activeOrg } = useAuth();
  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [selectedKbId, setSelectedKbId] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!activeOrg?.id) return;
    setLoading(true);
    knowledgeBasesApi
      .list(activeOrg.id)
      .then((kbs) => {
        const items = Array.isArray(kbs) ? kbs : kbs?.items || [];
        setKnowledgeBases(items);
        if (items.length > 0) {
          setSelectedKbId(items[0].id);
        }
      })
      .finally(() => {
        setLoading(false);
      });
  }, [activeOrg?.id]);

  const selectedKb = knowledgeBases.find((kb) => kb.id === selectedKbId);

  return (
    <div className="space-y-5">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <MessageSquare className="h-6 w-6 text-indigo-600" />
            <span>Interactive Chat & Retrieval</span>
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Query your company knowledge bases with evidence-grounded AI answers and exact source citations.
          </p>
        </div>

        {/* KB Selector Dropdown */}
        <div className="flex items-center gap-2">
          <Database className="h-4 w-4 text-slate-400" />
          <select
            value={selectedKbId}
            onChange={(e) => setSelectedKbId(e.target.value)}
            disabled={knowledgeBases.length === 0}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100 disabled:bg-slate-100"
          >
            {knowledgeBases.length === 0 ? (
              <option value="">No Knowledge Bases Found</option>
            ) : (
              knowledgeBases.map((kb) => (
                <option key={kb.id} value={kb.id}>
                  {kb.name} ({kb.rag_strategy})
                </option>
              ))
            )}
          </select>
        </div>
      </div>

      {/* Main Content Area */}
      {loading ? (
        <div className="flex h-96 items-center justify-center">
          <Spinner size="lg" className="text-indigo-600" />
        </div>
      ) : knowledgeBases.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 p-12 text-center bg-white shadow-xs">
          <Database className="mx-auto h-12 w-12 text-slate-400" />
          <h3 className="mt-4 text-base font-semibold text-slate-900">No knowledge bases found</h3>
          <p className="mt-1 text-sm text-slate-500 max-w-sm mx-auto">
            You need to create a knowledge base and upload documents before starting a grounded chat session.
          </p>
          <div className="mt-6">
            <Link to="/knowledge-bases">
              <Button icon={Plus}>Create Knowledge Base</Button>
            </Link>
          </div>
        </div>
      ) : (
        <ChatInterface
          orgId={activeOrg?.id}
          kbId={selectedKbId}
          kbName={selectedKb?.name || 'Knowledge Base'}
        />
      )}
    </div>
  );
}

export default ChatPage;
