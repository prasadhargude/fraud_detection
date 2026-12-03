"""
Tests for FastAPI HTTP Endpoints
"""
import pytest
from fastapi.testclient import TestClient
from fraud_platform.api.app import app

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture
def sample_payload():
    return {
        "txn_id": "API_TEST_1",
        "country": "US",
        "category": "electronics",
        "amount": 250.0,
        "hour": 15,
        "velocity_1h": 2.0,
        "velocity_24h": 4.0,
        "avg_txn_amount": 100.0,
        "amount_deviation": 2.5,
        "distinct_merchants_7d": 3.0,
        "foreign_txn": 0.0,
        "card_present": 1.0,
        "declined_prev_3": 0.0,
        "new_device": 0.0,
        "ip_country_match": 1.0,
        "time_since_last_txn_sec": 3600.0,
        "acc_out_degree": 5.0,
        "mer_in_degree": 20.0,
        "shared_neighbors": 1.0,
        "pagerank_score": 0.40,
        "community_id": 8.0,
        "neighborhood_fraud_ratio": 0.20,
        "flagged_in_fraud_ring": 0.0
    }

def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "calibrated_model" in data["models_available"]

def test_model_info_endpoint(client):
    response = client.get("/model-info")
    assert response.status_code == 200
    data = response.json()
    assert data["active_model"] == "calibrated_model"
    assert data["feature_count"] == 22
    assert "amount" in data["features"]
    assert "threshold_config" in data

def test_predict_single_endpoint_success(client, sample_payload):
    response = client.post("/predict", json={"transaction": sample_payload})
    assert response.status_code == 200
    data = response.json()
    assert 0.0 <= data["fraud_probability"] <= 1.0
    assert data["decision"] in ("REAL", "UNCERTAIN", "FRAUD")
    assert data["risk_tier"] in ("very_low", "low", "medium", "high", "very_high")
    assert data["model_id"] == "calibrated_model"
    assert data["txn_id"] == "API_TEST_1"

def test_predict_single_endpoint_unknown_category(client, sample_payload):
    bad_payload = sample_payload.copy()
    bad_payload["category"] = "unseen_space_travel"
    response = client.post("/predict", json={"transaction": bad_payload})
    assert response.status_code == 422
    assert "Unrecognized category" in response.json()["detail"]

def test_predict_single_endpoint_missing_feature(client, sample_payload):
    bad_payload = sample_payload.copy()
    del bad_payload["amount"]
    response = client.post("/predict", json={"transaction": bad_payload})
    assert response.status_code == 422
    assert "Missing required features" in response.json()["detail"]

def test_predict_batch_endpoint_success(client, sample_payload):
    payload2 = sample_payload.copy()
    payload2["txn_id"] = "API_TEST_2"
    payload2["amount"] = 800.0
    
    response = client.post("/predict/batch", json={"transactions": [sample_payload, payload2]})
    assert response.status_code == 200
    data = response.json()
    assert data["total_processed"] == 2
    assert len(data["predictions"]) == 2
    assert "decision_summary" in data
