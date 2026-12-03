# PHASE 6 — Test Results, Performance Benchmarks & Verification Ledger

**Project:** Fraud Intelligence Platform Enterprise v1.0  
**Date:** 2026-12-03

---

## 1. Automated Test Execution Summary

All commands below were executed after final backend and frontend code edits.

| Suite | Command | Passed | Failed / Skipped | Duration | Scope Covered |
|---|---|---|---|---|---|
| **Backend Platform Suite (Phase 1–6)** | `python -m pytest tests_platform/ -v` | **92** | 0 | 17.90 s | Preprocessor, encoders, registry, decision engine, replay lifecycle, alerts, batch scoring, uploads, evaluation, SHAP explainability, graph correctness, scope isolation, case lifecycle, Workflows A–E, error cases, JWT/API-key/RBAC/CORS/rate-limit/WS auth/redaction, WebSocket hub |
| **Phase 6 Graph Intelligence Suite** | `python -m pytest tests_platform/test_phase6_graph_intelligence.py -v` | **6** | 0 | 16.75 s | Repeated edges, shared-merchant paths, disconnected components, isolated nodes, duplicate deduplication, empty/missing entities, invalid filter rejection (400/422), large graph bounding, stable `acc:`/`mer:` IDs, Dataset/Job/Stream/Case scope isolation, 300-txn synthetic slice (`308 nodes, 298 edges`) & 5,500-txn/300-account corpus (`450 nodes, 5,060 edges`) + JSON/CSV/GraphML exports |
| **Phase 6 Case & Security Suite** | `python -m pytest tests_platform/test_phase6_case_and_security.py -v` | **3** | 0 | 7.85 s | Workflows A–E end-to-end, multi-alert cases, idempotent duplicate guard, 9-state lifecycle & forbidden transitions, notes, evidence link/unlink, Case HTML report download, 22-feature reconstruction without label leakage, TreeSHAP, 404/400 error cases, JWT/API key auth, RBAC (`viewer < analyst < admin`), WS auth (`1008` deny / JWT allow), CORS, 429 rate limits, header redaction |
| **Frontend Unit & Component Suite** | `npm run test` (`vitest run` in `frontend/`) | **18** (7 files) | 0 | 7.82 s | `Badge`, `PriorityBadge`, all 9 `ReviewStatusBadge` states, `MetricCard`, `Modal`, `Shell`, `WebSocketClient` multi-subscriber `INITIAL_SNAPSHOT`/`STATUS_CHANGE`/unsubscribe, `ErrorBoundary`, Phase 6 `fraudApi` endpoint mappings |
| **Frontend TypeScript Checks** | `npm run typecheck` (`tsc --noEmit`) & `tsc -b` | Pass (0 errors) | — | — | Strict TS compilation across all updated pages, hooks, components, services, and types |
| **Frontend Production Bundle** | `npm run build` (`vite build` in `frontend/`) | Pass | 0 warnings | 2.25 s | Route-level code splitting verified (`GraphExplorerPage` 478.53 kB / 147.94 kB gzip, `index` 361.97 kB / 117.52 kB gzip, all 11 lazy page chunks) |
| **Legacy BAF Baseline Suite** | `python -m pytest tests/ -v` | **6** | 0 | 23.64 s | Preserved legacy `backend/` research baseline (`test_api.py`, `test_explainability.py`, `test_inference_parity.py`, `test_risk_scorer.py`) |

---

## 2. Live Full-Stack & SQLite Migration Verification

- **Database Integrity & Migration Verification (`fraud_platform.db`):**
  - Executed `PRAGMA integrity_check` -> `ok`.
  - Verified zero data loss across schema migration + relational backfill: `review_cases=4,875`, `fraud_alerts=4,875`, `case_alerts=4,875`, `case_transactions=4,875`, `transaction_events=15,153`, `batch_scoring_results=16,500`, `review_history=4,900`, `dataset_records=3`, `batch_scoring_jobs=3`, `evaluation_runs=2`, `generated_reports=2`, `graph_builds=1`.
