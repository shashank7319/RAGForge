import React, { useState, useEffect, useCallback, useRef } from 'react';
import documentsApi from '../../api/documents';
import knowledgeBasesApi from '../../api/knowledgeBases';
import Card, { CardHeader, CardBody } from '../common/Card';
import Button from '../common/Button';
import Badge from '../common/Badge';
import Modal from '../common/Modal';
import Input from '../common/Input';
import Spinner from '../common/Spinner';
import ErrorAlert from '../common/ErrorAlert';
import EmptyState from '../common/EmptyState';
import {
  FileText,
  Upload,
  RefreshCw,
  Trash2,
  AlertCircle,
  CheckCircle2,
  Clock,
  Layers,
  FileCode,
  HardDrive,
  Filter,
} from 'lucide-react';

function formatBytes(bytes, decimals = 1) {
  if (!bytes || bytes === 0) return '0 B';
  const k = 1024;
  const dm = decimals < 0 ? 0 : decimals;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(dm))} ${sizes[i]}`;
}

export function DocumentManager({ orgId, fixedKbId = null, title = 'Document Management' }) {
  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [selectedKbId, setSelectedKbId] = useState(fixedKbId || '');
  const [kbLoading, setKbLoading] = useState(!fixedKbId);

  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [statusFilter, setStatusFilter] = useState('');

  // Upload modal state
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);
  const fileInputRef = useRef(null);

  // Delete modal state
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  // Reprocess state
  const [reprocessingId, setReprocessingId] = useState(null);

  // Polling ref
  const pollTimerRef = useRef(null);

  // 1. Load Knowledge Bases if not fixed
  useEffect(() => {
    if (fixedKbId) {
      setSelectedKbId(fixedKbId);
      return;
    }
    const fetchKbs = async () => {
      if (!orgId) return;
      setKbLoading(true);
      try {
        const kbs = await knowledgeBasesApi.list(orgId);
        setKnowledgeBases(kbs || []);
        if (kbs && kbs.length > 0 && !selectedKbId) {
          setSelectedKbId(kbs[0].id);
        }
      } catch (err) {
        setError(err);
      } finally {
        setKbLoading(false);
      }
    };
    fetchKbs();
  }, [orgId, fixedKbId]);

  // 2. Fetch documents for selected KB
  const fetchDocuments = useCallback(
    async (isBackgroundPoll = false) => {
      if (!orgId || !selectedKbId) {
        setDocuments([]);
        return;
      }
      if (!isBackgroundPoll) setLoading(true);
      try {
        const res = await documentsApi.list(orgId, selectedKbId, {
          status: statusFilter || undefined,
          limit: 100,
        });
        const items = res?.items || [];
        setDocuments(items);
        setError(null);
      } catch (err) {
        if (!isBackgroundPoll) setError(err);
      } finally {
        if (!isBackgroundPoll) setLoading(false);
      }
    },
    [orgId, selectedKbId, statusFilter]
  );

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  // 3. Auto-polling when documents are PENDING or PROCESSING
  useEffect(() => {
    const hasActiveTasks = documents.some(
      (d) => d.status === 'pending' || d.status === 'processing'
    );

    if (hasActiveTasks) {
      pollTimerRef.current = setInterval(() => {
        fetchDocuments(true);
      }, 3000);
    } else if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }

    return () => {
      if (pollTimerRef.current) {
        clearInterval(pollTimerRef.current);
      }
    };
  }, [documents, fetchDocuments]);

  // Handle Upload
  const handleFileChange = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      setUploadFile(file);
      if (!uploadTitle) {
        const nameWithoutExt = file.name.replace(/\.[^/.]+$/, '');
        setUploadTitle(nameWithoutExt);
      }
    }
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!uploadFile || !orgId || !selectedKbId) return;

    setUploading(true);
    setUploadError(null);
    try {
      await documentsApi.upload(orgId, selectedKbId, uploadFile, uploadTitle);
      setIsUploadOpen(false);
      setUploadFile(null);
      setUploadTitle('');
      if (fileInputRef.current) fileInputRef.current.value = '';
      fetchDocuments();
    } catch (err) {
      setUploadError(err);
    } finally {
      setUploading(false);
    }
  };

  // Handle Reprocess
  const handleReprocess = async (docId) => {
    if (!orgId || !selectedKbId) return;
    setReprocessingId(docId);
    try {
      await documentsApi.reprocess(orgId, selectedKbId, docId);
      fetchDocuments();
    } catch (err) {
      setError(err);
    } finally {
      setReprocessingId(null);
    }
  };

  // Handle Delete
  const handleDeleteConfirm = async () => {
    if (!deleteTarget || !orgId || !selectedKbId) return;
    setDeleting(true);
    try {
      await documentsApi.delete(orgId, selectedKbId, deleteTarget.id);
      setDeleteTarget(null);
      fetchDocuments();
    } catch (err) {
      setError(err);
    } finally {
      setDeleting(false);
    }
  };

  const getStatusBadge = (doc) => {
    switch (doc.status) {
      case 'completed':
        return (
          <Badge variant="green" size="sm" className="inline-flex items-center gap-1">
            <CheckCircle2 className="h-3.5 w-3.5" />
            <span>Ready ({doc.chunk_count} Chunks)</span>
          </Badge>
        );
      case 'processing':
        return (
          <Badge variant="blue" size="sm" className="inline-flex items-center gap-1 animate-pulse">
            <Spinner size="xs" />
            <span>Parsing & Chunking...</span>
          </Badge>
        );
      case 'pending':
        return (
          <Badge variant="yellow" size="sm" className="inline-flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" />
            <span>Queued</span>
          </Badge>
        );
      case 'failed':
        return (
          <div className="group relative inline-block">
            <Badge variant="red" size="sm" className="inline-flex items-center gap-1 cursor-help">
              <AlertCircle className="h-3.5 w-3.5" />
              <span>Failed</span>
            </Badge>
            {doc.error_message && (
              <div className="absolute left-0 top-full mt-1 hidden w-64 rounded bg-slate-900 px-2 py-1 text-xs text-white shadow-lg group-hover:block z-10">
                {doc.error_message}
              </div>
            )}
          </div>
        );
      default:
        return <Badge variant="gray" size="sm">{doc.status}</Badge>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Controls: KB Selector & Upload Button */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        {!fixedKbId && (
          <div className="flex items-center gap-3">
            <label className="text-sm font-medium text-slate-700 whitespace-nowrap">
              Knowledge Base:
            </label>
            {kbLoading ? (
              <Spinner size="sm" />
            ) : (
              <select
                value={selectedKbId}
                onChange={(e) => setSelectedKbId(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              >
                {knowledgeBases.map((kb) => (
                  <option key={kb.id} value={kb.id}>
                    {kb.name} ({kb.rag_strategy})
                  </option>
                ))}
              </select>
            )}
          </div>
        )}

        <div className="flex items-center gap-3 ml-auto">
          {/* Status Filter */}
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <Filter className="h-3.5 w-3.5" />
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-md border border-slate-200 px-2 py-1 text-xs text-slate-700 focus:outline-none"
            >
              <option value="">All Statuses</option>
              <option value="completed">Completed</option>
              <option value="processing">Processing</option>
              <option value="pending">Pending</option>
              <option value="failed">Failed</option>
            </select>
          </div>

          <Button
            variant="ghost"
            size="sm"
            icon={RefreshCw}
            onClick={() => fetchDocuments()}
            loading={loading}
          >
            Refresh
          </Button>

          <Button
            variant="primary"
            size="sm"
            icon={Upload}
            onClick={() => setIsUploadOpen(true)}
            disabled={!selectedKbId}
          >
            Upload Document
          </Button>
        </div>
      </div>

      {error && <ErrorAlert error={error} />}

      {/* Documents Table */}
      <Card>
        <CardHeader className="justify-between">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-slate-500" />
            <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
          </div>
          <Badge variant="gray" size="xs">
            {documents.length} {documents.length === 1 ? 'Document' : 'Documents'}
          </Badge>
        </CardHeader>
        <CardBody className="p-0">
          {loading && documents.length === 0 ? (
            <div className="flex h-48 items-center justify-center">
              <Spinner size="md" className="text-indigo-600" />
            </div>
          ) : documents.length === 0 ? (
            <EmptyState
              icon={HardDrive}
              title="No documents uploaded"
              description="Upload tender specifications, contracts, policies, or technical guides (.pdf, .docx, .txt, .md) to index them into this knowledge base."
              actionLabel="Upload First Document"
              onAction={() => setIsUploadOpen(true)}
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs text-slate-600">
                <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th scope="col" className="px-6 py-3">Document Title / File</th>
                    <th scope="col" className="px-4 py-3">Type / Size</th>
                    <th scope="col" className="px-4 py-3">Status</th>
                    <th scope="col" className="px-4 py-3">Chunks / Tokens</th>
                    <th scope="col" className="px-4 py-3">Uploaded</th>
                    <th scope="col" className="px-6 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {documents.map((doc) => (
                    <tr key={doc.id} className="hover:bg-slate-50/75 transition-colors">
                      <td className="px-6 py-3.5">
                        <div className="flex items-center gap-2.5">
                          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 font-semibold text-xs uppercase">
                            {doc.file_type || 'TXT'}
                          </div>
                          <div>
                            <div className="font-medium text-slate-900 line-clamp-1">
                              {doc.title || doc.filename}
                            </div>
                            <div className="text-[11px] text-slate-400 font-mono">
                              {doc.filename}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <span className="uppercase font-semibold text-slate-700">
                          {doc.file_type}
                        </span>
                        <div className="text-[11px] text-slate-400">
                          {formatBytes(doc.file_size_bytes)}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        {getStatusBadge(doc)}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <div className="font-medium text-slate-800">
                          {doc.chunk_count > 0 ? `${doc.chunk_count} chunks` : '—'}
                        </div>
                        <div className="text-[11px] text-slate-400">
                          {doc.token_count > 0 ? `${doc.token_count.toLocaleString()} tokens` : ''}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap text-slate-500 text-[11px]">
                        {new Date(doc.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-6 py-3.5 whitespace-nowrap text-right">
                        <div className="flex items-center justify-end gap-1.5">
                          {doc.status === 'failed' && (
                            <Button
                              variant="ghost"
                              size="xs"
                              icon={RefreshCw}
                              loading={reprocessingId === doc.id}
                              onClick={() => handleReprocess(doc.id)}
                              title="Reprocess failed document"
                              className="text-amber-600 hover:text-amber-800"
                            >
                              Retry
                            </Button>
                          )}
                          <Button
                            variant="ghost"
                            size="xs"
                            icon={Trash2}
                            onClick={() => setDeleteTarget(doc)}
                            title="Delete document"
                            className="text-slate-400 hover:text-red-600"
                          />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>

      {/* Upload Modal */}
      <Modal
        isOpen={isUploadOpen}
        onClose={() => !uploading && setIsUploadOpen(false)}
        title="Upload Document to Knowledge Base"
      >
        <form onSubmit={handleUploadSubmit} className="space-y-4">
          {uploadError && <ErrorAlert error={uploadError} />}

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">
              Select Document File
            </label>
            <div className="border-2 border-dashed border-slate-300 rounded-lg p-6 text-center hover:border-indigo-400 transition-colors">
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt,.md"
                onChange={handleFileChange}
                required
                className="hidden"
                id="file-upload-input"
              />
              <label htmlFor="file-upload-input" className="cursor-pointer">
                <Upload className="mx-auto h-8 w-8 text-slate-400 mb-2" />
                <div className="text-sm font-medium text-indigo-600 hover:text-indigo-700">
                  {uploadFile ? uploadFile.name : 'Click to select file'}
                </div>
                <p className="text-xs text-slate-400 mt-1">
                  Supported formats: PDF, DOCX, TXT, Markdown (Max 50MB)
                </p>
                {uploadFile && (
                  <p className="text-xs font-semibold text-slate-600 mt-2">
                    Size: {formatBytes(uploadFile.size)}
                  </p>
                )}
              </label>
            </div>
          </div>

          <Input
            label="Document Title (Optional)"
            placeholder="e.g. Tender Specifications 2026"
            value={uploadTitle}
            onChange={(e) => setUploadTitle(e.target.value)}
          />

          <div className="rounded-lg bg-indigo-50/50 border border-indigo-100 p-3 text-xs text-indigo-800">
            Uploaded files are asynchronously parsed, chunked with structure awareness, encoded with BGE-small embeddings, and indexed into Qdrant.
          </div>

          <div className="flex justify-end gap-3 pt-2 border-t border-slate-100">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setIsUploadOpen(false)}
              disabled={uploading}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              loading={uploading}
              disabled={!uploadFile}
            >
              Upload & Ingest
            </Button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={!!deleteTarget}
        onClose={() => !deleting && setDeleteTarget(null)}
        title="Delete Document"
      >
        <div className="space-y-4">
          <p className="text-sm text-slate-600">
            Are you sure you want to permanently delete{' '}
            <strong className="text-slate-900">{deleteTarget?.title || deleteTarget?.filename}</strong>?
          </p>
          <p className="text-xs text-slate-500">
            This will permanently remove the original file, its {deleteTarget?.chunk_count || 0} chunk records from PostgreSQL, and its vector embeddings from Qdrant. This action cannot be undone.
          </p>
          <div className="flex justify-end gap-3 pt-2 border-t border-slate-100">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setDeleteTarget(null)}
              disabled={deleting}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="danger"
              loading={deleting}
              onClick={handleDeleteConfirm}
            >
              Confirm Delete
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

export default DocumentManager;

