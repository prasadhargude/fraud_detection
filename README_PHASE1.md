# Fraud Intelligence & Live Transaction Analytics Platform — Phase 1

Research-grade inference foundation for real-time fraud scoring, batch transaction analysis, risk classification, and audit logging.

---

## 1. Architecture Overview

Phase 1 provides a clean, modular Python backend foundation built around the authoritative artifacts in `models_fraud`:

```text
Incoming Transaction Payload (JSON / Dict / DataFrame)
                       │
                       ▼
         [TransactionPreprocessor]
         ├─ Schema & Type Validation
         ├─ Finite Value Enforcement (NaN / Inf rejection)
         ├─ LabelEncoder Mapping (country, category)
         ├─ Decouple Metadata (txn_id, account_id, etc.)
         └─ Strictly Ordered 22-Feature Matrix
                       │
                       ▼
               [ModelRegistry]
         ├─ calibrated_model (Default: CalibratedClassifierCV)
         ├─ xgboost_main     (Standalone Booster JSON)
         └─ xgboost_base     (Uncalibrated Base Booster JSON)
                       │
                       ▼
               [DecisionEngine]
         ├─ fraud_threshold:       >= 0.60  --> FRAUD
         ├─ real_threshold:        <= 0.40  --> REAL
         ├─ uncertainty_threshold: 0.40–0.60 --> UNCERTAIN
         └─ Risk Tiers: very_low, low, medium, high, very_high
                       │
                       ▼
           [Standardized Response]
         ├─ fraud_probability / score
         ├─ score_semantics ('calibrated_probability' / 'raw_logistic_probability')
         ├─ decision & risk_tier
         ├─ threshold metadata & latency_ms
         └─ Structured Audit Log (JSON)
```

---

## 2. Model Registry & Artifacts

All model artifacts in `models_fraud/` are preserved in read-only condition:

| Artifact | Class / Type | Intended Role | Score Semantics |
| :--- | :--- | :--- | :--- |
| `calibrated_model.pkl` | `CalibratedClassifierCV` (3-fold Isotonic Regression) | **Default Model**. Production-grade inference engine outputting well-calibrated posterior probabilities. | `calibrated_probability` |
| `xgboost_model.json` | `xgboost.Booster` (220 trees) | Standalone fine-tuned booster for direct low-latency inference. | `raw_logistic_probability` |
| `xgboost_base_model.json` | `xgboost.Booster` (220 trees) | Base learner before tuning / post-hoc calibration. | `raw_logistic_probability` |
| `category_encoder.pkl` | `sklearn.preprocessing.LabelEncoder` | 10 merchant categories (`atm`, `crypto`, `electronics`, `gaming`, `grocery`, `luxury`, `online_retail`, `restaurant`, `travel`, `utility`). | Ordinal int `[0, 9]` |
| `country_encoder.pkl` | `sklearn.preprocessing.LabelEncoder` | 10 ISO country codes (`AE`, `BR`, `DE`, `FR`, `GB`, `IN`, `NG`, `RU`, `SG`, `US`). | Ordinal int `[0, 9]` |

---

## 3. Authoritative Feature Schema (22 Features)

Features must be provided in or ordered by:
1. `amount` (float)
2. `hour` (int/float)
3. `velocity_1h` (float)
4. `velocity_24h` (float)
5. `avg_txn_amount` (float)
6. `amount_deviation` (float)
7. `distinct_merchants_7d` (float)
8. `foreign_txn` (0.0 / 1.0)
9. `card_present` (0.0 / 1.0)
10. `declined_prev_3` (float)
11. `new_device` (0.0 / 1.0)
12. `ip_country_match` (0.0 / 1.0)
13. `time_since_last_txn_sec` (float)
14. `acc_out_degree` (float)
15. `mer_in_degree` (float)
16. `shared_neighbors` (float)
17. `pagerank_score` (float)
18. `community_id` (float)
19. `neighborhood_fraud_ratio` (float)
20. `flagged_in_fraud_ring` (0.0 / 1.0)
21. `country_enc` (int `[0, 9]` or raw string `country` from allowed list)
22. `category_enc` (int `[0, 9]` or raw string `category` from allowed list)

---

## 4. Quick Start & Execution

### Install Dependencies
```bash
pip install -r requirements_phase1.txt
```

### Run Artifact & Dataset Audit
```bash
python scripts/run_audit.py
```

### Run Smoke Tests
```bash
python scripts/run_smoke_tests.py
```

### Run Comprehensive Test Suite (32 Tests)
```bash
python -m pytest tests_platform/ -v
```

### Launch FastAPI Server
```bash
python run_server.py
```
- Base API: `http://localhost:8000`
- Interactive OpenAPI / Swagger UI: `http://localhost:8000/docs`

---

## 5. API Endpoints

### `GET /health`
Returns system status, platform version, active default model, and available model list.

### `GET /model-info`
Returns full feature schema, active model details, threshold configuration, category list, and country list.

### `POST /predict`
Scores a single transaction. Accepts either raw string categories/countries (`country: "US"`, `category: "electronics"`) or pre-encoded integers (`country_enc: 9`, `category_enc: 2`). Allows optional `model_name` override.

### `POST /predict/batch`
Scores a list of transactions in vectorized batch mode. Returns per-record predictions and aggregate decision/risk tier distributions.
