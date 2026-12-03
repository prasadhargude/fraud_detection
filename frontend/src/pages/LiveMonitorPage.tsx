import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useLiveStream } from '../hooks/useLiveStream';
import { useReplayControls } from '../hooks/useReplayControls';
import { fraudApi } from '../services/endpoints';
import { DecisionBadge, RiskTierBadge, ReviewStatusBadge } from '../components/common/Badge';
import { MetricCard } from '../components/common/MetricCard';
import { TransactionDrawer } from '../components/investigation/TransactionDrawer';
import { useToast } from '../components/common/ToastProvider';
import {
  Play,
  Pause,
  Square,
  RotateCcw,
  StepForward,
  Gauge,
  Layers,
  Zap,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import { LineChart, Line, ResponsiveContainer, XAxis, YAxis, Tooltip } from 'recharts';
import type { TransactionDetailResponse } from '../types/api';

export function LiveMonitorPage() {
  const navigate = useNavigate();
  const toast = useToast();
  const { status: wsStatus, transactions, alerts, metrics, lastEventTime, clearStreamHistory } = useLiveStream(150, 50);
  const {
    status: replayStatus,
    start,
    isStarting,
    pause,
    isPausing,
    resume,
    isResuming,
    stop,
    isStopping,
    reset,
    isResetting,
    step,
    isStepping,
    setSpeed,
    setLimit,
  } = useReplayControls();

  const [speedInput, setSpeedInput] = useState(10);
  const [limitInput, setLimitInput] = useState(1000);
  const [selectedTxn, setSelectedTxn] = useState<TransactionDetailResponse | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const isRunning = replayStatus?.status === 'RUNNING';
  const isPaused = replayStatus?.status === 'PAUSED';
  const op = metrics?.operational_metrics;

  const handleOpenTxn = async (txnId: string) => {
    try {
      const detail = await fraudApi.getTransactionDetail(txnId);
      setSelectedTxn(detail);
      setDrawerOpen(true);
    } catch (e) {
      toast.error('Transaction Load Failed', e instanceof Error ? e.message : 'Unable to load transaction');
    }
  };

  const handleStartOrResume = async () => {
    try {
      if (isPaused) {
        await resume();
        toast.info('Replay Resumed');
      } else {
        await start({ rate: speedInput, max_events: limitInput, model_name: 'calibrated_model' });
        toast.success('Replay Started', `Rate ${speedInput} tx/s, limit ${limitInput}`);
      }
    } catch (e) {
      toast.error('Replay Action Failed', e instanceof Error ? e.message : 'Error');
    }
  };

  const handleSpeedChange = async (val: number) => {
    setSpeedInput(val);
    try {
      await setSpeed(val);
    } catch (e) {
      toast.error('Speed Update Failed', e instanceof Error ? e.message : 'Error');
    }
  };

  const handleLimitChange = async (val: number) => {
    setLimitInput(val);
    if (val >= 1) {
      try {
        await setLimit(val);
      } catch (e) {
        toast.error('Limit Update Failed', e instanceof Error ? e.message : 'Error');
      }
    }
  };

  const latencyCurveData = transactions
    .slice(0, 30)
    .reverse()
    .map((t, idx) => ({
      idx: idx + 1,
      latency: t.latency_ms,
      score: t.score,
    }));

  const progressPct = replayStatus?.total_rows
    ? Math.min(100, (replayStatus.processed_count / replayStatus.total_rows) * 100)
    : 0;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between text-xs font-mono text-slate-400">
        <span>Real-Time Transaction Stream & WebSocket Feed</span>
        <div className="flex items-center gap-2">
          <span>Session:</span>
          <code className="text-cyan-400 bg-slate-900 px-2 py-0.5 rounded border border-slate-800">
            {replayStatus?.session_id || 'NONE'}
          </code>
        </div>
      </div>

      {/* Control Deck Card */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 backdrop-blur-md shadow-xl space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
          <div className="flex flex-wrap items-center gap-2.5">
            {!isRunning ? (
              <button
                onClick={handleStartOrResume}
                disabled={isStarting || isResuming}
                className="inline-flex items-center gap-2 px-4 py-2 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-bold uppercase tracking-wider transition-all disabled:opacity-50"
              >
                <Play size={14} />
                <span>{isPaused ? 'Resume Replay' : 'Start Replay'}</span>
              </button>
            ) : (
              <button
                onClick={() => pause()}
                disabled={isPausing}
                className="inline-flex items-center gap-2 px-4 py-2 bg-amber-600 hover:bg-amber-500 text-white rounded-lg text-xs font-bold uppercase tracking-wider transition-all disabled:opacity-50"
              >
                <Pause size={14} />
                <span>Pause</span>
              </button>
            )}

            <button
              onClick={() => stop()}
              disabled={isStopping || (!isRunning && !isPaused)}
              className="inline-flex items-center gap-2 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-xs font-bold uppercase tracking-wider border border-slate-700 disabled:opacity-40"
            >
              <Square size={14} />
              <span>Stop</span>
            </button>

            <button
              onClick={() => reset()}
              disabled={isResetting}
              className="inline-flex items-center gap-2 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-xs font-bold uppercase tracking-wider border border-slate-700 disabled:opacity-40"
            >
              <RotateCcw size={14} />
              <span>Reset State</span>
            </button>

            <button
              onClick={() => step()}
              disabled={isStepping || isRunning}
              className="inline-flex items-center gap-2 px-3 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 rounded-lg text-xs font-bold uppercase tracking-wider border border-slate-700 disabled:opacity-40"
            >
              <StepForward size={14} />
              <span>Step Txn</span>
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-6 text-xs font-mono">
            <div className="flex items-center gap-3">
              <span className="text-slate-400">Rate:</span>
              <input
                type="range"
                min="1"
                max="100"
                value={speedInput}
                onChange={(e) => handleSpeedChange(Number(e.target.value))}
                className="w-28 accent-cyan-500 cursor-pointer"
              />
              <span className="text-cyan-400 font-bold w-14">{speedInput} tx/s</span>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-slate-400">Limit:</span>
              <input
                type="number"
                min="1"
                max="50000"
                step="50"
                value={limitInput}
                onChange={(e) => handleLimitChange(Number(e.target.value))}
                className="w-24 px-2 py-1 bg-slate-950 border border-slate-800 rounded text-slate-200 font-mono text-xs"
              />
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs font-mono text-slate-400">
            <div>
              Status: <span className="text-slate-200 font-bold uppercase">{replayStatus?.status || 'IDLE'}</span>
              <span className="mx-2 text-slate-600">|</span>
              Processed: <strong className="text-slate-100">{replayStatus?.processed_count?.toLocaleString() || 0}</strong> /{' '}
              {replayStatus?.total_rows?.toLocaleString() || 0}
            </div>
            <div>
              Progress: <strong className="text-cyan-400">{progressPct.toFixed(1)}%</strong>
            </div>
          </div>

          <div className="w-full h-2 rounded-full bg-slate-800/80 overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-cyan-500 to-blue-500 transition-all duration-300 rounded-full"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>
      </div>

      {/* Streaming Live Metrics Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          title="Throughput Rate"
          value={`${op?.events_per_second_rolling_60s?.toFixed(1) || '0.0'} tx/s`}
          subtitle={`Configured Target: ${replayStatus?.rate_events_per_sec ?? speedInput} tx/s`}
          icon={<Gauge size={18} />}
          variant="info"
        />
        <MetricCard
          title="Buffer Volume"
          value={transactions.length}
          subtitle={`Last event: ${lastEventTime || 'Waiting...'}`}
          icon={<Layers size={18} />}
          variant="default"
        />
        <MetricCard
          title="Session Fraud Alerts"
          value={op?.total_alerts ?? alerts.length}
          subtitle={`${alerts.filter((a) => a.severity === 'CRITICAL' || a.severity === 'HIGH').length} high/critical visible`}
          icon={<ShieldAlert size={18} />}
          variant="danger"
        />
        <MetricCard
          title="Avg Inference Latency"
          value={`${op?.latency_stats_ms?.mean?.toFixed(2) || '0.00'} ms`}
          subtitle={`p95: ${op?.latency_stats_ms?.p95?.toFixed(2) || '0.00'} ms`}
          icon={<Zap size={18} />}
          variant="success"
        />
      </div>

      {/* Latency Rolling Chart */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 backdrop-blur-md shadow-lg">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
            Real-Time Scoring Latency (Last 30 Transactions)
          </h3>
          <span className="text-xs font-mono text-cyan-400">WebSocket Status: {wsStatus.toUpperCase()}</span>
        </div>
        <div className="h-44 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={latencyCurveData}>
              <XAxis dataKey="idx" stroke="#475569" fontSize={10} tickLine={false} />
              <YAxis stroke="#475569" fontSize={10} tickLine={false} unit="ms" />
              <Tooltip
                contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '8px' }}
                itemStyle={{ color: '#f8fafc', fontSize: '11px', fontFamily: 'monospace' }}
              />
              <Line type="monotone" dataKey="latency" stroke="#38bdf8" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Main Dual Feed */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/60 p-5 backdrop-blur-md shadow-lg flex flex-col h-[520px]">
          <div className="flex items-center justify-between mb-3 border-b border-slate-800/80 pb-3">
            <div className="flex items-center gap-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200">
                Live Transaction Ingestion Feed
              </h3>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-cyan-400 font-bold">
                {transactions.length} buffered
              </span>
            </div>
            <button
              onClick={clearStreamHistory}
              className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-200 font-mono"
            >
              <Trash2 size={13} /> Clear Feed
            </button>
          </div>

          <div className="flex-1 overflow-y-auto custom-scrollbar">
            <table className="w-full text-xs font-mono text-left">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 sticky top-0 bg-slate-900 z-10">
                  <th className="py-2 px-2">Seq</th>
                  <th className="py-2 px-2">Txn ID</th>
                  <th className="py-2 px-2">Amount</th>
                  <th className="py-2 px-2">Score</th>
                  <th className="py-2 px-2">Decision</th>
                  <th className="py-2 px-2">Risk Tier</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50">
                {transactions.length > 0 ? (
                  transactions.map((t) => (
                    <tr
                      key={t.event_id}
                      onClick={() => handleOpenTxn(t.event_id)}
                      className="hover:bg-slate-800/50 cursor-pointer transition-colors"
                    >
                      <td className="py-2 px-2 text-slate-500">#{t.sequence}</td>
                      <td className="py-2 px-2 text-cyan-400 font-medium truncate max-w-[120px]">
                        {t.source_txn_id}
                      </td>
                      <td className="py-2 px-2 text-emerald-400 font-bold">${t.amount.toFixed(2)}</td>
                      <td className="py-2 px-2 font-bold text-rose-400">{t.score.toFixed(4)}</td>
                      <td className="py-2 px-2">
                        <DecisionBadge decision={t.decision} />
                      </td>
                      <td className="py-2 px-2">
                        <RiskTierBadge tier={t.risk_tier} />
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={6} className="py-16 text-center text-slate-500">
                      WebSocket status: {wsStatus}. Start replay or step to ingest transactions.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 backdrop-blur-md shadow-lg flex flex-col h-[520px]">
          <div className="flex items-center justify-between mb-3 border-b border-slate-800/80 pb-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-rose-300 flex items-center gap-2">
              <ShieldAlert size={16} /> Triggered Fraud Alerts
            </h3>
            <span className="text-[11px] font-mono text-rose-400 font-bold">{alerts.length} alerts</span>
          </div>

          <div className="flex-1 overflow-y-auto space-y-2.5 custom-scrollbar pr-1">
            {alerts.length > 0 ? (
              alerts.map((a) => (
                <div
                  key={a.alert_id}
                  onClick={() =>
                    a.case_id ? navigate(`/alerts?case_id=${encodeURIComponent(a.case_id)}`) : navigate('/alerts')
                  }
                  className="p-3 rounded-lg border border-slate-800 bg-slate-950/70 space-y-1.5 hover:border-cyan-600/60 cursor-pointer transition-colors"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-slate-200">{a.alert_id}</span>
                    <ReviewStatusBadge status={a.status} />
                  </div>
                  <div className="flex items-center justify-between text-[11px] font-mono text-slate-400">
                    <span>
                      Score: <strong className="text-rose-400">{a.score.toFixed(4)}</strong>
                    </span>
                    <span className="text-amber-300">{a.severity}</span>
                  </div>
                  {a.reason_codes && a.reason_codes.length > 0 && (
                    <div className="text-[10px] text-slate-500 font-mono truncate">
                      {a.reason_codes.join(', ')}
                    </div>
                  )}
                </div>
              ))
            ) : (
              <div className="py-20 text-center text-slate-500 text-xs font-mono">No active fraud alerts detected.</div>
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
