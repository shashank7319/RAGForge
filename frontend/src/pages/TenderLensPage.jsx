import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import tenderlensApi from '../api/tenderlens';
import knowledgeBasesApi from '../api/knowledgeBases';
import documentsApi from '../api/documents';
import Card, { CardHeader, CardBody } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import Modal from '../components/common/Modal';
import Input from '../components/common/Input';
import Spinner from '../components/common/Spinner';
import ErrorAlert from '../components/common/ErrorAlert';
import {
  FileText,
  CheckCircle,
  AlertTriangle,
  AlertCircle,
  HelpCircle,
  Layers,
  Plus,
  RefreshCw,
  ChevronRight,
  ArrowLeft,
  Shield,
  Calendar,
  Building,
  Check,
  Play,
  History,
  FileCheck,
} from 'lucide-react';

export function TenderLensPage() {
  const { activeOrg } = useAuth();

  // State: Tenders List
  const [tenders, setTenders] = useState([]);
  const [selectedTender, setSelectedTender] = useState(null);
  const [tenderDetail, setTenderDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState(null);
  const [actionLoading, setActionLoading] = useState(false);

  // Sub-tab: 'matrix' | 'corrigenda' | 'evidence' | 'report'
  const [activeTab, setActiveTab] = useState('matrix');
  const [categoryFilter, setCategoryFilter] = useState('all');

  // Modals
  const [isNewTenderModalOpen, setIsNewTenderModalOpen] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newRefNumber, setNewRefNumber] = useState('');
  const [newAuthority, setNewAuthority] = useState('');
  const [newCategory, setNewCategory] = useState('infrastructure');
  const [newEstimatedValue, setNewEstimatedValue] = useState('');
  const [newTenderText, setNewTenderText] = useState('');

  const [isCorrigendumModalOpen, setIsCorrigendumModalOpen] = useState(false);
  const [corrNumber, setCorrNumber] = useState('');
  const [corrSummary, setCorrSummary] = useState('');

  const [isEvidenceModalOpen, setIsEvidenceModalOpen] = useState(false);
  const [evidenceTitle, setEvidenceTitle] = useState('');
  const [evidenceType, setEvidenceType] = useState('financial_statement');
  const [evidenceTurnover, setEvidenceTurnover] = useState('');
  const [evidenceExpYears, setEvidenceExpYears] = useState('');
  const [evidenceIsoCertified, setEvidenceIsoCertified] = useState(true);

  // Load tenders
  const loadTenders = useCallback(async () => {
    if (!activeOrg?.id) return;
    setLoading(true);
    setError(null);
    try {
      const res = await tenderlensApi.listTenders(activeOrg.id);
      setTenders(res?.items || []);
    } catch (err) {
      setError(err?.message || 'Failed to load tenders');
    } finally {
      setLoading(false);
    }
  }, [activeOrg?.id]);

  useEffect(() => {
    loadTenders();
  }, [loadTenders]);

  // Load single tender detail
  const loadTenderDetail = useCallback(async (tenderId) => {
    if (!activeOrg?.id || !tenderId) return;
    setLoadingDetail(true);
    try {
      const res = await tenderlensApi.getTender(activeOrg.id, tenderId);
      setTenderDetail(res);
    } catch (err) {
      setError(err?.message || 'Failed to load tender details');
    } finally {
      setLoadingDetail(false);
    }
  }, [activeOrg?.id]);

  const handleSelectTender = (tender) => {
    setSelectedTender(tender);
    loadTenderDetail(tender.id);
    setActiveTab('matrix');
  };

  const handleBackToList = () => {
    setSelectedTender(null);
    setTenderDetail(null);
    loadTenders();
  };

  // Actions
  const handleCreateTender = async (e) => {
    e.preventDefault();
    if (!activeOrg?.id || !newTitle || !newRefNumber) return;
    setActionLoading(true);
    try {
      const payload = {
        title: newTitle,
        reference_number: newRefNumber,
        issuing_authority: newAuthority || 'Government Procurement Agency',
        category: newCategory,
        estimated_value: newEstimatedValue ? parseFloat(newEstimatedValue) : null,
        metadata_json: newTenderText ? { tender_text: newTenderText } : null,
      };
      const created = await tenderlensApi.createTender(activeOrg.id, payload);
      setIsNewTenderModalOpen(false);
      setNewTitle('');
      setNewRefNumber('');
      setNewAuthority('');
      setNewEstimatedValue('');
      setNewTenderText('');
      await loadTenders();
      handleSelectTender(created);
    } catch (err) {
      setError(err?.message || 'Failed to create tender');
    } finally {
      setActionLoading(false);
    }
  };

  const handleExtractRequirements = async () => {
    if (!activeOrg?.id || !selectedTender?.id) return;
    setActionLoading(true);
    try {
      await tenderlensApi.extractRequirements(activeOrg.id, selectedTender.id);
      await loadTenderDetail(selectedTender.id);
    } catch (err) {
      setError(err?.message || 'Failed to extract requirements');
    } finally {
      setActionLoading(false);
    }
  };

  const handleRecordCorrigendum = async (e) => {
    e.preventDefault();
    if (!activeOrg?.id || !selectedTender?.id || !corrNumber || !corrSummary) return;
    setActionLoading(true);
    try {
      await tenderlensApi.recordCorrigendum(activeOrg.id, selectedTender.id, {
        corrigendum_number: corrNumber,
        summary_of_changes: corrSummary,
      });
      setIsCorrigendumModalOpen(false);
      setCorrNumber('');
      setCorrSummary('');
      await loadTenderDetail(selectedTender.id);
    } catch (err) {
      setError(err?.message || 'Failed to record corrigendum');
    } finally {
      setActionLoading(false);
    }
  };

  const handleRegisterEvidence = async (e) => {
    e.preventDefault();
    if (!activeOrg?.id || !selectedTender?.id || !evidenceTitle) return;
    setActionLoading(true);
    try {
      const entities = {};
      if (evidenceTurnover) entities.annual_turnover = parseFloat(evidenceTurnover);
      if (evidenceExpYears) entities.years_experience = parseFloat(evidenceExpYears);
      if (evidenceIsoCertified) entities.iso_9001_certified = true;

      // In sandbox/UI, create or attach document ID
      const docId = selectedTender.tender_document_id || selectedTender.id;

      await tenderlensApi.registerEvidence(activeOrg.id, selectedTender.id, {
        document_id: docId,
        title: evidenceTitle,
        evidence_type: evidenceType,
        extracted_entities: entities,
      });

      setIsEvidenceModalOpen(false);
      setEvidenceTitle('');
      setEvidenceTurnover('');
      setEvidenceExpYears('');
      await loadTenderDetail(selectedTender.id);
    } catch (err) {
      setError(err?.message || 'Failed to register evidence');
    } finally {
      setActionLoading(false);
    }
  };

  const handleEvaluate = async () => {
    if (!activeOrg?.id || !selectedTender?.id) return;
    setActionLoading(true);
    try {
      await tenderlensApi.evaluateEvidence(activeOrg.id, selectedTender.id);
      await loadTenderDetail(selectedTender.id);
      setActiveTab('report');
    } catch (err) {
      setError(err?.message || 'Failed to evaluate evidence');
    } finally {
      setActionLoading(false);
    }
  };

  // Filter requirements
  const filteredRequirements = (tenderDetail?.requirements || []).filter((req) => {
    if (categoryFilter === 'all') return true;
    return req.category === categoryFilter;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            {selectedTender && (
              <button
                onClick={handleBackToList}
                className="p-1 hover:bg-slate-100 rounded-md text-slate-500 mr-1"
                title="Back to Tenders List"
              >
                <ArrowLeft className="h-5 w-5" />
              </button>
            )}
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              {selectedTender ? selectedTender.title : 'TenderLens Intelligence'}
            </h1>
            <Badge variant="primary">Phase 9 Active</Badge>
          </div>
          <p className="mt-1 text-sm text-slate-500">
            {selectedTender
              ? `Reference: ${selectedTender.reference_number} • Authority: ${selectedTender.issuing_authority}`
              : 'Automated government tender extraction, eligibility analysis, and bid-readiness reporting.'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          {!selectedTender ? (
            <Button
              variant="primary"
              size="sm"
              onClick={() => setIsNewTenderModalOpen(true)}
            >
              <Plus className="h-4 w-4 mr-1.5" />
              New Tender Project
            </Button>
          ) : (
            <>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => loadTenderDetail(selectedTender.id)}
                disabled={loadingDetail || actionLoading}
              >
                <RefreshCw className="h-4 w-4 mr-1.5" />
                Refresh
              </Button>
              <Button
                variant="primary"
                size="sm"
                onClick={handleEvaluate}
                disabled={actionLoading || loadingDetail || (tenderDetail?.requirements?.length || 0) === 0}
              >
                <Play className="h-4 w-4 mr-1.5" />
                Run Bid Evaluation
              </Button>
            </>
          )}
        </div>
      </div>

      {error && <ErrorAlert message={error} onClose={() => setError(null)} />}

      {/* Main Content Area */}
      {!selectedTender ? (
        /* Tenders List View */
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-semibold text-slate-900">Active Tender Projects</h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Government RFPs, tenders, and corrigenda under active analysis.
                </p>
              </div>
              <span className="text-xs font-medium text-slate-500">
                {tenders.length} {tenders.length === 1 ? 'Project' : 'Projects'}
              </span>
            </div>
          </CardHeader>
          <CardBody className="p-0">
            {loading ? (
              <div className="py-16 text-center">
                <Spinner size="lg" className="text-indigo-600 mb-3" />
                <p className="text-xs text-slate-500">Loading tender projects...</p>
              </div>
            ) : tenders.length === 0 ? (
              <div className="py-16 text-center">
                <Shield className="h-10 w-10 text-slate-300 mx-auto mb-3" />
                <h4 className="text-sm font-semibold text-slate-800">No Tender Projects Found</h4>
                <p className="text-xs text-slate-500 max-w-sm mx-auto mt-1 mb-4">
                  Initialize a government tender project to automatically extract eligibility criteria, compare company evidence, and generate bid readiness reports.
                </p>
                <Button size="sm" onClick={() => setIsNewTenderModalOpen(true)}>
                  <Plus className="h-4 w-4 mr-1.5" />
                  Create First Tender
                </Button>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 bg-slate-50/75 text-slate-500 text-xs font-semibold uppercase tracking-wider">
                      <th className="px-5 py-3.5">Tender Reference & Title</th>
                      <th className="px-5 py-3.5">Issuing Authority</th>
                      <th className="px-5 py-3.5">Category</th>
                      <th className="px-5 py-3.5">Estimated Value</th>
                      <th className="px-5 py-3.5">Status</th>
                      <th className="px-5 py-3.5 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {tenders.map((t) => (
                      <tr
                        key={t.id}
                        className="hover:bg-slate-50/50 transition-colors cursor-pointer"
                        onClick={() => handleSelectTender(t)}
                      >
                        <td className="px-5 py-3.5">
                          <div className="font-semibold text-slate-900">{t.title}</div>
                          <div className="text-xs text-slate-400 font-mono mt-0.5">{t.reference_number}</div>
                        </td>
                        <td className="px-5 py-3.5 text-slate-600">{t.issuing_authority}</td>
                        <td className="px-5 py-3.5">
                          <Badge variant="neutral" className="capitalize">
                            {t.category}
                          </Badge>
                        </td>
                        <td className="px-5 py-3.5 font-medium text-slate-700">
                          {t.estimated_value
                            ? `${t.currency} ${t.estimated_value.toLocaleString()}`
                            : 'Unspecified'}
                        </td>
                        <td className="px-5 py-3.5">
                          <Badge
                            variant={
                              t.status === 'analyzed'
                                ? 'success'
                                : t.status === 'extracted'
                                ? 'primary'
                                : 'neutral'
                            }
                            className="capitalize"
                          >
                            {t.status}
                          </Badge>
                        </td>
                        <td className="px-5 py-3.5 text-right">
                          <Button variant="secondary" size="sm">
                            Open Project
                            <ChevronRight className="h-3.5 w-3.5 ml-1" />
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardBody>
        </Card>
      ) : (
        /* Selected Tender Workspace View */
        <div className="space-y-6">
          {/* Sub Navigation Bar */}
          <div className="flex border-b border-slate-200 gap-6 text-sm font-medium">
            <button
              onClick={() => setActiveTab('matrix')}
              className={`pb-3 border-b-2 flex items-center gap-2 transition-colors ${
                activeTab === 'matrix'
                  ? 'border-indigo-600 text-indigo-600'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              <Layers className="h-4 w-4" />
              Requirements Matrix
              <span className="ml-1 px-1.5 py-0.5 rounded-full text-[10px] bg-slate-100 text-slate-600">
                {tenderDetail?.requirements?.length || 0}
              </span>
            </button>

            <button
              onClick={() => setActiveTab('corrigenda')}
              className={`pb-3 border-b-2 flex items-center gap-2 transition-colors ${
                activeTab === 'corrigenda'
                  ? 'border-indigo-600 text-indigo-600'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              <History className="h-4 w-4" />
              Corrigenda & Amendments
              <span className="ml-1 px-1.5 py-0.5 rounded-full text-[10px] bg-slate-100 text-slate-600">
                {tenderDetail?.corrigenda?.length || 0}
              </span>
            </button>

            <button
              onClick={() => setActiveTab('evidence')}
              className={`pb-3 border-b-2 flex items-center gap-2 transition-colors ${
                activeTab === 'evidence'
                  ? 'border-indigo-600 text-indigo-600'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              <FileCheck className="h-4 w-4" />
              Company Evidence
              <span className="ml-1 px-1.5 py-0.5 rounded-full text-[10px] bg-slate-100 text-slate-600">
                {tenderDetail?.evidence_documents?.length || 0}
              </span>
            </button>

            <button
              onClick={() => setActiveTab('report')}
              className={`pb-3 border-b-2 flex items-center gap-2 transition-colors ${
                activeTab === 'report'
                  ? 'border-indigo-600 text-indigo-600'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              <FileText className="h-4 w-4" />
              Bid-Readiness Report
              {tenderDetail?.latest_report && (
                <span className="ml-1 px-1.5 py-0.5 rounded-full text-[10px] bg-emerald-100 text-emerald-800 font-semibold">
                  {tenderDetail.latest_report.overall_score}%
                </span>
              )}
            </button>
          </div>

          {/* Sub Tab: Requirements Matrix */}
          {activeTab === 'matrix' && (
            <div className="space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold uppercase text-slate-500 tracking-wider">
                    Category Filter:
                  </span>
                  {['all', 'eligibility', 'financial', 'experience', 'compliance', 'technical'].map((cat) => (
                    <button
                      key={cat}
                      onClick={() => setCategoryFilter(cat)}
                      className={`text-xs px-2.5 py-1 rounded-md capitalize font-medium transition-colors ${
                        categoryFilter === cat
                          ? 'bg-indigo-600 text-white'
                          : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
                      }`}
                    >
                      {cat}
                    </button>
                  ))}
                </div>

                <div className="flex items-center gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={handleExtractRequirements}
                    disabled={actionLoading}
                  >
                    <RefreshCw className="h-3.5 w-3.5 mr-1" />
                    Extract Requirements
                  </Button>
                </div>
              </div>

              {filteredRequirements.length === 0 ? (
                <Card className="py-12 text-center">
                  <FileText className="h-8 w-8 text-slate-300 mx-auto mb-2" />
                  <p className="text-sm font-semibold text-slate-700">No Requirements Extracted</p>
                  <p className="text-xs text-slate-500 max-w-sm mx-auto mt-1 mb-4">
                    Run automated clause extraction to parse eligibility, turnover, experience, and certifications.
                  </p>
                  <Button size="sm" onClick={handleExtractRequirements} disabled={actionLoading}>
                    Extract Requirements Now
                  </Button>
                </Card>
              ) : (
                <div className="grid grid-cols-1 gap-4">
                  {filteredRequirements.map((req) => (
                    <Card key={req.id} className="p-4">
                      <div className="flex items-start justify-between gap-3">
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="text-xs font-bold text-slate-900 bg-slate-100 px-2 py-0.5 rounded">
                              {req.clause_number}
                            </span>
                            <Badge
                              variant={
                                req.category === 'financial'
                                  ? 'primary'
                                  : req.category === 'experience'
                                  ? 'warning'
                                  : req.category === 'compliance'
                                  ? 'success'
                                  : 'neutral'
                              }
                              className="capitalize"
                            >
                              {req.category}
                            </Badge>
                            {req.mandatory && (
                              <Badge variant="danger" className="text-[10px]">
                                Mandatory
                              </Badge>
                            )}
                            {req.is_modified_by_corrigendum && (
                              <Badge variant="warning" className="text-[10px]">
                                Amended by Corrigendum
                              </Badge>
                            )}
                          </div>
                          <h4 className="text-sm font-semibold text-slate-900">{req.title}</h4>
                          <p className="text-xs text-slate-600 leading-relaxed">{req.description}</p>
                          {req.original_text && (
                            <div className="mt-2 text-xs bg-amber-50 border border-amber-200 text-amber-900 p-2 rounded">
                              <span className="font-semibold">Original Clause (pre-amendment): </span>
                              {req.original_text}
                            </div>
                          )}
                        </div>

                        <div className="text-right text-xs text-slate-400 flex-shrink-0">
                          {req.source_page && <div>Page {req.source_page}</div>}
                          <div>Conf: {Math.round(req.confidence_score * 100)}%</div>
                        </div>
                      </div>
                    </Card>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Sub Tab: Corrigenda */}
          {activeTab === 'corrigenda' && (
            <div className="space-y-4">
              <div className="flex justify-between items-center">
                <p className="text-xs text-slate-500">
                  Track official corrigenda, addenda, and requirement threshold modifications.
                </p>
                <Button size="sm" onClick={() => setIsCorrigendumModalOpen(true)}>
                  <Plus className="h-3.5 w-3.5 mr-1" />
                  Record Corrigendum
                </Button>
              </div>

              {(tenderDetail?.corrigenda || []).length === 0 ? (
                <Card className="py-12 text-center">
                  <History className="h-8 w-8 text-slate-300 mx-auto mb-2" />
                  <p className="text-sm font-semibold text-slate-700">No Corrigenda Recorded</p>
                  <p className="text-xs text-slate-500 max-w-sm mx-auto mt-1 mb-4">
                    Upload official addenda to automatically track changes in turnover limits, deadline extensions, or revised criteria.
                  </p>
                  <Button size="sm" onClick={() => setIsCorrigendumModalOpen(true)}>
                    Add Corrigendum
                  </Button>
                </Card>
              ) : (
                <div className="space-y-4">
                  {(tenderDetail?.corrigenda || []).map((corr) => (
                    <Card key={corr.id} className="p-4 border-l-4 border-l-indigo-600">
                      <div className="flex items-center justify-between mb-2">
                        <h4 className="text-sm font-semibold text-slate-900">{corr.corrigendum_number}</h4>
                        <span className="text-xs text-slate-400">
                          {new Date(corr.created_at).toLocaleDateString()}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 mb-3">{corr.summary_of_changes}</p>

                      {corr.changes_json && corr.changes_json.length > 0 && (
                        <div className="space-y-2 mt-3 pt-3 border-t border-slate-100">
                          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                            Clause Modifications:
                          </span>
                          {corr.changes_json.map((ch, idx) => (
                            <div
                              key={idx}
                              className="text-xs p-2.5 bg-slate-50 rounded border border-slate-200/80 flex items-center justify-between"
                            >
                              <div>
                                <span className="font-semibold text-slate-800">{ch.clause_number}: </span>
                                <span className="text-slate-600">{ch.impact_summary}</span>
                              </div>
                              <Badge
                                variant={
                                  ch.change_type === 'relaxed'
                                    ? 'success'
                                    : ch.change_type === 'tightened'
                                    ? 'danger'
                                    : 'primary'
                                }
                                className="capitalize text-[10px]"
                              >
                                {ch.change_type}
                              </Badge>
                            </div>
                          ))}
                        </div>
                      )}
                    </Card>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Sub Tab: Company Evidence */}
          {activeTab === 'evidence' && (
            <div className="space-y-4">
              <div className="flex justify-between items-center">
                <p className="text-xs text-slate-500">
                  Uploaded company credentials, financial statements, and past experience certificates.
                </p>
                <Button size="sm" onClick={() => setIsEvidenceModalOpen(true)}>
                  <Plus className="h-3.5 w-3.5 mr-1" />
                  Register Evidence Document
                </Button>
              </div>

              {(tenderDetail?.evidence_documents || []).length === 0 ? (
                <Card className="py-12 text-center">
                  <FileCheck className="h-8 w-8 text-slate-300 mx-auto mb-2" />
                  <p className="text-sm font-semibold text-slate-700">No Evidence Documents Registered</p>
                  <p className="text-xs text-slate-500 max-w-sm mx-auto mt-1 mb-4">
                    Register audited financials, experience certificates, and ISO credentials to evaluate compliance against tender requirements.
                  </p>
                  <Button size="sm" onClick={() => setIsEvidenceModalOpen(true)}>
                    Register Company Evidence
                  </Button>
                </Card>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {(tenderDetail?.evidence_documents || []).map((ev) => (
                    <Card key={ev.id} className="p-4">
                      <div className="flex items-start justify-between">
                        <div>
                          <Badge variant="primary" className="capitalize text-[10px] mb-1">
                            {ev.evidence_type.replace('_', ' ')}
                          </Badge>
                          <h4 className="text-sm font-semibold text-slate-900">{ev.title}</h4>
                        </div>
                        <CheckCircle className="h-4 w-4 text-emerald-500" />
                      </div>

                      {ev.extracted_entities && (
                        <div className="mt-3 text-xs bg-slate-50 p-2.5 rounded border border-slate-100 space-y-1">
                          <span className="font-semibold text-slate-700">Extracted Credentials:</span>
                          {ev.extracted_entities.annual_turnover && (
                            <div>Turnover: ₹{ev.extracted_entities.annual_turnover.toLocaleString()}</div>
                          )}
                          {ev.extracted_entities.years_experience && (
                            <div>Operating Experience: {ev.extracted_entities.years_experience} years</div>
                          )}
                          {ev.extracted_entities.iso_9001_certified && (
                            <div className="text-emerald-700 font-medium">✓ ISO 9001:2015 Accredited</div>
                          )}
                        </div>
                      )}
                    </Card>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Sub Tab: Bid-Readiness Report */}
          {activeTab === 'report' && (
            <div className="space-y-6">
              {/* Mandatory Legal Disclaimer Banner */}
              <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 text-xs text-amber-900 flex items-start gap-3">
                <Shield className="h-5 w-5 text-amber-700 flex-shrink-0 mt-0.5" />
                <div>
                  <h4 className="font-semibold text-amber-950 mb-0.5">Important Compliance Notice</h4>
                  <p className="leading-relaxed">
                    {tenderDetail?.latest_report?.disclaimer ||
                      'This report is a preliminary automated analysis generated by TenderLens for informational and decision-support purposes only. It does not constitute legal certification, compliance guarantee, or warranty of tender award eligibility. Final tender submissions must be verified by qualified legal and bid-management personnel.'}
                  </p>
                </div>
              </div>

              {tenderDetail?.latest_report ? (
                <>
                  {/* Gauge & Metric Cards */}
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                    <Card className="p-5 border-l-4 border-l-indigo-600">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Bid Readiness Score
                      </span>
                      <div className="mt-2 text-3xl font-extrabold text-indigo-600">
                        {tenderDetail.latest_report.overall_score}%
                      </div>
                      <div className="mt-1 text-xs text-slate-400">
                        Preliminary weighted compliance
                      </div>
                    </Card>

                    <Card className="p-5 border-l-4 border-l-emerald-500">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Supported Clauses
                      </span>
                      <div className="mt-2 text-3xl font-extrabold text-emerald-600">
                        {tenderDetail.latest_report.supported_count}
                      </div>
                      <div className="mt-1 text-xs text-slate-400">
                        Satisfied by company evidence
                      </div>
                    </Card>

                    <Card className="p-5 border-l-4 border-l-rose-500">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Critical Gaps
                      </span>
                      <div className="mt-2 text-3xl font-extrabold text-rose-600">
                        {tenderDetail.latest_report.unsupported_count +
                          tenderDetail.latest_report.conflicting_count}
                      </div>
                      <div className="mt-1 text-xs text-slate-400">
                        Missing or conflicting evidence
                      </div>
                    </Card>

                    <Card className="p-5 border-l-4 border-l-amber-500">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Requires Review
                      </span>
                      <div className="mt-2 text-3xl font-extrabold text-amber-600">
                        {tenderDetail.latest_report.requires_human_review_count}
                      </div>
                      <div className="mt-1 text-xs text-slate-400">
                        Qualitative/discretionary clauses
                      </div>
                    </Card>
                  </div>

                  {/* Critical Gaps Alert Card */}
                  {tenderDetail.latest_report.critical_gaps &&
                    tenderDetail.latest_report.critical_gaps.length > 0 && (
                      <Card className="p-5 border border-rose-200 bg-rose-50/40">
                        <div className="flex items-center gap-2 mb-3">
                          <AlertTriangle className="h-5 w-5 text-rose-600" />
                          <h3 className="text-sm font-bold text-rose-950">
                            Critical Eligibility Gaps Requiring Resolution
                          </h3>
                        </div>
                        <div className="space-y-3">
                          {tenderDetail.latest_report.critical_gaps.map((gap, idx) => (
                            <div
                              key={idx}
                              className="p-3 bg-white rounded-lg border border-rose-200 text-xs text-slate-800 space-y-1"
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-bold text-rose-900">
                                  {gap.clause} — {gap.title}
                                </span>
                                <Badge variant="danger" className="text-[10px]">
                                  Critical
                                </Badge>
                              </div>
                              <p className="text-slate-600">{gap.reason}</p>
                              <p className="text-rose-700 font-medium">
                                Action Required: {gap.missing_evidence}
                              </p>
                            </div>
                          ))}
                        </div>
                      </Card>
                    )}

                  {/* Unresolved Questions Card */}
                  {tenderDetail.latest_report.unresolved_questions &&
                    tenderDetail.latest_report.unresolved_questions.length > 0 && (
                      <Card className="p-5">
                        <div className="flex items-center gap-2 mb-3">
                          <HelpCircle className="h-5 w-5 text-amber-500" />
                          <h3 className="text-sm font-semibold text-slate-900">
                            Unresolved Questions & Discretionary Clauses
                          </h3>
                        </div>
                        <ul className="list-disc list-inside text-xs text-slate-600 space-y-2">
                          {tenderDetail.latest_report.unresolved_questions.map((q, idx) => (
                            <li key={idx} className="leading-relaxed">
                              {q}
                            </li>
                          ))}
                        </ul>
                      </Card>
                    )}
                </>
              ) : (
                <Card className="py-12 text-center">
                  <FileText className="h-8 w-8 text-slate-300 mx-auto mb-2" />
                  <p className="text-sm font-semibold text-slate-700">No Evaluation Generated Yet</p>
                  <p className="text-xs text-slate-500 max-w-sm mx-auto mt-1 mb-4">
                    Run the automated evaluation engine to cross-examine company evidence against tender criteria.
                  </p>
                  <Button size="sm" onClick={handleEvaluate} disabled={actionLoading}>
                    Generate Preliminary Bid Report
                  </Button>
                </Card>
              )}
            </div>
          )}
        </div>
      )}

      {/* Modal: New Tender */}
      <Modal
        isOpen={isNewTenderModalOpen}
        onClose={() => setIsNewTenderModalOpen(false)}
        title="Initialize New Tender Project"
      >
        <form onSubmit={handleCreateTender} className="space-y-4">
          <Input
            label="Tender Project Title"
            placeholder="e.g. State Highway Toll System EPC"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            required
          />
          <Input
            label="Tender Reference Number"
            placeholder="e.g. TND-2026-PWD-8841"
            value={newRefNumber}
            onChange={(e) => setNewRefNumber(e.target.value)}
            required
          />
          <Input
            label="Issuing Authority"
            placeholder="e.g. Ministry of Transport"
            value={newAuthority}
            onChange={(e) => setNewAuthority(e.target.value)}
          />
          <Input
            label="Estimated Value (INR)"
            type="number"
            placeholder="e.g. 50000000"
            value={newEstimatedValue}
            onChange={(e) => setNewEstimatedValue(e.target.value)}
          />
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Tender Document Clauses / RFP Text (Optional Paste)
            </label>
            <textarea
              className="w-full text-xs p-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              rows={4}
              placeholder="Paste tender text with clauses (e.g. Clause 4.1 Turnover Rs. 10 Crores...)"
              value={newTenderText}
              onChange={(e) => setNewTenderText(e.target.value)}
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setIsNewTenderModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={actionLoading}>
              Create Tender Project
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Record Corrigendum */}
      <Modal
        isOpen={isCorrigendumModalOpen}
        onClose={() => setIsCorrigendumModalOpen(false)}
        title="Record Tender Corrigendum / Addendum"
      >
        <form onSubmit={handleRecordCorrigendum} className="space-y-4">
          <Input
            label="Corrigendum Identifier"
            placeholder="e.g. Corrigendum No. 1"
            value={corrNumber}
            onChange={(e) => setCorrNumber(e.target.value)}
            required
          />
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Summary of Changes / Amendment Text
            </label>
            <textarea
              className="w-full text-xs p-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              rows={4}
              placeholder="e.g. Clause 4.1 is amended: The minimum average turnover is revised to Rs. 7.0 Crores..."
              value={corrSummary}
              onChange={(e) => setCorrSummary(e.target.value)}
              required
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setIsCorrigendumModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={actionLoading}>
              Apply Corrigendum
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Register Evidence */}
      <Modal
        isOpen={isEvidenceModalOpen}
        onClose={() => setIsEvidenceModalOpen(false)}
        title="Register Company Evidence Document"
      >
        <form onSubmit={handleRegisterEvidence} className="space-y-4">
          <Input
            label="Evidence Document Title"
            placeholder="e.g. FY 2024-25 Audited Balance Sheet & CA Turnover"
            value={evidenceTitle}
            onChange={(e) => setEvidenceTitle(e.target.value)}
            required
          />
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Evidence Type</label>
            <select
              className="w-full text-xs p-2.5 rounded-lg border border-slate-300 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
              value={evidenceType}
              onChange={(e) => setEvidenceType(e.target.value)}
            >
              <option value="financial_statement">Audited Financial Statement / Turnover</option>
              <option value="experience_certificate">Work Order / Project Completion</option>
              <option value="certification">Accreditation / ISO Certification</option>
              <option value="compliance_undertaking">Statutory Undertaking</option>
            </select>
          </div>
          <Input
            label="Annual Turnover (INR)"
            type="number"
            placeholder="e.g. 150000000"
            value={evidenceTurnover}
            onChange={(e) => setEvidenceTurnover(e.target.value)}
          />
          <Input
            label="Operating Experience (Years)"
            type="number"
            placeholder="e.g. 7"
            value={evidenceExpYears}
            onChange={(e) => setEvidenceExpYears(e.target.value)}
          />
          <div className="flex items-center gap-2 pt-1">
            <input
              type="checkbox"
              id="isoCheck"
              checked={evidenceIsoCertified}
              onChange={(e) => setEvidenceIsoCertified(e.target.checked)}
              className="rounded text-indigo-600 focus:ring-indigo-500"
            />
            <label htmlFor="isoCheck" className="text-xs text-slate-700 font-medium">
              Holds valid ISO 9001:2015 certification
            </label>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setIsEvidenceModalOpen(false)}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={actionLoading}>
              Save Evidence
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

export default TenderLensPage;

