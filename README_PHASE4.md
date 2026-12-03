# Fraud Intelligence Platform — Phase 4: Full-Stack Frontend & Systems Integration

## Executive Overview
Phase 4 completes the **Fraud Intelligence Platform** by delivering a high-performance, professional financial crime and transaction analytics console built with **React 19**, **TypeScript (Strict Mode)**, **Vite**, **Tailwind CSS**, **TanStack Query**, **Recharts**, and **Cytoscape.js**. 

The frontend integrates directly with the live **FastAPI** backend and real-time **WebSocket** event streams developed in Phases 1–3. It enables fraud analysts, data scientists, and compliance officers to monitor live transaction streams, conduct deep forensic investigations, trigger batch scoring jobs, audit model reliability, explore account-merchant entity graphs, and generate compliance-ready audit reports.

---

## Architecture & Technology Stack

### 1. Technology Stack
- **Core Runtime**: Node.js >= 18.0.0, Python >= 3.10.
- **Frontend Framework**: React 19 + TypeScript (Strict Type Checking, `erasableSyntaxOnly` compliant).
- **Build Tooling & Dev Server**: Vite 8.
- **Styling & Design System**: Tailwind CSS with custom slate/navy dark theme tailored for financial risk operations.
- **Server State & Caching**: TanStack Query (React Query v5) with query key invalidation on state transitions.
- **Routing**: React Router v7 with declarative route configuration and active status tracking.
- **Charts & Data Visualization**: Recharts (ROC Curves, PR Curves, Latency Distributions, Calibration Deciles, Operational KPIs).
- **Network Graph Visualization**: Cytoscape.js with force-directed layout, entity-distinguished nodes (Accounts vs. Merchants), and neighborhood expansion.
- **Real-Time Streaming**: Native typed WebSocket client with exponential backoff reconnection, heartbeat liveness, and event deduplication.
- **Testing & Quality Assurance**: Vitest, React Testing Library, JSDOM, and Oxlint.

### 2. Frontend Directory Structure
```
c:\fraud_detection\frontend\
├── src\
│   ├── components\
│   │   ├── common\             # Reusable UI primitives (Badge, MetricCard, Modal, EmptyState)
│   │   ├── graph\              # Cytoscape bipartite network canvas (CytoscapeGraph)
│   │   ├── investigation\      # Transaction forensic drawer with on-demand SHAP (TransactionDrawer)
│   │   └── layout\             # Application Shell, Sidebar, and Top Header (Shell, Sidebar, Header)
│   ├── hooks\                  # Custom React hooks (useLiveStream, useReplayControls)
│   ├── pages\                  # 11 Dedicated Financial Crime Workstations:
│   │   ├── OverviewPage.tsx         # Operational command center & high-level KPIs
│   │   ├── LiveMonitorPage.tsx      # Real-time transaction replay & WebSocket stream
│   │   ├── TransactionsPage.tsx     # Paginated multi-filter transaction search
│   │   ├── AlertsCasesPage.tsx      # Alert queue & forensic review state machine
│   │   ├── DatasetUploadPage.tsx    # Drag-and-drop CSV preflight validation & scoring
│   │   ├── BatchJobsPage.tsx        # Background job lifecycle, progress & CSV export
│   │   ├── EvaluationPage.tsx       # Offline model evaluation, sweeps & ROC/PR curves
│   │   ├── ExplainabilityPage.tsx   # TreeSHAP waterfall & local feature attributions
│   │   ├── GraphExplorerPage.tsx    # Bipartite entity graph & fraud ring cluster analysis
│   │   ├── ReportsPage.tsx          # Compliance HTML audit reports & CSV downloads
│   │   └── SystemHealthPage.tsx     # Model registry status, feature schema & thresholds
│   ├── services\               # Centralized typed API client & WebSocket abstraction:
│   │   ├── apiClient.ts             # Axios HTTP client with base URL configuration
│   │   ├── endpoints.ts             # Strongly-typed REST endpoints matching FastAPI
│   │   └── websocketService.ts      # Resilient WebSocket stream with deduplication
│   ├── types\
│   │   └── api.ts                   # Authoritative TypeScript types matching Pydantic schemas
│   ├── __tests__\              # Component and unit tests (Vitest + React Testing Library)
│   ├── App.tsx                 # Root application with QueryClientProvider & BrowserRouter
│   ├── main.tsx                # Application entrypoint
│   └── index.css               # Design system tokens and Tailwind directives
├── package.json
├── tsconfig.json
└── vite.config.ts
```

---

## Workstations & Capabilities

