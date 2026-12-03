# Phase 6A — Complete Repository & Functionality Audit

**Repository:** `C:\fraud_detection`  
**Audit Scope:** Full-stack inspection of `fraud_platform/`, `frontend/src/`, `tests_platform/`, `models_fraud/`, `fraud_platform.db`, and legacy prototype directories (`backend/`, `tests/`).

---

## 1. Repository Architecture & Hygiene Summary

### Authoritative Active Modules
- **Backend (`fraud_platform/`)**:
  - `api/`: `app.py`, `routes.py`, `stream_routes.py`, `analytics_routes.py`, `service.py`
  - `analytics/`: `dataset_manager.py`, `batch_scorer.py`, `investigation.py`, `evaluator.py`, `explainer.py`, `graph_analytics.py`, `reporter.py`
  - `stream/`: `replay_engine.py`, `alert_manager.py`, `metrics.py`, `websocket_hub.py`
  - `db/`: `session.py`, `models.py` (persisted in `fraud_platform.db` with 15,109 `transaction_events`, 4,871 `fraud_alerts`, 4,871 `review_cases`, 16,500 `batch_scoring_results`, 3 `dataset_records`, 3 `batch_scoring_jobs`, 2 `evaluation_runs`, 2 `generated_reports`)
  - `models/`: `registry.py`, `calibrated.py`, `xgboost_booster.py`
  - `preprocessing/`: `schema.py`, `encoders.py`, `preprocessor.py`
  - `decision/`: `risk_engine.py`
  - `schemas/`: `transaction.py`, `response.py`, `stream.py`, `analytics.py`
  - `audit/`: `logger.py`
- **Frontend (`frontend/src/`)**:
  - `App.tsx`, `main.tsx`, `index.css`
  - `components/`: `common/` (`Badge`, `EmptyState`, `MetricCard`, `Modal`), `graph/` (`CytoscapeGraph`), `investigation/` (`TransactionDrawer`), `layout/` (`Shell`, `Sidebar`, `Header`)
  - `hooks/`: `useLiveStream.ts`, `useReplayControls.ts`
  - `services/`: `apiClient.ts`, `endpoints.ts`, `websocketService.ts`
  - `types/`: `api.ts`
  - `pages/`: 11 active workstation pages routed in `App.tsx`
- **ML Artifacts (`models_fraud/`)**: Read-only calibrated & XGBoost artifacts + `test_synthetic_transactions (1).csv` (5,500 rows, 300 unique `account_id`, 150 unique `merchant_id`, 31 columns).
- **Tests (`tests_platform/`)**: 14 test files, 83 tests passing. Note: `test_reports_and_api.py` and `test_stream_api_endpoints.py` previously leaked test artifacts into `data/uploads/` and `fraud_platform.db`.

### Legacy / Unused Prototype Files Identified
- `backend/` and `tests/` (earlier Bank Account Fraud LightGBM prototype using `PHASE3_FINAL/`).
- Unrouted legacy frontend pages in `frontend/src/pages/`: `BatchAnalysisPage.tsx`, `DatasetEvaluationPage.tsx`, `DriftDashboardPage.tsx`, `SingleCasePage.tsx`, plus duplicate legacy client `frontend/src/services/api.ts` (none imported in `App.tsx`).

---

## 2. Workstation Functionality Matrix (All 11 Workstations)

### 1. Overview (`/`)
- **Frontend**: `frontend/src/pages/OverviewPage.tsx`
- **Backend Endpoints**: `GET /stream/metrics`, `GET /stream/status`, `GET /stream/events`, `GET /stream/alerts`
- **DB Entities**: `ReplaySession`, `TransactionEvent`, `FraudAlert` (plus in-memory `IncrementalMetricsTracker`)
- **Loading / Empty / Error States**: Shows `'...'` on metrics load; empty states for pie chart & tables; no explicit error banner on query failure.
- **Verified Defects**:
  1. **Broken Metrics Mapping**: Backend `/stream/metrics` returns `{ operational_metrics: { total_processed, events_per_second_rolling_60s, total_alerts, latency_stats_ms: { mean, p50, p95, p99 }, decision_distribution, risk_tier_distribution }, simulation_oracle_metrics }`. `OverviewPage.tsx` reads flat `metrics.total_processed`, `metrics.current_rate`, `metrics.latency_p95_ms`, `metrics.alert_counts.pending` — all `undefined`, causing KPI cards and charts to display `0` even during active replay.
  2. **Broken Recent Events Query**: `fraudApi.getStreamEvents({ page: 1, page_size: 8 })` sends `page`/`page_size`, whereas backend expects `limit`/`offset` and returns `{ total, limit, offset, events }` (not `items`). `recentEvents?.items` is always `undefined`.
  3. **Dead Row Click**: `OverviewPage` expects `onSelectTransaction` prop, which `App.tsx` never supplies. Clicking a transaction row or alert does nothing.

