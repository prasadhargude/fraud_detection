"""
Pydantic Schemas for Phase 3 Analytics, Batch Scoring, Investigation,
Offline Evaluation, Explainability, Graph Analytics, and Reports.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from datetime import datetime

# ============================================================================
# 1. Dataset Management Schemas
# ============================================================================

class PreflightReport(BaseModel):
    dataset_id: str
    filename: str
    sha256_checksum: str
    file_size_bytes: int
    row_count: int
    column_count: int
    columns: List[str]
    missingness: Dict[str, Any]
    invalid_values: Dict[str, Any]
    category_coverage: Dict[str, Any]
    country_coverage: Dict[str, Any]
    duplicate_txn_ids: Dict[str, Any]
    label_availability: Dict[str, Any]
    historical_output_columns: List[str]
    schema_status: str  # "VALID", "VALID_WITH_WARNINGS", "INVALID"
    warnings: List[str]
    can_score: bool

class DatasetUploadResponse(BaseModel):
    dataset_id: str
    filename: str
    sha256_checksum: str
    file_size_bytes: int
    row_count: int
    column_count: int
    preflight: PreflightReport

class DatasetSummary(BaseModel):
    dataset_id: str
    filename: str
    sha256_checksum: str
    file_size_bytes: int
    row_count: int
    column_count: int
    columns: List[str]
    has_labels: bool
    has_historical_predictions: bool
    created_at: Optional[str] = None
    preflight_summary: Optional[Dict[str, Any]] = None

# ============================================================================
# 2. Batch Scoring Schemas
# ============================================================================

class BatchScoringRequest(BaseModel):
    model_id: Optional[str] = Field("calibrated_model", description="Model identifier from verified registry")
    batch_size: Optional[int] = Field(1000, description="Chunk size for batch processing")

class BatchJobProgress(BaseModel):
    job_id: str
    dataset_id: str
    model_id: str
    status: str  # QUEUED, VALIDATING, RUNNING, COMPLETED, COMPLETED_WITH_ERRORS, FAILED, CANCELLED
    total_rows: int
    processed_rows: int
    failed_rows: int
    progress_pct: float
    throughput_ops_sec: float
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    scored_file_path: Optional[str] = None
    error_details: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

class BatchScoringResultItem(BaseModel):
    result_id: str
    job_id: str
    dataset_id: str
    row_index: int
    source_txn_id: str
    account_id: Optional[str] = None
    merchant_id: Optional[str] = None
    amount: float
    country: str
    category: str
    score: float
    score_semantics: str
    decision: str
    risk_tier: str
    latency_ms: float
    ground_truth_label: Optional[int] = None
    historical_score: Optional[float] = None
    historical_decision: Optional[str] = None
    created_at: Optional[str] = None

class PaginatedScoredResultsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: List[BatchScoringResultItem]

# ============================================================================
# 3. Investigation Schemas
# ============================================================================

class TransactionFilterParams(BaseModel):
    transaction_id: Optional[str] = None
    dataset_id: Optional[str] = None
    job_id: Optional[str] = None
    session_id: Optional[str] = None
    source: Optional[str] = Field("all", description="Source: 'batch', 'stream', or 'all'")
    decision: Optional[str] = None
    risk_tier: Optional[str] = None
    review_status: Optional[str] = None
    min_score: Optional[float] = None
    max_score: Optional[float] = None
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    country: Optional[str] = None
    category: Optional[str] = None
    account_id: Optional[str] = None
    merchant_id: Optional[str] = None
    sort_by: Optional[str] = "score"
    sort_order: Optional[str] = "desc"
    page: int = 1
    page_size: int = 20

class TransactionDetailResponse(BaseModel):
    transaction_id: str
    source_type: str  # "batch" or "stream"
    dataset_or_session_id: str
    job_id: Optional[str] = None
    row_index_or_seq: Optional[int] = None
    source_txn_id: str
    account_id: Optional[str] = None
    merchant_id: Optional[str] = None
    amount: float
    hour: Optional[int] = None
    country: str
    category: str
    prediction_timestamp: Optional[str] = None
    raw_features: Dict[str, Any]
    
    # Newly computed model prediction
    model_id: str
    score: float
    score_semantics: str
    decision: str
    risk_tier: str
    latency_ms: float
    is_calibrated: bool
    prediction_vs_confirmed_note: Optional[str] = None

    # Clearly separated historical reference outputs from CSV
    historical_output: Optional[Dict[str, Any]] = None

    # Evaluation-only ground truth
    ground_truth_label: Optional[int] = None
    ground_truth_disclosure: Optional[str] = None

    # Linked operational alerts & cases
    linked_alert: Optional[Dict[str, Any]] = None
    linked_case: Optional[Dict[str, Any]] = None
    linked_cases: List[Dict[str, Any]] = []
    related_transactions: List[Dict[str, Any]] = []

    # Graph neighborhood summary
    graph_context: Optional[Dict[str, Any]] = None

    # Precomputed / on-demand local explanation
    explanation: Optional[Dict[str, Any]] = None

class PaginatedTransactionsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    items: List[Dict[str, Any]]

# ============================================================================
# 4. Offline Model Evaluation Schemas
# ============================================================================

class EvaluationRequest(BaseModel):
    dataset_id: str
    job_id: Optional[str] = None
    label_column: str = Field("is_fraud", description="Explicit ground truth column name in dataset")
    threshold: Optional[float] = Field(0.6, description="Decision threshold for fraud classification")
    dataset_provenance: Optional[str] = Field("unverified_synthetic", description="Provenance disclosure")

class EvaluationMetricResponse(BaseModel):
    eval_id: str
    dataset_id: str
    job_id: Optional[str] = None
    model_id: str
    threshold: float
    dataset_provenance: str
    total_samples: int
    positive_samples: int
    negative_samples: int
    positive_prevalence_pct: float
    metrics: Dict[str, Optional[float]]
    confusion_matrix: Dict[str, int]
    pr_curve: List[Dict[str, float]]
    roc_curve: List[Dict[str, float]]
    calibration: List[Dict[str, Any]]
    threshold_sweep: List[Dict[str, Any]]
    methodology_caveats: List[str]
    created_at: Optional[str] = None

# ============================================================================
# 5. Explainability Schemas
# ============================================================================

class FeatureContribution(BaseModel):
    feature_name: str
    observed_value: Any
    attribution_value: float
    direction: str  # "INCREASES_RISK", "DECREASES_RISK", "NEUTRAL"
    description: str

class TransactionExplanationResponse(BaseModel):
    transaction_id: str
    model_id: str
    score: float
    decision: str
    base_value: float
    explanation_method: str  # "TreeSHAP" or "PerturbationFallback"
    contributions: List[FeatureContribution]
    methodology_disclaimer: str
    cached: bool = False

class GlobalFeatureImportanceItem(BaseModel):
    feature_name: str
    mean_abs_attribution: float
    rank: int
    description: str

class GlobalImportanceResponse(BaseModel):
    model_id: str
    sample_size: int
    features: List[GlobalFeatureImportanceItem]
    methodology: str
    limitations: str

# ============================================================================
# 6. Graph Analytics Schemas
# ============================================================================

class GraphBuildRequest(BaseModel):
    scope_type: str = Field("dataset", description="Scope: 'dataset', 'job', 'stream', or 'case'")
    scope_id: Optional[str] = Field(None, description="Target dataset_id, job_id, session_id ('all' for all stream), or case_id")
    dataset_id: Optional[str] = None
    job_id: Optional[str] = None
    case_id: Optional[str] = None

class GraphSummaryResponse(BaseModel):
    build_id: Optional[str] = None
    scope_type: Optional[str] = None
    scope_id: Optional[str] = None
    dataset_id: Optional[str] = None
    job_id: Optional[str] = None
    case_id: Optional[str] = None
    source_type: Optional[str] = None
    total_nodes: int
    account_nodes: int
    merchant_nodes: int
    total_edges: int
    total_transactions: int = 0
    isolated_nodes: int = 0
    density: float
    connected_components: int
    largest_component_size: int = 0
    community_count: int = 0
    avg_account_degree: float
    avg_merchant_degree: float
    max_account_degree: int
    max_merchant_degree: int
    top_central_accounts: List[Dict[str, Any]] = []
    top_central_merchants: List[Dict[str, Any]] = []
    skipped_missing_entities: int = 0
    data_limitations: List[str] = []
    temporal_boundary_note: str

class GraphNode(BaseModel):
    id: str
    raw_id: Optional[str] = None
    label: str
    node_type: str  # "account" or "merchant"
    degree: int
    global_degree: Optional[int] = None
    total_txns: int = 0
    total_amount: float = 0.0
    fraud_incident_count: int
    uncertain_incident_count: int = 0
    max_risk_score: float
    avg_risk_score: float = 0.0
    degree_centrality: float = 0.0
    betweenness_centrality: float = 0.0
    community_id: Optional[int] = None
    component_id: Optional[str] = None
    risk_provenance: Optional[str] = None

class GraphLink(BaseModel):
    edge_id: Optional[str] = None
    source: str
    target: str
    relationship_type: str = "TRANSACTED_WITH"
    transaction_count: int = 1
    total_amount: float = 0.0
    avg_amount: float = 0.0
    max_score: float = 0.0
    avg_score: float = 0.0
    fraud_count: int = 0
    transaction_ids: List[str] = []
    transactions: List[Dict[str, Any]] = []
    first_observed: Optional[str] = None
    last_observed: Optional[str] = None
    risk_provenance: Optional[str] = None
    txn_id: str
    amount: float
    score: float
    decision: str
    risk_tier: str
    timestamp_or_seq: Any

class GraphNeighborhoodResponse(BaseModel):
    root_node_id: str
    root_raw_id: Optional[str] = None
    root_node_type: str
    hop_depth: int
    nodes: List[GraphNode]
    links: List[GraphLink]
    shared_neighbors: List[Dict[str, Any]] = []
    transaction_concentration: Optional[Dict[str, Any]] = None
    linked_alerts_count: int = 0
    linked_cases: List[Dict[str, Any]] = []
    caveat: str

class SuspiciousClusterItem(BaseModel):
    cluster_id: str
    node_count: int
    edge_count: int
    accounts_count: int
    merchants_count: int
    total_transactions: int = 0
    total_amount: float = 0.0
    density: float = 0.0
    high_risk_txn_count: int
    fraud_ratio: float
    flagged_ring_nodes: List[str]
    account_ids: List[str] = []
    merchant_ids: List[str] = []
    transaction_ids: List[str] = []
    associated_alerts: List[Dict[str, Any]] = []
    associated_cases: List[Dict[str, Any]] = []
    nodes: List[GraphNode]
    links: List[GraphLink]
    candidate_reason: str

class SuspiciousClustersResponse(BaseModel):
    total_clusters_detected: int
    clusters: List[SuspiciousClusterItem]
    disclaimer: str

# ============================================================================
# 7. Report Generation Schemas
# ============================================================================

class GenerateReportRequest(BaseModel):
    dataset_id: str
    job_id: Optional[str] = None
    eval_id: Optional[str] = None
    report_title: Optional[str] = "Fraud Intelligence Investigation & Evaluation Audit Report"

class GeneratedReportSummary(BaseModel):
    report_id: str
    dataset_id: str
    job_id: Optional[str] = None
    eval_id: Optional[str] = None
    case_id: Optional[str] = None
    report_type: str = "dataset"
    report_title: str
    html_url: str
    csv_export_url: Optional[str] = None
    summary: Dict[str, Any]
    created_at: Optional[str] = None

# ============================================================================
# 8. Enterprise Case Management Schemas (Phase 6C)
# ============================================================================

class CreateCaseRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=256)
    summary: Optional[str] = None
    origin_type: str = Field("MANUAL", description="ALERT, MULTI_ALERT, TRANSACTION, GRAPH_CLUSTER, MANUAL")
    origin_ref: Optional[str] = None
    priority: str = Field("MEDIUM", description="LOW, MEDIUM, HIGH, CRITICAL")
    assignee: Optional[str] = None
    actor: str = Field("analyst", description="Actor initiating the case")
    alert_ids: List[str] = []
    transaction_ids: List[str] = []
    account_ids: List[str] = []
    merchant_ids: List[str] = []
    cluster_id: Optional[str] = None
    cluster_metadata: Optional[Dict[str, Any]] = None
    initial_note: Optional[str] = None

class CaseTransitionRequest(BaseModel):
    status: str
    actor: str = "analyst"
    notes: Optional[str] = None
    disposition: Optional[str] = None

class CaseMetadataUpdateRequest(BaseModel):
    actor: str = "analyst"
    priority: Optional[str] = None
    assignee: Optional[str] = None
    title: Optional[str] = None
    summary: Optional[str] = None
    disposition: Optional[str] = None

class CaseNoteRequest(BaseModel):
    author: str = "analyst"
    content: str = Field(..., min_length=1)

class CaseEvidenceLinkRequest(BaseModel):
    evidence_type: str = Field(..., description="ALERT, TRANSACTION, ACCOUNT, MERCHANT, GRAPH_CLUSTER, REPORT")
    reference_id: str = Field(..., min_length=1)
    title: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
    actor: str = "analyst"

class CaseReportRequest(BaseModel):
    report_title: Optional[str] = None