| Workstation | Route | Description & Features |
|---|---|---|
| **Overview** | `/` | Operational metrics (Fraud/Real/Uncertain counts, High/Very High risk ratios, average/p95 latency), Recharts distribution charts, and live stream summary. |
| **Live Monitor** | `/monitor` | Real-time transaction streaming console. Full replay controls: Start, Pause, Resume, Stop, Reset, Step-by-One, Replay Rate Slider (1–100x), and Max Rows limit. Live latency percentile tracking. |
| **Transactions** | `/transactions` | Paginated investigation table across both live stream and batch datasets. Multi-criteria filtering (decision, tier, country, category, score, amount). Slide-out forensic drawer with 22 model inputs, historical column separation, and on-demand TreeSHAP attributions. |
| **Alerts & Cases** | `/alerts` | Alert review queue with status filtering. State-transition modal enforcing legitimate transition paths (`PENDING_REVIEW` $\to$ `INVESTIGATING` $\to$ `CONFIRMED_FRAUD` / `CLEARED`) with reviewer note logging and case audit history. |
| **Dataset Uploads** | `/datasets` | Secure drag-and-drop CSV ingestion. Automatic preflight summary calculation (SHA-256 hash, row/column counts, missingness, schema compatibility, ground truth detection). One-click batch scoring launch. |
| **Batch Jobs** | `/jobs` | Background job tracker with live progress bar, throughput (rows/sec), elapsed time, job cancellation, scored predictions preview, and formula-injection-safe CSV export download. |
| **Model Evaluation** | `/evaluation` | Offline evaluation against verified ground-truth labels. 11 core metrics (Precision, Recall, F1, Specificity, FPR, FNR, Balanced Acc, MCC, ROC-AUC, PR-AUC), interactive Confusion Matrix, ROC/PR curves, 10-bin Reliability Calibration chart, and 19-point Threshold Sweep table. |
| **Explainability** | `/explain` | Local TreeSHAP waterfall visualization showing feature contributions, directional impact (`INCREASES_RISK`, `DECREASES_RISK`, `NEUTRAL`), what-if perturbation simulator, and global feature importance ranking. |
| **Graph Explorer** | `/graph` | NetworkX bipartite account-merchant graph visualized via Cytoscape.js. Visual differentiation between accounts and merchants, ego-network 1-hop/2-hop neighborhood expansion, and candidate fraud ring cluster detection. |
| **Reports** | `/reports` | Compliance and executive report generation. One-click generation of self-contained, responsive, print-ready HTML reports with strict XSS escaping and downloadable sanitized CSV exports. |
| **System Health** | `/health` | Real-time backend connectivity check, active model metadata (`calibrated_model`), registered model variants (`xgboost_main`, `xgboost_base`), 22-feature schema order, decision thresholds, and simulation disclosure. |

---

## Installation & Running the Application

### 1. Prerequisites
- **Python**: 3.10+ with active virtual environment
- **Node.js**: 18.0.0+ and `npm`

### 2. Environment Configuration
Create `frontend/.env` (or copy from `frontend/.env.example`):
```env
VITE_API_BASE_URL=http://localhost:8000
```

### 3. Startup Commands

#### Backend (FastAPI)
Run from workspace root (`c:\fraud_detection`):
```bash
python -m uvicorn fraud_platform.api.app:app --host 127.0.0.1 --port 8000 --reload
```
The backend health check will be accessible at: `http://127.0.0.1:8000/health`.

#### Frontend (Vite Dev Server)
Run from the `frontend/` directory:
```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```
The application will be available at: `http://localhost:5173/`.

#### Production Build & Preview
```bash
cd frontend
npm run build
npm run preview
```

---

## Verification & Test Results

### 1. Frontend Quality Suite
All commands executed in `frontend/`:
- **TypeScript Strict Check**:
  ```bash
  npm run typecheck
  ```
  *Result*: **0 errors**.
- **Linter (Oxlint)**:
  ```bash
  npm run lint
  ```
  *Result*: **Found 0 warnings and 0 errors across 42 files**.
- **Unit & Component Tests (Vitest)**:
  ```bash
  npm run test
  ```
  *Result*: **6 test files passed, 14 tests passed, 0 failures**:
  - `Badge.test.tsx` (3 passed)
  - `MetricCard.test.tsx` (2 passed)
  - `Endpoints.test.ts` (2 passed)
  - `WebSocketService.test.ts` (3 passed)
  - `Shell.test.tsx` (1 passed)
  - `Modal.test.tsx` (3 passed)
- **Production Bundle**:
  ```bash
  npm run build
  ```
  *Result*: **Passed in 1.30s (`dist/index.html`, `dist/assets/index.js`, `dist/assets/index.css`)**.

