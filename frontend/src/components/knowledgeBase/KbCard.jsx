import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Card, { CardHeader, CardBody, CardFooter } from '../common/Card';
import Badge from '../common/Badge';
import Button from '../common/Button';
import {
  Database,
  FileText,
  Layers,
  ChevronRight,
  Trash2,
  Cpu,
  Calendar,
} from 'lucide-react';

export function KbCard({ kb, onDelete }) {
  const navigate = useNavigate();
  const [deleting, setDeleting] = useState(false);

  const getStrategyVariant = (strategy) => {
    switch (strategy?.toLowerCase()) {
      case 'hybrid':
        return 'blue';
      case 'adaptive':
        return 'purple';
      case 'semantic':
        return 'green';
      default:
        return 'gray';
    }
  };

  const handleDelete = async (e) => {
    e.stopPropagation();
    if (!window.confirm(`Are you sure you want to delete "${kb.name}"? This cannot be undone.`)) {
      return;
    }
    setDeleting(true);
    try {
      await onDelete(kb.id);
    } finally {
      setDeleting(false);
    }
  };

  return (
    <Card hover onClick={() => navigate(`/knowledge-bases/${kb.id}`)} className="flex flex-col h-full">
      <CardHeader className="gap-2">
        <div className="flex items-center gap-2.5 truncate">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 flex-shrink-0">
            <Database className="h-4.5 w-4.5" />
          </div>
          <div className="truncate">
            <h4 className="font-semibold text-slate-900 text-sm truncate">{kb.name}</h4>
            <span className="text-[11px] text-slate-400 font-mono">
              {kb.embedding_model?.split('/')?.[1] || kb.embedding_model}
            </span>
          </div>
        </div>
        <Badge variant={getStrategyVariant(kb.rag_strategy)} size="xs">
          {kb.rag_strategy}
        </Badge>
      </CardHeader>

      <CardBody className="flex-1 py-4">
        <p className="text-xs text-slate-600 line-clamp-2 min-h-[32px]">
          {kb.description || 'No description provided.'}
        </p>

        <div className="mt-4 grid grid-cols-2 gap-2 border-t border-slate-100 pt-3">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <FileText className="h-3.5 w-3.5 text-slate-400" />
            <span>{kb.document_count ?? 0} docs</span>
          </div>
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Layers className="h-3.5 w-3.5 text-slate-400" />
            <span>{kb.total_chunks ?? 0} chunks</span>
          </div>
        </div>
      </CardBody>

      <CardFooter className="py-2.5">
        <div className="flex items-center gap-1 text-[11px] text-slate-400">
          <Calendar className="h-3 w-3" />
          <span>{new Date(kb.created_at).toLocaleDateString()}</span>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={handleDelete}
            disabled={deleting}
            className="p-1 text-slate-400 hover:text-rose-600 rounded transition-colors"
            title="Delete Knowledge Base"
          >
            <Trash2 className="h-4 w-4" />
          </button>
          <div className="p-1 text-slate-400 group-hover:text-indigo-600">
            <ChevronRight className="h-4 w-4" />
          </div>
        </div>
      </CardFooter>
    </Card>
  );
}

export default KbCard;

