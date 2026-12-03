"""
Unit and Integration Tests for Feature Explainability (Phase 3)
Tests:
  - Model-native TreeSHAP feature attributions on transaction input
  - Correct 22-feature alignment and ordering
  - Direction classification and non-causal descriptions
  - In-memory explanation caching
  - Global feature importance summary
"""
import pytest
from fraud_platform.analytics.explainer import FeatureExplainer
from fraud_platform.preprocessing.schema import FEATURE_COLUMNS

@pytest.fixture
def explainer():
    return FeatureExplainer()

@pytest.fixture
def sample_transaction():
    record = {
        "txn_id": "TXN_EXPL_001",
        "account_id": "ACC_100",
        "merchant_id": "MER_500",
        "amount": 450.0,
        "hour": 3,  # Unusual late hour
        "country": "US",
        "category": "electronics",
        "velocity_1h": 8.0,
        "velocity_24h": 22.0,
        "avg_txn_amount": 60.0,
        "amount_deviation": 7.5,
        "distinct_merchants_7d": 15.0,
        "foreign_txn": 1.0,
        "card_present": 0.0,
        "declined_prev_3": 2.0,
        "new_device": 1.0,
        "ip_country_match": 0.0,
        "time_since_last_txn_sec": 45.0,
        "acc_out_degree": 14.0,
        "mer_in_degree": 28.0,
        "shared_neighbors": 5.0,
        "pagerank_score": 0.0042,
        "community_id": 2.0,
        "neighborhood_fraud_ratio": 0.35,
        "flagged_in_fraud_ring": 1.0
    }
    return record

def test_explain_transaction_structure_and_contributions(explainer, sample_transaction):
    res = explainer.explain_transaction(sample_transaction, model_id="calibrated_model")

    assert res["transaction_id"] == "TXN_EXPL_001"
    assert res["model_id"] == "calibrated_model"
    assert 0.0 <= res["score"] <= 1.0
    assert res["decision"] in ("REAL", "UNCERTAIN", "FRAUD")
    assert res["explanation_method"] in ("TreeSHAP", "PerturbationFallback")
    assert "methodology_disclaimer" in res
    assert "NOT constitute causal proof" in res["methodology_disclaimer"]

    contributions = res["contributions"]
    assert len(contributions) == len(FEATURE_COLUMNS)

    # Check sorted descending by absolute attribution value
    abs_attributions = [abs(c["attribution_value"]) for c in contributions]
    assert abs_attributions == sorted(abs_attributions, reverse=True)

    # Check fields of each contribution
    for c in contributions:
        assert c["feature_name"] in FEATURE_COLUMNS
        assert c["direction"] in ("INCREASES_RISK", "DECREASES_RISK", "NEUTRAL")
        assert len(c["description"]) > 0

def test_explain_transaction_caching(explainer, sample_transaction):
    res1 = explainer.explain_transaction(sample_transaction, model_id="calibrated_model")
    assert res1["cached"] is False

    res2 = explainer.explain_transaction(sample_transaction, model_id="calibrated_model")
    assert res2["cached"] is True
    assert res1["score"] == res2["score"]

def test_global_importance(explainer):
    res = explainer.get_global_importance(model_id="calibrated_model")
    assert res["model_id"] == "calibrated_model"
    assert "features" in res
    assert len(res["features"]) == len(FEATURE_COLUMNS)
    assert res["features"][0]["rank"] == 1
    assert "limitations" in res
