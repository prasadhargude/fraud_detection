import { apiClient, API_BASE_URL } from './apiClient';
import type {
  HealthResponse,
  ModelInfoResponse,
  PredictionRequest,
  PredictionResponse,
  ReplayStatusResponse,
  StreamMetricsResponse,
  TransactionEventItem,
  FraudAlertItem,
  ReviewCaseItem,
  CaseDetailResponse,
  DatasetSummary,
  DatasetUploadResponse,
  BatchJobProgress,
  PaginatedScoredResults,
  TransactionFilterParams,
  TransactionDetailResponse,
  PaginatedTransactionsResponse,
  EvaluationMetricResponse,
  TransactionExplanationResponse,
  GlobalImportanceResponse,
  GraphSummaryResponse,
  GraphNeighborhoodResponse,
  GraphSubgraphResponse,
  GraphPathResponse,
  GraphComponentSummary,
  GraphCommunitySummary,
  GraphBuildRecord,
  GraphNode,
  SuspiciousClustersResponse,
  GeneratedReportSummary,
  GeneratedReportDetail,
  ReviewStatus,
  CasePriority,
  CaseOriginType,
} from '../types/api';

export const fraudApi = {
  // ==========================================================================
  // Health & Model Info
  // ==========================================================================
  getHealth: async (): Promise<HealthResponse> => {
    const res = await apiClient.get<HealthResponse>('/health');
    return res.data;
  },

  getModelInfo: async (): Promise<ModelInfoResponse> => {
    const res = await apiClient.get<ModelInfoResponse>('/model-info');
    return res.data;
  },

  predictSingle: async (req: PredictionRequest): Promise<PredictionResponse> => {
    const res = await apiClient.post<PredictionResponse>('/predict', {
      transaction: req.transaction,
      model_name: req.model_name,
    });
    return res.data;
  },

  // ==========================================================================
  // Stream & Replay Lifecycle
  // ==========================================================================
  getStreamStatus: async (): Promise<ReplayStatusResponse> => {
    const res = await apiClient.get<ReplayStatusResponse>('/stream/status');
    return res.data;
  },

  startReplay: async (params?: {
    rate?: number;
    max_events?: number;
    max_rows?: number;
    model_name?: string;
    continuous?: boolean;
  }): Promise<ReplayStatusResponse> => {
    const payload = {
      rate: params?.rate,
      max_events: params?.max_events ?? params?.max_rows,
      model_name: params?.model_name,
      continuous: params?.continuous,
    };
    const res = await apiClient.post<ReplayStatusResponse>('/stream/start', payload);
    return res.data;
  },

  pauseReplay: async (): Promise<ReplayStatusResponse> => {
    const res = await apiClient.post<ReplayStatusResponse>('/stream/pause');
    return res.data;
  },

  resumeReplay: async (): Promise<ReplayStatusResponse> => {
    const res = await apiClient.post<ReplayStatusResponse>('/stream/resume');
    return res.data;
  },

  stopReplay: async (): Promise<ReplayStatusResponse> => {
    const res = await apiClient.post<ReplayStatusResponse>('/stream/stop');
    return res.data;
  },

  resetReplay: async (): Promise<ReplayStatusResponse> => {
    const res = await apiClient.post<ReplayStatusResponse>('/stream/reset');
    return res.data;
  },

  stepReplay: async (): Promise<TransactionEventItem> => {
    const res = await apiClient.post<TransactionEventItem>('/stream/step');
    return res.data;
  },

  setReplaySpeed: async (rate: number): Promise<ReplayStatusResponse> => {
    const res = await apiClient.post<ReplayStatusResponse>('/stream/speed', { rate });
    return res.data;
  },

  setReplayLimit: async (limit: number | null): Promise<ReplayStatusResponse> => {
    const res = await apiClient.post<ReplayStatusResponse>('/stream/limit', { limit });
    return res.data;
  },

  getStreamMetrics: async (): Promise<StreamMetricsResponse> => {
    const res = await apiClient.get<StreamMetricsResponse>('/stream/metrics');
    return res.data;
  },

  getStreamEvents: async (params?: {
    page?: number;
    page_size?: number;
    limit?: number;
    offset?: number;
    session_id?: string;
    decision?: string;
    risk_tier?: string;
  }): Promise<{
    total: number;
    limit: number;
    offset: number;
    events: TransactionEventItem[];
  }> => {
    const q: Record<string, string | number> = {};
    if (params) {
      if (params.page !== undefined && params.page_size !== undefined) {
        q.limit = params.page_size;
        q.offset = (params.page - 1) * params.page_size;
      } else {
        if (params.limit !== undefined) q.limit = params.limit;
        if (params.offset !== undefined) q.offset = params.offset;
      }
      if (params.session_id) q.session_id = params.session_id;
      if (params.decision) q.decision = params.decision;
      if (params.risk_tier) q.risk_tier = params.risk_tier;
    }
    const res = await apiClient.get('/stream/events', { params: q });
    return res.data;
  },

  getStreamAlerts: async (params?: {
    page?: number;
    page_size?: number;
    limit?: number;
    offset?: number;
    severity?: string;
    status?: string;
    decision?: string;
    min_score?: number;
  }): Promise<{
    total: number;
    limit: number;
    offset: number;
    alerts: FraudAlertItem[];
  }> => {
    const q: Record<string, string | number> = {};
    if (params) {
      if (params.page !== undefined && params.page_size !== undefined) {
        q.limit = params.page_size;
        q.offset = (params.page - 1) * params.page_size;
      } else {
        if (params.limit !== undefined) q.limit = params.limit;
        if (params.offset !== undefined) q.offset = params.offset;
      }
      if (params.status) q.status = params.status;
      if (params.severity) q.severity = params.severity;
      if (params.decision) q.decision = params.decision;
      if (params.min_score !== undefined) q.min_score = params.min_score;
    }
    const res = await apiClient.get('/stream/alerts', { params: q });
    return res.data;
  },

  reviewAlert: async (
    alertId: string,
    payload: { status: ReviewStatus; actor?: string; notes?: string }
  ): Promise<{ alert: FraudAlertItem; case: ReviewCaseItem; message: string }> => {
    const res = await apiClient.post(`/stream/alerts/${alertId}/review`, payload);
    return res.data;
  },

  // ==========================================================================
  // Dataset Management & Preflight
  // ==========================================================================
  uploadDataset: async (file: File): Promise<DatasetUploadResponse> => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await apiClient.post<DatasetUploadResponse>('/datasets/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return res.data;
  },

  listDatasets: async (limit = 50, offset = 0): Promise<DatasetSummary[]> => {
    const res = await apiClient.get<DatasetSummary[]>('/datasets', { params: { limit, offset } });
    return res.data;
  },

  getDataset: async (datasetId: string): Promise<DatasetSummary> => {
    const res = await apiClient.get<DatasetSummary>(`/datasets/${datasetId}`);
    return res.data;
  },

  getDatasetProgress: async (datasetId: string): Promise<{
    dataset_id: string;
    has_job: boolean;
    status?: string;
    progress_pct?: number;
    job?: BatchJobProgress;
  }> => {
    const res = await apiClient.get(`/datasets/${datasetId}/progress`);
    return res.data;
  },

  scoreDataset: async (
    datasetId: string,
    payload?: { model_id?: string; batch_size?: number }
  ): Promise<BatchJobProgress> => {
    const res = await apiClient.post<BatchJobProgress>(`/datasets/${datasetId}/score`, payload || {});
    return res.data;
  },

  getDatasetResults: async (datasetId: string, page = 1, page_size = 50): Promise<PaginatedScoredResults> => {
    const res = await apiClient.get<PaginatedScoredResults>(`/datasets/${datasetId}/results`, {
      params: { page, page_size },
    });
    return res.data;
  },

  getScoredCsvUrl: (datasetId: string): string => {
    return `${API_BASE_URL}/datasets/${datasetId}/download/scored-csv`;
  },

  // ==========================================================================
  // Batch Scoring Jobs
  // ==========================================================================
  listJobs: async (limit = 50, offset = 0): Promise<BatchJobProgress[]> => {
    const res = await apiClient.get<BatchJobProgress[]>('/jobs', { params: { limit, offset } });
    return res.data;
  },

  getJob: async (jobId: string): Promise<BatchJobProgress> => {
    const res = await apiClient.get<BatchJobProgress>(`/jobs/${jobId}`);
    return res.data;
  },

  cancelJob: async (jobId: string): Promise<{ job_id: string; status: string; message: string }> => {
    const res = await apiClient.post(`/jobs/${jobId}/cancel`);
    return res.data;
  },

  getJobResults: async (jobId: string, page = 1, page_size = 50): Promise<PaginatedScoredResults> => {
    const res = await apiClient.get<PaginatedScoredResults>(`/jobs/${jobId}/results`, {
      params: { page, page_size },
    });
    return res.data;
  },

  // ==========================================================================
  // Forensic Investigation & Enterprise Case Management (Phase 6C/6D)
  // ==========================================================================
  queryTransactions: async (params: TransactionFilterParams): Promise<PaginatedTransactionsResponse> => {
    const res = await apiClient.get<PaginatedTransactionsResponse>('/investigation/transactions', { params });
    return res.data;
  },

  getTransactionDetail: async (transactionId: string): Promise<TransactionDetailResponse> => {
    const res = await apiClient.get<TransactionDetailResponse>(`/investigation/transactions/${transactionId}`);
    return res.data;
  },

  listReviewCases: async (params?: {
    status?: string;
    priority?: string;
    assignee?: string;
    origin_type?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<ReviewCaseItem[]> => {
    const res = await apiClient.get<ReviewCaseItem[]>('/investigation/cases', { params });
    return res.data;
  },

  createCase: async (payload: {
    title: string;
    summary?: string;
    origin_type: CaseOriginType;
    origin_ref?: string;
    priority?: CasePriority;
    assignee?: string;
    actor?: string;
    alert_ids?: string[];
    transaction_ids?: string[];
    account_ids?: string[];
    merchant_ids?: string[];
    cluster_id?: string;
    cluster_metadata?: Record<string, unknown>;
    initial_note?: string;
  }): Promise<CaseDetailResponse> => {
    const res = await apiClient.post<CaseDetailResponse>('/investigation/cases', payload);
    return res.data;
  },

  getReviewCaseDetail: async (caseId: string): Promise<CaseDetailResponse> => {
    const res = await apiClient.get<CaseDetailResponse>(`/investigation/cases/${caseId}`);
    return res.data;
  },

  transitionCase: async (
    caseId: string,
    payload: { status: ReviewStatus; actor?: string; notes?: string; disposition?: string }
  ): Promise<CaseDetailResponse> => {
    const res = await apiClient.post<CaseDetailResponse>(`/investigation/cases/${caseId}/transition`, payload);
    return res.data;
  },

  updateCaseMetadata: async (
    caseId: string,
    payload: {
      actor?: string;
      priority?: CasePriority;
      assignee?: string;
      title?: string;
      summary?: string;
      disposition?: string;
    }
  ): Promise<CaseDetailResponse> => {
    const res = await apiClient.patch<CaseDetailResponse>(`/investigation/cases/${caseId}`, payload);
    return res.data;
  },

  addCaseNote: async (
    caseId: string,
    payload: { author?: string; content: string }
  ): Promise<CaseDetailResponse> => {
    const res = await apiClient.post<CaseDetailResponse>(`/investigation/cases/${caseId}/notes`, payload);
    return res.data;
  },

  linkCaseEvidence: async (
    caseId: string,
    payload: {
      evidence_type: string;
      reference_id: string;
      title?: string;
      details?: Record<string, unknown>;
      actor?: string;
    }
  ): Promise<CaseDetailResponse> => {
    const res = await apiClient.post<CaseDetailResponse>(`/investigation/cases/${caseId}/evidence`, payload);
    return res.data;
  },

  unlinkCaseEvidence: async (
    caseId: string,
    evidenceId: string,
    actor = 'analyst'
  ): Promise<CaseDetailResponse> => {
    const res = await apiClient.delete<CaseDetailResponse>(
      `/investigation/cases/${caseId}/evidence/${evidenceId}`,
      { params: { actor } }
    );
    return res.data;
  },

  exportCaseReport: async (caseId: string, report_title?: string): Promise<GeneratedReportSummary> => {
    const res = await apiClient.post<GeneratedReportSummary>(`/investigation/cases/${caseId}/report`, {
      report_title,
    });
    return res.data;
  },

  // ==========================================================================
  // Offline Model Evaluation
  // ==========================================================================
  runEvaluation: async (payload: {
    dataset_id: string;
    label_column: string;
    threshold?: number;
    dataset_provenance?: string;
    job_id?: string;
  }): Promise<EvaluationMetricResponse> => {
    const res = await apiClient.post<EvaluationMetricResponse>('/evaluation/run', payload);
    return res.data;
  },

  listEvaluationRuns: async (limit = 50, offset = 0): Promise<EvaluationMetricResponse[]> => {
    const res = await apiClient.get<EvaluationMetricResponse[]>('/evaluation/runs', { params: { limit, offset } });
    return res.data;
  },

  getEvaluationRun: async (evalId: string): Promise<EvaluationMetricResponse> => {
    const res = await apiClient.get<EvaluationMetricResponse>(`/evaluation/runs/${evalId}`);
    return res.data;
  },

  // ==========================================================================
  // Feature Explainability
  // ==========================================================================
  explainPayload: async (
    record: Record<string, unknown>,
    model_id?: string
  ): Promise<TransactionExplanationResponse> => {
    const res = await apiClient.post<TransactionExplanationResponse>('/explain/transaction', record, {
      params: model_id ? { model_id } : {},
    });
    return res.data;
  },

  explainTransaction: async (transactionId: string): Promise<TransactionExplanationResponse> => {
    const res = await apiClient.get<TransactionExplanationResponse>(`/explain/transaction/${transactionId}`);
    return res.data;
  },

  getGlobalImportance: async (model_id?: string): Promise<GlobalImportanceResponse> => {
    const res = await apiClient.get<GlobalImportanceResponse>('/explain/global', {
      params: model_id ? { model_id } : {},
    });
    return res.data;
  },

  // ==========================================================================
  // Graph Intelligence (Phase 6B)
  // ==========================================================================
  buildGraph: async (
    scopeOrDatasetId:
      | string
      | { scope_type: 'dataset' | 'job' | 'stream' | 'case'; scope_id?: string; dataset_id?: string; job_id?: string; case_id?: string }
  ): Promise<GraphSummaryResponse> => {
    if (typeof scopeOrDatasetId === 'string') {
      const res = await apiClient.post<GraphSummaryResponse>('/graph/build', {
        scope_type: 'dataset',
        scope_id: scopeOrDatasetId,
        dataset_id: scopeOrDatasetId,
      });
      return res.data;
    }
    const res = await apiClient.post<GraphSummaryResponse>('/graph/build', scopeOrDatasetId);
    return res.data;
  },

  listGraphBuilds: async (limit = 20): Promise<GraphBuildRecord[]> => {
    const res = await apiClient.get<GraphBuildRecord[]>('/graph/builds', { params: { limit } });
    return res.data;
  },

  getGraphSummary: async (): Promise<GraphSummaryResponse> => {
    const res = await apiClient.get<GraphSummaryResponse>('/graph/summary');
    return res.data;
  },

  searchGraphNodes: async (params: {
    q?: string;
    node_type?: string;
    min_risk_score?: number;
    limit?: number;
  }): Promise<{ items: GraphNode[] }> => {
    const res = await apiClient.get<{ items: GraphNode[] }>('/graph/search', { params });
    return res.data;
  },

  getGraphSubgraph: async (params?: {
    node_type?: string;
    min_score?: number;
    min_amount?: number;
    decision?: string;
    community_id?: number;
    component_id?: string;
    start_date?: string;
    end_date?: string;
    only_high_risk?: boolean;
    max_nodes?: number;
  }): Promise<GraphSubgraphResponse> => {
    const res = await apiClient.get<GraphSubgraphResponse>('/graph/subgraph', { params });
    return res.data;
  },

  getNodeNeighborhood: async (
    nodeId: string,
    hopDepth = 1,
    filters?: { min_score?: number; decision?: string; max_nodes?: number }
  ): Promise<GraphNeighborhoodResponse> => {
    const res = await apiClient.get<GraphNeighborhoodResponse>(
      `/graph/nodes/${encodeURIComponent(nodeId)}/neighborhood`,
      { params: { hop_depth: hopDepth, ...(filters || {}) } }
    );
    return res.data;
  },

  findGraphPath: async (sourceId: string, targetId: string): Promise<GraphPathResponse> => {
    const res = await apiClient.get<GraphPathResponse>('/graph/path', {
      params: { source_id: sourceId, target_id: targetId },
    });
    return res.data;
  },

  getGraphComponents: async (limit = 30): Promise<{ items: GraphComponentSummary[] }> => {
    const res = await apiClient.get<{ items: GraphComponentSummary[] }>('/graph/components', {
      params: { limit },
    });
    return res.data;
  },

  getGraphCommunities: async (limit = 30): Promise<{ items: GraphCommunitySummary[] }> => {
    const res = await apiClient.get<{ items: GraphCommunitySummary[] }>('/graph/communities', {
      params: { limit },
    });
    return res.data;
  },

  getSuspiciousClusters: async (minClusterSize = 3, minFraudRatio = 0.2): Promise<SuspiciousClustersResponse> => {
    const res = await apiClient.get<SuspiciousClustersResponse>('/graph/suspicious-clusters', {
      params: { min_cluster_size: minClusterSize, min_fraud_ratio: minFraudRatio },
    });
    return res.data;
  },

  getGraphExportUrl: (format: 'json' | 'csv' | 'graphml' = 'json'): string => {
    return `${API_BASE_URL}/graph/export?format=${format}`;
  },

  // ==========================================================================
  // Reports & Compliance Exports
  // ==========================================================================
  generateReport: async (payload: {
    dataset_id: string;
    job_id?: string;
    eval_id?: string;
    report_title?: string;
  }): Promise<GeneratedReportSummary> => {
    const res = await apiClient.post<GeneratedReportSummary>('/reports/generate', payload);
    return res.data;
  },

  listReports: async (limit = 50, offset = 0): Promise<GeneratedReportDetail[]> => {
    const res = await apiClient.get<GeneratedReportDetail[]>('/reports', { params: { limit, offset } });
    return res.data;
  },

  getReport: async (reportId: string): Promise<GeneratedReportDetail> => {
    const res = await apiClient.get<GeneratedReportDetail>(`/reports/${reportId}`);
    return res.data;
  },

  getReportHtmlUrl: (reportId: string): string => {
    return `${API_BASE_URL}/reports/${reportId}/download/html`;
  },

  getReportCsvUrl: (reportId: string): string => {
    return `${API_BASE_URL}/reports/${reportId}/download/csv`;
  },
};