### 2. Live Monitor (`/monitor`)
- **Frontend**: `frontend/src/pages/LiveMonitorPage.tsx`, `hooks/useLiveStream.ts`, `hooks/useReplayControls.ts`, `services/websocketService.ts`
- **Backend Endpoints**: `GET /stream/status`, `POST /stream/start|pause|resume|stop|reset|step|speed|limit`, `GET /stream/metrics`, `GET /stream/events`, `GET /stream/alerts`, `WS /ws/stream`
- **DB Entities**: `ReplaySession`, `TransactionEvent`, `FraudAlert`, `ReviewCase`, `ReviewHistory`
- **Verified Defects**:
  1. **Payload Mismatch on `startReplay` & `setReplayLimit`**: `startReplay` sends `max_rows` (backend expects `max_events`); `setReplayLimit` sends `{ max_rows }` (backend expects `{ limit }`, causing HTTP 422).
  2. **Nested Metrics Mismatch**: `LiveMonitorPage` reads flat `metrics.throughput_ops_sec`, `metrics.latency_avg_ms`, `metrics.latency_p95_ms` instead of `operational_metrics.*`.
  3. **Dropped `INITIAL_SNAPSHOT` WebSocket Event**: `WebSocketClient._handleMessage` has no `case 'INITIAL_SNAPSHOT'`, dropping the initial status & metrics snapshot pushed on connect.
  4. **Shared Singleton WS Conflict**: `Header.tsx` connects `wsClient` on mount without cleanup, while `useLiveStream` calls `wsClient.disconnect()` on unmount, breaking the global Header WS status badge when navigating away from `/monitor`.
  5. **Dead Row Click**: `onSelectTransaction` is not passed from `App.tsx`; clicking stream rows or alerts does nothing.

### 3. Transactions (`/transactions`)
- **Frontend**: `frontend/src/pages/TransactionsPage.tsx`, `components/investigation/TransactionDrawer.tsx`
- **Backend Endpoints**: `GET /investigation/transactions`, `GET /investigation/transactions/{id}`, `POST /explain/transaction`, `GET /explain/transaction/{id}`
- **DB Entities**: `BatchScoringResult`, `TransactionEvent`, `FraudAlert`, `ReviewCase`
- **Verified Defects**:
  1. **Field Name Mismatches**: `TransactionsPage` renders `txn.fraud_score` (backend returns `score`), `txn.timestamp` (backend returns `created_at` / `ingestion_timestamp`, causing `Invalid Date`), and `txn.review_status` (never returned by backend).
  2. **Broken Search & Source Blending**: `InvestigationService.query_transactions()` ignores `transaction_id` search and `review_status` filters. When `source='all'`, it stops querying `TransactionEvent` whenever `BatchScoringResult` has `total > 0`, hiding all streamed transactions once any batch job exists.
  3. **Incomplete `raw_features` Breaks TreeSHAP**: `ReplayEngine` persists only `{hour, category, country}` in `TransactionEvent.raw_metadata`, and `InvestigationService._build_batch_detail()` puts only 5 fields in `raw_features`. Running TreeSHAP inside `TransactionDrawer` fails due to missing 17–19 mandatory features.
  4. **Full Page Reload Navigation & Missing Case/Related Links**: `onNavigateToGraph` uses `window.location.href` instead of React Router, and `TransactionsPage` ignores URL query params (`?account_id=...`, `?merchant_id=...`, `?dataset_id=...`, `?txn_id=...`). `TransactionDrawer` lacks linked Case navigation and related-transaction discovery.

