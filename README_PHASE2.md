# Phase 2: Live Transaction Streaming & Persistent Monitoring System

Research-grade live transaction replay simulator, SQLite persistent event storage, WebSocket real-time event dispatcher, alert generation, and fraud investigation state machine.

---

## 1. Architecture & Real-Time Data Flow

```text
[Synthetic Transaction CSV]
          │
          ▼
   [ReplayEngine] ──(Dynamic Rate & Limit Controls)
          │
          ▼
   [TransactionPreprocessor (Phase 1)]
   (Schema check, non-finite rejection, label isolation)
          │
          ▼
   [ModelRegistry (Phase 1)]
   (calibrated_model / xgboost_main / xgboost_base)
          │
          ▼
   [DecisionEngine (Phase 1)]
   (0.60 Fraud / 0.40 Real / 0.50 Uncertainty / 5 Risk Tiers)
          │
   ┌──────┴─────────────────────────────┐
   ▼                                    ▼
[Persistent Storage]             [Live Dispatchers]
├─ SQLite (SQLAlchemy)           ├─ WebSocketHub (ws://.../ws/stream)
│  ├─ ReplaySession              │  ├─ TRANSACTION_EVENT
│  ├─ TransactionEvent           │  ├─ FRAUD_ALERT
│  ├─ FraudAlert                 │  ├─ STATUS_CHANGE
│  ├─ ReviewCase                 │  └─ METRICS_UPDATE
│  └─ ReviewHistory              ├─ IncrementalMetricsTracker
└─ AlertManager State Machine    └─ Developer Web Console (/stream/demo)
```

---

## 2. API Endpoints Reference

### A. Streaming Control Endpoints

| Endpoint | Method | Payload / Params | Description |
| :--- | :---: | :--- | :--- |
| `/stream/status` | `GET` | None | Returns engine state, session ID, rate, processed count, total rows, and active model. |
| `/stream/start` | `POST` | `{"rate": 10.0, "max_events": 500, "continuous": false, "model_name": "calibrated_model"}` | Starts a new simulation session. |
| `/stream/pause` | `POST` | None | Pauses streaming at next safe event boundary. |
| `/stream/resume` | `POST` | None | Resumes streaming from paused sequence. |
| `/stream/stop` | `POST` | None | Stops streaming cleanly and updates session end timestamp. |
| `/stream/reset` | `POST` | None | Resets sequence position to 0. Historical database data is **never** deleted. |
| `/stream/speed` | `POST` | `{"rate": 25.0}` | **Dynamically updates streaming rate** in real time (0.1 to 100 events/sec). |
| `/stream/limit` | `POST` | `{"limit": 1000}` | **Dynamically sets transaction limit** (or `null` for unlimited continuous streaming). |
| `/stream/step` | `POST` | None | Processes exactly one transaction (Demo / Step mode). |

### B. Monitoring, Metrics & Query Endpoints

| Endpoint | Method | Params | Description |
| :--- | :---: | :--- | :--- |
| `/stream/metrics` | `GET` | None | Incremental live metrics, 60s rolling rates, latency percentiles (mean, p50, p95, p99), and isolated oracle evaluation. |
| `/stream/events` | `GET` | `session_id`, `decision`, `risk_tier`, `min_score`, `limit`, `offset` | Paginated query of persisted transaction events from database. |
| `/stream/alerts` | `GET` | `status`, `severity`, `decision`, `min_score`, `limit`, `offset` | Paginated query of triggered fraud alerts. |
| `/stream/alerts/{alert_id}/review` | `POST` | `{"status": "INVESTIGATING", "actor": "analyst", "notes": "..."}` | Executes formal state machine transition on alert/case. |
| `/stream/demo` | `GET` | None | Serves developer-facing interactive streaming console. |

### C. WebSocket Stream Endpoint

- **URL**: `ws://localhost:8000/ws/stream`
- **Initial Connection**: Clients immediately receive an `INITIAL_SNAPSHOT` containing engine status and current aggregate metrics.
- **Real-Time Feeds**:
  - `TRANSACTION_EVENT`: Event ID, sequence, source txn_id, amount, score, decision, risk tier, latency.
  - `FRAUD_ALERT`: Alert ID, severity, score, reason codes, status.
  - `STATUS_CHANGE`: Engine lifecycle updates (`RUNNING`, `PAUSED`, `STOPPED`, `COMPLETED`).
  - `METRICS_UPDATE`: Broadcast every 25 transactions with latest latency percentiles and throughput.
- **Backpressure Protection**: Bounded asynchronous queues (default: 100 messages) ensure slow consumers drop overflow without freezing ingestion.

---

## 3. Persistent Data Model (SQLite / PostgreSQL)