### 2. Backend Regression Suite
Command executed in `c:\fraud_detection`:
```bash
python -m pytest tests_platform/ -v
```
*Result*: **83 passed, 54 warnings in 17.5s**. Zero regressions across Phases 1, 2, and 3.

---

## End-to-End Manual Verification Checklist

1. **Dashboard & KPIs**:
   - Navigate to `http://localhost:5173/`.
   - Verify top header shows "System Status: Online" and "Active Model: calibrated_model".
   - Confirm metric cards load real database counts (Transactions, Predicted Fraud, Alert Counts, Avg Latency).
2. **Live Replay & WebSocket Stream**:
   - Navigate to `http://localhost:5173/monitor`.
   - Click **Start Replay**. Verify the session status badge switches to `RUNNING` and transactions populate the live table in real time.
   - Adjust the speed slider to 5x. Verify throughput scales smoothly.
   - Test **Pause**, **Resume**, and **Step One** buttons.
   - Click **Stop** and **Reset**.
3. **Forensic Transaction Inspection**:
   - Navigate to `http://localhost:5173/transactions`.
   - Filter by Decision: `FRAUD` or Risk Tier: `VERY_HIGH`.
   - Click on any transaction row to open the slide-out **TransactionDrawer**.
   - Verify the 22 preprocessed input features are displayed alongside the current model probability.
   - Click **Explain Prediction** inside the drawer to trigger on-demand TreeSHAP attributions.
4. **Alert Queue & Investigation Workflow**:
   - Navigate to `http://localhost:5173/alerts`.
   - Locate an alert with status `PENDING_REVIEW` and click **Review**.
   - In the modal, select `INVESTIGATING` or `CONFIRMED_FRAUD`, add an investigator note, and click **Submit Transition**.
   - Verify the alert status updates in the UI and the review note is recorded in the case audit log.
5. **CSV Dataset Upload & Batch Scoring**:
   - Navigate to `http://localhost:5173/datasets`.
   - Upload `models_fraud/synthetic_fraud_dataset.csv`.
   - Confirm preflight checks display SHA-256 hash, 22-feature compatibility, and label detection.
   - Click **Score Dataset** to launch a background job.
6. **Batch Job Monitoring & CSV Download**:
   - Navigate to `http://localhost:5173/jobs`.
   - Observe the progress bar advance as chunked batch scoring executes.
   - Once completed, click **Download Scored CSV** and verify the file downloads with formula-injection sanitization.
7. **Offline Model Evaluation**:
   - Navigate to `http://localhost:5173/evaluation`.
   - Select an uploaded dataset with ground-truth labels and click **Run Evaluation**.
   - Inspect the interactive Confusion Matrix, ROC-AUC curve, PR-AUC curve, Reliability Calibration deciles, and 19-point threshold sweep table.
8. **TreeSHAP Explainability**:
   - Navigate to `http://localhost:5173/explain`.
   - Enter a Transaction ID to view the directional waterfall chart (`INCREASES_RISK` in rose, `DECREASES_RISK` in teal).
   - Test the What-If Perturbation simulator to evaluate model sensitivity to adjusted feature values.
9. **Bipartite Graph Explorer**:
   - Navigate to `http://localhost:5173/graph`.
   - Verify Cytoscape canvas renders Account (cyan) and Merchant (emerald) nodes.
   - Click on any node to view entity metadata and trigger 1-hop or 2-hop neighborhood expansion.
   - Click **Detect Fraud Rings** to highlight suspicious bipartite clusters.
10. **Compliance Reports**:
    - Navigate to `http://localhost:5173/reports`.
    - Generate an audit report for a scored dataset or evaluation run.
    - Click **Download HTML Report** to open the print-ready, self-contained compliance dossier.
11. **System Health & Disclosures**:
    - Navigate to `http://localhost:5173/health`.
    - Verify all 3 model variants (`calibrated_model`, `xgboost_main`, `xgboost_base`) are registered, the 22-feature schema order is listed, and the research simulation notice is prominently displayed.

---

## Security, Safety & Operational Disclosures
- **Research Simulation Notice**: This system is designed for financial fraud analytics research, algorithm benchmarking, and investigator workflow evaluation. Transactions replayed via the streaming service are synthetic and do not represent live production banking traffic.
- **Model Predictions vs. Confirmed Fraud**: High-risk model scores and alert recommendations reflect statistical patterns and should never be conflated with investigator-confirmed fraud until verified through formal compliance procedures.
- **Explainability Attribution**: SHAP values depict model feature associations and mathematical attributions; they do not establish causal relationships or legal culpability.
- **Formula Injection Safeguard**: All exported CSV files prefix potentially active formula triggers (`=`, `+`, `-`, `@`) with single quotes to protect spreadsheet users.
