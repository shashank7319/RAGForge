import React from 'react';
import { useAuth } from '../context/AuthContext';
import DocumentManager from '../components/documents/DocumentManager';

export function DocumentsPage() {
  const { activeOrg } = useAuth();

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Document Management
        </h1>
        <p className="mt-1 text-sm text-slate-500">
          Upload, parse, and inspect ingested documents across knowledge bases in{' '}
          <span className="font-semibold text-slate-700">{activeOrg?.name}</span>.
        </p>
      </div>

      {/* Live Document Workbench */}
      <DocumentManager
        orgId={activeOrg?.id}
        title="Knowledge Base Documents"
      />
    </div>
  );
}

export default DocumentsPage;
