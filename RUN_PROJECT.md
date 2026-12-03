# How to Run the Fraud Intelligence Platform Enterprise v1.0

This guide provides instructions for starting, verifying, and operating the entire **Fraud Intelligence & Real-Time Analytics Platform** (FastAPI backend + React 19 frontend + WebSocket event streaming + SQLite persistence + ML model inference).

---

## 1. Quick Start (Fastest Way to Run)

### Option A: One-Click Windows Launchers
From the project root (`C:\fraud_detection`), you can run either:

- **Command Prompt / Windows Explorer**: Double-click `start_platform.bat`
- **PowerShell**: 
  ```powershell
  .\start_platform.ps1
  ```
*This automatically launches both the FastAPI backend and Vite frontend in separate terminal windows.*

---

### Option B: Manual Two-Terminal Launch

#### Terminal 1 — Start the Backend (FastAPI)
Open a terminal in `C:\fraud_detection`:
```powershell
python -m uvicorn fraud_platform.api.app:app --host 127.0.0.1 --port 8000 --reload
```
> **Backend URL**: [http://127.0.0.1:8000](http://127.0.0.1:8000)  
> **Health Check**: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)  
> **Interactive Swagger API Docs**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)  

#### Terminal 2 — Start the Frontend (React + Vite)
Open a second terminal in `C:\fraud_detection\frontend`:
```powershell
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```
> **Frontend Console**: [http://localhost:5173/](http://localhost:5173/)  

Open [http://localhost:5173/](http://localhost:5173/) in your web browser.

---

## 2. Complete Environment & Dependency Setup (First Time Setup)

If setting up the project on a new machine or fresh environment:

### Prerequisites
- **Python**: 3.10, 3.11, or 3.12 (64-bit)
- **Node.js**: 18.0.0 or higher
- **NPM**: 9.0.0 or higher

### Step 1: Install Backend Dependencies
From the repository root (`C:\fraud_detection`):
```powershell
# Optional: create & activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install requirements for Phases 1-3
pip install -r requirements_phase1.txt
pip install -r requirements_phase2.txt
pip install -r requirements_phase3.txt
```

### Step 2: Install Frontend Dependencies
From `C:\fraud_detection\frontend`:
```powershell
cd frontend
npm install
```

### Step 3: Frontend Configuration
Ensure `frontend/.env` exists (copied from `frontend/.env.example`):
```env
VITE_API_BASE_URL=http://localhost:8000
```

---

## 3. Platform Architecture & Service Map

```
                     ┌──────────────────────────────────────────┐
                     │   React 19 + TypeScript Console          │
                     │   http://localhost:5173                  │
                     │   (11 Dedicated Financial Workstations)  │
                     └────────────────────┬─────────────────────┘
                                          │
                   REST APIs (HTTP)       │        WebSocket Events (WS)
               http://127.0.0.1:8000      │      ws://127.0.0.1:8000/ws/stream
                                          │
                     ┌────────────────────▼─────────────────────┐
                     │         FastAPI Application Server       │
                     │         http://127.0.0.1:8000            │
                     └──────┬─────────────┬─────────────┬───────┘
                            │             │             │
        ┌───────────────────▼──┐   ┌──────▼──────┐   ┌──▼───────────────────┐
        │  Model Registry      │   │  Streaming  │   │  SQLite Persistence  │
        │  - calibrated_model  │   │  Replay     │   │  fraud_platform.db   │
        │  - xgboost_main      │   │  Engine     │   │  (WAL Journal Mode)  │
        │  - xgboost_base      │   │  (Async)    │   │                      │
        │  (models_fraud/)     │   │             │   │                      │
        └──────────────────────┘   └─────────────┘   └──────────────────────┘
```

---

## 4. End-to-End User Workstations & How to Use Them

Once both servers are running, access the 11 workstations via the left sidebar:

### 1. Overview Dashboard (`/`)
- View real-time database totals: Total Transactions, Predicted Fraud, Open Alerts, Inference Latency (p95).
- Inspect decision breakdowns (`REAL`, `UNCERTAIN`, `FRAUD`) and risk tier population charts.
- View recent streaming events and active security alerts.

### 2. Live Monitor (`/monitor`)
- Real-time transaction replay engine connected via WebSockets.
- **Controls**:
  - Click **Start Replay** to begin streaming synthetic transactions through the calibrated inference pipeline.
  - Use the **Rate Slider** to scale throughput from 1 to 100 transactions/sec.
  - Use **Pause**, **Resume**, **Step Txn** (step one transaction at a time), **Stop**, and **Reset State**.
- Watch live latency percentiles, throughput rates, and triggered fraud alerts.

### 3. Transactions Explorer (`/transactions`)
- Paginated search table across all ingested transactions.
- Filter by Decision (`FRAUD`, `REAL`, `UNCERTAIN`), Risk Tier, Country, Category, Score Range, and Amount.
- Click any row to open the slide-out **Forensic Transaction Drawer**:
  - Inspect the 22 preprocessed input features.
  - Review isolated historical predictions vs current model score.
  - Click **Explain Prediction** to generate on-demand TreeSHAP attributions.

### 4. Alerts & Cases Queue (`/alerts`)
- Queue of high-risk transactions triggered by the decision engine.
- Filter by review status (`PENDING_REVIEW`, `INVESTIGATING`, `CONFIRMED_FRAUD`, `CLEARED`).
- Click **Review** on any alert to open the state transition modal, add investigator audit notes, and log changes to the immutable case history.

### 5. Dataset Uploads (`/datasets`)
- Ingest new transaction CSV files via drag-and-drop.
- Test with the verified synthetic dataset: `models_fraud/test_synthetic_transactions (1).csv`.
- Inspect automated preflight checks: SHA-256 hash, row/column counts, missingness, 22-feature schema compatibility, and ground-truth label detection.
- Click **Score Dataset** to launch a background batch job.

### 6. Batch Scoring Jobs (`/jobs`)
- Real-time job tracker for asynchronous batch inference.
- Monitor progress bar, processed row counts, throughput (rows/sec), and elapsed time.
- Once completed, click **Download Scored CSV** to export the predictions with formula-injection sanitization.

### 7. Model Evaluation (`/evaluation`)
- Offline model evaluation using verified ground-truth labels.
- Select an uploaded dataset with labels and click **Run Evaluation**.
- Inspect 11 core metrics (ROC-AUC, PR-AUC, F1, Specificity, FPR, FNR, Balanced Accuracy, MCC).
- Analyze the interactive Confusion Matrix, ROC curve, PR curve, 10-bin Reliability Calibration chart, and 19-point Threshold Sweep table.

### 8. TreeSHAP Explainability (`/explain`)
- Inspect local feature contributions for any transaction.
- View directional impact bars: `INCREASES_RISK` (rose), `DECREASES_RISK` (teal), and `NEUTRAL`.
- Use the **What-If Perturbation Tool** to adjust feature values (e.g., amount, velocity, degree) and observe real-time model sensitivity.
- Review global feature importance rankings.

### 9. Bipartite Graph Explorer (`/graph`)
- NetworkX bipartite Account-Merchant network rendered in Cytoscape.js.
- Graph nodes visually distinguish Accounts (cyan) and Merchants (emerald).
- Click any node to view degree, transaction volume, and trigger 1-hop or 2-hop ego-network expansion.
- Click **Detect Fraud Rings** to highlight candidate suspicious syndicates and high-density clusters.

### 10. Compliance Reports (`/reports`)
- Generate formal audit reports for datasets and evaluation runs.
- Click **Generate Report**, enter a title, and click **Download HTML Report** to open a print-ready, self-contained compliance dossier with strict XSS escaping.

### 11. System Health (`/health`)
- Inspect real-time status of FastAPI Core, Active Inference Model (`calibrated_model`), Registered Models (`xgboost_main`, `xgboost_base`), WebSocket Gateway, and SQLite Database.
- Review the authoritative 22-feature schema ordering and active decision thresholds.

---

## 5. Automated Verification & Testing Commands

You can run all quality gates and test suites from your terminal:

### 1. Run Backend Regression Tests (83 Tests)
From `C:\fraud_detection`:
```powershell
python -m pytest tests_platform/ -v
```
*Expected: 83 passed in ~14 seconds.*

### 2. Run Frontend Unit & Component Tests (14 Tests)
From `C:\fraud_detection\frontend`:
```powershell
cd frontend
npm test
```
*Expected: 6 test files passed, 14 passed in ~4 seconds.*

### 3. Run Frontend TypeScript Typecheck
From `C:\fraud_detection\frontend`:
```powershell
cd frontend
npm run typecheck
```
*Expected: 0 errors.*

### 4. Run Frontend Linter (Oxlint)
From `C:\fraud_detection\frontend`:
```powershell
cd frontend
npm run lint
```
*Expected: 0 warnings, 0 errors across 42 files.*

### 5. Run Frontend Production Build
From `C:\fraud_detection\frontend`:
```powershell
cd frontend
npm run build
```
*Expected: Build completed in ~1 second (`dist/` directory generated).*

### 6. Run Complete End-to-End Workflow Verification Script
From `C:\fraud_detection` (with backend running):
```powershell
python scripts/verify_e2e_integration.py
```
*Expected: All 12 automated workflows return `[PASS]`.*

### 7. Run Performance Benchmarks
From `C:\fraud_detection` (with backend running):
```powershell
python scripts/benchmark_performance.py
```
*Measures single-inference latency percentiles (p50, p95, p99) and batch throughput.*

---

## 6. Troubleshooting & Common Issues

### Issue 1: `[WinError 10013]` — Socket Permission Error
- **Symptom**: When running `uvicorn`, you see: `ERROR: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions`.
- **Cause**: Port `8000` is already in use by another running uvicorn/backend process.
- **Solution**:
  Find and terminate the process using port 8000:
  ```powershell
  # Find PID using port 8000
  netstat -ano | findstr :8000
  
  # Kill the process (replace <PID> with the number from above)
  taskkill /F /PID <PID>
  ```
  Then restart uvicorn.

### Issue 2: Frontend Cannot Connect to Backend
- **Symptom**: Red "OFFLINE" or "DISCONNECTED" badge in top header.
- **Solution**:
  1. Confirm FastAPI is running by visiting: `http://127.0.0.1:8000/health`.
  2. Verify `frontend/.env` contains `VITE_API_BASE_URL=http://localhost:8000`.
  3. Ensure no firewall or VPN is blocking localhost loopback connections.

### Issue 3: PowerShell Script Execution Policy Error
- **Symptom**: `.\start_platform.ps1 cannot be loaded because running scripts is disabled on this system`.
- **Solution**:
  Run PowerShell with bypass execution policy:
  ```powershell
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
  .\start_platform.ps1
  ```
  Or simply double-click `start_platform.bat`.

### Issue 4: Missing Dependencies
- If Python packages are missing:
  ```powershell
  pip install -r requirements_phase1.txt -r requirements_phase2.txt -r requirements_phase3.txt
  ```
- If Node packages are missing:
  ```powershell
  cd frontend
  npm install
  ```

---

## 7. How to Gracefully Stop the Servers

- **Frontend**: In the frontend terminal window, press `Ctrl + C`.
- **Backend**: In the backend terminal window, press `Ctrl + C`.
- **To verify all background processes are stopped**:
  ```powershell
  taskkill /F /IM uvicorn.exe /T 2>$null
  taskkill /F /IM node.exe /T 2>$null
  ```
