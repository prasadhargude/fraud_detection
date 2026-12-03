/**
 * Authoritative TypeScript Type Definitions for Fraud Intelligence Platform Enterprise v1.0
 * Synchronized with Backend Pydantic Schemas and Relational SQLAlchemy Models.
 */

// ============================================================================
// 1. Core Model & System Health
// ============================================================================

export type DecisionType = 'REAL' | 'UNCERTAIN' | 'FRAUD' | 'UNSCORED';
export type RiskTier = 'very_low' | 'low' | 'medium' | 'high' | 'very_high' | 'unscored';

export interface ThresholdMetadata {
  fraud_threshold: number;
  real_threshold: number;
  uncertainty_threshold: number;
  alpha: number;
  decision_bands?: Record<string, string>;
  risk_tier_bands?: Record<string, string>;
}

export interface ModelMetadata {
  model_id: string;
  model_class?: string;
  is_calibrated: boolean;
  score_semantics: string;
  calibrator_methods?: string[];
  num_folds?: number;
  n_trees?: number;
  n_features_in?: number;
  feature_names_in?: string[];
  intended_role?: string;
  source_file?: string;
  compatibility_warnings?: string[];
}

export interface ModelInfoResponse {
  active_model: string;
  is_calibrated: boolean;
  score_semantics: string;
  feature_count: number;
  features: string[];
  threshold_config: ThresholdMetadata;
  available_models: string[];
  models_metadata: ModelMetadata[];
  allowed_categories: string[];
  allowed_countries: string[];
}

export interface HealthResponse {
  status: string;
  version: string;
  active_model: string;
  models_available: string[];
}

export interface PredictionRequest {
  transaction: Record<string, unknown>;
  model_name?: string;
}

export interface PredictionResponse {
  txn_id: string | null;
  fraud_probability: number;
  score_semantics: string;
  is_calibrated: boolean;
  decision: 'REAL' | 'UNCERTAIN' | 'FRAUD';
  risk_tier: RiskTier;
  model_id: string;
  thresholds_applied: ThresholdMetadata;
  latency_ms: number;
}

// ============================================================================
// 2. Live Monitoring & Replay Streaming
// ============================================================================

export type ReplayState = 'IDLE' | 'RUNNING' | 'PAUSED' | 'STOPPED' | 'COMPLETED' | 'FAILED';

export interface ReplayStatusResponse {
  status: ReplayState;
  session_id: string | null;
  dataset: string | null;
  rate_events_per_sec: number;
  processed_count: number;
  total_rows: number;
  model_id: string;
  continuous: boolean;
  connected_ws_clients: number;
}

export interface StreamLatencyStats {
  sample_size: number;
  mean: number;
  p50: number;
  p95: number;
  p99: number;
}

export interface OperationalMetrics {
  total_processed: number;
  total_amount: number;
  avg_amount: number;
  events_per_second_overall: number;
  events_per_second_rolling_60s: number;
  rolling_alerts_60s: number;
  total_alerts: number;
  error_count: number;
  skipped_count: number;
  latency_stats_ms: StreamLatencyStats;
  decision_distribution: {
    REAL: number;
    UNCERTAIN: number;
    FRAUD: number;
  };
  risk_tier_distribution: {
    very_low: number;
    low: number;
    medium: number;
    high: number;
    very_high: number;
  };
  uptime_seconds: number;
}

export interface StreamMetricsResponse {
  operational_metrics: OperationalMetrics;
  simulation_oracle_metrics: {
    disclaimer: string;
    total_evaluated: number;
    confusion_matrix: { tp: number; fp: number; tn: number; fn: number };
    precision: number;
    recall: number;
  } | null;
}

export interface TransactionEventItem {
  event_id: string;
  session_id: string;
  sequence: number;
  source_txn_id: string;
  account_id: string | null;
  merchant_id: string | null;
  amount: number;
  hour: number;
  country: string;
  category: string;
  simulation_timestamp: string;
  ingestion_timestamp: string;
  prediction_timestamp: string;
  model_id: string;
  score: number;
  score_semantics: string;
  is_calibrated: boolean;
  decision: 'REAL' | 'UNCERTAIN' | 'FRAUD';
  risk_tier: RiskTier;
  latency_ms: number;
  ground_truth_label: number | null;
  metadata?: Record<string, unknown>;
}

export type ReviewStatus =
  | 'NEW'
  | 'OPEN'
  | 'PENDING_REVIEW'
  | 'INVESTIGATING'
  | 'UNDER_INVESTIGATION'
  | 'ESCALATED'
  | 'CONFIRMED_FRAUD'
  | 'CLEARED'
  | 'CLOSED';

