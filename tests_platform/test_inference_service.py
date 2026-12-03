"""
Tests for InferenceService
Validates single and batch inference, repeatability, and model swapping.
"""
import pytest
from fraud_platform.api.service import InferenceService

@pytest.fixture
def service():
    return InferenceService()

@pytest.fixture
def sample_transaction():
    return {
        "txn_id": "TXN_SERVICE_TEST",
        "country": "US",
        "category": "electronics",
        "amount": 1250.0,
        "hour": 3,
        "velocity_1h": 8.0,
        "velocity_24h": 15.0,
        "avg_txn_amount": 100.0,
        "amount_deviation": 11.5,
        "distinct_merchants_7d": 8.0,
        "foreign_txn": 1.0,
        "card_present": 0.0,
        "declined_prev_3": 2.0,
        "new_device": 1.0,
        "ip_country_match": 0.0,
        "time_since_last_txn_sec": 120.0,
        "acc_out_degree": 14.0,
        "mer_in_degree": 42.0,
        "shared_neighbors": 5.0,
        "pagerank_score": 0.85,
        "community_id": 9.0,
        "neighborhood_fraud_ratio": 0.88,
        "flagged_in_fraud_ring": 1.0
    }

def test_single_inference_bounds_and_structure(service, sample_transaction):
    res = service.predict_single(sample_transaction)
    assert 0.0 <= res.fraud_probability <= 1.0
    assert res.is_calibrated is True
    assert res.score_semantics == "calibrated_probability"
    assert res.decision in ("REAL", "UNCERTAIN", "FRAUD")
    assert res.risk_tier in ("very_low", "low", "medium", "high", "very_high")
    assert res.txn_id == "TXN_SERVICE_TEST"
    assert res.latency_ms > 0

def test_deterministic_repeatability(service, sample_transaction):
    res1 = service.predict_single(sample_transaction)
    res2 = service.predict_single(sample_transaction)
    assert res1.fraud_probability == res2.fraud_probability
    assert res1.decision == res2.decision
    assert res1.risk_tier == res2.risk_tier

def test_model_switching(service, sample_transaction):
    res_cal = service.predict_single(sample_transaction, model_name="calibrated_model")
    res_xgb = service.predict_single(sample_transaction, model_name="xgboost_main")
    
    assert res_cal.is_calibrated is True
    assert res_xgb.is_calibrated is False
    assert res_xgb.score_semantics == "raw_logistic_probability"
    assert 0.0 <= res_xgb.fraud_probability <= 1.0

def test_batch_inference_consistency(service, sample_transaction):
    rec2 = sample_transaction.copy()
    rec2["txn_id"] = "TXN_SERVICE_TEST_2"
    rec2["amount"] = 15.0
    rec2["velocity_1h"] = 1.0
    rec2["flagged_in_fraud_ring"] = 0.0
    rec2["neighborhood_fraud_ratio"] = 0.05

    batch_res = service.predict_batch([sample_transaction, rec2])
    assert batch_res.total_processed == 2
    assert len(batch_res.predictions) == 2
    
    # Check that individual predict matches batch predict
    single_res1 = service.predict_single(sample_transaction)
    assert abs(batch_res.predictions[0].fraud_probability - single_res1.fraud_probability) < 1e-6
