import { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import {
  BarChart3,
  Play,
  RefreshCw,
  AlertTriangle,
  Info,
  Sliders,
  TrendingUp,
} from 'lucide-react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';
import { fraudApi } from '../services/endpoints';
import { MetricCard } from '../components/common/MetricCard';
import { EmptyState } from '../components/common/EmptyState';
import type { EvaluationMetricResponse } from '../types/api';

export function EvaluationPage() {
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const initialDsId = searchParams.get('dataset_id') || '';

  // Run selection state
  const [selectedEvalId, setSelectedEvalId] = useState<string>('');

  // New evaluation launcher state
  const [evalDatasetId, setEvalDatasetId] = useState(initialDsId);
  const [labelColumn, setLabelColumn] = useState('label');
  const [threshold, setThreshold] = useState(0.6);
  const [provenance] = useState('Offline synthetic benchmark holdout');
  const [evalError, setEvalError] = useState<string | null>(null);

  // Fetch past evaluation runs
  const {
    data: evalRuns,
    isLoading: runsLoading,
    refetch: refetchRuns,
  } = useQuery({
    queryKey: ['eval-runs-list'],
    queryFn: () => fraudApi.listEvaluationRuns(50, 0),
  });

  // Fetch datasets with ground truth to populate selector
  const { data: datasets } = useQuery({
    queryKey: ['datasets-list'],
    queryFn: () => fraudApi.listDatasets(50, 0),
  });

  // Auto-detect label column from selected dataset preflight summary
  useEffect(() => {
    if (!evalDatasetId || !datasets) return;
    const ds = datasets.find((d) => d.dataset_id === evalDatasetId);
    const detected = ds?.preflight_summary?.label_availability?.label_column_name;
    if (detected) {
      setLabelColumn(detected);
    }
  }, [evalDatasetId, datasets]);

  // Active evaluation data
  const activeEval: EvaluationMetricResponse | undefined =
    evalRuns?.find((r) => r.eval_id === selectedEvalId) || evalRuns?.[0];

  // Run Evaluation Mutation
  const evalMutation = useMutation({
    mutationFn: () =>
      fraudApi.runEvaluation({
        dataset_id: evalDatasetId,
        label_column: labelColumn,
        threshold: threshold,
        dataset_provenance: provenance,
      }),
    onSuccess: (data) => {
      setSelectedEvalId(data.eval_id);
      setEvalError(null);
      queryClient.invalidateQueries({ queryKey: ['eval-runs-list'] });
    },
    onError: (err: any) => {
      setEvalError(err?.response?.data?.detail || err.message || 'Evaluation run failed');
    },
  });

  const cm = activeEval?.confusion_matrix;
  const metrics = activeEval?.metrics;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <BarChart3 className="text-cyan-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Offline Model Evaluation & Curve Analytics</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Rigorous machine learning evaluation against labeled holdout datasets. Inspect ROC-AUC, PR-AUC, calibration deciles, and 19-point threshold sweeps.
          </p>
        </div>

        <button
          onClick={() => refetchRuns()}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-slate-100 hover:bg-slate-800 transition"
        >
          <RefreshCw size={14} className={runsLoading ? 'animate-spin text-cyan-400' : ''} />
          Refresh Runs
        </button>
      </div>

      {/* Evaluation Trigger Deck */}
      <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-3">
        <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
          <Play size={14} className="text-emerald-400" />
          Run Evaluation on Ingested Dataset
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Target Dataset</label>
            <select
              value={evalDatasetId}
              onChange={(e) => setEvalDatasetId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 focus:outline-none focus:border-cyan-500 font-mono text-xs"
            >
              <option value="">-- Choose Dataset --</option>
              {datasets?.map((ds) => (
                <option key={ds.dataset_id} value={ds.dataset_id}>
                  {ds.dataset_id} ({ds.filename})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Label Column Name</label>
            <input
              type="text"
              value={labelColumn}
              onChange={(e) => setLabelColumn(e.target.value)}
              placeholder="is_fraud"
              className="w-full bg-slate-950 border border-slate-800 rounded px-2.5 py-1.5 text-slate-200 focus:outline-none focus:border-cyan-500 font-mono text-xs"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Operating Threshold: {threshold.toFixed(2)}</label>
            <input
              type="range"
              min="0.05"
              max="0.95"
              step="0.05"
              value={threshold}
              onChange={(e) => setThreshold(parseFloat(e.target.value))}
              className="w-full mt-2 accent-cyan-500 cursor-pointer"
            />
          </div>

          <div className="flex items-end">
            <button
              onClick={() => evalMutation.mutate()}
              disabled={!evalDatasetId || evalMutation.isPending}
              className="w-full px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white font-semibold text-xs transition flex items-center justify-center gap-1.5 shadow-md shadow-emerald-600/20"
            >
              {evalMutation.isPending ? <RefreshCw size={14} className="animate-spin" /> : <Play size={14} />}
              Compute Evaluation Metrics
            </button>
          </div>
        </div>

        {evalError && (
          <div className="p-2.5 rounded bg-rose-950/60 border border-rose-800 text-rose-300 text-xs flex items-center gap-2">
            <AlertTriangle size={14} className="shrink-0" />
            <span>{evalError}</span>
          </div>
        )}
      </div>

      {/* Select Active Run Pill bar */}
      {evalRuns && evalRuns.length > 0 && (
        <div className="flex items-center gap-2 overflow-x-auto pb-2 text-xs">
          <span className="text-slate-500 font-semibold uppercase text-[10px] whitespace-nowrap">
            Evaluations:
          </span>
          {evalRuns.map((r) => (
            <button
              key={r.eval_id}
              onClick={() => setSelectedEvalId(r.eval_id)}
              className={`px-3 py-1.5 rounded-lg border font-mono whitespace-nowrap transition ${
                activeEval?.eval_id === r.eval_id
                  ? 'border-cyan-500/60 bg-cyan-950/40 text-cyan-300 font-bold'
                  : 'border-slate-800 bg-slate-900/60 text-slate-400 hover:text-slate-200'
              }`}
            >
              {r.eval_id} (Dataset: {r.dataset_id})
            </button>
          ))}
        </div>
      )}

      {/* Active Evaluation Hero Banner */}
      {activeEval ? (
        <div className="space-y-6">
          {/* Provenance & Model Banner */}
          <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur flex flex-col md:flex-row md:items-center justify-between gap-3 text-xs">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-bold text-slate-100 font-mono text-sm">{activeEval.eval_id}</span>
                <span className="px-2 py-0.5 rounded bg-cyan-950 text-cyan-400 border border-cyan-800 text-[10px] font-mono">
                  {activeEval.model_id}
                </span>
                <span className="text-slate-400">@ threshold {activeEval.threshold}</span>
              </div>
              <div className="text-slate-400 font-sans">
                Dataset: <span className="text-slate-200 font-mono">{activeEval.dataset_id}</span> • Provenance:{' '}
                <span className="text-slate-300 italic">{activeEval.dataset_provenance}</span>
              </div>
            </div>

            <div className="flex items-center gap-4 text-xs font-mono">
              <div className="text-right">
                <div className="text-[10px] text-slate-500">TOTAL SAMPLES</div>
                <div className="font-bold text-slate-200">{activeEval.total_samples}</div>
              </div>
              <div className="text-right">
                <div className="text-[10px] text-slate-500">FRAUD PREVALENCE</div>
                <div className="font-bold text-rose-400">
                  {activeEval.positive_prevalence_pct ? `${activeEval.positive_prevalence_pct.toFixed(2)}%` : 'N/A'}
                </div>
              </div>
            </div>
          </div>

          {/* Key Metrics Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <MetricCard
              title="ROC-AUC"
              value={metrics?.roc_auc !== null && metrics?.roc_auc !== undefined ? metrics.roc_auc.toFixed(4) : 'N/A'}
              subtitle="Discriminative power"
            />
            <MetricCard
              title="PR-AUC / AP"
              value={metrics?.pr_auc !== null && metrics?.pr_auc !== undefined ? metrics.pr_auc.toFixed(4) : 'N/A'}
              subtitle="Imbalanced precision"
            />
            <MetricCard
              title="F1 Score"
              value={metrics?.f1_score !== null && metrics?.f1_score !== undefined ? metrics.f1_score.toFixed(4) : 'N/A'}
              subtitle="Harmonic mean"
            />
            <MetricCard
              title="Precision"
              value={metrics?.precision !== null && metrics?.precision !== undefined ? metrics.precision.toFixed(4) : 'N/A'}
              subtitle="Positive predictive"
            />
            <MetricCard
              title="Recall / TPR"
              value={metrics?.recall !== null && metrics?.recall !== undefined ? metrics.recall.toFixed(4) : 'N/A'}
              subtitle="Sensitivity / Catch rate"
            />
            <MetricCard
              title="Specificity / TNR"
              value={metrics?.specificity !== null && metrics?.specificity !== undefined ? metrics.specificity.toFixed(4) : 'N/A'}
              subtitle="True negative rate"
            />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <MetricCard
              title="Balanced Accuracy"
              value={metrics?.balanced_accuracy !== null && metrics?.balanced_accuracy !== undefined ? metrics.balanced_accuracy.toFixed(4) : 'N/A'}
              subtitle="Mean of TPR and TNR"
            />
            <MetricCard
              title="Matthews CorrCoef"
              value={metrics?.matthews_corrcoef !== null && metrics?.matthews_corrcoef !== undefined ? metrics.matthews_corrcoef.toFixed(4) : 'N/A'}
              subtitle="Correlation [-1, +1]"
            />
            <MetricCard
              title="False Positive Rate"
              value={metrics?.false_positive_rate !== null && metrics?.false_positive_rate !== undefined ? metrics.false_positive_rate.toFixed(4) : 'N/A'}
              subtitle="False alarm rate"
            />
            <MetricCard
              title="False Negative Rate"
              value={metrics?.false_negative_rate !== null && metrics?.false_negative_rate !== undefined ? metrics.false_negative_rate.toFixed(4) : 'N/A'}
              subtitle="Missed fraud rate"
            />
          </div>

          {/* Confusion Matrix & Visual Breakdown */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-4">
              <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
                <Sliders size={16} className="text-cyan-400" />
                Confusion Matrix (Threshold: {activeEval.threshold})
              </h3>

              {cm ? (
                <div className="grid grid-cols-2 gap-3 text-xs font-mono">
                  {/* True Negatives */}
                  <div className="p-4 rounded-xl bg-slate-950 border border-emerald-900/40 text-center space-y-1">
                    <span className="text-[10px] text-slate-500 uppercase tracking-wider block">True Negatives (TN)</span>
                    <span className="text-2xl font-bold text-emerald-400">{cm.true_negatives}</span>
                    <span className="text-[10px] text-slate-500 block">Correctly Cleared</span>
                  </div>

                  {/* False Positives */}
                  <div className="p-4 rounded-xl bg-slate-950 border border-amber-900/40 text-center space-y-1">
                    <span className="text-[10px] text-slate-500 uppercase tracking-wider block">False Positives (FP)</span>
                    <span className="text-2xl font-bold text-amber-400">{cm.false_positives}</span>
                    <span className="text-[10px] text-slate-500 block">False Alarm</span>
                  </div>

                  {/* False Negatives */}
                  <div className="p-4 rounded-xl bg-slate-950 border border-rose-900/40 text-center space-y-1">
                    <span className="text-[10px] text-slate-500 uppercase tracking-wider block">False Negatives (FN)</span>
                    <span className="text-2xl font-bold text-rose-400">{cm.false_negatives}</span>
                    <span className="text-[10px] text-slate-500 block">Missed Fraud</span>
                  </div>

                  {/* True Positives */}
                  <div className="p-4 rounded-xl bg-slate-950 border border-cyan-900/40 text-center space-y-1">
                    <span className="text-[10px] text-slate-500 uppercase tracking-wider block">True Positives (TP)</span>
                    <span className="text-2xl font-bold text-cyan-400">{cm.true_positives}</span>
                    <span className="text-[10px] text-slate-500 block">Caught Fraud</span>
                  </div>
                </div>
              ) : null}

              <div className="text-[11px] text-slate-400 font-sans leading-relaxed">
                Notice: In financial fraud, <strong>False Negatives</strong> represent direct financial loss, while <strong>False Positives</strong> introduce friction to legitimate cardholders.
              </div>
            </div>

            {/* ROC Curve */}
            <div className="lg:col-span-2 p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-3">
              <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center justify-between">
                <span>Receiver Operating Characteristic (ROC Curve)</span>
                <span className="text-cyan-400 font-mono text-[11px]">ROC-AUC: {metrics?.roc_auc?.toFixed(4)}</span>
              </h3>

              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={activeEval.roc_curve} margin={{ top: 10, right: 20, left: 0, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="fpr"
                      type="number"
                      domain={[0, 1]}
                      stroke="#64748b"
                      fontSize={11}
                      label={{ value: 'False Positive Rate (FPR)', position: 'insideBottom', offset: -10, fill: '#64748b', fontSize: 11 }}
                    />
                    <YAxis
                      domain={[0, 1]}
                      stroke="#64748b"
                      fontSize={11}
                      label={{ value: 'True Positive Rate (TPR)', angle: -90, position: 'insideLeft', fill: '#64748b', fontSize: 11 }}
                    />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#020617', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }}
                      formatter={(val: any) => [typeof val === 'number' ? val.toFixed(4) : val, 'TPR']}
                    />
                    <Line type="monotone" dataKey="tpr" stroke="#06b6d4" strokeWidth={2.5} dot={false} name="Model ROC" />
                    <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#475569" strokeDasharray="4 4" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Precision-Recall & Calibration Curves */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* PR Curve */}
            <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-3">
              <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center justify-between">
                <span>Precision-Recall Curve (PR-AUC)</span>
                <span className="text-emerald-400 font-mono text-[11px]">PR-AUC: {metrics?.pr_auc?.toFixed(4)}</span>
              </h3>

              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={activeEval.pr_curve} margin={{ top: 10, right: 20, left: 0, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="recall"
                      type="number"
                      domain={[0, 1]}
                      stroke="#64748b"
                      fontSize={11}
                      label={{ value: 'Recall', position: 'insideBottom', offset: -10, fill: '#64748b', fontSize: 11 }}
                    />
                    <YAxis
                      domain={[0, 1]}
                      stroke="#64748b"
                      fontSize={11}
                      label={{ value: 'Precision', angle: -90, position: 'insideLeft', fill: '#64748b', fontSize: 11 }}
                    />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#020617', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }}
                    />
                    <Line type="monotone" dataKey="precision" stroke="#10b981" strokeWidth={2.5} dot={false} name="PR Curve" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Calibration Curve */}
            <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-3">
              <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center justify-between">
                <span>Reliability / Calibration Deciles</span>
                <span className="text-purple-400 font-mono text-[11px]">10 Decile Bins</span>
              </h3>

              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={activeEval.calibration} margin={{ top: 10, right: 20, left: 0, bottom: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="mean_predicted_probability"
                      type="number"
                      domain={[0, 1]}
                      stroke="#64748b"
                      fontSize={11}
                      label={{ value: 'Mean Predicted Prob', position: 'insideBottom', offset: -10, fill: '#64748b', fontSize: 11 }}
                    />
                    <YAxis
                      domain={[0, 1]}
                      stroke="#64748b"
                      fontSize={11}
                      label={{ value: 'Empirical Positive Rate', angle: -90, position: 'insideLeft', fill: '#64748b', fontSize: 11 }}
                    />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#020617', borderColor: '#334155', borderRadius: '8px', fontSize: '11px' }}
                    />
                    <Line
                      type="monotone"
                      dataKey="empirical_positive_rate"
                      stroke="#a855f7"
                      strokeWidth={2.5}
                      dot={{ r: 4, fill: '#a855f7' }}
                      name="Observed Fraud Rate"
                    />
                    <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#475569" strokeDasharray="4 4" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Threshold Sweep Table */}
          {activeEval.threshold_sweep && activeEval.threshold_sweep.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-sm font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
                <TrendingUp size={16} className="text-cyan-400" />
                19-Point Operating Threshold Sweep
              </h3>

              <div className="border border-slate-800 rounded-xl bg-slate-900/40 backdrop-blur overflow-hidden shadow-lg">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse font-mono text-xs">
                    <thead>
                      <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                        <th className="py-2.5 px-4">Threshold</th>
                        <th className="py-2.5 px-4">Flagged Fraud</th>
                        <th className="py-2.5 px-4">TP</th>
                        <th className="py-2.5 px-4">FP</th>
                        <th className="py-2.5 px-4">FN</th>
                        <th className="py-2.5 px-4">TN</th>
                        <th className="py-2.5 px-4">Precision</th>
                        <th className="py-2.5 px-4">Recall</th>
                        <th className="py-2.5 px-4">F1 Score</th>
                        <th className="py-2.5 px-4">FPR</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60">
                      {activeEval.threshold_sweep.map((pt, idx) => {
                        const isCurrent = Math.abs(pt.threshold - activeEval.threshold) < 0.001;
                        return (
                          <tr
                            key={idx}
                            className={`hover:bg-slate-800/40 transition ${
                              isCurrent ? 'bg-cyan-950/30 font-bold text-cyan-300' : 'text-slate-300'
                            }`}
                          >
                            <td className="py-2 px-4">
                              {pt.threshold.toFixed(2)}
                              {isCurrent && <span className="ml-1.5 text-[10px] text-cyan-400">★ active</span>}
                            </td>
                            <td className="py-2 px-4">{pt.flagged_fraud_count}</td>
                            <td className="py-2 px-4 text-cyan-400">{pt.tp}</td>
                            <td className="py-2 px-4 text-amber-400">{pt.fp}</td>
                            <td className="py-2 px-4 text-rose-400">{pt.fn}</td>
                            <td className="py-2 px-4 text-emerald-400">{pt.tn}</td>
                            <td className="py-2 px-4">{pt.precision?.toFixed(4) ?? '0.0000'}</td>
                            <td className="py-2 px-4">{pt.recall?.toFixed(4) ?? '0.0000'}</td>
                            <td className="py-2 px-4">{pt.f1_score?.toFixed(4) ?? '0.0000'}</td>
                            <td className="py-2 px-4">{pt.false_positive_rate?.toFixed(4) ?? '0.0000'}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* Methodology Caveats */}
          {activeEval.methodology_caveats && activeEval.methodology_caveats.length > 0 && (
            <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-2 text-xs">
              <h4 className="font-bold text-slate-300 flex items-center gap-1.5">
                <Info size={14} className="text-amber-400" />
                Methodology & Production Generalization Caveats
              </h4>
              <ul className="list-disc list-inside space-y-1 text-slate-400 font-sans leading-relaxed">
                {activeEval.methodology_caveats.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      ) : (
        <EmptyState
          title="No evaluation runs available"
          description="Select an ingested dataset above and execute your first offline evaluation run to generate confusion matrices, ROC/PR curves, and reliability charts."
        />
      )}
    </div>
  );
}
