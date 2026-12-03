import { useState, useRef } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  UploadCloud,
  FileCheck,
  AlertCircle,
  CheckCircle2,
  Play,
  ArrowRight,
  RefreshCw,
  HardDrive,
  Info,
  Share2,
  BarChart3,
} from 'lucide-react';
import { fraudApi } from '../services/endpoints';
import { EmptyState } from '../components/common/EmptyState';
import { useToast } from '../components/common/ToastProvider';
import type { DatasetUploadResponse } from '../types/api';

export function DatasetUploadPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [recentUpload, setRecentUpload] = useState<DatasetUploadResponse | null>(null);
  const [selectedModel, setSelectedModel] = useState('calibrated_model');

  const {
    data: datasets,
    isLoading: datasetsLoading,
    refetch: refetchDatasets,
  } = useQuery({
    queryKey: ['datasets-list'],
    queryFn: () => fraudApi.listDatasets(50, 0),
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => fraudApi.uploadDataset(file),
    onSuccess: (res) => {
      setRecentUpload(res);
      setSelectedFile(null);
      setUploadError(null);
      toast.success('Dataset Uploaded', `${res.filename} (${res.row_count} rows) verified.`);
      queryClient.invalidateQueries({ queryKey: ['datasets-list'] });
    },
    onError: (err) => {
      const msg = err instanceof Error ? err.message : 'CSV upload failed';
      setUploadError(msg);
      toast.error('Upload Failed', msg);
    },
  });

  const scoreMutation = useMutation({
    mutationFn: ({ datasetId, modelId }: { datasetId: string; modelId: string }) =>
      fraudApi.scoreDataset(datasetId, { model_id: modelId }),
    onSuccess: (job) => {
      toast.success('Batch Job Queued', `Job ${job.job_id} started.`);
      navigate(`/jobs?job_id=${job.job_id}`);
    },
    onError: (err) => {
      toast.error('Scoring Trigger Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  const buildGraphMutation = useMutation({
    mutationFn: (datasetId: string) => fraudApi.buildGraph({ scope_type: 'dataset', scope_id: datasetId, dataset_id: datasetId }),
    onSuccess: (res) => {
      toast.success('Graph Constructed', `${res.total_nodes} nodes, ${res.total_edges} edges`);
      queryClient.invalidateQueries({ queryKey: ['graph-summary'] });
      navigate('/graph');
    },
    onError: (err) => {
      toast.error('Graph Build Failed', err instanceof Error ? err.message : 'Error');
    },
  });

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') setDragActive(true);
    else if (e.type === 'dragleave') setDragActive(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const file = e.dataTransfer.files[0];
      if (file.name.toLowerCase().endsWith('.csv')) {
        setSelectedFile(file);
        setUploadError(null);
      } else {
        setUploadError('Only .csv files are supported.');
      }
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      if (file.name.toLowerCase().endsWith('.csv')) {
        setSelectedFile(file);
        setUploadError(null);
      } else {
        setUploadError('Only .csv files are supported.');
      }
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <UploadCloud className="text-cyan-400" size={24} />
            <h1 className="text-xl font-bold text-slate-100">Dataset Ingestion & Preflight Validation</h1>
          </div>
          <p className="text-xs text-slate-400 mt-1">
            Upload CSV transaction batches for cryptographic SHA-256 verification, preflight schema scanning, batch scoring, and graph construction.
          </p>
        </div>

        <button
          onClick={() => refetchDatasets()}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-slate-900 text-xs font-semibold text-slate-300 hover:text-white hover:bg-slate-800 transition"
        >
          <RefreshCw size={14} className={datasetsLoading ? 'animate-spin text-cyan-400' : ''} />
          Refresh Datasets
        </button>
      </div>

      {/* Upload & Dropzone Area */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-4">
          <div
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
            className={`border-2 border-dashed rounded-xl p-8 flex flex-col items-center justify-center text-center transition-all ${
              dragActive
                ? 'border-cyan-400 bg-cyan-950/20 scale-[0.99]'
                : 'border-slate-800 bg-slate-900/40 hover:border-slate-700 hover:bg-slate-900/60'
            }`}
          >
            <input ref={fileInputRef} type="file" accept=".csv" onChange={handleFileChange} className="hidden" />

            <div className="w-14 h-14 rounded-2xl bg-cyan-500/10 border border-cyan-500/20 text-cyan-400 flex items-center justify-center mb-4">
              <UploadCloud size={28} />
            </div>

            <h3 className="text-sm font-bold text-slate-100 mb-1">Drag & Drop transaction CSV file here</h3>
            <p className="text-xs text-slate-400 max-w-md mb-4">
              Maximum file size: 50MB. File must contain the 22-feature schema plus transaction/entity identifiers.
            </p>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold transition"
              >
                Browse Local Files
              </button>

              {selectedFile && (
                <button
                  type="button"
                  onClick={() => uploadMutation.mutate(selectedFile)}
                  disabled={uploadMutation.isPending}
                  className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold transition flex items-center gap-1.5"
                >
                  {uploadMutation.isPending ? <RefreshCw size={14} className="animate-spin" /> : <Play size={14} />}
                  Upload & Run Preflight Check
                </button>
              )}
            </div>

            {selectedFile && (
              <div className="mt-4 p-2 px-3 rounded-lg bg-slate-950 border border-slate-800 text-xs font-mono text-cyan-300 flex items-center gap-2">
                <FileCheck size={14} />
                <span>{selectedFile.name}</span>
                <span className="text-slate-500">({(selectedFile.size / 1024 / 1024).toFixed(2)} MB)</span>
              </div>
            )}

            {uploadError && (
              <div className="mt-4 p-3 rounded-lg bg-rose-950/60 border border-rose-800 text-rose-300 text-xs flex items-center gap-2">
                <AlertCircle size={14} className="shrink-0" />
                <span>{uploadError}</span>
              </div>
            )}
          </div>

          {/* Preflight Summary Card */}
          {recentUpload && (
            <div className="p-5 rounded-xl border border-cyan-500/30 bg-slate-900/80 backdrop-blur space-y-4 shadow-lg">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="text-emerald-400" size={20} />
                  <h3 className="text-sm font-bold text-slate-100">
                    Preflight Report: <span className="text-cyan-400 font-mono">{recentUpload.dataset_id}</span>
                  </h3>
                </div>
                <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded bg-emerald-950 text-emerald-400 border border-emerald-800">
                  {recentUpload.preflight?.schema_status || 'VALID'}
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800">
                  <div className="text-[10px] text-slate-500">ROWS / COLS</div>
                  <div className="text-base font-bold text-slate-200 mt-0.5">
                    {recentUpload.row_count} / {recentUpload.column_count}
                  </div>
                </div>
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800">
                  <div className="text-[10px] text-slate-500">SHA-256</div>
                  <div className="text-xs font-bold text-cyan-400 mt-1 truncate">
                    {recentUpload.sha256_checksum.slice(0, 14)}...
                  </div>
                </div>
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800">
                  <div className="text-[10px] text-slate-500">GROUND TRUTH</div>
                  <div className="text-xs font-bold mt-1">
                    {recentUpload.preflight?.label_availability?.has_label_column ? (
                      <span className="text-emerald-400">
                        {recentUpload.preflight.label_availability.label_column_name}
                      </span>
                    ) : (
                      <span className="text-slate-400">None</span>
                    )}
                  </div>
                </div>
                <div className="p-2.5 rounded bg-slate-950 border border-slate-800">
                  <div className="text-[10px] text-slate-500">CAT / CTRY COV</div>
                  <div className="text-xs font-bold text-slate-200 mt-1">
                    {recentUpload.preflight?.category_coverage?.coverage_pct ?? 100}% /{' '}
                    {recentUpload.preflight?.country_coverage?.coverage_pct ?? 100}%
                  </div>
                </div>
              </div>

              {recentUpload.preflight?.warnings && recentUpload.preflight.warnings.length > 0 && (
                <div className="p-3 rounded-lg bg-amber-950/30 border border-amber-800/50 text-[11px] text-amber-300 space-y-1">
                  {recentUpload.preflight.warnings.map((w, i) => (
                    <div key={i}>• {w}</div>
                  ))}
                </div>
              )}

              <div className="pt-3 border-t border-slate-800 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-slate-400">Model:</span>
                  <select
                    value={selectedModel}
                    onChange={(e) => setSelectedModel(e.target.value)}
                    className="bg-slate-950 border border-slate-800 rounded px-2.5 py-1 text-slate-200 font-mono text-xs"
                  >
                    <option value="calibrated_model">calibrated_model</option>
                    <option value="xgboost_main">xgboost_main</option>
                    <option value="xgboost_base">xgboost_base</option>
                  </select>
                </div>

                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => buildGraphMutation.mutate(recentUpload.dataset_id)}
                    className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-purple-600 text-white text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Share2 size={14} /> Build Graph
                  </button>
                  <button
                    onClick={() =>
                      scoreMutation.mutate({
                        datasetId: recentUpload.dataset_id,
                        modelId: selectedModel,
                      })
                    }
                    disabled={scoreMutation.isPending || !recentUpload.preflight?.can_score}
                    className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Play size={14} /> Execute Batch Scoring <ArrowRight size={14} />
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="space-y-4">
          <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur space-y-3">
            <h3 className="text-xs font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              <Info size={16} className="text-cyan-400" />
              Ingestion Guardrails & Lineage
            </h3>
            <ul className="text-xs text-slate-400 space-y-2 list-disc list-inside leading-relaxed">
              <li>
                <strong className="text-slate-300">22-Feature Schema:</strong> Strictly validated prior to scoring.
              </li>
              <li>
                <strong className="text-slate-300">Formula Injection Guard:</strong> Exported cells starting with `=`, `+`, `-`, or `@` are neutralized.
              </li>
              <li>
                <strong className="text-slate-300">Ground-Truth Isolation:</strong> Label columns are strictly excluded from inference.
              </li>
              <li>
                <strong className="text-slate-300">Dataset-Scoped Lineage:</strong> Batch jobs, graphs, evaluations, and reports track exact `dataset_id` & SHA-256 hash.
              </li>
            </ul>
          </div>
        </div>
      </div>

      {/* Uploaded Datasets Repository */}
      <div className="space-y-3">
        <h2 className="text-sm font-bold text-slate-200 uppercase tracking-wider flex items-center gap-2">
          <HardDrive size={16} className="text-cyan-400" />
          Ingested Datasets Repository
        </h2>

        <div className="border border-slate-800 rounded-xl bg-slate-900/40 backdrop-blur overflow-hidden shadow-lg">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
                  <th className="py-3 px-4">Dataset ID</th>
                  <th className="py-3 px-4">File Name / Hash</th>
                  <th className="py-3 px-4">Rows / Cols</th>
                  <th className="py-3 px-4">Schema</th>
                  <th className="py-3 px-4">Ground Truth</th>
                  <th className="py-3 px-4">Ingested At</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono text-xs">
                {!datasetsLoading && (!datasets || datasets.length === 0) && (
                  <tr>
                    <td colSpan={7} className="py-10">
                      <EmptyState
                        title="No datasets uploaded yet"
                        description="Upload a synthetic or evaluation CSV dataset using the dropzone above."
                      />
                    </td>
                  </tr>
                )}

                {!datasetsLoading &&
                  datasets?.map((ds) => (
                    <tr key={ds.dataset_id} className="hover:bg-slate-800/40 transition">
                      <td className="py-3 px-4 font-bold text-slate-200">{ds.dataset_id}</td>
                      <td className="py-3 px-4">
                        <div className="text-cyan-400 font-sans font-semibold">{ds.filename}</div>
                        <div className="text-[10px] text-slate-500">sha256: {ds.sha256_checksum.slice(0, 12)}...</div>
                      </td>
                      <td className="py-3 px-4 text-slate-300">
                        {ds.row_count} × {ds.column_count}
                      </td>
                      <td className="py-3 px-4 text-[11px]">
                        <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-200">
                          {ds.preflight_summary?.schema_status || 'VALID'}
                        </span>
                      </td>
                      <td className="py-3 px-4 font-sans text-[11px]">
                        {ds.has_labels ? (
                          <span className="text-emerald-400 font-semibold">
                            Yes ({ds.preflight_summary?.label_availability?.label_column_name || 'label'})
                          </span>
                        ) : (
                          <span className="text-slate-500">No</span>
                        )}
                      </td>
                      <td className="py-3 px-4 text-slate-400 text-[11px]">
                        {ds.created_at ? new Date(ds.created_at).toLocaleString() : 'N/A'}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <div className="flex items-center justify-end gap-1.5 font-sans">
                          <button
                            onClick={() => buildGraphMutation.mutate(ds.dataset_id)}
                            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-purple-600 text-slate-200 hover:text-white text-xs flex items-center gap-1"
                          >
                            <Share2 size={12} /> Graph
                          </button>
                          <button
                            onClick={() => navigate(`/evaluation?dataset_id=${encodeURIComponent(ds.dataset_id)}`)}
                            className="px-2.5 py-1 rounded bg-slate-800 hover:bg-cyan-600 text-slate-200 hover:text-white text-xs flex items-center gap-1"
                          >
                            <BarChart3 size={12} /> Eval
                          </button>
                          <button
                            onClick={() =>
                              scoreMutation.mutate({
                                datasetId: ds.dataset_id,
                                modelId: selectedModel,
                              })
                            }
                            disabled={scoreMutation.isPending}
                            className="px-2.5 py-1 rounded bg-emerald-700 hover:bg-emerald-600 text-white text-xs flex items-center gap-1"
                          >
                            <Play size={12} /> Score
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
