import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  Filter,
  RefreshCw,
  UserCheck,
  History,
  AlertCircle,
  ExternalLink,
  ChevronLeft,
  ChevronRight,
  FolderPlus,
  Briefcase,
  FileText,
  Link2,
  Trash2,
  MessageSquarePlus,
  GitBranch,
  Search,
} from 'lucide-react';
import { fraudApi } from '../services/endpoints';
import { ReviewStatusBadge, DecisionBadge, PriorityBadge } from '../components/common/Badge';
import { Modal } from '../components/common/Modal';
import { TransactionDrawer } from '../components/investigation/TransactionDrawer';
import { EmptyState } from '../components/common/EmptyState';
import { TableSkeleton } from '../components/common/Skeleton';
import { useToast } from '../components/common/ToastProvider';
import type {
  FraudAlertItem,
  ReviewStatus,
  CasePriority,
  TransactionDetailResponse,
} from '../types/api';

const ALERT_TRANSITIONS: Partial<Record<ReviewStatus, ReviewStatus[]>> = {
  PENDING_REVIEW: ['INVESTIGATING', 'CONFIRMED_FRAUD', 'CLEARED', 'ESCALATED'],
  INVESTIGATING: ['CONFIRMED_FRAUD', 'CLEARED', 'PENDING_REVIEW', 'ESCALATED', 'CLOSED'],
  UNDER_INVESTIGATION: ['CONFIRMED_FRAUD', 'CLEARED', 'ESCALATED', 'CLOSED'],
  OPEN: ['INVESTIGATING', 'CONFIRMED_FRAUD', 'CLEARED', 'ESCALATED', 'CLOSED'],
  ESCALATED: ['INVESTIGATING', 'CONFIRMED_FRAUD', 'CLEARED', 'CLOSED'],
  CONFIRMED_FRAUD: ['CLEARED', 'ESCALATED', 'CLOSED'],
  CLEARED: ['INVESTIGATING', 'OPEN', 'CLOSED'],
  CLOSED: ['OPEN', 'INVESTIGATING'],
};

const DISPOSITIONS = [
  '',
  'CONFIRMED_FRAUD',
  'CLEARED_LEGITIMATE',
  'FALSE_POSITIVE',
  'INSUFFICIENT_EVIDENCE',
  'REFERRED_TO_COMPLIANCE',
  'CLOSED',
];

