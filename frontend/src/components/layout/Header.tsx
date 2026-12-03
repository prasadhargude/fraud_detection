import { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { wsClient } from '../../services/websocketService';
import { Shield, Radio } from 'lucide-react';

const PAGE_TITLES: Record<string, string> = {
  '/': 'Fraud Operations Overview',
  '/overview': 'Fraud Operations Overview',
  '/monitor': 'Live Transaction Monitoring & Streaming Console',
  '/transactions': 'Transaction Forensic Explorer',
  '/alerts': 'Alert Management & Review Cases Queue',
  '/datasets': 'Dataset Ingestion & Preflight Validation',
  '/jobs': 'Asynchronous Batch Scoring Jobs',
  '/evaluation': 'Offline Model Evaluation & Curve Analytics',
  '/explain': 'Feature Explainability & SHAP Waterfall',
  '/graph': 'Account-Merchant Network Graph Explorer',
  '/reports': 'Compliance & Audit Report Downloads',
  '/health': 'Model Registry & Platform Architecture Health',
};

export function Header() {
  const location = useLocation();
  const [utcTime, setUtcTime] = useState('');
  const [wsStatus, setWsStatus] = useState<string>('connecting');

  useEffect(() => {
    const updateClock = () => {
      const now = new Date();
      setUtcTime(now.toUTCString().replace('GMT', 'UTC'));
    };
    updateClock();
    const timer = setInterval(updateClock, 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const unsubscribe = wsClient.subscribe({
      onStatusChange: (status) => setWsStatus(status),
    });
    return () => unsubscribe();
  }, []);

  const pageTitle = PAGE_TITLES[location.pathname] || 'Fraud Intelligence Platform';

  return (
    <header className="h-16 border-b border-slate-800/80 bg-slate-950/80 backdrop-blur-md px-6 flex items-center justify-between sticky top-0 z-30">
      <div>
        <h2 className="text-sm md:text-base font-bold text-slate-100 tracking-tight">{pageTitle}</h2>
        <div className="flex items-center gap-2 text-[11px] text-slate-400 font-mono">
          <span>Active Endpoint:</span>
          <span className="text-slate-300 font-medium">{location.pathname}</span>
        </div>
      </div>

      <div className="flex items-center gap-3">
        {/* WebSocket Stream Connection Pill */}
        <div
          className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] font-mono tracking-wider font-semibold transition-colors ${
            wsStatus === 'connected'
              ? 'bg-emerald-950/60 border-emerald-800/60 text-emerald-400'
              : wsStatus === 'connecting'
              ? 'bg-amber-950/60 border-amber-800/60 text-amber-400'
              : 'bg-rose-950/60 border-rose-800/60 text-rose-400'
          }`}
          title={`WebSocket Status: ${wsStatus}`}
        >
          <Radio size={12} className={wsStatus === 'connected' ? 'animate-pulse' : ''} />
          <span className="uppercase">{wsStatus === 'connected' ? 'LIVE STREAM' : wsStatus}</span>
        </div>

        {/* Model Identifier Pill */}
        <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-slate-800 bg-slate-900/60 text-[11px] font-mono text-slate-300">
          <Shield size={12} className="text-cyan-400" />
          <span>calibrated_model</span>
        </div>

        {/* UTC Clock */}
        <div className="hidden lg:block text-xs text-slate-400 font-mono pl-2 border-l border-slate-800">
          {utcTime || 'Loading UTC clock...'}
        </div>
      </div>
    </header>
  );
}
