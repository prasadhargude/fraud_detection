import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { fraudApi } from '../services/endpoints';
import { MetricCard } from '../components/common/MetricCard';
import { DecisionBadge, RiskTierBadge, ReviewStatusBadge } from '../components/common/Badge';
import { TransactionDrawer } from '../components/investigation/TransactionDrawer';
import { useToast } from '../components/common/ToastProvider';
import { ShieldAlert, Zap, Layers, Activity, AlertCircle } from 'lucide-react';
import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
} from 'recharts';
import type { TransactionDetailResponse } from '../types/api';

export function OverviewPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const [selectedTxn, setSelectedTxn] = useState<TransactionDetailResponse | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const { data: metrics, isLoading: metricsLoading, isError: metricsError } = useQuery({
    queryKey: ['streamMetrics'],
    queryFn: fraudApi.getStreamMetrics,
    refetchInterval: 3000,
  });

  const { data: status } = useQuery({
    queryKey: ['streamStatus'],
    queryFn: fraudApi.getStreamStatus,
    refetchInterval: 3000,
  });

  const { data: recentEvents } = useQuery({
    queryKey: ['recentEvents'],
    queryFn: () => fraudApi.getStreamEvents({ limit: 8, offset: 0 }),
    refetchInterval: 3000,
  });

  const { data: alerts } = useQuery({
    queryKey: ['recentAlerts'],
    queryFn: () => fraudApi.getStreamAlerts({ limit: 6, offset: 0 }),
    refetchInterval: 3000,
  });

  const op = metrics?.operational_metrics;
  const alertsList = alerts?.alerts || [];
  const eventsList = recentEvents?.events || [];

  const handleOpenTxn = async (txnId: string) => {
    try {
      const detail = await fraudApi.getTransactionDetail(txnId);
      setSelectedTxn(detail);
      setDrawerOpen(true);
    } catch (e) {
      toast.error('Transaction Load Failed', e instanceof Error ? e.message : 'Unable to load transaction');
    }
  };

  const decisionData = [
    { name: 'REAL', value: op?.decision_distribution?.REAL || 0, color: '#10b981' },
    { name: 'UNCERTAIN', value: op?.decision_distribution?.UNCERTAIN || 0, color: '#f59e0b' },
    { name: 'FRAUD', value: op?.decision_distribution?.FRAUD || 0, color: '#ef4444' },
  ];

  const tierData = [
    { name: 'Very Low', count: op?.risk_tier_distribution?.very_low || 0, fill: '#059669' },
    { name: 'Low', count: op?.risk_tier_distribution?.low || 0, fill: '#10b981' },
    { name: 'Medium', count: op?.risk_tier_distribution?.medium || 0, fill: '#f59e0b' },
    { name: 'High', count: op?.risk_tier_distribution?.high || 0, fill: '#f97316' },
    { name: 'Very High', count: op?.risk_tier_distribution?.very_high || 0, fill: '#ef4444' },
  ];

  const totalDecisions = decisionData.reduce((acc, curr) => acc + curr.value, 0);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between text-xs font-mono text-slate-400">
        <span>Operational Telemetry & Risk Summary</span>
        <span>
          Replay Status: <strong className="text-cyan-400 uppercase">{status?.status || 'IDLE'}</strong>
        </span>
      </div>

      {metricsError && (
        <div className="p-3 rounded-xl border border-rose-800 bg-rose-950/40 text-rose-300 text-xs flex items-center gap-2">
          <AlertCircle size={14} />
          <span>Backend telemetry unreachable. Ensure FastAPI server is running on port 8000.</span>
        </div>
      )}

      {/* KPI Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Total Processed (Session)"
          value={op?.total_processed?.toLocaleString() || (metricsLoading ? '...' : '0')}
          subtitle={`Rolling 60s rate: ${op?.events_per_second_rolling_60s?.toFixed(1) || '0.0'} tx/s`}
          icon={<Layers size={18} />}
          variant="default"
        />
        <MetricCard
          title="Fraud Detected (Session)"
          value={op?.decision_distribution?.FRAUD?.toLocaleString() || '0'}
          subtitle={`${totalDecisions > 0 ? (((op?.decision_distribution?.FRAUD || 0) / totalDecisions) * 100).toFixed(1) : '0.0'}% of processed`}
          icon={<ShieldAlert size={18} />}
          variant="danger"
        />
        <MetricCard
          title="Persisted Alerts (DB)"
          value={(alerts?.total ?? op?.total_alerts ?? 0).toLocaleString()}
          subtitle={`${op?.total_alerts ?? 0} in active session`}
          icon={<Activity size={18} />}
          variant="warning"
        />
        <MetricCard
          title="Inference Latency (p95)"
          value={`${op?.latency_stats_ms?.p95?.toFixed(2) || '0.00'} ms`}
          subtitle={`Avg: ${op?.latency_stats_ms?.mean?.toFixed(2) || '0.00'} ms (p99: ${op?.latency_stats_ms?.p99?.toFixed(2) || '0.00'} ms)`}
          icon={<Zap size={18} />}
          variant="info"
        />
      </div>

      {/* Analytical Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 backdrop-blur-md shadow-lg flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
              Decision Breakdown (Active Session)
            </h3>
            <span className="text-xs font-mono text-slate-500">{totalDecisions.toLocaleString()} Total</span>
          </div>

          <div className="h-64 w-full flex items-center justify-center">
            {totalDecisions > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={decisionData}
                    cx="50%"
                    cy="50%"
                    innerRadius={55}
                    outerRadius={85}
                    paddingAngle={4}
                    dataKey="value"
                  >
                    {decisionData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }}
                    itemStyle={{ color: '#f8fafc', fontSize: '12px', fontFamily: 'monospace' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="text-xs text-slate-500 font-mono">
                No transactions processed in current session. Start replay in Live Monitor.
              </div>
            )}
          </div>

          <div className="flex items-center justify-center gap-6 mt-2 text-xs font-mono">
            {decisionData.map((d) => (
              <div key={d.name} className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: d.color }} />
                <span className="text-slate-300">{d.name}:</span>
                <strong className="text-slate-100">{d.value.toLocaleString()}</strong>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 backdrop-blur-md shadow-lg flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
              Risk Tier Population Distribution
            </h3>
            <span className="text-xs font-mono text-slate-500">5 Categorical Bands</span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={tierData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                <XAxis dataKey="name" stroke="#64748b" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748b" fontSize={11} tickLine={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }}
                  itemStyle={{ color: '#f8fafc', fontSize: '12px', fontFamily: 'monospace' }}
                />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {tierData.map((entry, index) => (
                    <Cell key={`bar-${index}`} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="text-[11px] text-slate-500 font-mono text-center mt-2">
            Segmentation: Very Low (&le;0.2) | Low (&le;0.4) | Medium (&le;0.6) | High (&le;0.8) | Very High (&gt;0.8)
          </div>
        </div>
      </div>

      {/* Bottom Grid: Recent Transactions & Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 backdrop-blur-md shadow-lg">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
              Recent Stream Transactions ({recentEvents?.total?.toLocaleString() ?? 0} total)
            </h3>
            <button
              onClick={() => navigate('/transactions')}
              className="text-xs font-mono text-cyan-400 hover:underline"
            >
              View All →
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs font-mono text-left">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 px-2">Txn ID</th>
                  <th className="py-2 px-2">Account</th>
                  <th className="py-2 px-2">Amount</th>
                  <th className="py-2 px-2">Score</th>
                  <th className="py-2 px-2">Decision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {eventsList.length > 0 ? (
                  eventsList.map((ev) => (
                    <tr
                      key={ev.event_id}
                      onClick={() => handleOpenTxn(ev.event_id)}
                      className="hover:bg-slate-800/40 cursor-pointer transition-colors"
                    >
                      <td className="py-2 px-2 text-cyan-400 truncate max-w-[110px]">
                        {ev.source_txn_id || ev.event_id}
                      </td>
                      <td className="py-2 px-2 text-slate-400 truncate max-w-[85px]">{ev.account_id || 'N/A'}</td>
                      <td className="py-2 px-2 text-slate-100 font-bold">${ev.amount.toFixed(2)}</td>
                      <td className="py-2 px-2 font-bold text-rose-400">{ev.score.toFixed(4)}</td>
                      <td className="py-2 px-2">
                        <DecisionBadge decision={ev.decision} />
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={5} className="py-6 text-center text-slate-500">
                      No stream events recorded yet. Start replay in Live Monitor.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 backdrop-blur-md shadow-lg">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
              Recent Operational Alerts ({alerts?.total?.toLocaleString() ?? 0} total)
            </h3>
            <button
              onClick={() => navigate('/alerts')}
              className="text-xs font-mono text-rose-400 hover:underline"
            >
              Open Queue →
            </button>
          </div>

          <div className="space-y-2.5">
            {alertsList.length > 0 ? (
              alertsList.map((al) => (
                <div
                  key={al.alert_id}
                  onClick={() =>
                    al.case_id ? navigate(`/alerts?case_id=${encodeURIComponent(al.case_id)}`) : navigate('/alerts')
                  }
                  className="p-3 rounded-lg border border-slate-800/80 bg-slate-950/50 hover:border-cyan-600/50 cursor-pointer flex items-center justify-between transition"
                >
                  <div className="space-y-0.5">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-slate-200">{al.alert_id}</span>
                      <RiskTierBadge tier={al.risk_tier} />
                    </div>
                    <div className="text-[11px] text-slate-400 font-mono">
                      Score: <strong className="text-rose-400">{al.score.toFixed(4)}</strong> •{' '}
                      {al.case_reference || al.status}
                    </div>
                  </div>
                  <ReviewStatusBadge status={al.status} />
                </div>
              ))
            ) : (
              <div className="py-8 text-center text-slate-500 text-xs font-mono">No active alerts generated.</div>
            )}
          </div>
        </div>
      </div>

      <TransactionDrawer
        transaction={selectedTxn}
        isOpen={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        onSelectRelatedTransaction={(id) => handleOpenTxn(id)}
      />
    </div>
  );
}
