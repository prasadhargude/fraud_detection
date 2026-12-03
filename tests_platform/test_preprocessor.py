"""
Tests for TransactionPreprocessor
Validates schema enforcement, missing features, extra features, ordering, and finite checks.
"""
import pytest
import pandas as pd
import numpy as np
from fraud_platform.preprocessing.preprocessor import (
    TransactionPreprocessor,
    FeatureValidationError
)
from fraud_platform.preprocessing.schema import FEATURE_COLUMNS

@pytest.fixture
def preprocessor():
    return TransactionPreprocessor()

@pytest.fixture
def valid_record():
    return {
        "txn_id": "TXN_TEST_1",
        "account_id": "ACC_1",
        "merchant_id": "MER_1",
        "country": "US",
        "category": "electronics",
        "amount": 150.0,
        "hour": 12,
        "velocity_1h": 1.0,
        "velocity_24h": 3.0,
        "avg_txn_amount": 100.0,
        "amount_deviation": 1.5,
        "distinct_merchants_7d": 2.0,
        "foreign_txn": 0.0,
        "card_present": 1.0,
        "declined_prev_3": 0.0,
        "new_device": 0.0,
        "ip_country_match": 1.0,
        "time_since_last_txn_sec": 7200.0,
        "acc_out_degree": 4.0,
        "mer_in_degree": 15.0,
        "shared_neighbors": 1.0,
        "pagerank_score": 0.35,
        "community_id": 5.0,
        "neighborhood_fraud_ratio": 0.12,
        "flagged_in_fraud_ring": 0.0
    }

def test_preprocess_single_success(preprocessor, valid_record):
    df, meta = preprocessor.preprocess_single(valid_record)
    assert isinstance(df, pd.DataFrame)
    assert df.shape == (1, 22)
    assert list(df.columns) == FEATURE_COLUMNS
    assert meta["txn_id"] == "TXN_TEST_1"
    assert meta["account_id"] == "ACC_1"
    assert "txn_id" not in df.columns
    # Check categorical encoding
    assert df["country_enc"].iloc[0] == 9
    assert df["category_enc"].iloc[0] == 2

def test_preencoded_input_success(preprocessor, valid_record):
    # Pass country_enc and category_enc instead of raw strings
    rec = valid_record.copy()
    del rec["country"]
    del rec["category"]
    rec["country_enc"] = 9
    rec["category_enc"] = 2
    df, _ = preprocessor.preprocess_single(rec)
    assert df["country_enc"].iloc[0] == 9
    assert df["category_enc"].iloc[0] == 2

def test_inconsistent_encoding_rejection(preprocessor, valid_record):
    rec = valid_record.copy()
    rec["country"] = "US"  # encodes to 9
    rec["country_enc"] = 3  # mismatch!
    with pytest.raises(FeatureValidationError) as exc:
        preprocessor.preprocess_single(rec)
    assert "Inconsistent country encoding" in str(exc.value)

def test_missing_feature_rejection(preprocessor, valid_record):
    rec = valid_record.copy()
    del rec["amount"]
    with pytest.raises(FeatureValidationError) as exc:
        preprocessor.preprocess_single(rec)
    assert "Missing required features" in str(exc.value)
    assert "amount" in str(exc.value)

def test_non_finite_feature_rejection(preprocessor, valid_record):
    rec = valid_record.copy()
    rec["amount"] = float("inf")
    with pytest.raises(FeatureValidationError) as exc:
        preprocessor.preprocess_single(rec)
    assert "non-finite" in str(exc.value)

def test_invalid_type_rejection(preprocessor, valid_record):
    rec = valid_record.copy()
    rec["velocity_1h"] = "not_a_number"
    with pytest.raises(FeatureValidationError) as exc:
        preprocessor.preprocess_single(rec)
    assert "must be a finite numeric value" in str(exc.value)

def test_extra_columns_safe_exclusion(preprocessor, valid_record):
    rec = valid_record.copy()
    rec["custom_audit_token"] = "TOKEN_XYZ_123"
    rec["label"] = 1  # Should NOT leak into feature matrix
    df, meta = preprocessor.preprocess_single(rec)
    assert "custom_audit_token" not in df.columns
    assert "label" not in df.columns
    assert df.shape == (1, 22)

def test_batch_preprocessing(preprocessor, valid_record):
    rec2 = valid_record.copy()
    rec2["txn_id"] = "TXN_TEST_2"
    rec2["amount"] = 500.0
    batch_df = pd.DataFrame([valid_record, rec2])
    feats, meta = preprocessor.preprocess_batch(batch_df)
    assert feats.shape == (2, 22)
    assert list(feats.columns) == FEATURE_COLUMNS
    assert meta["txn_id"].tolist() == ["TXN_TEST_1", "TXN_TEST_2"]
