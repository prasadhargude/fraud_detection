import { useState, useEffect } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Lightbulb,
  Search,
  RefreshCw,
  BarChart2,
  AlertTriangle,
  ArrowUpRight,
  ArrowDownRight,
  Sliders,
  FileCode,
} from 'lucide-react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
  ReferenceLine,
} from 'recharts';
import { fraudApi } from '../services/endpoints';
import { DecisionBadge } from '../components/common/Badge';
import { EmptyState } from '../components/common/EmptyState';
import type { TransactionExplanationResponse, GlobalImportanceResponse } from '../types/api';

const DEFAULT_RECORD = {
  amount: 4500.0,
  hour: 3,
  velocity_1h: 6.0,
  velocity_24h: 18.0,
  avg_txn_amount: 120.0,
  amount_deviation: 36.5,
  distinct_merchants_7d: 8,
  foreign_txn: 1,
  card_present: 0,
  declined_prev_3: 2,
  new_device: 1,
  ip_country_match: 0,
  time_since_last_txn_sec: 45.0,
  acc_out_degree: 15,
  mer_in_degree: 120,
  shared_neighbors: 0,
  pagerank_score: 0.0042,
  community_id: 3,
  neighborhood_fraud_ratio: 0.45,
  flagged_in_fraud_ring: 1,
  country_enc: 2,
  category_enc: 4,
};

