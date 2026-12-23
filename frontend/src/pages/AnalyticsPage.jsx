import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import evaluationApi from '../api/evaluation';
import knowledgeBasesApi from '../api/knowledgeBases';
import Card, { CardHeader, CardBody } from '../components/common/Card';
import Button from '../components/common/Button';
import Badge from '../components/common/Badge';
import Modal from '../components/common/Modal';
import Input from '../components/common/Input';
import Spinner from '../components/common/Spinner';
import ErrorAlert from '../components/common/ErrorAlert';
import {
  Clock,
  CheckCircle,
  Zap,
  TrendingUp,
  Play,
  Eye,
  AlertTriangle,
  ShieldCheck,
  FileText,
  Layers,
  BarChart3,
  Database,
  RefreshCw,
  Search,
  Check,
} from 'lucide-react';

export function AnalyticsPage() {
  const { activeOrg } = useAuth();

  // State
  const [overview, setOverview] = useState(null);
  const [runs, setRuns] = useState([]);
  const [knowledgeBases, setKnowledgeBases] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Trigger Run Modal State
  const [isRunModalOpen, setIsRunModalOpen] = useState(false);
  const [selectedKbId, setSelectedKbId] = useState('');
  const [runStrategy, setRunStrategy] = useState('adaptive');
  const [runTopK, setRunTopK] = useState(5);
  const [runName, setRunName] = useState('');
  const [isExecutingRun, setIsExecutingRun] = useState(false);
  const [runError, setRunError] = useState(null);

  // Inspect Run Modal State
  const [inspectRun, setInspectRun] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Load telemetry and evaluation runs
  const loadData = useCallback(async () => {
    if (!activeOrg?.id) return;
    setLoading(true);
    setError(null);
    try {
      const [overviewData, runsData, kbsData] = await Promise.all([
        evaluationApi.getAnalyticsOverview(activeOrg.id).catch((err) => {
          console.warn('Overview fetch error:', err);
          return null;
        }),
        evaluationApi.listEvaluations(activeOrg.id).catch((err) => {
          console.warn('Runs fetch error:', err);
          return { items: [], total: 0 };
        }),
        knowledgeBasesApi.list(activeOrg.id).catch((err) => {
          console.warn('KBs fetch error:', err);
          return { items: [] };
        }),
      ]);

      setOverview(overviewData);
      setRuns(runsData?.items || []);
      const kbs = kbsData?.items || kbsData || [];
      setKnowledgeBases(Array.isArray(kbs) ? kbs : []);
      if (Array.isArray(kbs) && kbs.length > 0 && !selectedKbId) {
        setSelectedKbId(kbs[0].id);
      }
    } catch (err) {
      setError(err.message || 'Failed to load analytics telemetry.');
    } finally {
      setLoading(false);
    }
  }, [activeOrg?.id]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // Handle triggering an evaluation run
  const handleExecuteEvaluation = async (e) => {
    e.preventDefault();
    if (!selectedKbId) {
      setRunError('Please select a knowledge base to evaluate.');
      return;
    }

    setIsExecutingRun(true);
    setRunError(null);
    try {
      const detail = await evaluationApi.triggerEvaluation(activeOrg.id, selectedKbId, {
        name: runName.trim() || undefined,
        strategy: runStrategy,
        top_k: Number(runTopK),
        dataset_name: 'Standard RAGForge Benchmark',
      });
      setIsRunModalOpen(false);
      setRunName('');
      // Open inspection modal directly to view results
      setInspectRun(detail);
      await loadData();
    } catch (err) {
      setRunError(err.message || 'Failed to execute evaluation run.');
    } finally {
      setIsExecutingRun(false);
    }
  };

  // Inspect run details
  const handleInspectRun = async (runId) => {
    setLoadingDetail(true);
    try {
      const detail = await evaluationApi.getEvaluationDetail(activeOrg.id, runId);
      setInspectRun(detail);
    } catch (err) {
      console.error('Failed to load run detail:', err);
    } finally {
      setLoadingDetail(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Analytics & Evaluation
            </h1>
            <Badge variant="success">Phase 8 Active</Badge>
          </div>
          <p className="mt-1 text-sm text-slate-500">
            Real-time telemetry, faithfulness verification, citation accuracy, and retrieval benchmarks for{' '}
            <span className="font-semibold text-slate-700">{activeOrg?.name}</span>.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="secondary" onClick={loadData} disabled={loading} size="sm">
            <RefreshCw className={`h-4 w-4 mr-1.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
          <Button
            variant="primary"
            onClick={() => setIsRunModalOpen(true)}
            size="sm"
            disabled={knowledgeBases.length === 0}
          >
            <Play className="h-4 w-4 mr-1.5" />
            Run Benchmark
          </Button>
        </div>
      </div>

      {error && <ErrorAlert message={error} />}

      {loading && !overview ? (
        <div className="py-16 flex justify-center">
          <Spinner size="lg" />
        </div>
      ) : (
        <>
          {/* Key Metrics Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>Average Latency</span>
                <Clock className="h-4 w-4 text-indigo-500" />
              </div>
              <div className="mt-3 text-2xl font-bold text-slate-900">
                {overview?.avg_latency_ms ? `${overview.avg_latency_ms} ms` : '0.0 ms'}
              </div>
              <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-400">
                <span>
                  Retrieval: {overview?.avg_retrieval_latency_ms || 0}ms • LLM: {overview?.avg_generation_latency_ms || 0}ms
                </span>
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>Answer Faithfulness</span>
                <CheckCircle className="h-4 w-4 text-emerald-500" />
              </div>
              <div className="mt-3 text-2xl font-bold text-slate-900">
                {overview?.faithfulness_score !== undefined
                  ? `${overview.faithfulness_score}%`
                  : '100%'}
              </div>
              <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-400">
                <span>Verified against retrieved passages</span>
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>Routing Accuracy</span>
                <Zap className="h-4 w-4 text-amber-500" />
              </div>
              <div className="mt-3 text-2xl font-bold text-slate-900">
                {overview?.routing_accuracy !== undefined
                  ? `${overview.routing_accuracy}%`
                  : '100%'}
              </div>
              <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-400">
                <span>Deterministic query router</span>
              </div>
            </Card>

            <Card className="p-5">
              <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500">
                <span>Total Telemetry</span>
                <TrendingUp className="h-4 w-4 text-purple-500" />
              </div>
              <div className="mt-3 text-2xl font-bold text-slate-900">
                {overview?.total_queries?.toLocaleString() || 0}
              </div>
              <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-400">
                <span>
                  {overview?.total_tokens?.toLocaleString() || 0} tokens processed
                </span>
              </div>
            </Card>
          </div>

          {/* Retrieval Strategy & Query Intent Breakdowns */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold text-slate-900">
                  Retrieval Strategy Distribution
                </h3>
                <Layers className="h-4 w-4 text-slate-400" />
              </div>
              <p className="text-xs text-slate-500 mb-6">
                Proportion of queries executed via Adaptive Auto-route, Balanced Hybrid, Semantic, and BM25.
              </p>

              {overview?.strategy_distribution && Object.keys(overview.strategy_distribution).length > 0 ? (
                <div className="space-y-4">
                  {Object.entries(overview.strategy_distribution).map(([strat, count]) => {
                    const total = Object.values(overview.strategy_distribution).reduce((a, b) => a + b, 0) || 1;
                    const pct = Math.round((count / total) * 100);
                    return (
                      <div key={strat}>
                        <div className="flex justify-between text-xs font-medium text-slate-700 mb-1">
                          <span className="capitalize">{strat.replace('_', ' ')}</span>
                          <span className="text-slate-500">
                            {count} queries ({pct}%)
                          </span>
                        </div>
                        <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              strat === 'adaptive'
                                ? 'bg-indigo-600'
                                : strat === 'hybrid'
                                ? 'bg-emerald-500'
                                : strat === 'semantic'
                                ? 'bg-amber-500'
                                : 'bg-blue-500'
                            }`}
                            style={{ width: `${Math.max(pct, 4)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="h-36 flex flex-col items-center justify-center border-2 border-dashed border-slate-100 rounded-xl text-slate-400 text-xs">
                  <BarChart3 className="h-6 w-6 text-slate-300 mb-1.5" />
                  <span>No strategy distribution data recorded yet.</span>
                </div>
              )}
            </Card>

            <Card className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold text-slate-900">
                  Evaluated Query Intent Breakdown
                </h3>
                <Search className="h-4 w-4 text-slate-400" />
              </div>
              <p className="text-xs text-slate-500 mb-6">
                Distribution of query classes evaluated during reproducible benchmarks.
              </p>

              {overview?.intent_distribution && Object.keys(overview.intent_distribution).length > 0 ? (
                <div className="grid grid-cols-2 gap-3">
                  {Object.entries(overview.intent_distribution).map(([intent, count]) => (
                    <div
                      key={intent}
                      className="p-3 bg-slate-50 rounded-lg border border-slate-100 flex items-center justify-between"
                    >
                      <div>
                        <div className="text-xs font-medium text-slate-800 capitalize">
                          {intent.replace('_', ' ')}
                        </div>
                        <div className="text-[11px] text-slate-400">Intent category</div>
                      </div>
                      <span className="text-sm font-bold text-indigo-600">{count}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="h-36 flex flex-col items-center justify-center border-2 border-dashed border-slate-100 rounded-xl text-slate-400 text-xs">
                  <Database className="h-6 w-6 text-slate-300 mb-1.5" />
                  <span>Run a benchmark to record intent-specific metrics.</span>
                </div>
              )}
            </Card>
          </div>

          {/* Evaluation Benchmark History Table */}
          <Card>
            <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between border-b border-slate-100">
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Evaluation Benchmark Runs
                </h3>
                <p className="text-xs text-slate-500">
                  History of verified retrieval benchmarks, MRR, Recall@5, Faithfulness, and Citation Correctness.
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setIsRunModalOpen(true)}
                disabled={knowledgeBases.length === 0}
              >
                <Play className="h-3.5 w-3.5 mr-1" />
                New Run
              </Button>
            </CardHeader>
            <CardBody className="p-0">
              {runs.length === 0 ? (
                <div className="py-12 text-center text-slate-500">
                  <BarChart3 className="h-10 w-10 text-slate-300 mx-auto mb-2" />
                  <p className="text-sm font-medium">No evaluation runs recorded yet.</p>
                  <p className="text-xs text-slate-400 mt-1 max-w-sm mx-auto">
                    Click "Run Benchmark" above to test your knowledge base against the labeled multi-query evaluation dataset.
                  </p>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-slate-50/75 text-xs uppercase tracking-wider text-slate-500 border-b border-slate-100">
                      <tr>
                        <th className="px-5 py-3">Run Name</th>
                        <th className="px-5 py-3">Strategy</th>
                        <th className="px-5 py-3">MRR</th>
                        <th className="px-5 py-3">Recall@5</th>
                        <th className="px-5 py-3">Precision@5</th>
                        <th className="px-5 py-3">Faithfulness</th>
                        <th className="px-5 py-3">Citation Acc.</th>
                        <th className="px-5 py-3">Latency</th>
                        <th className="px-5 py-3 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 text-slate-700">
                      {runs.map((r) => (
                        <tr key={r.id} className="hover:bg-slate-50/50 transition-colors">
                          <td className="px-5 py-3.5 font-medium text-slate-900">
                            <div>{r.name}</div>
                            <div className="text-[11px] text-slate-400 font-normal">
                              {new Date(r.created_at).toLocaleString()}
                            </div>
                          </td>
                          <td className="px-5 py-3.5">
                            <Badge
                              variant={
                                r.strategy === 'adaptive'
                                  ? 'primary'
                                  : r.strategy === 'hybrid'
                                  ? 'success'
                                  : 'neutral'
                              }
                            >
                              {r.strategy}
                            </Badge>
                          </td>
                          <td className="px-5 py-3.5 font-semibold text-indigo-600">
                            {r.mrr != null ? r.mrr.toFixed(3) : '-'}
                          </td>
                          <td className="px-5 py-3.5">
                            {r.recall_at_k != null ? `${(r.recall_at_k * 100).toFixed(1)}%` : '-'}
                          </td>
                          <td className="px-5 py-3.5">
                            {r.precision_at_k != null ? `${(r.precision_at_k * 100).toFixed(1)}%` : '-'}
                          </td>
                          <td className="px-5 py-3.5 text-emerald-600 font-medium">
                            {r.faithfulness_score != null ? `${(r.faithfulness_score * 100).toFixed(1)}%` : '-'}
                          </td>
                          <td className="px-5 py-3.5 text-slate-700">
                            {r.citation_accuracy_score != null ? `${(r.citation_accuracy_score * 100).toFixed(1)}%` : '-'}
                          </td>
                          <td className="px-5 py-3.5 text-slate-500 text-xs">
                            {r.avg_total_latency_ms != null ? `${Math.round(r.avg_total_latency_ms)}ms` : '-'}
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            <Button
                              variant="secondary"
                              size="sm"
                              onClick={() => handleInspectRun(r.id)}
                            >
                              <Eye className="h-3.5 w-3.5 mr-1" />
                              Inspect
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
        </>
      )}

      {/* Trigger Evaluation Run Modal */}
      <Modal
        isOpen={isRunModalOpen}
        onClose={() => !isExecutingRun && setIsRunModalOpen(false)}
        title="Execute RAG Benchmark Evaluation"
        maxWidth="max-w-md"
      >
        <form onSubmit={handleExecuteEvaluation} className="p-6 space-y-4">
          <p className="text-xs text-slate-500">
            Executes a multi-query benchmark against the selected knowledge base, testing exact match, conceptual, comparative, and unanswerable uncertainty queries.
          </p>

          {runError && <ErrorAlert message={runError} />}

          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
              Target Knowledge Base
            </label>
            <select
              value={selectedKbId}
              onChange={(e) => setSelectedKbId(e.target.value)}
              className="w-full text-sm rounded-lg border border-slate-200 px-3 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              disabled={isExecutingRun}
            >
              {knowledgeBases.map((kb) => (
                <option key={kb.id} value={kb.id}>
                  {kb.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase mb-1">
              Retrieval Strategy
            </label>
            <select
              value={runStrategy}
              onChange={(e) => setRunStrategy(e.target.value)}
              className="w-full text-sm rounded-lg border border-slate-200 px-3 py-2 bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              disabled={isExecutingRun}
            >
              <option value="adaptive">Adaptive Auto-Routing (Recommended)</option>
              <option value="hybrid">Fixed Hybrid Baseline (BM25 + Semantic)</option>
              <option value="semantic">Semantic Vector Only</option>
              <option value="bm25">BM25 Keyword Only</option>
            </select>
          </div>

          <Input
            label="Run Name (Optional)"
            placeholder="e.g., Adaptive Benchmark vs Hybrid Baseline"
            value={runName}
            onChange={(e) => setRunName(e.target.value)}
            disabled={isExecutingRun}
          />

          <div>
            <div className="flex justify-between text-xs font-semibold text-slate-700 uppercase mb-1">
              <span>Top K Passages</span>
              <span className="text-indigo-600">{runTopK}</span>
            </div>
            <input
              type="range"
              min="1"
              max="15"
              value={runTopK}
              onChange={(e) => setRunTopK(e.target.value)}
              className="w-full accent-indigo-600"
              disabled={isExecutingRun}
            />
          </div>

          <div className="pt-2 flex justify-end gap-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setIsRunModalOpen(false)}
              disabled={isExecutingRun}
            >
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={isExecutingRun}>
              {isExecutingRun ? (
                <>
                  <Spinner size="sm" className="mr-2" />
                  Evaluating Queries...
                </>
              ) : (
                'Run Evaluation'
              )}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Inspect Evaluation Run Modal */}
      <Modal
        isOpen={Boolean(inspectRun)}
        onClose={() => setInspectRun(null)}
        title={inspectRun?.name || 'Evaluation Run Details'}
        maxWidth="max-w-4xl"
      >
        <div className="p-6 space-y-6 max-h-[80vh] overflow-y-auto">
          {/* Run Summary Banner */}
          {inspectRun && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-4 bg-slate-50 rounded-xl border border-slate-100 text-center">
              <div>
                <div className="text-[11px] font-semibold uppercase text-slate-500">MRR</div>
                <div className="text-lg font-bold text-indigo-600">
                  {inspectRun.mrr?.toFixed(3)}
                </div>
              </div>
              <div>
                <div className="text-[11px] font-semibold uppercase text-slate-500">Recall@5</div>
                <div className="text-lg font-bold text-slate-900">
                  {(inspectRun.recall_at_k * 100)?.toFixed(1)}%
                </div>
              </div>
              <div>
                <div className="text-[11px] font-semibold uppercase text-slate-500">Faithfulness</div>
                <div className="text-lg font-bold text-emerald-600">
                  {(inspectRun.faithfulness_score * 100)?.toFixed(1)}%
                </div>
              </div>
              <div>
                <div className="text-[11px] font-semibold uppercase text-slate-500">Citation Acc.</div>
                <div className="text-lg font-bold text-slate-900">
                  {(inspectRun.citation_accuracy_score * 100)?.toFixed(1)}%
                </div>
              </div>
            </div>
          )}

          {/* Intent Breakdown */}
          {inspectRun?.intent_breakdown && Object.keys(inspectRun.intent_breakdown).length > 0 && (
            <div>
              <h4 className="text-xs font-semibold uppercase text-slate-700 tracking-wider mb-2">
                Performance by Query Intent
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
                {Object.entries(inspectRun.intent_breakdown).map(([intent, stats]) => (
                  <div key={intent} className="p-3 bg-white border border-slate-200 rounded-lg text-xs">
                    <div className="font-semibold text-slate-800 capitalize mb-1">
                      {intent.replace('_', ' ')}
                    </div>
                    <div className="space-y-0.5 text-slate-500 text-[11px]">
                      <div>MRR: <span className="font-medium text-slate-700">{stats.mrr}</span></div>
                      <div>Recall: <span className="font-medium text-slate-700">{(stats.recall_at_5 * 100).toFixed(0)}%</span></div>
                      <div>Faithfulness: <span className="font-medium text-slate-700">{(stats.faithfulness * 100).toFixed(0)}%</span></div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Sample Query Results */}
          <div>
            <h4 className="text-xs font-semibold uppercase text-slate-700 tracking-wider mb-3">
              Sample Queries ({inspectRun?.item_results?.length || 0})
            </h4>

            <div className="space-y-3">
              {inspectRun?.item_results?.map((item) => (
                <div
                  key={item.id}
                  className="p-4 bg-white border border-slate-200 rounded-xl text-xs space-y-2.5 hover:border-slate-300 transition-colors"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-sm text-slate-900">
                      {item.query}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="neutral">{item.query_intent}</Badge>
                      <Badge variant="primary">{item.routing_strategy}</Badge>
                      {item.is_faithful ? (
                        <Badge variant="success">Faithful</Badge>
                      ) : (
                        <Badge variant="danger">Unsupported Claims</Badge>
                      )}
                    </div>
                  </div>

                  {/* Generated Answer */}
                  <div className="p-2.5 bg-slate-50 rounded-lg border border-slate-100 text-slate-700">
                    <div className="text-[10px] font-semibold uppercase text-slate-400 mb-1">
                      Generated Answer:
                    </div>
                    <div>{item.answer || '<No answer generated>'}</div>
                  </div>

                  {/* Reference Answer */}
                  {item.reference_answer && (
                    <div className="text-slate-500 text-[11px]">
                      <span className="font-semibold text-slate-600">Reference: </span>
                      {item.reference_answer}
                    </div>
                  )}

                  {/* Alerts for Unsupported Claims */}
                  {item.unsupported_claims && item.unsupported_claims.length > 0 && (
                    <div className="p-2 bg-red-50 border border-red-200 rounded-lg text-red-700 text-[11px] flex items-start gap-1.5">
                      <AlertTriangle className="h-4 w-4 shrink-0 text-red-500 mt-0.5" />
                      <div>
                        <div className="font-semibold">Detected Unsupported Claims:</div>
                        <ul className="list-disc list-inside mt-0.5">
                          {item.unsupported_claims.map((claim, idx) => (
                            <li key={idx}>{claim}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}

                  {/* Alerts for Citation Errors */}
                  {item.citation_errors && item.citation_errors.length > 0 && (
                    <div className="p-2 bg-amber-50 border border-amber-200 rounded-lg text-amber-700 text-[11px] flex items-start gap-1.5">
                      <AlertTriangle className="h-4 w-4 shrink-0 text-amber-500 mt-0.5" />
                      <div>
                        <div className="font-semibold">Citation Errors:</div>
                        <ul className="list-disc list-inside mt-0.5">
                          {item.citation_errors.map((err, idx) => (
                            <li key={idx}>{err}</li>
                          ))}
                        </ul>
                      </div>
                    </div>
                  )}

                  {/* Metrics Footer */}
                  <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-500 pt-1 border-t border-slate-100">
                    <div>MRR: <span className="font-semibold text-slate-800">{item.reciprocal_rank}</span></div>
                    <div>Recall@5: <span className="font-semibold text-slate-800">{(item.recall * 100).toFixed(0)}%</span></div>
                    <div>Faithfulness: <span className="font-semibold text-emerald-600">{(item.faithfulness * 100).toFixed(0)}%</span></div>
                    <div>Latency: <span className="font-semibold text-slate-800">{item.total_latency_ms}ms</span> ({item.retrieval_latency_ms}ms ret + {item.generation_latency_ms}ms gen)</div>
                    <div>Tokens: <span className="font-semibold text-slate-800">{item.token_count}</span></div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </Modal>
    </div>
  );
}

export default AnalyticsPage;