- **Live Server HTTP & WebSocket Smoke Check (`python -m uvicorn` on `:8000` + Vite on `:5173`):**
  - Verified HTTP `200` with explicit CORS header `access-control-allow-origin: http://127.0.0.1:5173` on: `http://127.0.0.1:5173/`, `/health`, `/model-info`, `/stream/status`, `/stream/metrics`, `/stream/events`, `/stream/alerts`, `/datasets`, `/jobs`, `/evaluation/runs`, `/explain/global`, `/graph/summary`, `/graph/subgraph`, `/graph/suspicious-clusters`, `/investigation/transactions`, `/investigation/cases`, `/reports`.
  - Verified live `POST /graph/build` for dataset `ds_3d58b4a144ff` (`test_synthetic_sample.csv`): built persisted `gb_9ec89b3055da` (`total_nodes=450`, `account_nodes=300`, `merchant_nodes=150`, `total_edges=5,060`, `total_transactions=5,500`, `connected_components=1`, `community_count=4`).
  - Verified live `/investigation/cases/CASE_46F0A2D5881C`, `/investigation/transactions/EVT_437EADE5AC55`, `/explain/transaction/EVT_437EADE5AC55`, and WebSocket `ws://127.0.0.1:8000/ws/stream` delivering `INITIAL_SNAPSHOT` (`['status', 'metrics']`).

---

## 3. Measured Performance Benchmarks (Isolated Script)

Measured via isolated benchmark execution (`benchmark_phase6.py`) on `models_fraud/test_synthetic_transactions (1).csv`:

| Operation | Measured Latency / Throughput | Result Metadata |
|---|---|---|
| Bipartite graph construction (300 txns) | **51.89 ms** | 308 nodes, 298 edges, 27 components, 39 communities |
| Bipartite graph construction (5,500 txns / 300 accounts) | **1,348.79 ms** | 450 nodes, 5,060 edges, 1 component, 4 communities |
| Bounded subgraph extraction (`max_nodes=180`) | **126.84 ms** | Prioritized by edge risk score & transaction count |
| Ego-network neighborhood (1-hop) | **2.09 ms** | Includes shared-neighbor & concentration stats |
| Ego-network neighborhood (2-hop) | **12.80 ms** | Includes shared-neighbor & concentration stats |
| Shortest path lookup (`nx.shortest_path`) | **0.52 ms** | Account–merchant–account path |
| Suspicious cluster detection (5,500-txn graph) | **779.94 ms** | 4 candidate clusters returned |
| Single-transaction inference (`calibrated_model`) | **30.03 ms** | Includes preprocessing + calibrated probability |
| Batch scoring (500 rows) | **68.34 ms** (**7,316.8 txns/sec**) | Vectorized preprocessing & XGBoost inference |
| Paginated transaction query (5,500 DB rows, page=25) | **13.50 ms** | Indexed SQLite query |
| Forensic transaction detail + CSV 22-feature load | **33.87 ms** | Row-indexed read avoiding full CSV scan |
| Relational case creation (10 txns + entities) | **72.62 ms** | Persists case, entities, transactions, evidence, audit |
| Case detail relational load (`get_case_detail`) | **11.68 ms** | Full case + alerts + txns + entities + history |

---

## 4. Environment & Tooling Limitations Observed

1. **`oxlint` (`npm run lint`)**: Blocked locally by Windows Application Control policy (`oxlint.win32-x64-msvc.node`). Static typing was fully verified instead via `tsc --noEmit`, `tsc -b`, and `vite build`.
2. **`uvicorn.exe` standalone wrapper**: Blocked locally by Windows Application Control; launching via `python -m uvicorn fraud_platform.api.app:app --host 127.0.0.1 --port 8000` works cleanly.
3. **Headless Chrome Browser UI Automation (`browser` subagent)**: Blocked because Chrome remote debugging was not active (`DevToolsActivePort` ENOENT at `C:\Users\pp860\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`). All UI rendering & service behaviors were verified via Vitest component tests + Vite build + live FastAPI/Vite HTTP & WebSocket probing, while interactive visual click-through in a real Chrome window remains unexecuted until Chrome remote debugging or manual UI session is run.
4. **Process RSS measurement**: Windows `psapi` wrapper inside `benchmark_phase6.py` returned `-1.0` fallback due to Win32 API lookup error, so memory RSS figure is omitted rather than estimated.

