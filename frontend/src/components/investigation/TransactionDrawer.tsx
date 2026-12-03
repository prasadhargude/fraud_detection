import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  X,
  ShieldAlert,
  Cpu,
  ExternalLink,
  FolderPlus,
  GitBranch,
  Briefcase,
  Lightbulb,
  Info,
} from 'lucide-react';
import { DecisionBadge, RiskTierBadge, ReviewStatusBadge } from '../common/Badge';
import { useToast } from '../common/ToastProvider';
import { fraudApi } from '../../services/endpoints';
import type { TransactionDetailResponse, TransactionExplanationResponse } from '../../types/api';

interface TransactionDrawerProps {
  transaction: TransactionDetailResponse | null;
  isOpen: boolean;
  onClose: () => void;
  onNavigateToGraph?: (nodeId: string) => void;
  onSelectRelatedTransaction?: (txnId: string) => void;
}

export function TransactionDrawer({
  transaction,
  isOpen,
  onClose,
  onNavigateToGraph,
  onSelectRelatedTransaction,
}: TransactionDrawerProps) {
  const navigate = useNavigate();
  const toast = useToast();
  const [explanation, setExplanation] = useState<TransactionExplanationResponse | null>(null);
  const [isExplaining, setIsExplaining] = useState(false);
  const [isCreatingCase, setIsCreatingCase] = useState(false);
  const [activeTab, setActiveTab] = useState<'features' | 'explanation' | 'provenance'>('features');

  useEffect(() => {
    setExplanation(null);
    setActiveTab('features');
  }, [transaction?.transaction_id]);

  if (!isOpen || !transaction) return null;

  const handleComputeExplanation = async () => {
    setIsExplaining(true);
    try {
      const res = await fraudApi.explainTransaction(transaction.transaction_id).catch(async () => {
        return fraudApi.explainPayload(transaction.raw_features, transaction.model_id);
      });
      setExplanation(res);
      setActiveTab('explanation');
    } catch (e) {
      toast.error('Explanation Failed', e instanceof Error ? e.message : 'Unable to compute SHAP');
    } finally {
      setIsExplaining(false);
    }
  };

  const handleOpenGraph = (nodeId: string) => {
    onClose();
    if (onNavigateToGraph) {
      onNavigateToGraph(nodeId);
    } else {
      navigate(`/graph?node=${encodeURIComponent(nodeId)}`);
    }
  };

  const handleCreateCase = async () => {
    setIsCreatingCase(true);
    try {
      const created = await fraudApi.createCase({
        title: `Txn Investigation: ${transaction.source_txn_id || transaction.transaction_id}`,
        summary: `Initiated from forensic transaction view (${transaction.decision}, score ${transaction.score.toFixed(4)}).`,
        origin_type: 'TRANSACTION',
        origin_ref: transaction.transaction_id,
        priority: transaction.score >= 0.8 ? 'CRITICAL' : transaction.score >= 0.6 ? 'HIGH' : 'MEDIUM',
        transaction_ids: [transaction.transaction_id],
        account_ids: transaction.account_id ? [transaction.account_id] : [],
        merchant_ids: transaction.merchant_id ? [transaction.merchant_id] : [],
        alert_ids: transaction.linked_alert ? [transaction.linked_alert.alert_id] : [],
      });
      toast.success('Investigation Case Created', `Reference ${created.case_reference}`);
      onClose();
      navigate(`/alerts?case_id=${encodeURIComponent(created.case_id)}`);
    } catch (e) {
      toast.error('Case Creation Failed', e instanceof Error ? e.message : 'Error creating case');
    } finally {
      setIsCreatingCase(false);
    }
  };

  const currentExplanation = explanation || transaction.explanation;
  const linkedCases = transaction.linked_cases || (transaction.linked_case ? [transaction.linked_case] : []);

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-sm animate-fade-in">
      <div className="w-full max-w-2xl h-full bg-slate-900 border-l border-slate-800 shadow-2xl flex flex-col overflow-hidden text-slate-100">
        {/* Drawer Header */}
        <div className="px-6 py-4 border-b border-slate-800 bg-slate-950/80 flex items-center justify-between gap-3">
          <div className="space-y-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 text-cyan-400 font-bold uppercase">
                {transaction.source_type}
              </span>
              <h2 className="text-base font-bold font-mono tracking-tight text-slate-100 truncate">
                {transaction.source_txn_id || transaction.transaction_id}
              </h2>
            </div>
            <div className="flex items-center gap-2 flex-wrap">
              <DecisionBadge decision={transaction.decision} />
              <RiskTierBadge tier={transaction.risk_tier} />
              <span className="text-xs text-slate-400 font-mono">
                Amount: <strong className="text-emerald-400">${transaction.amount.toFixed(2)}</strong>
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              onClick={handleCreateCase}
              disabled={isCreatingCase}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold transition disabled:opacity-50"
            >
              <FolderPlus size={14} />
              <span>{isCreatingCase ? 'Opening...' : 'Open Case'}</span>
            </button>
            <button
              onClick={onClose}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-slate-800 transition-colors"
              aria-label="Close transaction drawer"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        {/* Tab Navigation */}
        <div className="flex border-b border-slate-800 bg-slate-950/40 px-6">
          <button
            onClick={() => setActiveTab('features')}
            className={`py-3 px-4 text-xs font-semibold uppercase tracking-wider border-b-2 transition-colors ${
              activeTab === 'features'
                ? 'border-cyan-500 text-cyan-400'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            Features & Context
          </button>
          <button
            onClick={() => setActiveTab('explanation')}
            className={`py-3 px-4 text-xs font-semibold uppercase tracking-wider border-b-2 transition-colors flex items-center gap-1.5 ${
              activeTab === 'explanation'
                ? 'border-cyan-500 text-cyan-400'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            <Cpu size={14} />
            TreeSHAP
          </button>
          <button
            onClick={() => setActiveTab('provenance')}
            className={`py-3 px-4 text-xs font-semibold uppercase tracking-wider border-b-2 transition-colors ${
              activeTab === 'provenance'
                ? 'border-cyan-500 text-cyan-400'
                : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            Cases, Links & Audit
          </button>
        </div>

        {/* Drawer Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5 custom-scrollbar">
          {/* Model Score vs Confirmed Fraud Distinction */}
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-bold uppercase tracking-wider text-slate-400">Model Prediction Output</span>
              <span className="text-[11px] text-cyan-400 font-mono">
                {transaction.model_id} •{' '}
                {transaction.prediction_timestamp
                  ? new Date(transaction.prediction_timestamp).toLocaleString()
                  : 'Timestamp N/A'}
              </span>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
              <div className="p-2.5 rounded-lg bg-slate-900 border border-slate-800">
                <div className="text-[10px] text-slate-400 uppercase font-mono">Model Score</div>
                <div className="text-xl font-bold font-mono text-rose-400 mt-1">{transaction.score.toFixed(4)}</div>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-900 border border-slate-800">
                <div className="text-[10px] text-slate-400 uppercase font-mono">Model Decision</div>
                <div className="text-sm font-bold uppercase mt-1.5 text-slate-200">{transaction.decision}</div>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-900 border border-slate-800">
                <div className="text-[10px] text-slate-400 uppercase font-mono">Risk Tier</div>
                <div className="text-sm font-bold uppercase mt-1.5 text-slate-200">{transaction.risk_tier}</div>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-900 border border-slate-800">
                <div className="text-[10px] text-slate-400 uppercase font-mono">Latency</div>
                <div className="text-sm font-bold font-mono text-cyan-400 mt-1.5">
                  {transaction.latency_ms.toFixed(2)} ms
                </div>
              </div>
            </div>
            <div className="text-[11px] text-amber-300/90 bg-amber-950/20 border border-amber-900/40 rounded-lg px-3 py-2 flex items-center gap-2">
              <Info size={13} className="shrink-0" />
              <span>
                {transaction.prediction_vs_confirmed_note ||
                  'Model predictions are statistical estimates, NOT investigator-confirmed fraud.'}
              </span>
            </div>
          </div>

          {/* Entity Links Card */}
          <div className="rounded-xl border border-slate-800 bg-slate-950/40 p-4 flex flex-wrap items-center justify-between gap-3 text-xs font-mono">
            <div className="space-y-1">
              <div>
                <span className="text-slate-400">Account: </span>
                <strong className="text-cyan-300">{transaction.account_id || 'N/A'}</strong>
                {transaction.graph_context && (
                  <span className="text-slate-500 ml-2">
                    ({transaction.graph_context.account_txn_count} txns)
                  </span>
                )}
              </div>
              <div>
                <span className="text-slate-400">Merchant: </span>
                <strong className="text-purple-300">{transaction.merchant_id || 'N/A'}</strong>
                {transaction.graph_context && (
                  <span className="text-slate-500 ml-2">
                    ({transaction.graph_context.merchant_txn_count} txns)
                  </span>
                )}
              </div>
            </div>
            <div className="flex flex-wrap gap-2 font-sans">
              {transaction.account_id && (
                <button
                  onClick={() => handleOpenGraph(`acc:${transaction.account_id}`)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-cyan-600 text-xs text-slate-200 hover:text-white transition"
                >
                  <GitBranch size={12} />
                  Account Graph
                </button>
              )}
              {transaction.merchant_id && (
                <button
                  onClick={() => handleOpenGraph(`mer:${transaction.merchant_id}`)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-purple-600 text-xs text-slate-200 hover:text-white transition"
                >
                  <GitBranch size={12} />
                  Merchant Graph
                </button>
              )}
              <button
                onClick={() => {
                  onClose();
                  navigate(`/explain?txn_id=${encodeURIComponent(transaction.transaction_id)}`);
                }}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 transition"
              >
                <Lightbulb size={12} />
                Full XAI View
              </button>
            </div>
          </div>

          {/* TAB 1: FEATURES MATRIX */}
          {activeTab === 'features' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Transaction Attributes & Feature Matrix ({Object.keys(transaction.raw_features || {}).length} fields)
                </h4>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs font-mono">
                {Object.entries(transaction.raw_features || {}).map(([key, val]) => (
                  <div
                    key={key}
                    className="flex items-center justify-between p-2.5 rounded-lg border border-slate-800/80 bg-slate-950/40"
                  >
                    <span className="text-slate-400 truncate pr-2">{key}</span>
                    <span className="text-slate-100 font-bold">{String(val)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* TAB 2: TREESHAP EXPLANATION */}
          {activeTab === 'explanation' && (
            <div className="space-y-4">
              {!currentExplanation ? (
                <div className="p-8 text-center border border-dashed border-slate-800 rounded-xl bg-slate-950/40 space-y-3">
                  <Cpu size={32} className="mx-auto text-cyan-400" />
                  <h4 className="text-sm font-bold text-slate-200">Generate Local TreeSHAP Attributions</h4>
                  <p className="text-xs text-slate-400 max-w-sm mx-auto">
                    Compute model-native feature contributions for this transaction.
                  </p>
                  <button
                    onClick={handleComputeExplanation}
                    disabled={isExplaining}
                    className="inline-flex items-center gap-2 px-4 py-2 bg-cyan-600 hover:bg-cyan-500 text-white rounded-lg text-xs font-bold uppercase tracking-wider transition-colors disabled:opacity-50"
                  >
                    {isExplaining ? 'Computing SHAP Attributions...' : 'Run TreeSHAP Analysis'}
                  </button>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="p-3 rounded-lg border border-cyan-900/50 bg-cyan-950/20 text-xs text-cyan-300 font-mono">
                    <span className="font-bold">Method:</span> {currentExplanation.explanation_method} |{' '}
                    <span>Base Value: {currentExplanation.base_value?.toFixed(4)}</span> |{' '}
                    <span>Score: {currentExplanation.score?.toFixed(4)}</span>
                  </div>

                  <div className="space-y-2">
                    {currentExplanation.contributions.map((c) => (
                      <div
                        key={c.feature_name}
                        className="p-3 rounded-lg border border-slate-800 bg-slate-950/60 flex flex-col gap-1.5"
                      >
                        <div className="flex items-center justify-between text-xs font-mono">
                          <span className="font-bold text-slate-200">{c.feature_name}</span>
                          <span
                            className={`font-bold ${
                              c.attribution_value > 0
                                ? 'text-rose-400'
                                : c.attribution_value < 0
                                ? 'text-emerald-400'
                                : 'text-slate-400'
                            }`}
                          >
                            {c.attribution_value > 0 ? `+${c.attribution_value.toFixed(4)}` : c.attribution_value.toFixed(4)}
                          </span>
                        </div>
                        <div className="flex items-center justify-between text-[11px] text-slate-400">
                          <span>
                            Observed: <strong className="text-slate-300 font-mono">{String(c.observed_value)}</strong>
                          </span>
                          <span
                            className={`text-[10px] px-1.5 py-0.5 rounded font-mono font-bold uppercase ${
                              c.direction === 'INCREASES_RISK'
                                ? 'bg-rose-950/60 text-rose-300 border border-rose-800/60'
                                : c.direction === 'DECREASES_RISK'
                                ? 'bg-emerald-950/60 text-emerald-300 border border-emerald-800/60'
                                : 'bg-slate-800 text-slate-300'
                            }`}
                          >
                            {c.direction}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-400 leading-relaxed">{c.description}</p>
                      </div>
                    ))}
                  </div>

                  <div className="p-3 rounded-lg border border-amber-900/50 bg-amber-950/20 text-[11px] text-amber-300 leading-relaxed">
                    <strong>CAVEAT:</strong> {currentExplanation.methodology_disclaimer}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: PROVENANCE, ALERTS, CASES & RELATED TRANSACTIONS */}
          {activeTab === 'provenance' && (
            <div className="space-y-4">
              {/* Linked Alerts */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">Linked Alert</h4>
                {transaction.linked_alert ? (
                  <div className="flex items-center justify-between text-xs font-mono">
                    <div>
                      <div className="font-bold text-slate-200">{transaction.linked_alert.alert_id}</div>
                      <div className="text-slate-400">
                        Severity: <strong className="text-rose-400">{transaction.linked_alert.severity}</strong>
                      </div>
                    </div>
                    <ReviewStatusBadge status={transaction.linked_alert.status} />
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No automated alert linked to this transaction.</p>
                )}
              </div>

              {/* Linked Cases */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Briefcase size={13} className="text-cyan-400" />
                  Linked Investigation Cases ({linkedCases.length})
                </h4>
                {linkedCases.length > 0 ? (
                  <div className="space-y-2">
                    {linkedCases.map((c) => (
                      <div
                        key={c.case_id}
                        className="p-2.5 rounded-lg border border-slate-800 bg-slate-900/60 flex items-center justify-between text-xs"
                      >
                        <div>
                          <div className="font-mono font-bold text-cyan-400">{c.case_reference || c.case_id}</div>
                          <div className="text-slate-400 text-[11px]">{c.title}</div>
                        </div>
                        <div className="flex items-center gap-2">
                          <ReviewStatusBadge status={c.status} />
                          <button
                            onClick={() => {
                              onClose();
                              navigate(`/alerts?case_id=${encodeURIComponent(c.case_id)}`);
                            }}
                            className="px-2 py-1 rounded bg-slate-800 hover:bg-cyan-600 text-slate-200 hover:text-white text-[11px] flex items-center gap-1"
                          >
                            Open <ExternalLink size={10} />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No investigation cases linked yet. Use "Open Case" above to create one.</p>
                )}
              </div>

              {/* Related Transactions */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Related Transactions (Shared Account / Merchant)
                </h4>
                {transaction.related_transactions && transaction.related_transactions.length > 0 ? (
                  <div className="space-y-1.5 max-h-52 overflow-y-auto">
                    {transaction.related_transactions.map((rt) => (
                      <div
                        key={rt.transaction_id}
                        onClick={() => onSelectRelatedTransaction?.(rt.transaction_id)}
                        className="p-2 rounded border border-slate-800/80 bg-slate-900/40 hover:bg-slate-800/50 cursor-pointer flex items-center justify-between text-xs font-mono"
                      >
                        <div>
                          <span className="text-cyan-400 font-bold">{rt.source_txn_id}</span>
                          <span className="text-[10px] text-slate-500 ml-2">{rt.relation}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-slate-300">${rt.amount.toFixed(2)}</span>
                          <span className="text-rose-400 font-bold">{rt.score.toFixed(3)}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No related transactions found for this account or merchant.</p>
                )}
              </div>

              {/* Historical CSV Output Separation */}
              {transaction.historical_output && (
                <div className="p-4 rounded-xl border border-purple-900/50 bg-purple-950/20 space-y-2">
                  <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-purple-400">
                    <ShieldAlert size={14} />
                    <span>Historical CSV Prediction Reference</span>
                  </div>
                  <p className="text-xs text-purple-200">
                    Excluded from current model inference inputs.
                  </p>
                  <div className="grid grid-cols-2 gap-3 text-xs font-mono mt-2">
                    <div className="p-2 rounded bg-slate-900/80 border border-purple-900/50">
                      <span className="text-slate-400">Historical Score:</span>{' '}
                      <strong className="text-purple-300">
                        {transaction.historical_output.historical_fraud_score ?? 'N/A'}
                      </strong>
                    </div>
                    <div className="p-2 rounded bg-slate-900/80 border border-purple-900/50">
                      <span className="text-slate-400">Historical Decision:</span>{' '}
                      <strong className="text-purple-300 uppercase">
                        {transaction.historical_output.historical_decision ?? 'N/A'}
                      </strong>
                    </div>
                  </div>
                </div>
              )}

              {/* Evaluation-Only Ground Truth */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-950/40 space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Evaluation-Only Ground Truth
                </h4>
                <div className="text-xs font-mono">
                  <span>Label: </span>
                  {transaction.ground_truth_label !== null ? (
                    <span
                      className={`font-bold px-2 py-0.5 rounded ${
                        transaction.ground_truth_label === 1
                          ? 'bg-rose-950 text-rose-400 border border-rose-800'
                          : 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                      }`}
                    >
                      {transaction.ground_truth_label === 1 ? '1 (FRAUD)' : '0 (REAL)'}
                    </span>
                  ) : (
                    <span className="text-slate-500">Unlabeled / Operational Record</span>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
