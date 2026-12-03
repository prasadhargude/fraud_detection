# Fraud Intelligence Platform — Phase 3: Analytics, Investigation & Evaluation Engine

## Executive Overview
Phase 3 extends the persistent transaction streaming and decision platform built in Phases 1 and 2 with an enterprise-grade offline analytics and forensic investigation suite. The platform now supports:
1. **Secure CSV Dataset Ingestion**: Cryptographic SHA-256 verification, path traversal prevention, and preflight schema/missingness/coverage validation.
2. **Chunked Asynchronous Batch Scoring**: Bounded-memory chunk processing using the Phase 1 verified model registry, progress tracking, cancellation, and formula-injection-safe CSV exports.
3. **Forensic Transaction & Case Investigation**: Multi-parameter search across streaming events and batch scoring results, separate display of historical CSV prediction columns, and linked alert/case histories.
4. **Rigorous Offline Model Evaluation**: True ground-truth evaluation (confusion matrix, precision, recall, F1, specificity, FPR, FNR, balanced accuracy, MCC, ROC-AUC, PR-AUC), threshold sweeps, reliability calibration deciles, and explicit synthetic provenance disclosure.
5. **Model-Native Explainability**: TreeSHAP local feature attributions, ranked directional impact (`INCREASES_RISK`, `DECREASES_RISK`, `NEUTRAL`), non-causal descriptions, in-memory caching, and global feature importance.
6. **NetworkX Graph Analytics**: Bipartite Account-Merchant network modeling, ego-network subgraph extraction for React visualizers, and candidate fraud ring / high-density cluster detection.
7. **Archival Compliance Reporting**: Self-contained, responsive, print-ready HTML reports with strict XSS escaping and downloadable sanitized CSV exports.

---

## Architecture & Module Structure

```
fraud_platform/
├── analytics/
│   ├── __init__.py               # Analytics package interface
│   ├── dataset_manager.py        # CSV upload, checksums, preflight validation
│   ├── batch_scorer.py           # Background batch inference, progress, sanitized CSV export
│   ├── investigation.py          # Forensic search across batch/stream, historical separation
│   ├── evaluator.py              # Offline model evaluation, sweeps, reliability deciles
│   ├── explainer.py              # TreeSHAP local attributions, caching, global importance
│   ├── graph_analytics.py        # Bipartite NetworkX modeling, ego-networks, fraud rings
│   └── reporter.py               # XSS-safe HTML report generator & download manager
├── api/
│   ├── analytics_routes.py       # FastAPI endpoints for Phase 3 analytics
│   ├── app.py                    # Application factory with registered analytics routes
│   └── routes.py                 # Phase 1 & 2 endpoints
├── db/
│   ├── models.py                 # SQLAlchemy models (DatasetRecord, BatchScoringJob, BatchScoringResult, EvaluationRun, GeneratedReport)
│   └── session.py                # Database connection & session management
├── models/
│   ├── registry.py               # ModelRegistry (calibrated_model, xgboost_main, xgboost_base)
│   └── calibrated.py             # CalibratedClassifierCV wrapper
├── preprocessing/
│   ├── preprocessor.py           # 22-feature deterministic preprocessor
│   └── schema.py                 # Feature definitions and column separation
└── config.py                     # Configuration settings, paths, and limits
```

---

## API Endpoints Reference

### 1. Dataset Management
| Method | Path | Description |
|---|---|---|
| `POST` | `/datasets/upload` | Upload CSV with SHA-256 calculation and preflight report |
| `GET` | `/datasets` | List uploaded datasets |
| `GET` | `/datasets/{dataset_id}` | Retrieve dataset details and preflight summary |
| `GET` | `/datasets/{dataset_id}/progress` | Get active scoring job status for dataset |
| `POST` | `/datasets/{dataset_id}/score` | Trigger chunked asynchronous batch scoring |
| `GET` | `/datasets/{dataset_id}/results` | Paginated scored transaction predictions |
| `GET` | `/datasets/{dataset_id}/download/scored-csv` | Download formula-injection-safe scored CSV |

### 2. Batch Scoring Jobs
| Method | Path | Description |
|---|---|---|
| `GET` | `/jobs` | List batch scoring jobs |
| `GET` | `/jobs/{job_id}` | Job progress, processed rows, throughput ops/sec |
| `POST` | `/jobs/{job_id}/cancel` | Cancel ongoing background scoring job |
| `GET` | `/jobs/{job_id}/results` | Paginated results for specific job |

### 3. Investigation
| Method | Path | Description |
|---|---|---|
| `GET` | `/investigation/transactions` | Filter transactions across batch/stream by score, decision, tier, amount, country, account, etc. |
| `GET` | `/investigation/transactions/{id}` | Forensic drilldown: features, model output, separated historical outputs, alerts, and cases |
| `GET` | `/investigation/cases` | List review cases with status/assignee filtering |
| `GET` | `/investigation/cases/{id}` | Case detail view with alert reason codes and review history |

### 4. Offline Model Evaluation
| Method | Path | Description |
|---|---|---|
| `POST` | `/evaluation/run` | Execute offline evaluation on verified ground truth column |
| `GET` | `/evaluation/runs` | List evaluation runs |
| `GET` | `/evaluation/runs/{id}` | Detailed metrics (ROC-AUC, PR-AUC, F1, MCC, curves, calibration) |

### 5. Feature Explainability
| Method | Path | Description |
|---|---|---|
| `POST` | `/explain/transaction` | Compute TreeSHAP attributions for transaction payload |
| `GET` | `/explain/transaction/{id}` | Compute or retrieve cached explanation for transaction by ID |
| `GET` | `/explain/global` | Global feature importance summary |

