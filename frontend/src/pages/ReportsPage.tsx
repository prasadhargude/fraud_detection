import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  FileText,
  Plus,
  RefreshCw,
  Download,
  AlertTriangle,
  Globe,
} from 'lucide-react';
import { fraudApi } from '../services/endpoints';
import { Modal } from '../components/common/Modal';
import { EmptyState } from '../components/common/EmptyState';

export function ReportsPage() {
  const queryClient = useQueryClient();

  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [reportTitle, setReportTitle] = useState('Executive Fraud Risk & Analytical Audit');
  const [targetDatasetId, setTargetDatasetId] = useState('');
  const [targetJobId, setTargetJobId] = useState('');
  const [targetEvalId, setTargetEvalId] = useState('');
  const [createError, setCreateError] = useState<string | null>(null);

  // List existing reports
  const {
    data: reports,
    isLoading: reportsLoading,
    isFetching: reportsFetching,
    refetch: refetchReports,
  } = useQuery({
    queryKey: ['generated-reports-list'],
    queryFn: () => fraudApi.listReports(50, 0),
  });

  // Query datasets for creation form
  const { data: datasets } = useQuery({
    queryKey: ['datasets-list'],
    queryFn: () => fraudApi.listDatasets(50, 0),
  });

  // Query eval runs & batch jobs for creation form
  const { data: evalRuns } = useQuery({
    queryKey: ['eval-runs-list'],
    queryFn: () => fraudApi.listEvaluationRuns(50, 0),
  });
  const { data: batchJobs } = useQuery({
    queryKey: ['batch-jobs-list'],
    queryFn: () => fraudApi.listJobs(50, 0),
  });

  // Generate Report Mutation
  const generateMutation = useMutation({
    mutationFn: () =>
      fraudApi.generateReport({
        dataset_id: targetDatasetId,
        job_id: targetJobId || undefined,
        eval_id: targetEvalId || undefined,
        report_title: reportTitle.trim() || undefined,
      }),
    onSuccess: () => {
      setIsCreateModalOpen(false);
      setCreateError(null);
      queryClient.invalidateQueries({ queryKey: ['generated-reports-list'] });
    },
    onError: (err: any) => {
      setCreateError(err?.response?.data?.detail || err.message || 'Report generation failed');
    },
  });

  const handleOpenCreate = () => {
    if (datasets && datasets.length > 0 && !targetDatasetId) {
      setTargetDatasetId(datasets[0].dataset_id);
    }
    setCreateError(null);
    setIsCreateModalOpen(true);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <FileText className="text-cyan-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Compliance & Audit Report Downloads</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Generate and export formal financial crime audits, offline evaluation summaries, and scored transaction CSV exports.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={() => refetchReports()}
            disabled={reportsFetching}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-slate-100 hover:bg-slate-800 transition"
          >
            <RefreshCw size={14} className={reportsFetching ? 'animate-spin text-cyan-400' : ''} />
            Refresh
          </button>

          <button
            onClick={handleOpenCreate}
            className="px-3.5 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold text-xs transition flex items-center gap-1.5 shadow-md shadow-cyan-600/20"
          >
            <Plus size={14} />
            Generate New Report
          </button>
        </div>
      </div>

      {/* Reports Table */}
      <div className="border border-slate-800 rounded-xl bg-slate-900/40 backdrop-blur overflow-hidden shadow-lg">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse font-sans text-xs">
            <thead>
              <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold font-mono">
                <th className="py-3 px-4">Report ID</th>
                <th className="py-3 px-4">Title / Name</th>
                <th className="py-3 px-4">Target Dataset</th>
                <th className="py-3 px-4">Linked Eval ID</th>
                <th className="py-3 px-4">Created Time</th>
                <th className="py-3 px-4 text-right">Downloads</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {reportsLoading && (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-slate-500">
                    <RefreshCw className="animate-spin inline-block mr-2 text-cyan-400" size={16} />
                    Loading generated reports list...
                  </td>
                </tr>
              )}

              {!reportsLoading && (!reports || reports.length === 0) && (
                <tr>
                  <td colSpan={6} className="py-12">
                    <EmptyState
                      title="No reports generated yet"
                      description="Generate an executive HTML audit report for compliance reviews or offline documentation."
                      actionLabel="Generate Report"
                      onAction={handleOpenCreate}
                    />
                  </td>
                </tr>
              )}

              {!reportsLoading &&
                reports?.map((rep) => (
                  <tr key={rep.report_id} className="hover:bg-slate-800/40 transition">
                    <td className="py-3 px-4 font-mono font-bold text-slate-200">{rep.report_id}</td>
                    <td className="py-3 px-4 font-semibold text-cyan-400 max-w-[280px] truncate">
                      {rep.report_title}
                    </td>
                    <td className="py-3 px-4 font-mono text-slate-300">{rep.dataset_id}</td>
                    <td className="py-3 px-4 font-mono text-slate-400">{rep.eval_id || 'N/A'}</td>
                    <td className="py-3 px-4 text-slate-400 text-[11px]">
                      {rep.created_at ? new Date(rep.created_at).toLocaleString() : 'N/A'}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="flex items-center justify-end gap-2 font-sans">
                        <a
                          href={fraudApi.getReportHtmlUrl(rep.report_id)}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="px-2.5 py-1 rounded bg-slate-800 hover:bg-cyan-600 hover:text-white text-slate-200 text-xs transition flex items-center gap-1 shadow-sm"
                        >
                          <Globe size={12} />
                          HTML Report
                        </a>

                        {rep.csv_export_path && (
                          <a
                            href={fraudApi.getReportCsvUrl(rep.report_id)}
                            download
                            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-emerald-600 hover:text-white text-slate-200 text-xs transition flex items-center gap-1 shadow-sm"
                          >
                            <Download size={12} />
                            CSV Data
                          </a>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Generate Report Modal */}
      <Modal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        title="Generate Analytical & Compliance Report"
      >
        <div className="space-y-4 text-xs font-sans">
          <div>
            <label className="block text-slate-300 font-semibold mb-1">Report Title</label>
            <input
              type="text"
              value={reportTitle}
              onChange={(e) => setReportTitle(e.target.value)}
              placeholder="e.g., Executive Fraud Risk Audit"
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 focus:outline-none focus:border-cyan-500"
            />
          </div>

          <div>
            <label className="block text-slate-300 font-semibold mb-1">Target Ingested Dataset</label>
            <select
              value={targetDatasetId}
              onChange={(e) => setTargetDatasetId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 font-mono focus:outline-none focus:border-cyan-500 text-xs"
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
            <label className="block text-slate-300 font-semibold mb-1">Batch Scoring Job (Optional)</label>
            <select
              value={targetJobId}
              onChange={(e) => setTargetJobId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 font-mono focus:outline-none focus:border-cyan-500 text-xs"
            >
              <option value="">-- Latest Job for Dataset --</option>
              {batchJobs
                ?.filter((j) => !targetDatasetId || j.dataset_id === targetDatasetId)
                .map((j) => (
                  <option key={j.job_id} value={j.job_id}>
                    {j.job_id} ({j.model_id} • {j.status})
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label className="block text-slate-300 font-semibold mb-1">Attach Evaluation Run (Optional)</label>
            <select
              value={targetEvalId}
              onChange={(e) => setTargetEvalId(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-slate-100 font-mono focus:outline-none focus:border-cyan-500 text-xs"
            >
              <option value="">-- None / General Report --</option>
              {evalRuns?.map((er) => (
                <option key={er.eval_id} value={er.eval_id}>
                  {er.eval_id} (ROC-AUC: {er.metrics?.roc_auc?.toFixed(4)})
                </option>
              ))}
            </select>
          </div>

          {createError && (
            <div className="p-2.5 rounded bg-rose-950/60 border border-rose-800 text-rose-300 text-xs flex items-center gap-2">
              <AlertTriangle size={14} className="shrink-0" />
              <span>{createError}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-800">
            <button
              onClick={() => setIsCreateModalOpen(false)}
              className="px-3 py-1.5 rounded-lg border border-slate-800 hover:bg-slate-800 text-slate-300 font-semibold"
            >
              Cancel
            </button>
            <button
              onClick={() => generateMutation.mutate()}
              disabled={!targetDatasetId || generateMutation.isPending}
              className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-40 text-white font-semibold flex items-center gap-1.5 shadow-md shadow-cyan-600/20"
            >
              {generateMutation.isPending && <RefreshCw size={12} className="animate-spin" />}
              Generate Report
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