1. **`ReplaySession`**:
   - Primary key: `session_id`
   - Attributes: `dataset_name`, `model_id`, `status`, `rate`, `total_rows`, `processed_count`, `error_count`, `start_time`, `end_time`.
2. **`TransactionEvent`**:
   - Primary key: `event_id`
   - Foreign key: `session_id` $\rightarrow$ `ReplaySession`
   - Attributes: `sequence`, `source_txn_id`, `account_id`, `merchant_id`, `amount`, `hour`, `country`, `category`, `simulation_timestamp`, `ingestion_timestamp`, `score`, `decision`, `risk_tier`, `latency_ms`, `ground_truth_label`.
3. **`FraudAlert`**:
   - Primary key: `alert_id`
   - Unique foreign key: `event_id` $\rightarrow$ `TransactionEvent`
   - Attributes: `severity` (`MEDIUM`, `HIGH`, `CRITICAL`), `score`, `reason_codes`, `status` (`PENDING_REVIEW`, `INVESTIGATING`, `CONFIRMED_FRAUD`, `CLEARED`).
4. **`ReviewCase`**:
   - Primary key: `case_id`
   - Foreign key: `alert_id` $\rightarrow$ `FraudAlert`
   - Attributes: `status`, `assignee`, `notes`.
5. **`ReviewHistory`**:
   - Audit trail of all state transitions: `case_id`, `old_status`, `new_status`, `actor`, `notes`, `timestamp`.

---

## 4. Investigation State Machine

```text
       ┌───────────────────────────────┐
       ▼                               │
[PENDING_REVIEW] ───► [INVESTIGATING] ─┤
       │                     │         │
       ▼                     ▼         ▼
   [CLEARED] ◄──────── [CONFIRMED_FRAUD]
       │ (Reopen)
       └──────────────► [INVESTIGATING]
```

- Allowed Transitions:
  - `PENDING_REVIEW` $\rightarrow$ `INVESTIGATING`, `CLEARED`, `CONFIRMED_FRAUD`
  - `INVESTIGATING` $\rightarrow$ `CONFIRMED_FRAUD`, `CLEARED`, `PENDING_REVIEW`
  - `CONFIRMED_FRAUD` $\rightarrow$ `CLEARED` (appealed / overturned)
  - `CLEARED` $\rightarrow$ `INVESTIGATING` (reopened upon new evidence)

---

## 5. Quick Start & Execution

### 1. Install Dependencies
```bash
pip install -r requirements_phase2.txt
```

### 2. Run Test Suite (58 Automated Tests)
```bash
python -m pytest tests_platform/ -v
```

### 3. Launch the Server
```bash
python run_server.py
```
- API Swagger Documentation: [http://localhost:8000/docs](http://localhost:8000/docs)
- Interactive Developer Streaming Console: [http://localhost:8000/stream/demo](http://localhost:8000/stream/demo)

---

## 6. Example API Commands (cURL / PowerShell)

### Start Replay at 15 transactions/second:
```bash
curl -X POST http://localhost:8000/stream/start \
  -H "Content-Type: application/json" \
  -d '{"rate": 15.0, "max_events": 500, "continuous": false}'
```

### Dynamically Adjust Speed to 30 transactions/second:
```bash
curl -X POST http://localhost:8000/stream/speed \
  -H "Content-Type: application/json" \
  -d '{"rate": 30.0}'
```

### Dynamically Adjust Event Limit to 100 transactions:
```bash
curl -X POST http://localhost:8000/stream/limit \
  -H "Content-Type: application/json" \
  -d '{"limit": 100}'
```

### Query Live Metrics:
```bash
curl http://localhost:8000/stream/metrics
```

### Review an Alert:
```bash
curl -X POST http://localhost:8000/stream/alerts/ALT_XXXXXXXXXXXX/review \
  -H "Content-Type: application/json" \
  -d '{"status": "INVESTIGATING", "actor": "analyst_john", "notes": "Customer called about suspicious crypto activity"}'
```

---

## 7. Known Limitations & Phase 3 Handoff

### Known Limitations
1. **Simulation Timestamps**: Ground truth data contains an `hour` integer (`0–23`), not full epoch timestamps. Timestamps are simulated anchored to the source transaction hour.
2. **Local SQLite Concurrency**: SQLite supports high read concurrency with WAL mode, but production deployments handling >1,000 writes/second should configure `FRAUD_DATABASE_URL` to a PostgreSQL cluster.

### Phase 3 Handoff (Upcoming)
- CSV upload endpoint for ad-hoc batch scoring without streaming.
- Transaction investigation detail view with feature explainability (SHAP).
- Offline evaluation metrics calculation (ROC, PR curves, Confusion Matrix).
- In-memory graph analytics to dynamically compute `neighborhood_fraud_ratio` and `pagerank_score`.
- Downloadable executive compliance reports.