### 6. Graph Analytics
| Method | Path | Description |
|---|---|---|
| `POST` | `/graph/build` | Build bipartite account-merchant graph from dataset |
| `GET` | `/graph/summary` | Global graph topology metrics (nodes, edges, density, degrees) |
| `GET` | `/graph/nodes/{node_id}/neighborhood` | Ego-network subgraph (node-link format for visualizers) |
| `GET` | `/graph/suspicious-clusters` | Detect candidate fraud rings and high-density components |

### 7. Reports & Exports
| Method | Path | Description |
|---|---|---|
| `POST` | `/reports/generate` | Generate self-contained HTML audit report |
| `GET` | `/reports` | List generated compliance reports |
| `GET` | `/reports/{id}` | Report metadata and summary |
| `GET` | `/reports/{id}/download/html` | Download archival HTML report |
| `GET` | `/reports/{id}/download/csv` | Download linked scored CSV |

---

## Security & Integrity Safeguards

1. **Path Traversal Protection**: Uploaded filenames are sanitized by stripping directory components and non-whitelisted characters. Files are saved under generated UUID identifiers in `data/uploads/`.
2. **Formula Injection Sanitization (CSV)**: All exported CSV strings starting with `=`, `+`, `-`, `@`, `\t`, or `\r` are prefixed with `'` to prevent command execution in Microsoft Excel and Google Sheets.
3. **HTML XSS Escaping**: All dynamic strings (usernames, filenames, comments, raw attributes) are escaped via `html.escape` before being injected into HTML reports.
4. **Strict Ground-Truth Isolation**: `fraud_score`, `predicted_label`, `risk_tier`, `decision`, and `model_score` are strictly forbidden from being used as ground truth labels. Historical output columns from input CSVs are retained purely for comparative reference and are excluded from model features.
5. **Non-Causal Attribution Disclosures**: All local explanations clearly state that SHAP attributions represent statistical model mechanics, not causal evidence of fraudulent intent.
6. **Exploratory Graph Disclosures**: Bipartite graph components and candidate fraud rings are designated exploratory structural signals, not confirmed legal conspiracy.

---

## Phase 4 Frontend Handoff Specification

The React + TypeScript dashboard can consume the following primary contracts:

### 1. Dataset Upload & Preflight Modal
- **Endpoint**: `POST /datasets/upload` (`multipart/form-data`)
- **Key Response Fields**: `dataset_id`, `row_count`, `preflight.schema_status` (`VALID`, `VALID_WITH_WARNINGS`, `INVALID`), `preflight.can_score`, `preflight.warnings`, `preflight.category_coverage.coverage_pct`.

### 2. Processing Jobs Progress Bar
- **Endpoint**: `GET /jobs/{job_id}`
- **Key Response Fields**: `status`, `progress_pct` (0.0 to 100.0), `processed_rows`, `total_rows`, `throughput_ops_sec`.

### 3. Forensic Transaction Explorer
- **Endpoint**: `GET /investigation/transactions?page=1&page_size=20&decision=FRAUD&min_score=0.7`
- **Key Response Fields**: `total`, `page`, `total_pages`, `items: [{transaction_id, source_type, score, decision, risk_tier, amount, country, category, account_id, merchant_id}]`.

### 4. Single Transaction Detail & SHAP Waterfall
- **Endpoint**: `GET /investigation/transactions/{id}`
- **Key Response Fields**:
  - `model_id`, `score`, `decision`, `risk_tier`
  - `historical_output`: `{historical_fraud_score, historical_decision}` (rendered in a distinct comparative card)
  - `explanation.contributions`: array of `{feature_name, observed_value, attribution_value, direction, description}` (used to render bar charts or waterfall plots).

### 5. Offline Evaluation & Calibration Curves
- **Endpoint**: `GET /evaluation/runs/{eval_id}`
- **Key Response Fields**:
  - `metrics`: `{accuracy, precision, recall, f1_score, specificity, roc_auc, pr_auc, matthews_corrcoef}`
  - `confusion_matrix`: `{true_positives, false_positives, true_negatives, false_negatives}`
  - `pr_curve`: array of `{threshold, recall, precision}`
  - `roc_curve`: array of `{threshold, fpr, tpr}`
  - `calibration`: array of `{bin_index, bin_low, bin_high, mean_predicted_probability, empirical_positive_rate, sample_count}`
  - `threshold_sweep`: 19 evaluation points for interactive threshold slider.

### 6. Interactive Network Graph Explorer
- **Endpoint**: `GET /graph/nodes/{node_id}/neighborhood?hop_depth=2` or `GET /graph/suspicious-clusters`
- **Key Response Fields**:
  - `nodes`: array of `{id, label, node_type, degree, fraud_incident_count, max_risk_score}`
  - `links`: array of `{source, target, txn_id, amount, score, decision, risk_tier}`
  - Ready for drop-in consumption by Vis.js, React Force Graph, Cytoscape, or D3.

---

## Verification & Test Results
The test suite consists of **83 automated unit, integration, and regression tests**, all passing synchronously and asynchronously:
```bash
python -m pytest tests_platform/ -v
# ====================== 83 passed in 12.71s =======================
```
- **Phase 1 & 2 Regressions**: 58 passing tests (model registry, preprocessor, decision engine, streaming replay, alerts, review cases, websocket hub).
- **Phase 3 New Tests**: 25 passing tests (dataset upload validation, path traversal sanitization, chunked batch scoring, cancellation, formula injection safety, metric correctness, single-class edge cases, TreeSHAP explanations, caching, bipartite graph ego-networks, suspicious clusters, and HTML report XSS escaping).
