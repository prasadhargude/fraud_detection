import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useSearchParams, useNavigate } from 'react-router-dom';
import {
  Cpu,
  RefreshCw,
  AlertTriangle,
  Download,
  StopCircle,
  Layers,
  Eye,
  FileSpreadsheet,
  Share2,
} from 'lucide-react';
import { fraudApi } from '../services/endpoints';
import { DecisionBadge, RiskTierBadge } from '../components/common/Badge';
import { EmptyState } from '../components/common/EmptyState';
import { TransactionDrawer } from '../components/investigation/TransactionDrawer';
import { useToast } from '../components/common/ToastProvider';
import type { TransactionDetailResponse } from '../types/api';

export function BatchJobsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const activeJobId = searchParams.get('job_id') || '';

  const [resultsPage, setResultsPage] = useState(1);
  const [resultsPageSize] = useState(25);
  const [selectedTxn, setSelectedTxn] = useState<TransactionDetailResponse | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const {
    data: jobs,
    isLoading: jobsLoading,
    isFetching: jobsFetching,
    refetch: refetchJobs,
  } = useQuery({
    queryKey: ['batch-jobs-list'],
    queryFn: () => fraudApi.listJobs(50, 0),
    refetchInterval: (query) => {
      const running = query.state.data?.some((j) =>
        ['QUEUED', 'VALIDATING', 'RUNNING'].includes(j.status)
      );
      return running ? 1500 : false;
    },
  });

  const currentJob = jobs?.find((j) => j.job_id === activeJobId) || jobs?.[0];
  const isJobComplete =
    currentJob?.status === 'COMPLETED' || currentJob?.status === 'COMPLETED_WITH_ERRORS';

  const {
    data: resultsData,
    isLoading: resultsLoading,
    refetch: refetchResults,
  } = useQuery({
    queryKey: ['job-results', currentJob?.job_id, resultsPage, resultsPageSize],
    queryFn: () => {
      if (!currentJob) return null;
      return fraudApi.getJobResults(currentJob.job_id, resultsPage, resultsPageSize);
    },
    enabled: isJobComplete && !!currentJob?.job_id,
  });

  const cancelMutation = useMutation({
    mutationFn: (jobId: string) => fraudApi.cancelJob(jobId),
    onSuccess: () => {
      toast.info('Job Cancelled', 'Cancellation request submitted.');
      queryClient.invalidateQueries({ queryKey: ['batch-jobs-list'] });
    },
    onError: (err) => {
      toast.error('Cancellation Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  const handleOpenTxn = async (resultId: string) => {
    try {
      const detail = await fraudApi.getTransactionDetail(resultId);
      setSelectedTxn(detail);
      setDrawerOpen(true);
    } catch (e) {
      toast.error('Detail Load Failed', e instanceof Error ? e.message : 'Unable to load row detail');
    }
  };

  const getElapsedDisplay = (start: string | null, end: string | null) => {
    if (!start) return 'N/A';
    const sMs = new Date(start).getTime();
    const eMs = end ? new Date(end).getTime() : Date.now();
    const diffSec = Math.max(0, (eMs - sMs) / 1000);
    return `${diffSec.toFixed(2)}s`;
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'COMPLETED':
        return 'bg-emerald-950 text-emerald-400 border-emerald-800';
      case 'COMPLETED_WITH_ERRORS':
        return 'bg-amber-950 text-amber-400 border-amber-800';
      case 'RUNNING':
      case 'VALIDATING':
      case 'QUEUED':
        return 'bg-cyan-950 text-cyan-400 border-cyan-800 animate-pulse';
      case 'FAILED':
      case 'CANCELLED':
        return 'bg-rose-950 text-rose-400 border-rose-800';
      default:
        return 'bg-slate-900 text-slate-400 border-slate-800';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Cpu className="text-cyan-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Asynchronous Batch Scoring Jobs</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Track chunked ML scoring progress, inspect batch predictions, launch scoped graphs, and export sanitized CSVs.
          </p>
        </div>

        <button
          onClick={() => {
            refetchJobs();
            if (isJobComplete) refetchResults();
          }}
          disabled={jobsFetching}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-white hover:bg-slate-800 transition"
        >
          <RefreshCw size={14} className={jobsFetching ? 'animate-spin text-cyan-400' : ''} />
          Refresh Status
        </button>
      </div>

      {/* Active Job Hero Banner */}
      {currentJob && (
        <div className="p-6 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-5 shadow-xl">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <div className="flex items-center gap-2.5">
                <h2 className="text-base font-bold font-mono text-slate-100">{currentJob.job_id}</h2>
                <span
                  className={`text-[10px] font-mono uppercase px-2 py-0.5 rounded border font-semibold ${getStatusColor(
                    currentJob.status
                  )}`}
                >
                  {currentJob.status}
                </span>
              </div>
              <div className="text-xs text-slate-400 font-sans mt-1">
                Dataset: <span className="font-mono text-cyan-400">{currentJob.dataset_id}</span> • Model:{' '}
                <span className="font-mono text-slate-200">{currentJob.model_id}</span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {['QUEUED', 'VALIDATING', 'RUNNING'].includes(currentJob.status) && (
                <button
                  onClick={() => cancelMutation.mutate(currentJob.job_id)}
                  disabled={cancelMutation.isPending}
                  className="px-3 py-1.5 rounded-lg border border-rose-800 bg-rose-950/60 hover:bg-rose-900 text-rose-300 text-xs font-semibold flex items-center gap-1.5"
                >
                  <StopCircle size={14} /> Cancel Job
                </button>
              )}

              {isJobComplete && (
                <>
                  <button
                    onClick={async () => {
                      await fraudApi.buildGraph({
                        scope_type: 'job',
                        scope_id: currentJob.job_id,
                        job_id: currentJob.job_id,
                      });
                      navigate('/graph');
                    }}
                    className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-purple-600 text-white text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Share2 size={14} /> Build Job Graph
                  </button>
                  <a
                    href={fraudApi.getScoredCsvUrl(currentJob.dataset_id)}
                    download
                    className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Download size={14} /> Download Scored CSV
                  </a>
                </>
              )}
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="text-slate-400">Execution Progress</span>
              <span className="text-cyan-400 font-bold">{currentJob.progress_pct.toFixed(1)}%</span>
            </div>
            <div className="w-full h-3 bg-slate-950 rounded-full overflow-hidden border border-slate-800">
              <div
                className={`h-full transition-all duration-300 ${
                  currentJob.status === 'FAILED'
                    ? 'bg-rose-500'
                    : currentJob.status === 'COMPLETED'
                    ? 'bg-emerald-500'
                    : 'bg-gradient-to-r from-cyan-500 to-blue-500'
                }`}
                style={{ width: `${Math.min(100, currentJob.progress_pct)}%` }}
              />
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs font-mono">
            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-[10px] text-slate-500 uppercase">Processed Rows</div>
              <div className="text-sm font-bold text-slate-100 mt-0.5">
                {currentJob.processed_rows} / {currentJob.total_rows}
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-[10px] text-slate-500 uppercase">Throughput</div>
              <div className="text-sm font-bold text-cyan-400 mt-0.5">
                {currentJob.throughput_ops_sec ? `${currentJob.throughput_ops_sec.toFixed(1)} rows/s` : 'N/A'}
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-[10px] text-slate-500 uppercase">Elapsed Time</div>
              <div className="text-sm font-bold text-slate-300 mt-0.5">
                {getElapsedDisplay(currentJob.start_time, currentJob.end_time)}
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-[10px] text-slate-500 uppercase">Failed Rows</div>
              <div className="text-sm font-bold text-rose-400 mt-0.5">{currentJob.failed_rows}</div>
            </div>
            <div className="p-3 rounded-lg bg-slate-950 border border-slate-800/80">
              <div className="text-[10px] text-slate-500 uppercase">Created At</div>
              <div className="text-[11px] text-slate-400 mt-1 font-sans">
                {currentJob.created_at ? new Date(currentJob.created_at).toLocaleString() : 'N/A'}
              </div>
            </div>
          </div>

          {currentJob.error_details && (
            <div className="p-3 rounded-lg bg-rose-950/60 border border-rose-800 text-rose-300 text-xs flex items-center gap-2">
              <AlertTriangle size={14} className="shrink-0" />
              <span>Job Error: {currentJob.error_details}</span>
            </div>
          )}
        </div>
      )}

      {/* Scored Results Preview Table */}
      {isJobComplete && currentJob && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              <FileSpreadsheet size={16} className="text-cyan-400" />
              Scored Dataset Results Preview
            </h2>
            <div className="text-xs text-slate-400 font-mono">
              Total Scored Rows: <span className="text-slate-200 font-bold">{resultsData?.total ?? 0}</span>
            </div>
          </div>

          <div className="border border-slate-800 rounded-xl bg-slate-900/40 backdrop-blur overflow-hidden shadow-lg">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                    <th className="py-3 px-4">Row</th>
                    <th className="py-3 px-4">Transaction ID</th>
                    <th className="py-3 px-4">Account / Merchant</th>
                    <th className="py-3 px-4">Amount</th>
                    <th className="py-3 px-4">Model Score</th>
                    <th className="py-3 px-4">Decision</th>
                    <th className="py-3 px-4">Risk Tier</th>
                    <th className="py-3 px-4">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                  {resultsLoading && (
                    <tr>
                      <td colSpan={8} className="py-10 text-center text-slate-500 font-sans">
                        <RefreshCw className="animate-spin inline-block mr-2 text-cyan-400" size={16} />
                        Loading scored rows...
                      </td>
                    </tr>
                  )}

                  {!resultsLoading &&
                    resultsData?.items?.map((item) => (
                      <tr
                        key={item.result_id}
                        onClick={() => handleOpenTxn(item.result_id)}
                        className="hover:bg-slate-800/40 cursor-pointer transition"
                      >
                        <td className="py-2.5 px-4 text-slate-500">#{item.row_index}</td>
                        <td className="py-2.5 px-4 font-bold text-cyan-400">{item.source_txn_id}</td>
                        <td className="py-2.5 px-4 text-slate-400">
                          {item.account_id || 'N/A'} / {item.merchant_id || 'N/A'}
                        </td>
                        <td className="py-2.5 px-4 font-semibold text-slate-300">
                          ${item.amount?.toFixed(2) ?? '0.00'}
                        </td>
                        <td className="py-2.5 px-4 font-bold text-slate-100">{item.score?.toFixed(4)}</td>
                        <td className="py-2.5 px-4">
                          <DecisionBadge decision={item.decision} />
                        </td>
                        <td className="py-2.5 px-4">
                          <RiskTierBadge tier={item.risk_tier} />
                        </td>
                        <td className="py-2.5 px-4 text-slate-400 text-[11px]">
                          {item.latency_ms !== undefined ? `${item.latency_ms.toFixed(3)} ms` : 'N/A'}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>

            {resultsData && resultsData.total_pages > 1 && (
              <div className="px-4 py-2.5 border-t border-slate-800 bg-slate-950/80 flex items-center justify-between text-xs text-slate-400">
                <div>
                  Page {resultsPage} of {resultsData.total_pages}
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setResultsPage((p) => Math.max(1, p - 1))}
                    disabled={resultsPage <= 1}
                    className="px-2 py-1 rounded bg-slate-900 border border-slate-800 disabled:opacity-40 text-slate-200"
                  >
                    Prev
                  </button>
                  <button
                    onClick={() => setResultsPage((p) => Math.min(resultsData.total_pages, p + 1))}
                    disabled={resultsPage >= resultsData.total_pages}
                    className="px-2 py-1 rounded bg-slate-900 border border-slate-800 disabled:opacity-40 text-slate-200"
                  >
                    Next
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Historical Jobs List */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
          <Layers size={16} className="text-cyan-400" />
          Job History Queue
        </h2>

        <div className="border border-slate-800 rounded-xl bg-slate-900/40 backdrop-blur overflow-hidden shadow-lg">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                  <th className="py-3 px-4">Job ID</th>
                  <th className="py-3 px-4">Dataset ID</th>
                  <th className="py-3 px-4">Model</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Progress</th>
                  <th className="py-3 px-4">Created</th>
                  <th className="py-3 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                {!jobsLoading && (!jobs || jobs.length === 0) && (
                  <tr>
                    <td colSpan={7} className="py-10">
                      <EmptyState
                        title="No batch scoring jobs found"
                        description="Execute a batch scoring run from the Dataset Ingestion page."
                      />
                    </td>
                  </tr>
                )}

                {!jobsLoading &&
                  jobs?.map((j) => (
                    <tr
                      key={j.job_id}
                      onClick={() => {
                        setResultsPage(1);
                        setSearchParams({ job_id: j.job_id });
                      }}
                      className={`hover:bg-slate-800/40 transition cursor-pointer ${
                        currentJob?.job_id === j.job_id ? 'bg-cyan-950/20' : ''
                      }`}
                    >
                      <td className="py-3 px-4 font-bold text-slate-200">{j.job_id}</td>
                      <td className="py-3 px-4 text-cyan-400">{j.dataset_id}</td>
                      <td className="py-3 px-4 text-slate-300">{j.model_id}</td>
                      <td className="py-3 px-4">
                        <span
                          className={`text-[10px] font-mono uppercase px-2 py-0.5 rounded border font-semibold ${getStatusColor(
                            j.status
                          )}`}
                        >
                          {j.status}
                        </span>
                      </td>
                      <td className="py-3 px-4">
                        <span className="font-bold text-slate-200">{j.progress_pct.toFixed(0)}%</span>{' '}
                        <span className="text-slate-500">
                          ({j.processed_rows}/{j.total_rows})
                        </span>
                      </td>
                      <td className="py-3 px-4 text-slate-400 text-[11px] font-sans">
                        {j.created_at ? new Date(j.created_at).toLocaleString() : 'N/A'}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            setResultsPage(1);
                            setSearchParams({ job_id: j.job_id });
                          }}
                          className="px-2.5 py-1 rounded bg-slate-800 hover:bg-cyan-600 hover:text-white text-slate-200 text-xs font-sans transition inline-flex items-center gap-1"
                        >
                          <Eye size={12} /> Inspect
                        </button>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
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