### 4. Alerts & Cases (`/alerts`)
- **Frontend**: `frontend/src/pages/AlertsCasesPage.tsx`
- **Backend Endpoints**: `GET /stream/alerts`, `POST /stream/alerts/{alert_id}/review`, `GET /investigation/cases`, `GET /investigation/cases/{case_id}`
- **DB Entities**: `FraudAlert`, `ReviewCase`, `ReviewHistory`
- **Verified Defects**:
  1. **Missing Entity Context on Alerts**: `FraudAlert.to_dict()` omits `source_txn_id`, `account_id`, `merchant_id`, `amount`, and linked `case_id`, so Alerts table shows `Acc: N/A • Mer: N/A` and links by `event_id`.
  2. **Rigid 1:1 Case Data Model**: `ReviewCase.alert_id` is `UNIQUE NOT NULL`, preventing multi-alert cases, transaction-originated cases, graph-cluster cases, or manual investigations.
  3. **Incomplete Lifecycle & Workspace**: Only 4 statuses (`PENDING_REVIEW`, `INVESTIGATING`, `CONFIRMED_FRAUD`, `CLEARED`); missing `NEW`, `OPEN`, `UNDER_INVESTIGATION`, `ESCALATED`, `CLOSED`. No Case Workspace UI to add notes, change priority, assign analyst, attach/detach evidence (alerts, transactions, accounts, merchants, graph clusters, reports), transition case status directly, or export a case investigation report.

### 5. Dataset Uploads (`/datasets`)
- **Frontend**: `frontend/src/pages/DatasetUploadPage.tsx`
- **Backend Endpoints**: `POST /datasets/upload`, `GET /datasets`, `GET /datasets/{id}`, `POST /datasets/{id}/score`
- **DB Entities**: `DatasetRecord`, `BatchScoringJob`
- **Verified Defects**:
  1. Preflight details computed by backend (missingness, invalid values, duplicate `txn_id`s, category/country coverage %, warnings) are not rendered in the Dataset Upload / Repository view.
  2. Uses native `window.alert()` on error instead of inline/toast notifications.
  3. No direct navigation to Graph Explorer (`Build Graph`) or Evaluation (`Evaluate Dataset`) from an uploaded dataset row.

### 6. Batch Jobs (`/jobs`)
- **Frontend**: `frontend/src/pages/BatchJobsPage.tsx`
- **Backend Endpoints**: `GET /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/cancel`, `GET /jobs/{id}/results`, `GET /datasets/{id}/download/scored-csv`
- **DB Entities**: `BatchScoringJob`, `BatchScoringResult`
- **Verified Defects**:
  1. **Field Mismatches in Results Preview**: Reads `item.transaction_id` (backend returns `result_id` / `source_txn_id`), `item.fraud_score` (backend returns `score`), `item.inference_latency_ms` (backend returns `latency_ms`), and `currentJob.elapsed_seconds` (omitted by backend).
  2. **Polling Gap**: Polls only on `RUNNING`/`PENDING`, missing `QUEUED` and `VALIDATING`.
  3. **No Drilldown**: Scored rows cannot open the Transaction Investigation Drawer, and there is no link to build a Graph scoped to the batch job.

### 7. Model Evaluation (`/evaluation`)
- **Frontend**: `frontend/src/pages/EvaluationPage.tsx`
- **Backend Endpoints**: `POST /evaluation/run`, `GET /evaluation/runs`, `GET /evaluation/runs/{id}`
- **DB Entities**: `EvaluationRun`, `BatchScoringResult`, `DatasetRecord`
- **Verified Defects**:
  1. **Default Label Column Mismatch**: Defaults `labelColumn` to `is_fraud` instead of auto-detecting `label` from the selected dataset's preflight metadata.
  2. **Missing Summary Fields on `/evaluation/runs`**: `EvaluationRun.to_dict()` omits `total_samples`, `positive_samples`, `negative_samples`, `positive_prevalence_pct`, `methodology_caveats`, and `/evaluation/runs/{id}` hardcodes `positive_prevalence_pct: 0.0`.
  3. **Model ID Hardcoding**: `OfflineEvaluator.run_evaluation` hardcodes `model_id = "calibrated_model"` when result rows match dataset length, ignoring the actual job's `model_id`.