export function ExplainabilityPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const urlTxnId = searchParams.get('txn_id') || '';

  const [activeTab, setActiveTab] = useState<'local' | 'global'>('local');
  const [selectedModel, setSelectedModel] = useState('calibrated_model');

  // Local explanation state
  const [searchTxnId, setSearchTxnId] = useState(urlTxnId);
  const [payloadText, setPayloadText] = useState(JSON.stringify(DEFAULT_RECORD, null, 2));
  const [explanationData, setExplanationData] = useState<TransactionExplanationResponse | null>(null);
  const [explanationError, setExplanationError] = useState<string | null>(null);

  // Global importance query
  const {
    data: globalData,
    isLoading: globalLoading,
    refetch: refetchGlobal,
  } = useQuery<GlobalImportanceResponse>({
    queryKey: ['global-importance', selectedModel],
    queryFn: () => fraudApi.getGlobalImportance(selectedModel),
    enabled: activeTab === 'global',
  });

  // Explain Transaction ID Mutation
  const explainTxnMutation = useMutation({
    mutationFn: (txnId: string) => fraudApi.explainTransaction(txnId),
    onSuccess: (data) => {
      setExplanationData(data);
      setExplanationError(null);
    },
    onError: (err: any) => {
      setExplanationError(err?.response?.data?.detail || err.message || 'Transaction explanation failed');
    },
  });

  // Explain Raw Payload Mutation
  const explainPayloadMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) => fraudApi.explainPayload(payload, selectedModel),
    onSuccess: (data) => {
      setExplanationData(data);
      setExplanationError(null);
    },
    onError: (err: unknown) => {
      setExplanationError(err instanceof Error ? err.message : 'Payload explanation failed');
    },
  });

  useEffect(() => {
    if (urlTxnId) {
      setSearchTxnId(urlTxnId);
      explainTxnMutation.mutate(urlTxnId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [urlTxnId]);

  const handleExplainTxn = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchTxnId.trim()) return;
    explainTxnMutation.mutate(searchTxnId.trim());
  };

  const handleExplainPayload = () => {
    try {
      const parsed = JSON.parse(payloadText);
      explainPayloadMutation.mutate(parsed);
    } catch (e: any) {
      setExplanationError(`Invalid JSON: ${e.message}`);
    }
  };

  const chartData = explanationData?.contributions?.map((c) => ({
    name: c.feature_name,
    attribution: c.attribution_value,
    direction: c.direction,
    value: c.observed_value,
  })) || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Lightbulb className="text-cyan-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Model Explainability & TreeSHAP Attributions</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Explain individual transaction inference decisions with TreeSHAP waterfalls and examine global feature importance across models.
          </p>
        </div>

        {/* Model & View Tabs */}
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedModel}
            onChange={(e) => setSelectedModel(e.target.value)}
            className="bg-slate-900 border border-slate-800 rounded-lg px-2.5 py-1.5 text-xs font-mono text-slate-200"
          >
            <option value="calibrated_model">calibrated_model</option>
            <option value="xgboost_main">xgboost_main</option>
            <option value="xgboost_base">xgboost_base</option>
          </select>
          <div className="flex items-center p-1 rounded-lg bg-slate-900 border border-slate-800 text-xs">
            <button
              onClick={() => setActiveTab('local')}
              className={`px-3 py-1.5 rounded-md font-semibold transition ${
                activeTab === 'local' ? 'bg-cyan-600 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Transaction Explanation
            </button>
            <button
              onClick={() => setActiveTab('global')}
              className={`px-3 py-1.5 rounded-md font-semibold transition ${
                activeTab === 'global' ? 'bg-cyan-600 text-white shadow-sm' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Global Feature Importance
            </button>
          </div>
        </div>
      </div>

      {/* LOCAL EXPLANATION TAB */}
      {activeTab === 'local' && (
        <div className="space-y-6">
          {/* Query Inputs Card */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* By Transaction ID */}
            <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-4">
              <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
                <Search size={14} className="text-cyan-400" />
                Explain Stored Transaction
              </h3>

              <form onSubmit={handleExplainTxn} className="flex gap-2">
                <input
                  type="text"
                  placeholder="Enter Transaction ID (e.g., txn_...)"
                  value={searchTxnId}
                  onChange={(e) => setSearchTxnId(e.target.value)}
                  className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 text-xs font-mono focus:outline-none focus:border-cyan-500"
                />
                <button
                  type="submit"
                  disabled={explainTxnMutation.isPending || !searchTxnId}
                  className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-40 text-white font-semibold text-xs transition flex items-center gap-1.5 shadow-md shadow-cyan-600/20"
                >
                  {explainTxnMutation.isPending ? <RefreshCw size={14} className="animate-spin" /> : <Search size={14} />}
                  Explain
                </button>
              </form>
              <div className="text-[11px] text-slate-400">
                Queries cached or on-demand TreeSHAP attributions for any replayed or batch scored transaction.
              </div>
            </div>

            {/* By Synthetic/Custom 22-Feature Payload */}
            <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
                  <FileCode size={14} className="text-purple-400" />
                  What-If Feature Simulation
                </h3>
                <button
                  type="button"
                  onClick={handleExplainPayload}
                  disabled={explainPayloadMutation.isPending}
                  className="px-3 py-1 rounded bg-purple-600 hover:bg-purple-500 text-white font-semibold text-xs transition flex items-center gap-1.5 shadow-md shadow-purple-600/20"
                >
                  {explainPayloadMutation.isPending ? <RefreshCw size={12} className="animate-spin" /> : <Sliders size={12} />}
                  Compute TreeSHAP
                </button>
              </div>

              <textarea
                rows={4}
                value={payloadText}
                onChange={(e) => setPayloadText(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-lg p-2.5 text-[11px] font-mono text-cyan-300 focus:outline-none focus:border-purple-500 custom-scrollbar"
              />
            </div>
          </div>

          {explanationError && (
            <div className="p-3 rounded-xl bg-rose-950/60 border border-rose-800 text-rose-300 text-xs flex items-center gap-2">
              <AlertTriangle size={14} className="shrink-0" />
              <span>{explanationError}</span>
            </div>
          )}

          {/* Explanation Results */}
          {explanationData ? (
            <div className="space-y-6">
              {/* Score Progression Hero */}
              <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-100 font-mono text-sm">{explanationData.transaction_id}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-400 text-[10px] font-mono">
                      {explanationData.model_id}
                    </span>
                    <span className="text-[11px] text-slate-400 font-mono">
                      Method: {explanationData.explanation_method}
                    </span>
                  </div>
                  <div className="flex items-center gap-2 mt-1">
                    <span className="text-xs text-slate-400 font-sans">Final Decision:</span>
                    <DecisionBadge decision={explanationData.decision as any} />
                    {explanationData.transaction_id && explanationData.transaction_id !== 'adhoc_transaction' && (
                      <button
                        onClick={() => navigate(`/transactions?txn_id=${encodeURIComponent(explanationData.transaction_id)}`)}
                        className="ml-2 text-xs font-mono text-cyan-400 hover:underline"
                      >
                        Inspect Transaction →
                      </button>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-6 font-mono text-xs">
                  <div className="text-center">
                    <div className="text-[10px] text-slate-500">BASE (PRIOR) VALUE</div>
                    <div className="font-bold text-slate-300 text-base">{explanationData.base_value?.toFixed(4)}</div>
                  </div>
                  <div className="text-cyan-400 font-bold text-xl">→</div>
                  <div className="text-center">
                    <div className="text-[10px] text-slate-500">FINAL FRAUD SCORE</div>
                    <div className="font-bold text-rose-400 text-base">{explanationData.score?.toFixed(4)}</div>
                  </div>
                </div>
              </div>

              {/* Waterfall Chart */}
              <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-3">
                <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center justify-between">
                  <span>TreeSHAP Feature Attribution Values</span>
                  <div className="flex items-center gap-4 text-[11px] font-mono">
                    <span className="flex items-center gap-1 text-rose-400">■ Increases Risk (+SHAP)</span>
                    <span className="flex items-center gap-1 text-emerald-400">■ Decreases Risk (-SHAP)</span>
                  </div>
                </h3>

                <div className="h-96 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      layout="vertical"
                      data={chartData}
                      margin={{ top: 10, right: 30, left: 140, bottom: 10 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis type="number" stroke="#64748b" fontSize={11} />
                      <YAxis
                        type="category"
                        dataKey="name"
                        stroke="#94a3b8"
                        fontSize={11}
                        tickLine={false}
                      />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#020617', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }}
                        formatter={(val: any) => [typeof val === 'number' ? val.toFixed(4) : val, 'Attribution Value']}
                      />
                      <ReferenceLine x={0} stroke="#475569" />
                      <Bar dataKey="attribution" radius={[4, 4, 4, 4]}>
                        {chartData.map((entry, index) => (
                          <Cell
                            key={`cell-${index}`}
                            fill={entry.attribution >= 0 ? '#f43f5e' : '#10b981'}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Ranked Attribution Table */}
              <div className="border border-slate-800 rounded-xl bg-slate-900/40 backdrop-blur overflow-hidden shadow-lg">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs font-mono">
                    <thead>
                      <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                        <th className="py-2.5 px-4">Feature Name</th>
                        <th className="py-2.5 px-4">Observed Value</th>
                        <th className="py-2.5 px-4">Attribution Value</th>
                        <th className="py-2.5 px-4">Risk Direction</th>
                        <th className="py-2.5 px-4 font-sans">Business Interpretation</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {explanationData.contributions.map((c, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/40 transition">
                          <td className="py-2.5 px-4 font-bold text-slate-200">{c.feature_name}</td>
                          <td className="py-2.5 px-4 text-cyan-400">{String(c.observed_value)}</td>
                          <td className="py-2.5 px-4 font-bold">
                            <span className={c.attribution_value >= 0 ? 'text-rose-400' : 'text-emerald-400'}>
                              {c.attribution_value >= 0 ? '+' : ''}
                              {c.attribution_value.toFixed(4)}
                            </span>
                          </td>
                          <td className="py-2.5 px-4">
                            {c.direction === 'INCREASES_RISK' ? (
                              <span className="flex items-center gap-1 text-rose-400 font-semibold">
                                <ArrowUpRight size={14} /> Increases Risk
                              </span>
                            ) : c.direction === 'DECREASES_RISK' ? (
                              <span className="flex items-center gap-1 text-emerald-400 font-semibold">
                                <ArrowDownRight size={14} /> Decreases Risk
                              </span>
                            ) : (
                              <span className="text-slate-400">Neutral</span>
                            )}
                          </td>
                          <td className="py-2.5 px-4 font-sans text-slate-300 text-[11px]">
                            {c.description}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Methodology Disclaimer */}
              <div className="p-4 rounded-xl border border-amber-900/40 bg-amber-950/20 text-amber-300 text-xs flex items-start gap-2.5">
                <AlertTriangle size={16} className="shrink-0 mt-0.5" />
                <div className="space-y-1">
                  <div className="font-bold">Legal & Investigative Causality Notice</div>
                  <div className="text-[11px] text-amber-400/90 leading-relaxed font-sans">
                    {explanationData.methodology_disclaimer ||
                      'SHAP attributions quantify the marginal contribution of features to the mathematical model output. They explain model behavior and do not establish causal criminal liability or proof of fraud.'}
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <EmptyState
              title="No transaction explanation computed yet"
              description="Enter a Transaction ID above or click 'Compute TreeSHAP' on the simulation payload to inspect real-time feature attributions."
            />
          )}
        </div>
      )}

      {/* GLOBAL IMPORTANCE TAB */}
      {activeTab === 'global' && (
        <div className="space-y-6">
          <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h3 className="text-sm font-bold text-slate-100 flex items-center gap-2">
                  <BarChart2 size={16} className="text-cyan-400" />
                  Global Mean |SHAP| Feature Importance
                </h3>
                <p className="text-xs text-slate-400 mt-1">
                  Aggregated across the training and holdout populations (Sample Size: {globalData?.sample_size ?? 'N/A'})
                </p>
              </div>

              <button
                onClick={() => refetchGlobal()}
                disabled={globalLoading}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-slate-100 hover:bg-slate-800 transition"
              >
                <RefreshCw size={14} className={globalLoading ? 'animate-spin text-cyan-400' : ''} />
                Refresh
              </button>
            </div>

            {/* Global Chart */}
            <div className="h-96 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  layout="vertical"
                  data={globalData?.features?.slice(0, 15) || []}
                  margin={{ top: 10, right: 30, left: 160, bottom: 10 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis type="number" stroke="#64748b" fontSize={11} />
                  <YAxis
                    type="category"
                    dataKey="feature_name"
                    stroke="#94a3b8"
                    fontSize={11}
                    tickLine={false}
                  />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#020617', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }}
                    formatter={(val: any) => [typeof val === 'number' ? val.toFixed(4) : val, 'Mean |SHAP|']}
                  />
                  <Bar dataKey="mean_abs_attribution" fill="#06b6d4" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Global Features Table */}
          <div className="border border-slate-800 rounded-xl bg-slate-900/40 backdrop-blur overflow-hidden shadow-lg">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs font-mono">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                    <th className="py-2.5 px-4">Rank</th>
                    <th className="py-2.5 px-4">Feature Name</th>
                    <th className="py-2.5 px-4">Mean |SHAP| Attribution</th>
                    <th className="py-2.5 px-4 font-sans">Description</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {globalData?.features?.map((f) => (
                    <tr key={f.rank} className="hover:bg-slate-800/40 transition">
                      <td className="py-2.5 px-4 font-bold text-cyan-400">#{f.rank}</td>
                      <td className="py-2.5 px-4 font-bold text-slate-200">{f.feature_name}</td>
                      <td className="py-2.5 px-4 text-slate-100">{f.mean_abs_attribution?.toFixed(4)}</td>
                      <td className="py-2.5 px-4 font-sans text-slate-300 text-[11px]">{f.description}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
