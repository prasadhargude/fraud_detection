"""
Unit and Integration Tests for Asynchronous Batch Scoring (Phase 3)
Tests:
  - Batch job creation and model validation
  - Full batch scoring execution with chunking
  - Progress percentage, throughput, and error tracking
  - Scored CSV export and formula injection sanitization
  - Background job cancellation
  - Result ordering preservation
"""
import os
import csv
import pytest
import asyncio
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fraud_platform.db.session import Base
from fraud_platform.analytics.dataset_manager import DatasetManager
from fraud_platform.analytics.batch_scorer import BatchScorer, sanitize_csv_cell
from fraud_platform.preprocessing.schema import FEATURE_COLUMNS
from fraud_platform.models.registry import ModelRegistry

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
def scorer():
    return BatchScorer()

@pytest.fixture
def valid_dataset_id(test_db):
    mgr = DatasetManager()
    headers = ["txn_id", "account_id", "merchant_id", "amount", "hour", "country", "category"] + [
        f for f in FEATURE_COLUMNS if f not in ("amount", "hour", "country_enc", "category_enc")
    ]
    rows = []
    for i in range(10):
        r = [f"TXN_{i:03d}", f"ACC_{i}", f"MER_{i%3}", f"{20.0 + i*5}", "14", "US", "grocery"] + ["0.5"] * (len(headers) - 7)
        rows.append(",".join(r))
    csv_bytes = (",".join(headers) + "\n" + "\n".join(rows) + "\n").encode("utf-8")
    res = mgr.upload_dataset(csv_bytes, "batch_test.csv", test_db)
    return res["dataset_id"]

def test_sanitize_csv_cell():
    assert sanitize_csv_cell("=cmd|'/C calc'!A0") == "'=cmd|'/C calc'!A0"
    assert sanitize_csv_cell("+12345") == "'+12345"
    assert sanitize_csv_cell("-2+3") == "'-2+3"
    assert sanitize_csv_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_csv_cell("Normal Text") == "Normal Text"
    assert sanitize_csv_cell(123.45) == 123.45

def test_create_job_invalid_model(scorer, valid_dataset_id, test_db):
    with pytest.raises(KeyError):
        scorer.create_job(valid_dataset_id, model_id="nonexistent_alien_model", db=test_db)

def test_create_job_success(scorer, valid_dataset_id, test_db):
    job = scorer.create_job(valid_dataset_id, model_id="calibrated_model", db=test_db)
    assert job.job_id.startswith("job_")
    assert job.status == "QUEUED"
    assert job.total_rows == 10
    assert job.processed_rows == 0

@pytest.mark.asyncio
async def test_run_scoring_job_lifecycle(scorer, valid_dataset_id, test_db):
    job = scorer.create_job(valid_dataset_id, model_id="calibrated_model", db=test_db)
    # Execute scoring worker
    await scorer.run_scoring_job(job.job_id, batch_size=5, db_session=test_db)

    updated_job = scorer.get_job(job.job_id, test_db)
    assert updated_job.status == "COMPLETED"
    assert updated_job.processed_rows == 10
    assert updated_job.failed_rows == 0
    assert updated_job.progress_pct == 100.0
    assert updated_job.scored_file_path is not None
    assert os.path.exists(updated_job.scored_file_path)

    # Check results ordering
    results_page = scorer.get_paginated_results(job.job_id, test_db, page=1, page_size=20)
    assert results_page["total"] == 10
    items = results_page["items"]
    assert items[0]["source_txn_id"] == "TXN_000"
    assert items[9]["source_txn_id"] == "TXN_009"
    # Ensure scores bounded in [0, 1]
    for it in items:
        assert 0.0 <= it["score"] <= 1.0
        assert it["decision"] in ("REAL", "UNCERTAIN", "FRAUD")

    # Verify scored CSV content
    with open(updated_job.scored_file_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        scored_rows = list(reader)
        assert len(scored_rows) == 10
        assert "model_score" in scored_rows[0]
        assert "model_decision" in scored_rows[0]
        assert "model_risk_tier" in scored_rows[0]

def test_cancel_job(scorer, valid_dataset_id, test_db):
    job = scorer.create_job(valid_dataset_id, model_id="calibrated_model", db=test_db)
    cancelled = scorer.cancel_job(job.job_id, test_db)
    assert cancelled is True
    updated_job = scorer.get_job(job.job_id, test_db)
    assert updated_job.status == "CANCELLED"
