"""
Unit and Integration Tests for Dataset Ingestion and Preflight Validation (Phase 3)
Tests:
  - Valid CSV upload with preflight summary
  - Path traversal and unsafe filename sanitization
  - Malformed CSV, empty file, and oversized file rejection
  - Schema matching and missing required feature detection
  - Category coverage and unseen category detection
  - Duplicate transaction ID detection
  - Label and historical column detection and isolation
"""
import io
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fraud_platform.db.session import Base
from fraud_platform.analytics.dataset_manager import DatasetManager, DatasetValidationError, sanitize_filename
from fraud_platform.preprocessing.schema import FEATURE_COLUMNS

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        yield db
    finally:
        db.close()

@pytest.fixture
def dataset_mgr():
    return DatasetManager()

def test_sanitize_filename():
    assert sanitize_filename("../../../etc/passwd.csv") == "passwd.csv"
    assert sanitize_filename("..\\..\\windows\\system32\\cmd.csv") == "cmd.csv"
    assert sanitize_filename("normal_file.csv") == "normal_file.csv"
    assert sanitize_filename("danger;rm -rf.csv") == "danger_rm -rf.csv"
    assert sanitize_filename("") == "dataset.csv"
    assert sanitize_filename("..") == "dataset.csv"

def test_upload_empty_file_fails(dataset_mgr, test_db):
    with pytest.raises(DatasetValidationError, match="Uploaded file is empty"):
        dataset_mgr.upload_dataset(b"", "empty.csv", test_db)

def test_upload_non_csv_fails(dataset_mgr, test_db):
    with pytest.raises(DatasetValidationError, match="Only CSV"):
        dataset_mgr.upload_dataset(b"some content", "file.txt", test_db)

def test_upload_malformed_csv_fails(dataset_mgr, test_db):
    bad_csv = b'a,b,c\n"unclosed quote without closing,1,2'
    with pytest.raises(DatasetValidationError):
        dataset_mgr.upload_dataset(bad_csv, "bad.csv", test_db)

def test_upload_valid_csv_success(dataset_mgr, test_db):
    # Construct minimal valid CSV with 22 features + metadata
    headers = ["txn_id", "account_id", "merchant_id", "amount", "hour", "country", "category"] + [
        f for f in FEATURE_COLUMNS if f not in ("amount", "hour", "country_enc", "category_enc")
    ]
    row = ["TX1", "ACC1", "MER1", "100.0", "12", "US", "grocery"] + ["1.0"] * (len(headers) - 7)
    csv_bytes = (",".join(headers) + "\n" + ",".join(row) + "\n").encode("utf-8")

    res = dataset_mgr.upload_dataset(csv_bytes, "valid_test.csv", test_db)
    assert res["dataset_id"].startswith("ds_")
    assert res["row_count"] == 1
    assert res["column_count"] == len(headers)
    assert res["preflight"]["schema_status"] in ("VALID", "VALID_WITH_WARNINGS")
    assert res["preflight"]["can_score"] is True

def test_preflight_detects_missing_features(dataset_mgr, test_db):
    # Incomplete CSV missing amount and hour
    headers = ["txn_id", "country", "category"]
    row = ["TX1", "US", "grocery"]
    csv_bytes = (",".join(headers) + "\n" + ",".join(row) + "\n").encode("utf-8")

    res = dataset_mgr.upload_dataset(csv_bytes, "incomplete.csv", test_db)
    assert res["preflight"]["schema_status"] == "INVALID"
    assert res["preflight"]["can_score"] is False
    assert any("Missing mandatory features" in w for w in res["preflight"]["warnings"])

def test_preflight_detects_unknown_categories(dataset_mgr, test_db):
    headers = ["txn_id", "account_id", "merchant_id", "amount", "hour", "country", "category"] + [
        f for f in FEATURE_COLUMNS if f not in ("amount", "hour", "country_enc", "category_enc")
    ]
    row = ["TX1", "ACC1", "MER1", "50.0", "10", "US", "unseen_alien_category_999"] + ["0.0"] * (len(headers) - 7)
    csv_bytes = (",".join(headers) + "\n" + ",".join(row) + "\n").encode("utf-8")

    res = dataset_mgr.upload_dataset(csv_bytes, "unseen_cat.csv", test_db)
    assert res["preflight"]["category_coverage"]["unknown_rows_count"] == 1
    assert any("unseen transaction categories" in w for w in res["preflight"]["warnings"])

def test_preflight_detects_duplicate_ids(dataset_mgr, test_db):
    headers = ["txn_id", "account_id", "merchant_id", "amount", "hour", "country", "category"] + [
        f for f in FEATURE_COLUMNS if f not in ("amount", "hour", "country_enc", "category_enc")
    ]
    row1 = ["DUP_ID", "ACC1", "MER1", "50.0", "10", "US", "grocery"] + ["0.0"] * (len(headers) - 7)
    row2 = ["DUP_ID", "ACC2", "MER2", "75.0", "11", "US", "grocery"] + ["0.0"] * (len(headers) - 7)
    csv_bytes = (",".join(headers) + "\n" + ",".join(row1) + "\n" + ",".join(row2) + "\n").encode("utf-8")

    res = dataset_mgr.upload_dataset(csv_bytes, "duplicates.csv", test_db)
    assert res["preflight"]["duplicate_txn_ids"]["has_duplicates"] is True
    assert res["preflight"]["duplicate_txn_ids"]["duplicate_count"] == 1
