#!/usr/bin/env python3
"""
Smoke Test Script for Phase 1 Fraud Analytics Platform
Verifies that all components can initialize, preprocess sample data,
run inference through each model in the registry, and serve predictions via FastAPI.
"""
import sys
from pathlib import Path

# Add project root to path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from fastapi.testclient import TestClient
from fraud_platform.api.app import app
from fraud_platform.api.service import InferenceService
from fraud_platform.models.registry import ModelRegistry
import pandas as pd

def smoke_test():
    print("=" * 70)
    print("RUNNING PHASE 1 SMOKE TESTS")
    print("=" * 70)

    # 1. Registry Smoke Test
    print("[Step 1] Initializing Model Registry...")
    registry = ModelRegistry()
    available = list(registry.models.keys())
    print(f"  Available models: {available}")
    assert "calibrated_model" in available, "calibrated_model missing!"
    assert "xgboost_main" in available, "xgboost_main missing!"
    assert "xgboost_base" in available, "xgboost_base missing!"
    print("  [PASS] ModelRegistry initialized cleanly.\n")

    # 2. Service Smoke Test with Real Holdout Row
    print("[Step 2] Testing InferenceService on real holdout row...")
    service = InferenceService(registry=registry)
    csv_path = BASE_DIR / "models_fraud" / "test_synthetic_transactions (1).csv"
    df = pd.read_csv(csv_path, nrows=5)
    row = df.iloc[0].to_dict()
    
    # Test with default (calibrated) model
    res_cal = service.predict_single(row)
    print(f"  Default Model:  {res_cal.model_id}")
    print(f"  Probability:    {res_cal.fraud_probability:.4f} ({res_cal.score_semantics})")
    print(f"  Decision:       {res_cal.decision}")
    print(f"  Risk Tier:      {res_cal.risk_tier}")
    print(f"  Latency:        {res_cal.latency_ms:.2f}ms")
    assert 0.0 <= res_cal.fraud_probability <= 1.0
    assert res_cal.is_calibrated is True

    # Test with xgboost_main
    res_xgb = service.predict_single(row, model_name="xgboost_main")
    print(f"  XGB Main Model: {res_xgb.model_id}")
    print(f"  Score:          {res_xgb.fraud_probability:.4f} ({res_xgb.score_semantics})")
    print("  [PASS] Single-row inference passed on both models.\n")

    # 3. Batch Inference Smoke Test
    print("[Step 3] Testing Batch Inference...")
    rows = df.to_dict(orient="records")
    batch_res = service.predict_batch(rows)
    print(f"  Batch processed: {batch_res.total_processed} records")
    print(f"  Summary:         {batch_res.decision_summary}")
    print(f"  Total Latency:   {batch_res.total_latency_ms:.2f}ms")
    assert batch_res.total_processed == 5
    print("  [PASS] Batch inference executed cleanly.\n")

    # 4. HTTP API Smoke Test
    print("[Step 4] Testing FastAPI Endpoints via TestClient...")
    client = TestClient(app)
    
    # /health
    h_res = client.get("/health")
    assert h_res.status_code == 200
    print(f"  GET /health:      {h_res.json()}")

    # /model-info
    m_res = client.get("/model-info")
    assert m_res.status_code == 200
    print(f"  GET /model-info:  Active={m_res.json()['active_model']}, Features={m_res.json()['feature_count']}")

    # /predict
    p_res = client.post("/predict", json={"transaction": row})
    assert p_res.status_code == 200
    print(f"  POST /predict:    Score={p_res.json()['fraud_probability']:.4f}, Decision={p_res.json()['decision']}")

    # /predict/batch
    pb_res = client.post("/predict/batch", json={"transactions": rows})
    assert pb_res.status_code == 200
    print(f"  POST /predict/batch: Total={pb_res.json()['total_processed']}")
    print("  [PASS] All HTTP endpoints responded with 200 OK.\n")

    print("=" * 70)
    print("[SUCCESS] ALL SMOKE TESTS COMPLETED SUCCESSFULLY!")
    print("=" * 70)

if __name__ == "__main__":
    smoke_test()