export type CasePriority = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
export type CaseOriginType = 'ALERT' | 'MULTI_ALERT' | 'TRANSACTION' | 'GRAPH_CLUSTER' | 'MANUAL';

export interface FraudAlertItem {
  alert_id: string;
  event_id: string;
  transaction_id?: string;
  source_txn_id?: string | null;
  account_id?: string | null;
  merchant_id?: string | null;
  amount?: number | null;
  case_id?: string | null;
  case_reference?: string | null;
  session_id: string;
  severity: 'MEDIUM' | 'HIGH' | 'CRITICAL';
  decision: 'UNCERTAIN' | 'FRAUD';
  risk_tier: RiskTier;
  score: number;
  reason_codes: string[];
  status: ReviewStatus;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReviewCaseItem {
  case_id: string;
  case_reference: string;
  alert_id: string | null;
  event_id: string | null;
  title: string;
  summary: string | null;
  status: ReviewStatus;
  priority: CasePriority;
  origin_type: CaseOriginType;
  origin_ref: string | null;
  assignee: string | null;
  disposition: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
  alerts_count?: number;
  transactions_count?: number;
  entities_count?: number;
}

export interface ReviewHistoryItem {
  history_id: number;
  case_id: string;
  event_type: string;
  old_status: string;
  new_status: string;
  actor: string;
  notes: string | null;
  metadata?: Record<string, unknown> | null;
  timestamp: string;
}

export interface CaseTransactionRef {
  case_id: string;
  transaction_id: string;
  source_type: string;
  source_txn_id: string | null;
  dataset_id: string | null;
  amount?: number;
  score?: number;
  decision?: string;
  risk_tier?: string;
  account_id?: string | null;
  merchant_id?: string | null;
  added_by: string;
  added_at: string;
}

export interface CaseEntityRef {
  case_id: string;
  entity_type: 'account' | 'merchant' | 'graph_cluster' | string;
  entity_id: string;
  label: string;
  metadata?: Record<string, unknown>;
  added_by: string;
  added_at: string;
}

export interface CaseEvidenceItem {
  evidence_id: string;
  case_id: string;
  evidence_type: string;
  reference_id: string;
  title: string;
  details: Record<string, unknown>;
  added_by: string;
  created_at: string;
}

export interface CaseNoteItem {
  note_id: string;
  case_id: string;
  author: string;
  content: string;
  created_at: string;
}

export interface CaseDetailResponse extends ReviewCaseItem {
  alert: FraudAlertItem | null;
  alerts: FraudAlertItem[];
  transactions: CaseTransactionRef[];
  accounts: CaseEntityRef[];
  merchants: CaseEntityRef[];
  graph_clusters: CaseEntityRef[];
  evidence_items: CaseEvidenceItem[];
  notes_list: CaseNoteItem[];
  reports: GeneratedReportDetail[];
  history: ReviewHistoryItem[];
  allowed_transitions: ReviewStatus[];
}

export interface WebSocketMessage {
  type:
    | 'INITIAL_SNAPSHOT'
    | 'TRANSACTION_EVENT'
    | 'TRANSACTION'
    | 'FRAUD_ALERT'
    | 'ALERT'
    | 'STATUS_CHANGE'
    | 'METRICS_UPDATE'
    | 'METRICS'
    | 'CONNECTED'
    | 'ERROR';
  data?: unknown;
  message?: string;
}

// ============================================================================
// 3. Dataset Management & Preflight Validation
// ============================================================================

export interface PreflightReport {
  dataset_id: string;
  filename: string;
  sha256_checksum: string;
  file_size_bytes: number;
  row_count: number;
  column_count: number;
  columns: string[];
  missingness: Record<string, { null_count: number; null_percentage: number }>;
  invalid_values: Record<string, unknown>;
  category_coverage: {
    status?: string;
    known_categories_count?: number;
    unique_categories_in_data?: number;
    unknown_categories?: string[];
    unknown_rows_count?: number;
    coverage_pct?: number;
  };
  country_coverage: {
    status?: string;
    known_countries_count?: number;
    unique_countries_in_data?: number;
    unknown_countries?: string[];
    unknown_rows_count?: number;
    coverage_pct?: number;
  };
  duplicate_txn_ids: {
    checked: boolean;
    duplicate_count?: number;
    has_duplicates?: boolean;
    sample_duplicate_ids?: string[];
  };
  label_availability: {
    has_label_column: boolean;
    label_column_name: string | null;
    distribution?: Record<string, number>;
  };
  historical_output_columns: string[];
  schema_status: 'VALID' | 'VALID_WITH_WARNINGS' | 'INVALID';
  warnings: string[];
  can_score: boolean;
}

export interface DatasetUploadResponse {
  dataset_id: string;
  filename: string;
  sha256_checksum: string;
  file_size_bytes: number;
  row_count: number;
  column_count: number;
  preflight: PreflightReport;
}

export interface DatasetSummary {
  dataset_id: string;
  filename: string;
  sha256_checksum: string;
  file_size_bytes: number;
  row_count: number;
  column_count: number;
  columns: string[];
  has_labels: boolean;
  has_historical_predictions: boolean;
  created_at: string | null;
  preflight_summary?: PreflightReport;
}

// ============================================================================
// 4. Batch Scoring Jobs
// ============================================================================

export type BatchJobStatus =
  | 'QUEUED'
  | 'VALIDATING'
  | 'RUNNING'
  | 'COMPLETED'
  | 'COMPLETED_WITH_ERRORS'
  | 'FAILED'
  | 'CANCELLED';

export interface BatchJobProgress {
  job_id: string;
  dataset_id: string;
  model_id: string;
  status: BatchJobStatus;
  total_rows: number;
  processed_rows: number;
  failed_rows: number;
  progress_pct: number;
  throughput_ops_sec: number;
  start_time: string | null;
  end_time: string | null;
  scored_file_path: string | null;
  error_details: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface BatchScoringResultItem {
  result_id: string;
  job_id: string;
  dataset_id: string;
  row_index: number;
  source_txn_id: string;
  account_id: string | null;
  merchant_id: string | null;
  amount: number;
  country: string;
  category: string;
  score: number;
  score_semantics: string;
  decision: 'REAL' | 'UNCERTAIN' | 'FRAUD';
  risk_tier: RiskTier;
  latency_ms: number;
  ground_truth_label: number | null;
  historical_score: number | null;
  historical_decision: string | null;
  created_at: string | null;
}

export interface PaginatedScoredResults {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: BatchScoringResultItem[];
}

// ============================================================================
// 5. Forensic Investigation
// ============================================================================

export interface TransactionFilterParams {
  transaction_id?: string;
  dataset_id?: string;
  job_id?: string;
  session_id?: string;
  source?: 'batch' | 'stream' | 'all';
  decision?: DecisionType;
  risk_tier?: RiskTier;
  review_status?: string;
  min_score?: number;
  max_score?: number;
  min_amount?: number;
  max_amount?: number;
  country?: string;
  category?: string;
  account_id?: string;
  merchant_id?: string;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
  page?: number;
  page_size?: number;
}

export interface InvestigationTransactionItem {
  transaction_id: string;
  source_type: 'batch' | 'stream';
  source_txn_id: string;
  account_id: string | null;
  merchant_id: string | null;
  amount: number;
  country: string;
  category: string;
  score: number;
  fraud_score?: number;
  decision: 'REAL' | 'UNCERTAIN' | 'FRAUD';
  risk_tier: RiskTier;
  latency_ms: number;
  timestamp: string | null;
  review_status: string;
  linked_alert_id?: string | null;
  linked_case_id?: string | null;
  linked_case_reference?: string | null;
}

export interface RelatedTransactionRef {
  transaction_id: string;
  source_txn_id: string;
  source_type: 'batch' | 'stream';
  account_id: string | null;
  merchant_id: string | null;
  amount: number;
  score: number;
  decision: string;
  risk_tier: string;
  relation: string;
}

export interface TransactionDetailResponse {
  transaction_id: string;
  source_type: 'batch' | 'stream';
  dataset_or_session_id: string;
  job_id?: string | null;
  row_index_or_seq?: number;
  source_txn_id: string;
  account_id: string | null;
  merchant_id: string | null;
  amount: number;
  hour?: number;
  country: string;
  category: string;
  prediction_timestamp?: string | null;
  raw_features: Record<string, unknown>;
  model_id: string;
  score: number;
  score_semantics: string;
  decision: 'REAL' | 'UNCERTAIN' | 'FRAUD';
  risk_tier: RiskTier;
  latency_ms: number;
  is_calibrated: boolean;
  prediction_vs_confirmed_note?: string;
  historical_output?: {
    historical_fraud_score?: number;
    historical_decision?: string;
    provenance_note?: string;
  } | null;
  ground_truth_label: number | null;
  ground_truth_disclosure?: string;
  linked_alert?: FraudAlertItem | null;
  linked_case?: ReviewCaseItem | null;
  linked_cases?: ReviewCaseItem[];
  related_transactions?: RelatedTransactionRef[];
  graph_context?: {
    account_id?: string;
    merchant_id?: string;
    account_txn_count: number;
    merchant_txn_count: number;
  };
  explanation?: TransactionExplanationResponse | null;
}

export interface PaginatedTransactionsResponse {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: InvestigationTransactionItem[];
}

// ============================================================================
// 6. Offline Model Evaluation
// ============================================================================

export interface ConfusionMatrix {
  true_positives: number;
  false_positives: number;
  true_negatives: number;
  false_negatives: number;
}

export interface EvaluationMetricsMap {
  accuracy: number | null;
  precision: number | null;
  recall: number | null;
  specificity: number | null;
  f1_score: number | null;
  false_positive_rate: number | null;
  false_negative_rate: number | null;
  balanced_accuracy: number | null;
  matthews_corrcoef: number | null;
  roc_auc: number | null;
  pr_auc: number | null;
}

export interface CalibrationBin {
  bin_index: number;
  bin_low: number;
  bin_high: number;
  sample_count: number;
  mean_predicted_probability: number;
  empirical_positive_rate: number;
}

export interface ThresholdSweepPoint {
  threshold: number;
  tp: number;
  fp: number;
  tn: number;
  fn: number;
  precision: number;
  recall: number;
  f1_score: number;
  false_positive_rate: number;
  flagged_fraud_count: number;
}

export interface EvaluationMetricResponse {
  eval_id: string;
  dataset_id: string;
  job_id: string | null;
  model_id: string;
  threshold: number;
  dataset_provenance: string;
  total_samples: number;
  positive_samples: number;
  negative_samples: number;
  positive_prevalence_pct: number;
  metrics: EvaluationMetricsMap;
  confusion_matrix: ConfusionMatrix;
  pr_curve: Array<{ threshold: number; recall: number; precision: number }>;
  roc_curve: Array<{ threshold: number; fpr: number; tpr: number }>;
  calibration: CalibrationBin[];
  threshold_sweep: ThresholdSweepPoint[];
  methodology_caveats: string[];
  created_at: string | null;
}

// ============================================================================
// 7. Explainability
// ============================================================================

export interface FeatureContribution {
  feature_name: string;
  observed_value: unknown;
  attribution_value: number;
  direction: 'INCREASES_RISK' | 'DECREASES_RISK' | 'NEUTRAL';
  description: string;
}

export interface TransactionExplanationResponse {
  transaction_id: string;
  model_id: string;
  score: number;
  decision: string;
  base_value: number;
  explanation_method: string;
  contributions: FeatureContribution[];
  methodology_disclaimer: string;
  cached?: boolean;
}

export interface GlobalImportanceItem {
  feature_name: string;
  mean_abs_attribution: number;
  rank: number;
  description: string;
}

export interface GlobalImportanceResponse {
  model_id: string;
  sample_size: number;
  features: GlobalImportanceItem[];
  methodology: string;
  limitations: string;
}

// ============================================================================
// 8. Graph Intelligence (Phase 6B)
// ============================================================================

export interface GraphSummaryResponse {
  build_id?: string | null;
  scope_type?: string | null;
  scope_id?: string | null;
  dataset_id?: string | null;
  job_id?: string | null;
  case_id?: string | null;
  source_type?: string | null;
  total_nodes: number;
  account_nodes: number;
  merchant_nodes: number;
  total_edges: number;
  total_transactions?: number;
  isolated_nodes?: number;
  density: number;
  connected_components: number;
  largest_component_size?: number;
  community_count?: number;
  avg_account_degree: number;
  avg_merchant_degree: number;
  max_account_degree: number;
  max_merchant_degree: number;
  top_central_accounts?: GraphNode[];
  top_central_merchants?: GraphNode[];
  skipped_missing_entities?: number;
  data_limitations?: string[];
  temporal_boundary_note: string;
}

export interface GraphNode {
  id: string;
  raw_id?: string;
  label: string;
  node_type: 'account' | 'merchant' | string;
  degree: number;
  global_degree?: number;
  total_txns?: number;
  total_amount?: number;
  fraud_incident_count: number;
  uncertain_incident_count?: number;
  max_risk_score: number;
  avg_risk_score?: number;
  degree_centrality?: number;
  betweenness_centrality?: number;
  community_id?: number | null;
  component_id?: string | null;
  risk_provenance?: string;
}

export interface GraphEdgeTransactionItem {
  transaction_id: string;
  txn_id: string;
  source_txn_id: string;
  amount: number;
  score: number;
  decision: string;
  risk_tier: string;
  timestamp: string | null;
  seq: number;
  country: string;
  category: string;
}

export interface GraphLink {
  edge_id?: string;
  source: string;
  target: string;
  relationship_type?: string;
  transaction_count?: number;
  total_amount?: number;
  avg_amount?: number;
  max_score?: number;
  avg_score?: number;
  fraud_count?: number;
  transaction_ids?: string[];
  transactions?: GraphEdgeTransactionItem[];
  first_observed?: string | null;
  last_observed?: string | null;
  risk_provenance?: string;
  txn_id: string;
  amount: number;
  score: number;
  decision: string;
  risk_tier: string;
  timestamp_or_seq: unknown;
}

export interface GraphSubgraphResponse {
  nodes: GraphNode[];
  links: GraphLink[];
  truncated: boolean;
  total_matching_nodes: number;
  caveat: string;
}

export interface SharedNeighborItem {
  node_id: string;
  raw_id: string;
  node_type: string;
  shared_counterparty_count: number;
  max_risk_score: number;
}

export interface GraphNeighborhoodResponse {
  root_node_id: string;
  root_raw_id?: string;
  root_node_type: string;
  hop_depth: number;
  nodes: GraphNode[];
  links: GraphLink[];
  shared_neighbors?: SharedNeighborItem[];
  transaction_concentration?: {
    counterparty_count: number;
    total_transactions: number;
    total_amount: number;
    top_counterparty_txn_share: number;
    top_counterparty_amount_share: number;
  } | null;
  linked_alerts_count?: number;
  linked_cases?: ReviewCaseItem[];
  caveat: string;
}

export interface GraphPathResponse {
  found: boolean;
  source_id: string;
  target_id: string;
  path_length: number;
  path_node_ids: string[];
  path_edge_ids: string[];
  nodes: GraphNode[];
  links: GraphLink[];
  message: string;
}

export interface GraphComponentSummary {
  component_id: string;
  node_count: number;
  edge_count: number;
  accounts_count: number;
  merchants_count: number;
  total_transactions: number;
  total_amount: number;
  high_risk_txn_count: number;
  fraud_ratio: number;
  density: number;
  sample_nodes: string[];
}

export interface GraphCommunitySummary {
  community_id: number;
  node_count: number;
  edge_count: number;
  accounts_count: number;
  merchants_count: number;
  total_transactions: number;
  total_amount: number;
  high_risk_txn_count: number;
  fraud_ratio: number;
  density: number;
  sample_nodes: string[];
}

export interface GraphBuildRecord {
  build_id: string;
  scope_type: string;
  scope_id: string;
  dataset_id: string | null;
  job_id: string | null;
  case_id: string | null;
  source_type: string;
  node_count: number;
  edge_count: number;
  account_count: number;
  merchant_count: number;
  connected_components: number;
  density: number;
  suspicious_cluster_count: number;
  created_at: string | null;
}

export interface SuspiciousClusterItem {
  cluster_id: string;
  node_count: number;
  edge_count: number;
  accounts_count: number;
  merchants_count: number;
  total_transactions?: number;
  total_amount?: number;
  density?: number;
  high_risk_txn_count: number;
  fraud_ratio: number;
  flagged_ring_nodes: string[];
  account_ids?: string[];
  merchant_ids?: string[];
  transaction_ids?: string[];
  associated_alerts?: FraudAlertItem[];
  associated_cases?: ReviewCaseItem[];
  nodes: GraphNode[];
  links: GraphLink[];
  candidate_reason: string;
}

export interface SuspiciousClustersResponse {
  total_clusters_detected: number;
  clusters: SuspiciousClusterItem[];
  disclaimer: string;
}

// ============================================================================
// 9. Reports & Exports
// ============================================================================

export interface GeneratedReportSummary {
  report_id: string;
  dataset_id: string;
  job_id: string | null;
  eval_id: string | null;
  case_id?: string | null;
  report_type?: string;
  report_title: string;
  html_url: string;
  csv_export_url: string | null;
  summary: Record<string, unknown>;
  created_at: string | null;
}

export interface GeneratedReportDetail {
  report_id: string;
  dataset_id: string;
  job_id: string | null;
  eval_id: string | null;
  case_id?: string | null;
  report_type?: string;
  report_title: string;
  html_path: string;
  csv_export_path: string | null;
  summary: Record<string, unknown>;
  created_at: string | null;
}