export function AlertsCasesPage() {
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();

  const urlCaseId = searchParams.get('case_id') || '';
  const [activeTab, setActiveTab] = useState<'alerts' | 'cases'>(urlCaseId ? 'cases' : 'alerts');

  // Alert filters & multi-select
  const [alertPage, setAlertPage] = useState(1);
  const [alertPageSize] = useState(20);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [severityFilter, setSeverityFilter] = useState<string>('');
  const [selectedAlertIds, setSelectedAlertIds] = useState<string[]>([]);

  // Case filters
  const [caseSearch, setCaseSearch] = useState('');
  const [caseStatusFilter, setCaseStatusFilter] = useState('');
  const [caseOriginFilter, setCaseOriginFilter] = useState('');

  // Alert Review Transition Modal
  const [selectedAlertForReview, setSelectedAlertForReview] = useState<FraudAlertItem | null>(null);
  const [targetStatus, setTargetStatus] = useState<ReviewStatus>('INVESTIGATING');
  const [actorName, setActorName] = useState('Senior Fraud Investigator');
  const [reviewNotes, setReviewNotes] = useState('');

  // Create Case Modal (Manual or Multi-Alert)
  const [createCaseOpen, setCreateCaseOpen] = useState(false);
  const [newCaseTitle, setNewCaseTitle] = useState('');
  const [newCaseSummary, setNewCaseSummary] = useState('');
  const [newCasePriority, setNewCasePriority] = useState<CasePriority>('HIGH');
  const [newCaseAssignee, setNewCaseAssignee] = useState('');

  // Selected Case Workspace
  const [activeCaseId, setActiveCaseId] = useState<string>(urlCaseId);
  const [caseNextStatus, setCaseNextStatus] = useState<ReviewStatus>('INVESTIGATING');
  const [caseTransitionNote, setCaseTransitionNote] = useState('');
  const [caseDisposition, setCaseDisposition] = useState('');
  const [noteInput, setNoteInput] = useState('');
  const [editAssignee, setEditAssignee] = useState('');
  const [editPriority, setEditPriority] = useState<CasePriority>('MEDIUM');
  const [evidenceType, setEvidenceType] = useState('TRANSACTION');
  const [evidenceRef, setEvidenceRef] = useState('');

  // Transaction Drawer
  const [selectedTxn, setSelectedTxn] = useState<TransactionDetailResponse | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    if (urlCaseId) {
      setActiveTab('cases');
      setActiveCaseId(urlCaseId);
    }
  }, [urlCaseId]);

  const {
    data: alertsData,
    isLoading: alertsLoading,
    isFetching: alertsFetching,
    refetch: refetchAlerts,
  } = useQuery({
    queryKey: ['stream-alerts', alertPage, alertPageSize, statusFilter, severityFilter],
    queryFn: () =>
      fraudApi.getStreamAlerts({
        page: alertPage,
        page_size: alertPageSize,
        status: statusFilter || undefined,
        severity: severityFilter || undefined,
      }),
  });

  const {
    data: casesData,
    isLoading: casesLoading,
    isFetching: casesFetching,
    refetch: refetchCases,
  } = useQuery({
    queryKey: ['investigation-cases', caseSearch, caseStatusFilter, caseOriginFilter],
    queryFn: () =>
      fraudApi.listReviewCases({
        search: caseSearch || undefined,
        status: caseStatusFilter || undefined,
        origin_type: caseOriginFilter || undefined,
        limit: 100,
      }),
  });

  const {
    data: caseDetail,
    isLoading: caseDetailLoading,
    refetch: refetchCaseDetail,
  } = useQuery({
    queryKey: ['case-detail', activeCaseId],
    queryFn: () => fraudApi.getReviewCaseDetail(activeCaseId),
    enabled: !!activeCaseId,
  });

  useEffect(() => {
    if (caseDetail) {
      if (caseDetail.allowed_transitions && caseDetail.allowed_transitions.length > 0) {
        setCaseNextStatus(caseDetail.allowed_transitions[0]);
      }
      setEditAssignee(caseDetail.assignee || '');
      setEditPriority((caseDetail.priority as CasePriority) || 'MEDIUM');
      setCaseDisposition(caseDetail.disposition || '');
    }
  }, [caseDetail]);

  const invalidateCaseAndAlertQueries = () => {
    queryClient.invalidateQueries({ queryKey: ['stream-alerts'] });
    queryClient.invalidateQueries({ queryKey: ['investigation-cases'] });
    queryClient.invalidateQueries({ queryKey: ['case-detail'] });
    queryClient.invalidateQueries({ queryKey: ['investigation-transactions'] });
    queryClient.invalidateQueries({ queryKey: ['streamMetrics'] });
  };

  // Alert review mutation
  const reviewMutation = useMutation({
    mutationFn: ({
      alertId,
      payload,
    }: {
      alertId: string;
      payload: { status: ReviewStatus; actor?: string; notes?: string };
    }) => fraudApi.reviewAlert(alertId, payload),
    onSuccess: () => {
      setSelectedAlertForReview(null);
      setReviewNotes('');
      toast.success('Alert Updated', 'Status transition and audit log persisted.');
      invalidateCaseAndAlertQueries();
    },
    onError: (err) => {
      toast.error('Transition Failed', err instanceof Error ? err.message : 'Unable to transition alert');
    },
  });

  // Create case mutation
  const createCaseMutation = useMutation({
    mutationFn: () =>
      fraudApi.createCase({
        title:
          newCaseTitle.trim() ||
          (selectedAlertIds.length > 0
            ? `Consolidated Alert Investigation (${selectedAlertIds.length} alerts)`
            : 'Manual Fraud Investigation'),
        summary: newCaseSummary.trim() || undefined,
        origin_type:
          selectedAlertIds.length > 1
            ? 'MULTI_ALERT'
            : selectedAlertIds.length === 1
            ? 'ALERT'
            : 'MANUAL',
        priority: newCasePriority,
        assignee: newCaseAssignee.trim() || undefined,
        actor: actorName.trim() || 'analyst',
        alert_ids: selectedAlertIds,
      }),
    onSuccess: (created) => {
      setCreateCaseOpen(false);
      setNewCaseTitle('');
      setNewCaseSummary('');
      setSelectedAlertIds([]);
      setActiveTab('cases');
      setActiveCaseId(created.case_id);
      setSearchParams({ case_id: created.case_id });
      toast.success('Investigation Case Created', `Opened ${created.case_reference}`);
      invalidateCaseAndAlertQueries();
    },
    onError: (err) => {
      toast.error('Case Creation Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  // Case workspace mutations
  const caseTransitionMutation = useMutation({
    mutationFn: () =>
      fraudApi.transitionCase(activeCaseId, {
        status: caseNextStatus,
        actor: actorName.trim() || 'analyst',
        notes: caseTransitionNote.trim() || undefined,
        disposition: caseDisposition || undefined,
      }),
    onSuccess: () => {
      setCaseTransitionNote('');
      toast.success('Case Transitioned', `Status moved to ${caseNextStatus}`);
      invalidateCaseAndAlertQueries();
    },
    onError: (err) => {
      toast.error('Transition Rejected', err instanceof Error ? err.message : 'Invalid transition');
    },
  });

  const updateMetaMutation = useMutation({
    mutationFn: () =>
      fraudApi.updateCaseMetadata(activeCaseId, {
        actor: actorName.trim() || 'analyst',
        priority: editPriority,
        assignee: editAssignee,
        disposition: caseDisposition || undefined,
      }),
    onSuccess: () => {
      toast.success('Case Updated', 'Priority, assignee, and disposition persisted.');
      invalidateCaseAndAlertQueries();
    },
    onError: (err) => {
      toast.error('Update Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  const addNoteMutation = useMutation({
    mutationFn: () =>
      fraudApi.addCaseNote(activeCaseId, {
        author: actorName.trim() || 'analyst',
        content: noteInput.trim(),
      }),
    onSuccess: () => {
      setNoteInput('');
      toast.success('Note Added', 'Recorded in case timeline.');
      invalidateCaseAndAlertQueries();
    },
    onError: (err) => {
      toast.error('Failed to Add Note', err instanceof Error ? err.message : 'Error');
    },
  });

  const linkEvidenceMutation = useMutation({
    mutationFn: () =>
      fraudApi.linkCaseEvidence(activeCaseId, {
        evidence_type: evidenceType,
        reference_id: evidenceRef.trim(),
        actor: actorName.trim() || 'analyst',
      }),
    onSuccess: () => {
      setEvidenceRef('');
      toast.success('Evidence Linked', `Attached ${evidenceType} evidence to case.`);
      invalidateCaseAndAlertQueries();
    },
    onError: (err) => {
      toast.error('Link Failed', err instanceof Error ? err.message : 'Could not link evidence');
    },
  });

  const unlinkEvidenceMutation = useMutation({
    mutationFn: (evidenceId: string) =>
      fraudApi.unlinkCaseEvidence(activeCaseId, evidenceId, actorName.trim() || 'analyst'),
    onSuccess: () => {
      toast.info('Evidence Unlinked', 'Removal recorded in audit history.');
      invalidateCaseAndAlertQueries();
    },
    onError: (err) => {
      toast.error('Unlink Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  const exportCaseReportMutation = useMutation({
    mutationFn: () => fraudApi.exportCaseReport(activeCaseId),
    onSuccess: (rep) => {
      toast.success('Case Report Generated', `Dossier ${rep.report_id} ready for download.`);
      invalidateCaseAndAlertQueries();
      queryClient.invalidateQueries({ queryKey: ['generated-reports-list'] });
      window.open(fraudApi.getReportHtmlUrl(rep.report_id), '_blank', 'noopener,noreferrer');
    },
    onError: (err) => {
      toast.error('Report Export Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  const handleOpenTxn = async (txnId: string) => {
    try {
      const detail = await fraudApi.getTransactionDetail(txnId);
      setSelectedTxn(detail);
      setDrawerOpen(true);
    } catch (e) {
      toast.error('Transaction Load Failed', e instanceof Error ? e.message : 'Not found');
    }
  };

  const toggleAlertSelect = (alertId: string) => {
    setSelectedAlertIds((prev) =>
      prev.includes(alertId) ? prev.filter((id) => id !== alertId) : [...prev, alertId]
    );
  };

  const currentAlertStatus = (selectedAlertForReview?.status as ReviewStatus) || 'PENDING_REVIEW';
  const availableNextStatuses = ALERT_TRANSITIONS[currentAlertStatus] || ['INVESTIGATING', 'CONFIRMED_FRAUD', 'CLEARED'];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <AlertTriangle className="text-amber-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Alerts & Investigation Case Management</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Triage triggered alerts, consolidate multi-entity evidence into relational cases, and record validated dispositions with immutable audit trails.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center p-1 rounded-lg bg-slate-900 border border-slate-800 text-xs">
            <button
              onClick={() => setActiveTab('alerts')}
              className={`px-3 py-1.5 rounded-md font-semibold transition ${
                activeTab === 'alerts' ? 'bg-cyan-600 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Triggered Alerts ({alertsData?.total ?? 0})
            </button>
            <button
              onClick={() => setActiveTab('cases')}
              className={`px-3 py-1.5 rounded-md font-semibold transition ${
                activeTab === 'cases' ? 'bg-cyan-600 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Investigation Cases ({casesData?.length ?? 0})
            </button>
          </div>

          <button
            onClick={() => {
              setCreateCaseOpen(true);
            }}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold transition"
          >
            <FolderPlus size={14} />
            {selectedAlertIds.length > 0 ? `Create Case (${selectedAlertIds.length} Alerts)` : 'New Case'}
          </button>

          <button
            onClick={() => {
              refetchAlerts();
              refetchCases();
              if (activeCaseId) refetchCaseDetail();
            }}
            disabled={alertsFetching || casesFetching}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-white hover:bg-slate-800 transition"
          >
            <RefreshCw size={14} className={alertsFetching || casesFetching ? 'animate-spin text-cyan-400' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* ALERTS TAB */}
      {activeTab === 'alerts' && (
        <div className="space-y-4">
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-slate-400 font-semibold flex items-center gap-1.5">
                <Filter size={14} /> Filter Queue:
              </span>
              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setAlertPage(1);
                }}
                className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-slate-200"
              >
                <option value="">All Statuses</option>
                <option value="PENDING_REVIEW">Pending Review</option>
                <option value="INVESTIGATING">Investigating</option>
                <option value="ESCALATED">Escalated</option>
                <option value="CONFIRMED_FRAUD">Confirmed Fraud</option>
                <option value="CLEARED">Cleared</option>
                <option value="CLOSED">Closed</option>
              </select>

              <select
                value={severityFilter}
                onChange={(e) => {
                  setSeverityFilter(e.target.value);
                  setAlertPage(1);
                }}
                className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-slate-200"
              >
                <option value="">All Severities</option>
                <option value="CRITICAL">Critical</option>
                <option value="HIGH">High</option>
                <option value="MEDIUM">Medium</option>
              </select>
            </div>

            <div className="text-slate-400 font-mono text-[11px]">
              Total: <span className="text-slate-200 font-bold">{alertsData?.total ?? 0}</span>
              {selectedAlertIds.length > 0 && (
                <span className="ml-3 text-cyan-400 font-bold">{selectedAlertIds.length} selected</span>
              )}
            </div>
          </div>

          <div className="border border-slate-800 rounded-xl bg-slate-900/40 overflow-hidden shadow-lg">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                    <th className="py-3 px-3 w-8">Sel</th>
                    <th className="py-3 px-4">Alert ID</th>
                    <th className="py-3 px-4">Severity</th>
                    <th className="py-3 px-4">Score / Decision</th>
                    <th className="py-3 px-4">Transaction / Entities</th>
                    <th className="py-3 px-4">Linked Case</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                  {alertsLoading && <TableSkeleton rows={6} cols={8} />}

                  {!alertsLoading && (!alertsData?.alerts || alertsData.alerts.length === 0) && (
                    <tr>
                      <td colSpan={8} className="py-12">
                        <EmptyState
                          title="No alerts in queue"
                          description="No alerts match the selected filters. Start a live replay to generate alerts."
                        />
                      </td>
                    </tr>
                  )}

                  {!alertsLoading &&
                    alertsData?.alerts?.map((alert) => (
                      <tr key={alert.alert_id} className="hover:bg-slate-800/40 transition">
                        <td className="py-3 px-3">
                          <input
                            type="checkbox"
                            checked={selectedAlertIds.includes(alert.alert_id)}
                            onChange={() => toggleAlertSelect(alert.alert_id)}
                            className="accent-cyan-500"
                            aria-label={`Select alert ${alert.alert_id}`}
                          />
                        </td>
                        <td className="py-3 px-4">
                          <span className="font-bold text-slate-200">{alert.alert_id}</span>
                          <div className="text-[10px] text-slate-500 font-sans">
                            {new Date(alert.created_at).toLocaleString()}
                          </div>
                        </td>
                        <td className="py-3 px-4">
                          <PriorityBadge priority={alert.severity} />
                        </td>
                        <td className="py-3 px-4">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-slate-100">{alert.score?.toFixed(4)}</span>
                            <DecisionBadge decision={alert.decision || 'FRAUD'} />
                          </div>
                        </td>
                        <td className="py-3 px-4">
                          <button
                            onClick={() => handleOpenTxn(alert.event_id)}
                            className="text-cyan-400 hover:underline flex items-center gap-1 font-semibold"
                          >
                            <span>{alert.source_txn_id || alert.event_id}</span>
                            <ExternalLink size={10} />
                          </button>
                          <div className="text-[10px] text-slate-400 font-sans">
                            Acc: {alert.account_id || 'N/A'} • Mer: {alert.merchant_id || 'N/A'}
                            {alert.amount !== null && alert.amount !== undefined ? ` • $${alert.amount.toFixed(2)}` : ''}
                          </div>
                        </td>
                        <td className="py-3 px-4">
                          {alert.case_id ? (
                            <button
                              onClick={() => {
                                setActiveCaseId(alert.case_id!);
                                setSearchParams({ case_id: alert.case_id! });
                                setActiveTab('cases');
                              }}
                              className="text-cyan-400 hover:underline font-bold"
                            >
                              {alert.case_reference || alert.case_id}
                            </button>
                          ) : (
                            <span className="text-slate-500">Unlinked</span>
                          )}
                        </td>
                        <td className="py-3 px-4">
                          <ReviewStatusBadge status={alert.status} />
                        </td>
                        <td className="py-3 px-4 text-right">
                          <button
                            onClick={() => {
                              setSelectedAlertForReview(alert);
                              const allowed = ALERT_TRANSITIONS[alert.status] || ['INVESTIGATING'];
                              setTargetStatus(allowed[0]);
                              setReviewNotes('');
                            }}
                            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-cyan-600 hover:text-white text-slate-200 text-xs font-sans transition inline-flex items-center gap-1"
                          >
                            <UserCheck size={12} /> Review
                          </button>
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>

            {alertsData && alertsData.total > alertPageSize && (
              <div className="px-4 py-3 border-t border-slate-800 bg-slate-950/80 flex items-center justify-between text-xs text-slate-400">
                <div>
                  Showing {(alertPage - 1) * alertPageSize + 1} to{' '}
                  {Math.min(alertPage * alertPageSize, alertsData.total)} of {alertsData.total}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setAlertPage((p) => Math.max(1, p - 1))}
                    disabled={alertPage <= 1}
                    className="p-1 rounded border border-slate-800 bg-slate-900 disabled:opacity-40 text-slate-200"
                  >
                    <ChevronLeft size={16} />
                  </button>
                  <span className="font-mono text-slate-200 px-2">Page {alertPage}</span>
                  <button
                    onClick={() => setAlertPage((p) => p + 1)}
                    disabled={alertPage * alertPageSize >= alertsData.total}
                    className="p-1 rounded border border-slate-800 bg-slate-900 disabled:opacity-40 text-slate-200"
                  >
                    <ChevronRight size={16} />
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* CASES TAB: Queue + Split Case Investigation Workspace */}
      {activeTab === 'cases' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Left: Case List & Filters */}
          <div className={`${activeCaseId ? 'lg:col-span-5' : 'lg:col-span-12'} space-y-3`}>
            <div className="p-3 rounded-xl border border-slate-800 bg-slate-900/60 flex flex-wrap gap-2 text-xs">
              <div className="relative flex-1 min-w-[160px]">
                <Search className="absolute left-2.5 top-2 text-slate-500" size={14} />
                <input
                  type="text"
                  placeholder="Search reference or title..."
                  value={caseSearch}
                  onChange={(e) => setCaseSearch(e.target.value)}
                  className="w-full pl-8 pr-3 py-1.5 bg-slate-950 border border-slate-800 rounded-lg text-slate-200 font-mono"
                />
              </div>
              <select
                value={caseStatusFilter}
                onChange={(e) => setCaseStatusFilter(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5 text-slate-200"
              >
                <option value="">All Statuses</option>
                <option value="NEW">NEW</option>
                <option value="OPEN">OPEN</option>
                <option value="PENDING_REVIEW">PENDING_REVIEW</option>
                <option value="INVESTIGATING">INVESTIGATING</option>
                <option value="UNDER_INVESTIGATION">UNDER_INVESTIGATION</option>
                <option value="ESCALATED">ESCALATED</option>
                <option value="CONFIRMED_FRAUD">CONFIRMED_FRAUD</option>
                <option value="CLEARED">CLEARED</option>
                <option value="CLOSED">CLOSED</option>
              </select>
              <select
                value={caseOriginFilter}
                onChange={(e) => setCaseOriginFilter(e.target.value)}
                className="bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-1.5 text-slate-200"
              >
                <option value="">All Origins</option>
                <option value="ALERT">ALERT</option>
                <option value="MULTI_ALERT">MULTI_ALERT</option>
                <option value="TRANSACTION">TRANSACTION</option>
                <option value="GRAPH_CLUSTER">GRAPH_CLUSTER</option>
                <option value="MANUAL">MANUAL</option>
              </select>
            </div>

            <div className="border border-slate-800 rounded-xl bg-slate-900/40 overflow-hidden shadow-lg">
              <div className="overflow-x-auto max-h-[680px] overflow-y-auto custom-scrollbar">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-800 bg-slate-950/90 text-[11px] uppercase tracking-wider text-slate-400 font-semibold sticky top-0">
                      <th className="py-2.5 px-3">Reference</th>
                      <th className="py-2.5 px-3">Title / Origin</th>
                      <th className="py-2.5 px-3">Priority</th>
                      <th className="py-2.5 px-3">Status</th>
                      {!activeCaseId && <th className="py-2.5 px-3">Evidence</th>}
                      {!activeCaseId && <th className="py-2.5 px-3">Assignee</th>}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 text-xs">
                    {casesLoading && <TableSkeleton rows={5} cols={activeCaseId ? 4 : 6} />}
                    {!casesLoading && (!casesData || casesData.length === 0) && (
                      <tr>
                        <td colSpan={6} className="py-10">
                          <EmptyState
                            title="No investigation cases found"
                            description="Create a case manually, from selected alerts, from a transaction, or from a graph cluster."
                          />
                        </td>
                      </tr>
                    )}
                    {!casesLoading &&
                      casesData?.map((c) => (
                        <tr
                          key={c.case_id}
                          onClick={() => {
                            setActiveCaseId(c.case_id);
                            setSearchParams({ case_id: c.case_id });
                          }}
                          className={`hover:bg-slate-800/40 cursor-pointer transition ${
                            activeCaseId === c.case_id ? 'bg-cyan-950/30' : ''
                          }`}
                        >
                          <td className="py-2.5 px-3 font-mono font-bold text-cyan-400 whitespace-nowrap">
                            {c.case_reference}
                          </td>
                          <td className="py-2.5 px-3">
                            <div className="font-semibold text-slate-200 truncate max-w-[200px]">{c.title}</div>
                            <div className="text-[10px] font-mono text-slate-500">{c.origin_type}</div>
                          </td>
                          <td className="py-2.5 px-3">
                            <PriorityBadge priority={c.priority} />
                          </td>
                          <td className="py-2.5 px-3">
                            <ReviewStatusBadge status={c.status} />
                          </td>
                          {!activeCaseId && (
                            <td className="py-2.5 px-3 font-mono text-[11px] text-slate-400">
                              {c.alerts_count ?? 0}A / {c.transactions_count ?? 0}T / {c.entities_count ?? 0}E
                            </td>
                          )}
                          {!activeCaseId && (
                            <td className="py-2.5 px-3 text-slate-300">{c.assignee || 'Unassigned'}</td>
                          )}
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          {/* Right: Full Case Investigation Workspace */}
          {activeCaseId && (
            <div className="lg:col-span-7 border border-slate-800 rounded-xl bg-slate-900/70 p-5 space-y-5 shadow-2xl">
              {caseDetailLoading || !caseDetail ? (
                <div className="py-16 text-center text-xs text-slate-400">
                  <RefreshCw className="animate-spin inline-block mr-2 text-cyan-400" size={16} />
                  Loading investigation workspace...
                </div>
              ) : (
                <>
                  {/* Case Overview Header */}
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 border-b border-slate-800 pb-4">
                    <div className="space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <Briefcase size={16} className="text-cyan-400" />
                        <span className="font-mono font-bold text-cyan-400 text-sm">
                          {caseDetail.case_reference}
                        </span>
                        <ReviewStatusBadge status={caseDetail.status} />
                        <PriorityBadge priority={caseDetail.priority} />
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                          {caseDetail.origin_type}
                        </span>
                      </div>
                      <h2 className="text-base font-bold text-slate-100">{caseDetail.title}</h2>
                      <p className="text-xs text-slate-400">
                        {caseDetail.summary || 'No case summary recorded.'}
                      </p>
                      <div className="text-[11px] font-mono text-slate-500">
                        Created: {new Date(caseDetail.created_at).toLocaleString()} • Updated:{' '}
                        {new Date(caseDetail.updated_at).toLocaleString()}
                        {caseDetail.disposition && (
                          <span className="ml-2 text-amber-300">• Disposition: {caseDetail.disposition}</span>
                        )}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 shrink-0">
                      <button
                        onClick={() => exportCaseReportMutation.mutate()}
                        disabled={exportCaseReportMutation.isPending}
                        className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-cyan-600 text-slate-200 hover:text-white text-xs font-semibold flex items-center gap-1.5"
                      >
                        <FileText size={13} /> Export Dossier
                      </button>
                      <button
                        onClick={async () => {
                          await fraudApi.buildGraph({ scope_type: 'case', scope_id: caseDetail.case_id, case_id: caseDetail.case_id });
                          navigate('/graph');
                        }}
                        className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-purple-600 text-slate-200 hover:text-white text-xs font-semibold flex items-center gap-1.5"
                      >
                        <GitBranch size={13} /> Case Graph
                      </button>
                      <button
                        onClick={() => {
                          setActiveCaseId('');
                          setSearchParams({});
                        }}
                        className="px-2.5 py-1.5 rounded-lg border border-slate-700 text-xs text-slate-400 hover:text-white"
                      >
                        Close Panel
                      </button>
                    </div>
                  </div>

                  {/* Lifecycle Transition + Metadata Controls */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                    {/* Transition Card */}
                    <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800 space-y-2.5">
                      <div className="font-bold text-slate-200 uppercase tracking-wider text-[11px]">
                        Lifecycle Status Transition
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <select
                          value={caseNextStatus}
                          onChange={(e) => setCaseNextStatus(e.target.value as ReviewStatus)}
                          className="bg-slate-900 border border-slate-800 rounded px-2 py-1.5 text-slate-100 font-mono"
                        >
                          {caseDetail.allowed_transitions.map((st) => (
                            <option key={st} value={st}>
                              {st}
                            </option>
                          ))}
                        </select>
                        <select
                          value={caseDisposition}
                          onChange={(e) => setCaseDisposition(e.target.value)}
                          className="bg-slate-900 border border-slate-800 rounded px-2 py-1.5 text-slate-100 font-mono"
                        >
                          {DISPOSITIONS.map((d) => (
                            <option key={d} value={d}>
                              {d || '-- Disposition --'}
                            </option>
                          ))}
                        </select>
                      </div>
                      <input
                        type="text"
                        placeholder="Transition reason / audit note..."
                        value={caseTransitionNote}
                        onChange={(e) => setCaseTransitionNote(e.target.value)}
                        className="w-full bg-slate-900 border border-slate-800 rounded px-2.5 py-1.5 text-slate-100"
                      />
                      <button
                        onClick={() => caseTransitionMutation.mutate()}
                        disabled={caseTransitionMutation.isPending || caseDetail.allowed_transitions.length === 0}
                        className="w-full py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-40 text-white font-semibold"
                      >
                        Apply Status Transition
                      </button>
                    </div>

                    {/* Assignment & Priority Card */}
                    <div className="p-3.5 rounded-xl bg-slate-950/70 border border-slate-800 space-y-2.5">
                      <div className="font-bold text-slate-200 uppercase tracking-wider text-[11px]">
                        Assignment & Priority
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <select
                          value={editPriority}
                          onChange={(e) => setEditPriority(e.target.value as CasePriority)}
                          className="bg-slate-900 border border-slate-800 rounded px-2 py-1.5 text-slate-100"
                        >
                          <option value="LOW">LOW</option>
                          <option value="MEDIUM">MEDIUM</option>
                          <option value="HIGH">HIGH</option>
                          <option value="CRITICAL">CRITICAL</option>
                        </select>
                        <input
                          type="text"
                          placeholder="Assignee..."
                          value={editAssignee}
                          onChange={(e) => setEditAssignee(e.target.value)}
                          className="bg-slate-900 border border-slate-800 rounded px-2.5 py-1.5 text-slate-100"
                        />
                      </div>
                      <input
                        type="text"
                        placeholder="Actor name..."
                        value={actorName}
                        onChange={(e) => setActorName(e.target.value)}
                        className="w-full bg-slate-900 border border-slate-800 rounded px-2.5 py-1.5 text-slate-100 font-mono"
                      />
                      <button
                        onClick={() => updateMetaMutation.mutate()}
                        disabled={updateMetaMutation.isPending}
                        className="w-full py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-100 font-semibold"
                      >
                        Save Assignment & Priority
                      </button>
                    </div>
                  </div>

                  {/* Linked Evidence Grid */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                    {/* Linked Alerts & Transactions */}
                    <div className="p-3.5 rounded-xl bg-slate-950/50 border border-slate-800 space-y-2.5">
                      <div className="font-bold text-slate-300 uppercase tracking-wider text-[11px]">
                        Linked Alerts ({caseDetail.alerts.length}) & Transactions ({caseDetail.transactions.length})
                      </div>
                      <div className="space-y-1.5 max-h-40 overflow-y-auto custom-scrollbar">
                        {caseDetail.alerts.map((al) => (
                          <div
                            key={al.alert_id}
                            className="p-2 rounded bg-slate-900 border border-slate-800 flex items-center justify-between font-mono text-[11px]"
                          >
                            <span className="text-amber-300 font-bold">{al.alert_id}</span>
                            <span className="text-rose-400">{al.score.toFixed(4)}</span>
                          </div>
                        ))}
                        {caseDetail.transactions.map((tx) => (
                          <button
                            key={tx.transaction_id}
                            onClick={() => handleOpenTxn(tx.transaction_id)}
                            className="w-full p-2 rounded bg-slate-900 border border-slate-800 hover:border-cyan-600 flex items-center justify-between font-mono text-[11px]"
                          >
                            <span className="text-cyan-400 font-bold">{tx.source_txn_id || tx.transaction_id}</span>
                            <span className="text-slate-300">
                              {tx.amount !== undefined ? `$${tx.amount.toFixed(2)}` : ''}{' '}
                              {tx.score !== undefined ? `(${tx.score.toFixed(3)})` : ''}
                            </span>
                          </button>
                        ))}
                      </div>
                    </div>

                    {/* Linked Entities & Link Evidence Form */}
                    <div className="p-3.5 rounded-xl bg-slate-950/50 border border-slate-800 space-y-2.5">
                      <div className="font-bold text-slate-300 uppercase tracking-wider text-[11px]">
                        Entities ({caseDetail.accounts.length} Acc, {caseDetail.merchants.length} Mer,{' '}
                        {caseDetail.graph_clusters.length} Clusters)
                      </div>
                      <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto">
                        {caseDetail.accounts.map((a) => (
                          <button
                            key={a.entity_id}
                            onClick={() => navigate(`/graph?node=${encodeURIComponent(`acc:${a.entity_id}`)}`)}
                            className="px-2 py-0.5 rounded bg-sky-950/60 border border-sky-800/60 text-sky-300 font-mono text-[10px]"
                          >
                            Acc: {a.entity_id}
                          </button>
                        ))}
                        {caseDetail.merchants.map((m) => (
                          <button
                            key={m.entity_id}
                            onClick={() => navigate(`/graph?node=${encodeURIComponent(`mer:${m.entity_id}`)}`)}
                            className="px-2 py-0.5 rounded bg-purple-950/60 border border-purple-800/60 text-purple-300 font-mono text-[10px]"
                          >
                            Mer: {m.entity_id}
                          </button>
                        ))}
                        {caseDetail.graph_clusters.map((gc) => (
                          <span
                            key={gc.entity_id}
                            className="px-2 py-0.5 rounded bg-rose-950/60 border border-rose-800/60 text-rose-300 font-mono text-[10px]"
                          >
                            Cluster: {gc.entity_id}
                          </span>
                        ))}
                      </div>

                      {/* Link new evidence */}
                      <div className="flex gap-1.5 pt-1 border-t border-slate-800">
                        <select
                          value={evidenceType}
                          onChange={(e) => setEvidenceType(e.target.value)}
                          className="bg-slate-900 border border-slate-800 rounded px-2 py-1 text-[11px]"
                        >
                          <option value="TRANSACTION">Txn</option>
                          <option value="ALERT">Alert</option>
                          <option value="ACCOUNT">Account</option>
                          <option value="MERCHANT">Merchant</option>
                        </select>
                        <input
                          type="text"
                          placeholder="Reference ID..."
                          value={evidenceRef}
                          onChange={(e) => setEvidenceRef(e.target.value)}
                          className="flex-1 bg-slate-900 border border-slate-800 rounded px-2 py-1 font-mono text-[11px]"
                        />
                        <button
                          onClick={() => linkEvidenceMutation.mutate()}
                          disabled={!evidenceRef.trim() || linkEvidenceMutation.isPending}
                          className="px-2.5 py-1 rounded bg-slate-800 hover:bg-cyan-600 text-slate-200 hover:text-white flex items-center gap-1"
                        >
                          <Link2 size={11} /> Link
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Evidence Items with Unlink + Notes */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                    <div className="p-3.5 rounded-xl bg-slate-950/50 border border-slate-800 space-y-2">
                      <div className="font-bold text-slate-300 uppercase tracking-wider text-[11px]">
                        Evidence Log ({caseDetail.evidence_items.length})
                      </div>
                      <div className="space-y-1.5 max-h-36 overflow-y-auto custom-scrollbar">
                        {caseDetail.evidence_items.map((ev) => (
                          <div
                            key={ev.evidence_id}
                            className="p-2 rounded bg-slate-900 border border-slate-800 flex items-center justify-between gap-2 text-[11px]"
                          >
                            <div className="min-w-0">
                              <span className="text-[10px] font-mono text-cyan-400 mr-1.5">[{ev.evidence_type}]</span>
                              <span className="text-slate-200 truncate">{ev.title}</span>
                            </div>
                            <button
                              onClick={() => unlinkEvidenceMutation.mutate(ev.evidence_id)}
                              className="text-slate-500 hover:text-rose-400 shrink-0"
                              title="Unlink evidence"
                            >
                              <Trash2 size={12} />
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="p-3.5 rounded-xl bg-slate-950/50 border border-slate-800 space-y-2">
                      <div className="font-bold text-slate-300 uppercase tracking-wider text-[11px]">
                        Investigator Notes ({caseDetail.notes_list.length})
                      </div>
                      <div className="flex gap-1.5">
                        <input
                          type="text"
                          placeholder="Add forensic note..."
                          value={noteInput}
                          onChange={(e) => setNoteInput(e.target.value)}
                          className="flex-1 bg-slate-900 border border-slate-800 rounded px-2.5 py-1.5 text-slate-100"
                        />
                        <button
                          onClick={() => addNoteMutation.mutate()}
                          disabled={!noteInput.trim() || addNoteMutation.isPending}
                          className="px-3 py-1.5 rounded bg-cyan-600 hover:bg-cyan-500 text-white font-semibold flex items-center gap-1"
                        >
                          <MessageSquarePlus size={12} /> Add
                        </button>
                      </div>
                      <div className="space-y-1.5 max-h-28 overflow-y-auto custom-scrollbar">
                        {caseDetail.notes_list.map((n) => (
                          <div key={n.note_id} className="p-2 rounded bg-slate-900 border border-slate-800 text-[11px]">
                            <div className="flex justify-between text-slate-400 text-[10px] font-mono">
                              <span>{n.author}</span>
                              <span>{new Date(n.created_at).toLocaleString()}</span>
                            </div>
                            <p className="text-slate-200 mt-0.5">{n.content}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Audit Timeline */}
                  <div className="p-3.5 rounded-xl bg-slate-950/50 border border-slate-800 space-y-2 text-xs">
                    <div className="font-bold text-slate-300 uppercase tracking-wider text-[11px] flex items-center gap-1.5">
                      <History size={13} className="text-cyan-400" />
                      Immutable Investigation Timeline ({caseDetail.history.length})
                    </div>
                    <div className="space-y-1.5 max-h-48 overflow-y-auto custom-scrollbar">
                      {caseDetail.history.map((h) => (
                        <div
                          key={h.history_id}
                          className="p-2 rounded bg-slate-900 border border-slate-800/80 text-[11px] flex flex-col gap-0.5"
                        >
                          <div className="flex items-center justify-between font-mono">
                            <div>
                              <span className="text-cyan-400 mr-2">[{h.event_type}]</span>
                              <span className="text-slate-400">{h.old_status}</span>
                              <span className="text-cyan-400 mx-1">→</span>
                              <span className="font-bold text-slate-100">{h.new_status}</span>
                            </div>
                            <span className="text-[10px] text-slate-500">
                              {h.actor} • {new Date(h.timestamp).toLocaleString()}
                            </span>
                          </div>
                          {h.notes && <div className="text-slate-300 italic">{h.notes}</div>}
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      )}

      {/* Alert Review Transition Modal */}
      <Modal
        isOpen={!!selectedAlertForReview}
        onClose={() => setSelectedAlertForReview(null)}
        title={`Review Alert: ${selectedAlertForReview?.alert_id || ''}`}
      >
        <div className="space-y-4 text-xs">
          <div className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-slate-400 font-mono">Current Status:</span>
              <ReviewStatusBadge status={currentAlertStatus} />
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400 font-mono">Model Score:</span>
              <span className="font-bold text-rose-400 font-mono">
                {selectedAlertForReview?.score?.toFixed(4)}
              </span>
            </div>
          </div>

          <div>
            <label className="block text-slate-300 font-semibold mb-1">Target Status</label>
            <select
              value={targetStatus}
              onChange={(e) => setTargetStatus(e.target.value as ReviewStatus)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 font-semibold"
            >
              {availableNextStatuses.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-slate-300 font-semibold mb-1">Reviewer / Actor</label>
            <input
              type="text"
              value={actorName}
              onChange={(e) => setActorName(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 font-mono"
            />
          </div>

          <div>
            <label className="block text-slate-300 font-semibold mb-1">Investigation Notes</label>
            <textarea
              rows={3}
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
            />
          </div>

          <div className="flex justify-end gap-2 pt-3 border-t border-slate-800">
            <button
              onClick={() => setSelectedAlertForReview(null)}
              className="px-3 py-1.5 rounded-lg border border-slate-800 text-slate-300 font-semibold"
            >
              Cancel
            </button>
            <button
              onClick={() => {
                if (!selectedAlertForReview) return;
                reviewMutation.mutate({
                  alertId: selectedAlertForReview.alert_id,
                  payload: {
                    status: targetStatus,
                    actor: actorName.trim() || 'Investigator',
                    notes: reviewNotes.trim() || undefined,
                  },
                });
              }}
              disabled={reviewMutation.isPending}
              className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold"
            >
              {reviewMutation.isPending ? 'Saving...' : 'Confirm Transition'}
            </button>
          </div>
        </div>
      </Modal>

      {/* Create Case Modal */}
      <Modal
        isOpen={createCaseOpen}
        onClose={() => setCreateCaseOpen(false)}
        title={
          selectedAlertIds.length > 0
            ? `Create Case from ${selectedAlertIds.length} Alert(s)`
            : 'Create Manual Investigation Case'
        }
      >
        <div className="space-y-4 text-xs">
          <div>
            <label className="block text-slate-300 font-semibold mb-1">Case Title</label>
            <input
              type="text"
              value={newCaseTitle}
              onChange={(e) => setNewCaseTitle(e.target.value)}
              placeholder="e.g., Coordinated High-Velocity Merchant Activity"
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-slate-300 font-semibold mb-1">Priority</label>
              <select
                value={newCasePriority}
                onChange={(e) => setNewCasePriority(e.target.value as CasePriority)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
              >
                <option value="CRITICAL">CRITICAL</option>
                <option value="HIGH">HIGH</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="LOW">LOW</option>
              </select>
            </div>
            <div>
              <label className="block text-slate-300 font-semibold mb-1">Assignee (Optional)</label>
              <input
                type="text"
                value={newCaseAssignee}
                onChange={(e) => setNewCaseAssignee(e.target.value)}
                placeholder="Analyst name"
                className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
              />
            </div>
          </div>
          <div>
            <label className="block text-slate-300 font-semibold mb-1">Investigation Summary</label>
            <textarea
              rows={3}
              value={newCaseSummary}
              onChange={(e) => setNewCaseSummary(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100"
            />
          </div>
          {selectedAlertIds.length > 0 && (
            <div className="p-2.5 rounded bg-slate-950 border border-slate-800 font-mono text-[11px] text-cyan-300">
              Linking alerts: {selectedAlertIds.join(', ')}
            </div>
          )}
          <div className="flex justify-end gap-2 pt-3 border-t border-slate-800">
            <button
              onClick={() => setCreateCaseOpen(false)}
              className="px-3 py-1.5 rounded-lg border border-slate-800 text-slate-300"
            >
              Cancel
            </button>
            <button
              onClick={() => createCaseMutation.mutate()}
              disabled={createCaseMutation.isPending}
              className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold flex items-center gap-1.5"
            >
              <AlertCircle size={13} />
              {createCaseMutation.isPending ? 'Creating...' : 'Create Case'}
            </button>
          </div>
        </div>
      </Modal>

      <TransactionDrawer
        transaction={selectedTxn}
        isOpen={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        onSelectRelatedTransaction={(id) => handleOpenTxn(id)}
      />
    </div>
  );
}
