import React, { useState, useEffect, useRef } from 'react';
import chatApi from '../../api/chat';
import Card from '../common/Card';
import Button from '../common/Button';
import Badge from '../common/Badge';
import Spinner from '../common/Spinner';
import ErrorAlert from '../common/ErrorAlert';
import {
  Send,
  Sparkles,
  BookOpen,
  MessageSquare,
  Plus,
  Trash2,
  Clock,
  ExternalLink,
  ChevronRight,
  ShieldAlert,
  Sliders,
  Check,
  Copy,
  Hash,
  FileText,
  Zap,
} from 'lucide-react';

export function ChatInterface({ orgId, kbId, kbName = 'Knowledge Base' }) {
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [strategy, setStrategy] = useState('adaptive');
  const [topK, setTopK] = useState(5);
  const [loading, setLoading] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [error, setError] = useState(null);
  const [selectedCitation, setSelectedCitation] = useState(null);
  const [copiedSnippet, setCopiedSnippet] = useState(false);
  const [showSettings, setShowSettings] = useState(false);

  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  // Load conversations on kbId or orgId change
  useEffect(() => {
    if (!orgId || !kbId) return;
    loadConversations();
    setActiveConvId(null);
    setMessages([]);
    setSelectedCitation(null);
    setError(null);
  }, [orgId, kbId]);

  // Scroll on new messages
  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const loadConversations = async () => {
    try {
      const res = await chatApi.listConversations(orgId, kbId);
      const items = Array.isArray(res) ? res : res?.items || [];
      setConversations(items);
    } catch (err) {
      // Don't hard-crash if conversation listing is empty
      console.warn('Could not load conversations:', err);
      setConversations([]);
    }
  };

  const selectConversation = async (convId) => {
    if (activeConvId === convId) return;
    setActiveConvId(convId);
    setSelectedCitation(null);
    setError(null);
    setLoadingHistory(true);
    try {
      const fullConv = await chatApi.getConversation(orgId, kbId, convId);
      setMessages(fullConv?.messages || []);
      // If latest assistant message has citations, default selected to first citation
      const lastAssistantMsg = [...(fullConv?.messages || [])]
        .reverse()
        .find((m) => m.role === 'assistant' && m.citations?.length > 0);
      if (lastAssistantMsg && lastAssistantMsg.citations.length > 0) {
        setSelectedCitation(lastAssistantMsg.citations[0]);
      }
    } catch (err) {
      setError(err?.detail?.error?.message || 'Failed to load conversation history.');
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleStartNewChat = () => {
    setActiveConvId(null);
    setMessages([]);
    setSelectedCitation(null);
    setError(null);
  };

  const handleDeleteConversation = async (e, convId) => {
    e.stopPropagation();
    if (!window.confirm('Are you sure you want to delete this conversation session?')) {
      return;
    }
    try {
      await chatApi.deleteConversation(orgId, kbId, convId);
      setConversations((prev) =>
        Array.isArray(prev) ? prev.filter((c) => c.id !== convId) : []
      );
      if (activeConvId === convId) {
        handleStartNewChat();
      }
    } catch (err) {
      setError('Failed to delete conversation.');
    }
  };

  const handleSendMessage = async (e) => {
    e?.preventDefault();
    const queryText = inputMessage.trim();
    if (!queryText || loading) return;

    setError(null);
    setInputMessage('');

    // Optimistically append user message
    const tempUserMsg = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: queryText,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);
    setLoading(true);

    try {
      const res = await chatApi.query(orgId, kbId, {
        message: queryText,
        conversation_id: activeConvId || undefined,
        strategy,
        top_k: topK,
      });

      // Update active session ID
      if (!activeConvId && res.conversation_id) {
        setActiveConvId(res.conversation_id);
        loadConversations();
      }

      // Append returned assistant response
      const assistantMsg = {
        ...res.message,
        has_sufficient_evidence: res.has_sufficient_evidence !== false,
        routing_decision: res.routing_decision || null,
      };

      setMessages((prev) => [...prev, assistantMsg]);

      // If citations returned, select the first citation for inspection
      if (assistantMsg.citations && assistantMsg.citations.length > 0) {
        setSelectedCitation(assistantMsg.citations[0]);
      } else {
        setSelectedCitation(null);
      }
    } catch (err) {
      const errorMsg =
        err?.response?.data?.error?.message ||
        err?.message ||
        'Failed to generate answer. Ensure the backend RAG pipeline is running.';
      setError(errorMsg);
      // Remove optimistic message if submission completely failed
      setMessages((prev) => prev.filter((m) => m.id !== tempUserMsg.id));
      setInputMessage(queryText);
    } finally {
      setLoading(false);
    }
  };

  // Find all citations across the current view or latest assistant message
  const activeCitations =
    messages
      .slice()
      .reverse()
      .find((m) => m.role === 'assistant' && m.citations?.length > 0)?.citations || [];

  const handleCopySnippet = (snippet) => {
    if (!snippet) return;
    navigator.clipboard.writeText(snippet);
    setCopiedSnippet(true);
    setTimeout(() => setCopiedSnippet(false), 2000);
  };

  return (
    <div className="flex flex-col lg:flex-row gap-4 h-[680px]">
      {/* 1. Conversations Sessions Sidebar */}
      <div className="w-full lg:w-64 flex-shrink-0 flex flex-col bg-white border border-slate-200 rounded-xl overflow-hidden shadow-xs">
        <div className="p-3.5 border-b border-slate-100 bg-slate-50/70 flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-700 uppercase tracking-wider">
            <MessageSquare className="h-4 w-4 text-indigo-600" />
            <span>Chat Sessions</span>
          </div>
          <Button
            size="xs"
            variant="outline"
            icon={Plus}
            onClick={handleStartNewChat}
            title="Start new conversation"
          >
            New
          </Button>
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {conversations.length === 0 ? (
            <div className="p-4 text-center text-xs text-slate-400">
              No previous chats in this knowledge base.
            </div>
          ) : (
            conversations.map((conv) => {
              const isActive = activeConvId === conv.id;
              return (
                <div
                  key={conv.id}
                  onClick={() => selectConversation(conv.id)}
                  className={`group flex items-center justify-between px-3 py-2.5 rounded-lg text-xs cursor-pointer transition-colors ${
                    isActive
                      ? 'bg-indigo-50/80 text-indigo-900 font-medium'
                      : 'text-slate-700 hover:bg-slate-100'
                  }`}
                >
                  <div className="flex-1 min-w-0 pr-2">
                    <p className="truncate font-medium">
                      {conv.title || 'Conversation Session'}
                    </p>
                    <span className="text-[10px] text-slate-400 flex items-center gap-1 mt-0.5">
                      <Clock className="h-3 w-3" />
                      {new Date(conv.updated_at).toLocaleDateString()}
                    </span>
                  </div>
                  <button
                    onClick={(e) => handleDeleteConversation(e, conv.id)}
                    className="opacity-0 group-hover:opacity-100 text-slate-400 hover:text-rose-600 p-1 rounded transition-opacity"
                    title="Delete session"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* 2. Main Chat Feed */}
      <Card className="flex-1 flex flex-col h-full overflow-hidden">
        {/* Top Header & Strategy Controls */}
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3 bg-slate-50/60">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-indigo-600" />
            <span className="text-xs font-semibold text-slate-800">
              Grounded Assistant &bull; {kbName}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <Button
              size="xs"
              variant="ghost"
              icon={Sliders}
              onClick={() => setShowSettings(!showSettings)}
              className={showSettings ? 'text-indigo-600 bg-indigo-50' : ''}
            >
              RAG Settings
            </Button>
            <Badge variant="green" size="xs">
              Phase 6 Adaptive
            </Badge>
          </div>
        </div>

        {/* Collapsible Retrieval Parameters Bar */}
        {showSettings && (
          <div className="px-5 py-2.5 bg-indigo-50/50 border-b border-indigo-100/70 flex flex-wrap items-center gap-4 text-xs text-slate-700">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-slate-600">Retrieval Strategy:</span>
              <select
                value={strategy}
                onChange={(e) => setStrategy(e.target.value)}
                className="bg-white border border-slate-200 rounded px-2 py-1 text-xs font-medium focus:ring-1 focus:ring-indigo-500"
              >
                <option value="adaptive">Adaptive Routing (Auto-detect)</option>
                <option value="hybrid">Hybrid (RRF Dense + BM25)</option>
                <option value="semantic">Semantic Only (Qdrant)</option>
                <option value="bm25">BM25 Only (Keyword)</option>
              </select>
            </div>

            <div className="flex items-center gap-2">
              <span className="font-semibold text-slate-600">Top Passages:</span>
              <select
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                className="bg-white border border-slate-200 rounded px-2 py-1 text-xs font-medium focus:ring-1 focus:ring-indigo-500"
              >
                <option value={3}>Top 3</option>
                <option value={5}>Top 5 (Recommended)</option>
                <option value={8}>Top 8</option>
                <option value={10}>Top 10</option>
              </select>
            </div>
          </div>
        )}

        {/* Error Alert if any */}
        {error && (
          <div className="p-3 border-b border-rose-100 bg-rose-50/70">
            <ErrorAlert error={error} onDismiss={() => setError(null)} />
          </div>
        )}

        {/* Messages Stream */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {loadingHistory ? (
            <div className="flex h-full items-center justify-center">
              <Spinner size="md" className="text-indigo-600" />
            </div>
          ) : messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-6 text-slate-400">
              <div className="w-12 h-12 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mb-3">
                <Sparkles className="h-6 w-6" />
              </div>
              <h4 className="text-sm font-semibold text-slate-700">
                Ask Questions Grounded in Your Documents
              </h4>
              <p className="text-xs text-slate-400 max-w-sm mt-1">
                Responses are synthesized with citations directly from indexed PDFs, DOCX, and text
                files.
              </p>

              <div className="mt-6 flex flex-wrap justify-center gap-2 max-w-md">
                {[
                  'What are the core warranty terms in our contracts?',
                  'Summarize the compliance and security policies.',
                  'What is the delivery timeline for current deliverables?',
                ].map((samplePrompt, idx) => (
                  <button
                    key={idx}
                    onClick={() => {
                      setInputMessage(samplePrompt);
                    }}
                    className="text-[11px] text-slate-600 bg-slate-100 hover:bg-indigo-50 hover:text-indigo-700 px-3 py-1.5 rounded-full transition-colors text-left"
                  >
                    &ldquo;{samplePrompt}&rdquo;
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg, index) => {
              const isUser = msg.role === 'user';
              return (
                <div
                  key={msg.id || index}
                  className={`flex items-start gap-3 ${isUser ? 'flex-row-reverse' : ''}`}
                >
                  {/* Avatar */}
                  <div
                    className={`h-7 w-7 rounded-lg flex items-center justify-center flex-shrink-0 text-xs font-bold ${
                      isUser
                        ? 'bg-slate-800 text-white'
                        : 'bg-indigo-600 text-white shadow-xs'
                    }`}
                  >
                    {isUser ? 'You' : 'RF'}
                  </div>

                  {/* Bubble */}
                  <div
                    className={`max-w-[85%] rounded-2xl p-4 text-xs leading-relaxed ${
                      isUser
                        ? 'bg-slate-900 text-white rounded-tr-sm'
                        : 'bg-slate-50 border border-slate-200/80 text-slate-800 rounded-tl-sm'
                    }`}
                  >
                    {/* Insufficient evidence banner */}
                    {!isUser && msg.has_sufficient_evidence === false && (
                      <div className="mb-2.5 flex items-center gap-1.5 px-2.5 py-1.5 bg-amber-50 border border-amber-200 text-amber-800 rounded-md font-medium text-[11px]">
                        <ShieldAlert className="h-3.5 w-3.5 text-amber-600 flex-shrink-0" />
                        <span>Insufficient verified evidence found in knowledge base.</span>
                      </div>
                    )}

                    {/* Adaptive Routing Decision Badge */}
                    {!isUser && msg.routing_decision && (
                      <div className="mb-2.5 flex items-center gap-1.5 px-2.5 py-1 bg-indigo-50/80 border border-indigo-100 text-indigo-700 rounded-md text-[10px]">
                        <Zap className="h-3 w-3 text-indigo-600 flex-shrink-0" />
                        <span className="font-mono font-semibold uppercase">{msg.routing_decision.strategy}</span>
                        <span className="text-indigo-300">&bull;</span>
                        <span className="truncate" title={msg.routing_decision.reason}>
                          {msg.routing_decision.reason}
                        </span>
                      </div>
                    )}

                    <div className="whitespace-pre-wrap">{msg.content}</div>

                    {/* Metadata Pill & Citations for Assistant */}
                    {!isUser && (
                      <div className="mt-3 pt-2.5 border-t border-slate-200/60 flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-500">
                        {/* Metrics */}
                        <div className="flex items-center gap-2">
                          {msg.latency_ms && (
                            <span>{(msg.latency_ms / 1000).toFixed(2)}s</span>
                          )}
                          {msg.token_count > 0 && <span>&bull; {msg.token_count} tokens</span>}
                        </div>

                        {/* Citation Badges */}
                        {msg.citations && msg.citations.length > 0 && (
                          <div className="flex flex-wrap items-center gap-1">
                            <span className="font-semibold text-slate-600">Sources:</span>
                            {msg.citations.map((c) => {
                              const isSelected = selectedCitation?.source_id === c.source_id;
                              return (
                                <button
                                  key={c.source_id}
                                  onClick={() => setSelectedCitation(c)}
                                  className={`px-1.5 py-0.5 rounded text-[10px] font-semibold transition-colors ${
                                    isSelected
                                      ? 'bg-indigo-600 text-white'
                                      : 'bg-indigo-100 text-indigo-700 hover:bg-indigo-200'
                                  }`}
                                  title={`Source ${c.source_id}: ${c.filename || c.document_title}`}
                                >
                                  [{c.source_id}]
                                </button>
                              );
                            })}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })
          )}

          {/* Loading Indicator */}
          {loading && (
            <div className="flex items-start gap-3">
              <div className="h-7 w-7 rounded-lg bg-indigo-600 text-white flex items-center justify-center flex-shrink-0 text-xs font-bold">
                RF
              </div>
              <div className="bg-slate-50 border border-slate-200 p-3.5 rounded-2xl rounded-tl-sm text-xs text-slate-600 flex items-center gap-2">
                <Spinner size="xs" className="text-indigo-600" />
                <span>Synthesizing grounded answer with citations...</span>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Bottom Input Form */}
        <div className="p-3.5 border-t border-slate-100 bg-white">
          <form onSubmit={handleSendMessage} className="flex items-center gap-2">
            <input
              type="text"
              placeholder="Ask a question about indexed documents..."
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              disabled={loading}
              className="flex-1 rounded-lg border border-slate-300 px-3.5 py-2.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-100 disabled:bg-slate-50"
            />
            <Button
              type="submit"
              disabled={!inputMessage.trim() || loading}
              loading={loading}
              icon={Send}
              size="sm"
            >
              Send
            </Button>
          </form>
        </div>
      </Card>

      {/* 3. Citation & Evidence Inspector Panel */}
      <Card className="w-full lg:w-80 flex-shrink-0 flex flex-col h-full overflow-hidden">
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3 bg-slate-50/60">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-800 uppercase tracking-wider">
            <BookOpen className="h-4 w-4 text-slate-500" />
            <span>Citation Inspector</span>
          </div>
          {activeCitations.length > 0 && (
            <Badge variant="blue" size="xs">
              {activeCitations.length} sources
            </Badge>
          )}
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          {selectedCitation ? (
            <div className="space-y-4">
              {/* Source Header */}
              <div className="p-3 bg-indigo-50/70 border border-indigo-100 rounded-lg">
                <div className="flex items-center justify-between mb-1.5">
                  <Badge variant="blue" size="xs">
                    Source #{selectedCitation.source_id}
                  </Badge>
                  {selectedCitation.score > 0 && (
                    <span className="text-[10px] font-mono text-slate-500">
                      Score: {selectedCitation.score.toFixed(3)}
                    </span>
                  )}
                </div>
                <h5 className="font-semibold text-xs text-slate-900 truncate" title={selectedCitation.document_title}>
                  {selectedCitation.document_title || selectedCitation.filename}
                </h5>
                <p className="text-[10px] text-slate-500 truncate mt-0.5">
                  {selectedCitation.filename}
                </p>
              </div>

              {/* Coordinates: Page, Section */}
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="p-2.5 bg-slate-50 rounded-lg border border-slate-100">
                  <span className="text-[10px] uppercase font-semibold text-slate-400 block">
                    Page
                  </span>
                  <span className="text-xs font-medium text-slate-800">
                    {selectedCitation.page_number ? `Page ${selectedCitation.page_number}` : 'N/A'}
                  </span>
                </div>
                <div className="p-2.5 bg-slate-50 rounded-lg border border-slate-100">
                  <span className="text-[10px] uppercase font-semibold text-slate-400 block">
                    Section
                  </span>
                  <span className="text-xs font-medium text-slate-800 truncate block" title={selectedCitation.section_heading}>
                    {selectedCitation.section_heading || 'Main Body'}
                  </span>
                </div>
              </div>

              {/* Passage Snippet */}
              <div>
                <div className="flex items-center justify-between mb-1">
                  <span className="text-[10px] uppercase font-semibold text-slate-500">
                    Verified Document Passage
                  </span>
                  <button
                    onClick={() => handleCopySnippet(selectedCitation.snippet)}
                    className="text-[10px] text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
                  >
                    {copiedSnippet ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                    <span>{copiedSnippet ? 'Copied' : 'Copy'}</span>
                  </button>
                </div>
                <div className="p-3 bg-slate-50 border border-slate-200/90 rounded-lg text-xs text-slate-700 italic leading-relaxed whitespace-pre-wrap max-h-48 overflow-y-auto">
                  &ldquo;{selectedCitation.snippet}&rdquo;
                </div>
              </div>

              {/* Other Citations in Current Answer */}
              {activeCitations.length > 1 && (
                <div>
                  <span className="text-[10px] uppercase font-semibold text-slate-400 block mb-2">
                    Other Answer Citations
                  </span>
                  <div className="space-y-1.5">
                    {activeCitations.map((cit) => (
                      <button
                        key={cit.source_id}
                        onClick={() => setSelectedCitation(cit)}
                        className={`w-full text-left p-2 rounded-lg text-xs flex items-center justify-between transition-colors ${
                          selectedCitation.source_id === cit.source_id
                            ? 'bg-indigo-100/70 text-indigo-900 font-medium'
                            : 'bg-slate-50 hover:bg-slate-100 text-slate-700'
                        }`}
                      >
                        <span className="truncate pr-2">
                          [{cit.source_id}] {cit.filename || cit.document_title}
                        </span>
                        <ChevronRight className="h-3.5 w-3.5 text-slate-400 flex-shrink-0" />
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="h-full flex flex-col items-center justify-center text-center p-4 text-slate-400">
              <BookOpen className="h-8 w-8 text-slate-300 mb-2" />
              <p className="text-xs font-medium text-slate-600">No Citation Selected</p>
              <p className="text-[11px] text-slate-400 mt-1 max-w-xs">
                When answers are generated, click source pills to view exact document passages,
                page numbers, and relevance metrics.
              </p>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}

export default ChatInterface;

