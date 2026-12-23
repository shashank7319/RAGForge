import React, { useState } from 'react';
import Modal from '../common/Modal';
import Input from '../common/Input';
import Button from '../common/Button';
import ErrorAlert from '../common/ErrorAlert';

export function CreateKbModal({ isOpen, onClose, onCreated, orgId }) {
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    embedding_model: 'BAAI/bge-small-en-v1.5',
    rag_strategy: 'hybrid',
    chunk_size: 512,
    chunk_overlap: 50,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleChange = (e) => {
    const { name, value, type } = e.target;
    setFormData((prev) => ({
      ...prev,
      [name]: type === 'number' ? (value === '' ? '' : Number(value)) : value,
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.name.trim()) return;

    setLoading(true);
    setError(null);

    try {
      await onCreated({
        ...formData,
        name: formData.name.trim(),
        description: formData.description.trim() || undefined,
        chunk_size: Number(formData.chunk_size),
        chunk_overlap: Number(formData.chunk_overlap),
      });
      // Reset form
      setFormData({
        name: '',
        description: '',
        embedding_model: 'BAAI/bge-small-en-v1.5',
        rag_strategy: 'hybrid',
        chunk_size: 512,
        chunk_overlap: 50,
      });
      onClose();
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Create New Knowledge Base"
      maxWidth="max-w-xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <ErrorAlert error={error} onDismiss={() => setError(null)} />}

        <Input
          label="Knowledge Base Name"
          name="name"
          placeholder="e.g. Enterprise Contracts & Policies"
          required
          value={formData.name}
          onChange={handleChange}
        />

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-1.5">
            Description
          </label>
          <textarea
            name="description"
            rows={2}
            placeholder="What documents does this knowledge base contain?"
            value={formData.description}
            onChange={handleChange}
            className="w-full rounded-lg border border-slate-300 px-3.5 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">
              RAG Retrieval Strategy
            </label>
            <select
              name="rag_strategy"
              value={formData.rag_strategy}
              onChange={handleChange}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
            >
              <option value="hybrid">Hybrid (BM25 + Semantic - Recommended)</option>
              <option value="semantic">Semantic Only (Dense Vectors)</option>
              <option value="bm25">BM25 Only (Exact Keyword)</option>
              <option value="adaptive">Adaptive Routing (Dynamic Strategy)</option>
            </select>
            <p className="mt-1 text-[11px] text-slate-500">
              Initial engine default uses hybrid search with reciprocal rank fusion.
            </p>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">
              Embedding Model
            </label>
            <select
              name="embedding_model"
              value={formData.embedding_model}
              onChange={handleChange}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100"
            >
              <option value="BAAI/bge-small-en-v1.5">
                BAAI/bge-small-en-v1.5 (Fast, 384-dim)
              </option>
              <option value="BAAI/bge-base-en-v1.5">
                BAAI/bge-base-en-v1.5 (768-dim)
              </option>
            </select>
            <p className="mt-1 text-[11px] text-slate-500">
              Stored in Qdrant collections scoped to your organization.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Input
            label="Chunk Size (Tokens)"
            name="chunk_size"
            type="number"
            min={100}
            max={2000}
            value={formData.chunk_size}
            onChange={handleChange}
            helperText="Default 512 tokens per chunk."
          />
          <Input
            label="Chunk Overlap (Tokens)"
            name="chunk_overlap"
            type="number"
            min={0}
            max={500}
            value={formData.chunk_overlap}
            onChange={handleChange}
            helperText="Default 50 tokens overlap."
          />
        </div>

        <div className="flex justify-end gap-2.5 pt-4 border-t border-slate-100">
          <Button type="button" variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={loading}>
            Create Knowledge Base
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export default CreateKbModal;

