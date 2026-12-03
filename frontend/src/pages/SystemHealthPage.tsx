import { useQuery } from '@tanstack/react-query';
import {
  ShieldCheck,
  Cpu,
  Database,
  Radio,
  Layers,
  Sliders,
  RefreshCw,
  Info,
  Server,
} from 'lucide-react';
import { fraudApi } from '../services/endpoints';
import { wsClient } from '../services/websocketService';

export function SystemHealthPage() {
  const {
    data: health,
    isFetching: healthFetching,
    refetch: refetchHealth,
  } = useQuery({
    queryKey: ['system-health'],
    queryFn: () => fraudApi.getHealth(),
  });

  const { data: modelInfo, refetch: refetchModelInfo } = useQuery({
    queryKey: ['model-info'],
    queryFn: () => fraudApi.getModelInfo(),
  });

  const wsStatus = wsClient.getStatus();
  const featuresList = modelInfo?.features || [];
  const thresholds = modelInfo?.threshold_config;
  const modelsMeta = modelInfo?.models_metadata || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="text-cyan-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Model Registry & Platform Architecture Health</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Live backend diagnostics, registered ML artifacts, authoritative 22-feature schema, and active decision engine thresholds.
          </p>
        </div>

        <button
          onClick={() => {
            refetchHealth();
            refetchModelInfo();
          }}
          disabled={healthFetching}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-white hover:bg-slate-800 transition"
        >
          <RefreshCw size={14} className={healthFetching ? 'animate-spin text-cyan-400' : ''} />
          Refresh Diagnostics
        </button>
      </div>

      {/* System Status Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-400 font-semibold uppercase tracking-wider flex items-center gap-1.5">
              <Server size={14} className="text-cyan-400" /> FastAPI Core
            </span>
            <span
              className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold uppercase ${
                health?.status === 'ok'
                  ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                  : 'bg-rose-950 text-rose-400 border border-rose-800'
              }`}
            >
              {health?.status || 'OFFLINE'}
            </span>
          </div>
          <div className="text-base font-bold text-slate-100 font-mono">Fraud Platform API</div>
          <div className="text-[11px] text-slate-400 font-mono">
            Version: <strong className="text-slate-300">{health?.version || '1.0.0'}</strong> • Models:{' '}
            {health?.models_available?.length ?? 0}
          </div>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-400 font-semibold uppercase tracking-wider flex items-center gap-1.5">
              <Cpu size={14} className="text-purple-400" /> Active Model
            </span>
            <span className="px-2 py-0.5 rounded bg-purple-950 text-purple-400 border border-purple-800 text-[10px] font-mono font-bold">
              LOADED
            </span>
          </div>
          <div className="text-base font-bold text-slate-100 font-mono">
            {modelInfo?.active_model || health?.active_model || 'calibrated_model'}
          </div>
          <div className="text-[11px] text-slate-400">
            Semantics: <span className="text-slate-300 italic">{modelInfo?.score_semantics || 'calibrated_probability'}</span>
          </div>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-400 font-semibold uppercase tracking-wider flex items-center gap-1.5">
              <Radio size={14} className="text-emerald-400" /> WebSocket Gateway
            </span>
            <span
              className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold uppercase ${
                wsStatus === 'connected'
                  ? 'bg-emerald-950 text-emerald-400 border border-emerald-800'
                  : 'bg-amber-950 text-amber-400 border border-amber-800'
              }`}
            >
              {wsStatus}
            </span>
          </div>
          <div className="text-base font-bold text-slate-100 font-mono">/ws/stream</div>
          <div className="text-[11px] text-slate-400">Shared duplex event bus</div>
        </div>

        <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-400 font-semibold uppercase tracking-wider flex items-center gap-1.5">
              <Database size={14} className="text-cyan-400" /> Persistence Engine
            </span>
            <span className="px-2 py-0.5 rounded bg-cyan-950 text-cyan-400 border border-cyan-800 text-[10px] font-mono font-bold">
              ACTIVE
            </span>
          </div>
          <div className="text-base font-bold text-slate-100 font-mono">SQLite + SQLAlchemy</div>
          <div className="text-[11px] text-slate-400">WAL mode + relational case & graph lineage</div>
        </div>
      </div>

      {/* Model Registry Details (Live from /model-info) */}
      <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-4">
        <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
          <Cpu size={16} className="text-purple-400" />
          Registered Machine Learning Models ({modelsMeta.length})
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {modelsMeta.map((m) => {
            const isActive = m.model_id === modelInfo?.active_model;
            return (
              <div
                key={m.model_id}
                className={`p-4 rounded-xl bg-slate-950 border space-y-2 ${
                  isActive ? 'border-cyan-500/40' : 'border-slate-800'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className={`font-bold font-mono text-sm ${isActive ? 'text-cyan-400' : 'text-slate-200'}`}>
                    {m.model_id}
                  </span>
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                      isActive
                        ? 'bg-cyan-950 text-cyan-300 border border-cyan-800'
                        : 'bg-slate-800 text-slate-400 font-mono'
                    }`}
                  >
                    {isActive ? 'DEFAULT / ACTIVE' : 'REGISTERED'}
                  </span>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">{m.intended_role || m.model_class}</p>
                <div className="text-[11px] text-slate-500 font-mono">
                  Calibrated:{' '}
                  <strong className={m.is_calibrated ? 'text-emerald-400' : 'text-amber-400'}>
                    {m.is_calibrated ? 'Yes' : 'No (Raw Logistic)'}
                  </strong>{' '}
                  • Features: {m.n_features_in ?? 22}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Decision Engine Thresholds (Synced to model_config.json) */}
      <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-4">
        <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
          <Sliders size={16} className="text-cyan-400" />
          Active Decision Engine Thresholds
        </h3>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs font-mono">
          <div className="p-3.5 rounded-lg bg-slate-950 border border-rose-900/40">
            <div className="text-[10px] text-slate-500 uppercase">FRAUD Threshold</div>
            <div className="text-xl font-bold text-rose-400 mt-1">
              {(thresholds?.fraud_threshold ?? 0.6).toFixed(2)}
            </div>
            <div className="text-[10px] text-slate-400 font-sans mt-0.5">
              Score &ge; {(thresholds?.fraud_threshold ?? 0.6).toFixed(2)} classified as FRAUD
            </div>
          </div>

          <div className="p-3.5 rounded-lg bg-slate-950 border border-amber-900/40">
            <div className="text-[10px] text-slate-500 uppercase">UNCERTAIN Band</div>
            <div className="text-xl font-bold text-amber-400 mt-1">
              {(thresholds?.real_threshold ?? 0.4).toFixed(2)} – {(thresholds?.fraud_threshold ?? 0.6).toFixed(2)}
            </div>
            <div className="text-[10px] text-slate-400 font-sans mt-0.5">
              Routed to manual review queue (midpoint {(thresholds?.uncertainty_threshold ?? 0.5).toFixed(2)})
            </div>
          </div>

          <div className="p-3.5 rounded-lg bg-slate-950 border border-emerald-900/40">
            <div className="text-[10px] text-slate-500 uppercase">REAL Threshold</div>
            <div className="text-xl font-bold text-emerald-400 mt-1">
              &le; {(thresholds?.real_threshold ?? 0.4).toFixed(2)}
            </div>
            <div className="text-[10px] text-slate-400 font-sans mt-0.5">
              Score &le; {(thresholds?.real_threshold ?? 0.4).toFixed(2)} cleared as REAL
            </div>
          </div>
        </div>
      </div>

      {/* Authoritative 22-Feature Schema */}
      <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
            <Layers size={16} className="text-cyan-400" />
            Authoritative Feature Schema ({featuresList.length} Features)
          </h3>
          <span className="text-[10px] font-mono text-cyan-400">STRICT ORDER ENFORCED</span>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-2 font-mono text-xs">
          {featuresList.map((feat, idx) => (
            <div
              key={feat}
              className="p-2 rounded bg-slate-950 border border-slate-800/80 flex items-center gap-1.5"
            >
              <span className="text-[10px] text-slate-500 font-bold">#{idx + 1}</span>
              <span className="text-slate-200 truncate" title={feat}>
                {feat}
              </span>
            </div>
          ))}
        </div>
      </div>

      <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 text-slate-400 text-xs flex items-start gap-3">
        <Info size={18} className="text-cyan-400 shrink-0 mt-0.5" />
        <div className="space-y-1 leading-relaxed">
          <div className="font-bold text-slate-300">Simulation Environment Disclosure</div>
          <div>
            This platform operates in a research and simulation sandbox using synthetic transaction datasets. It is intended for financial crime research, benchmark evaluation, and investigator workflow evaluation — not live banking payment settlement.
          </div>
        </div>
      </div>
    </div>
  );
}