### 8. Explainability (`/explain`)
- **Frontend**: `frontend/src/pages/ExplainabilityPage.tsx`
- **Backend Endpoints**: `POST /explain/transaction`, `GET /explain/transaction/{id}`, `GET /explain/global`
- **DB Entities**: `BatchScoringResult`, `TransactionEvent` (via `InvestigationService`)
- **Verified Defects**:
  1. **Stored Transaction Failure**: Cannot reliably explain stored batch or stream transactions because full 22-feature vectors are not retrieved/persisted (see Transactions defect #3).
  2. **Disconnected Navigation**: Does not read `?txn_id=...` URL parameter, and lacks links back to Transaction Detail, Graph Context, or Cases.
  3. **Missing Model Selector**: Hardcodes `'calibrated_model'` for global importance and cannot choose model on stored transaction explain.

### 9. Graph Explorer (`/graph`) — **HIGHEST PRIORITY**
- **Frontend**: `frontend/src/pages/GraphExplorerPage.tsx`, `components/graph/CytoscapeGraph.tsx`
- **Backend Endpoints**: `POST /graph/build`, `GET /graph/summary`, `GET /graph/nodes/{id}/neighborhood`, `GET /graph/suspicious-clusters`
- **DB Entities**: `BatchScoringResult` (read-only); NO graph build persistence table.
- **Verified Defects**:
  1. **No Graph Build UI / Empty on Startup**: Backend stores `self.graph` only in memory (`GraphAnalyticsEngine`). The UI has no dataset/scope selector and no "Build Graph" button, leaving `/graph` permanently empty after restart unless manually triggered via API.
  2. **No Scope Isolation or Persistence**: Graph builds are not persisted in SQLite (`graph_builds` / scopes), cannot build from unscored CSV datasets, batch jobs, stream sessions, or cases, and `last_dataset_id` is never exposed in `/graph/summary`.
  3. **Truncated Edge & Transaction Data**: `get_node_neighborhood` and `find_suspicious_clusters` collapse multi-transaction edges into `txns[0]`, omitting stable edge IDs, transaction counts, associated transaction ID lists, and timestamps.
  4. **Missing Centrality & Community Analytics**: No degree centrality, betweenness centrality, Louvain/greedy modularity community detection, shared-neighbor analysis, transaction concentration, or path finding.
  5. **Broken Navigation & Prefix Bug**: "View Txns" links to `/transactions?account_id=acc:ACC_001` (with `acc:` prefix that doesn't exist in DB, and `TransactionsPage` ignores URL params anyway) via full-page `<a href>`.
  6. **Missing Investigation UI**: No edge selection side panel with transaction list, no path highlighting between entities, no node/risk/amount/date filters, no graph export (JSON/CSV/GraphML), no non-color-only visual encoding on risk edges/nodes, and no **Graph-to-Case** creation from suspicious clusters.

### 10. Reports (`/reports`)
- **Frontend**: `frontend/src/pages/ReportsPage.tsx`
- **Backend Endpoints**: `POST /reports/generate`, `GET /reports`, `GET /reports/{id}`, `GET /reports/{id}/download/html`, `GET /reports/{id}/download/csv`
- **DB Entities**: `GeneratedReport`, `DatasetRecord`, `BatchScoringJob`, `EvaluationRun`
- **Verified Defects**:
  1. **Dead CSV Download Button**: Renders `CSV Data` download button even when `csv_export_path` is `null` (causes 404).
  2. **Unwired Job Selector**: `targetJobId` state has no setter or UI dropdown.
  3. **No Case Investigation Report Export**: Cannot generate/export a compliance dossier for an investigation case.

### 11. System Health (`/health`)
- **Frontend**: `frontend/src/pages/SystemHealthPage.tsx`
- **Backend Endpoints**: `GET /health`, `GET /model-info`
- **Verified Defects**:
  1. **Schema Mismatches**: Reads `health.app_name`, `thresholds.uncertain_lower`, and `modelInfo.feature_schema` / `model_details` instead of backend's `features`, `threshold_config.real_threshold`, `threshold_config.fraud_threshold` (causing wrong `0.70` fallback to display instead of actual `0.60`!), and `models_metadata`.
  2. **Hardcoded Cards & Stale WS Path**: Displays hardcoded static model cards and `/ws/transactions` label while `wsClient` connects to `/ws/stream`.

---

## 3. Security & Infrastructure Findings Summary
1. `app.py` configures `allow_origins=["*"]` with `allow_credentials=True`.
2. All REST routes and `/ws/stream` lack authentication/RBAC enforcement for shared-network deployments.
3. Heavy endpoints (`/predict`, `/datasets/upload`, `/graph/build`) lack rate limiting.
4. `frontend` builds a single `1.37 MB` JS chunk without route-level code splitting, lacks a React `ErrorBoundary`, and uses `window.alert` instead of toast notifications.
5. `tests_platform` tests partially write into `data/uploads/` and `fraud_platform.db` instead of fully isolated temp storage.

