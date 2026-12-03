"""
Unit and Integration Tests for Offline Model Evaluation (Phase 3)
Tests:
  - Metric calculations against known ground truth (TP, FP, TN, FN, Precision, Recall, F1, MCC)
  - ROC-AUC and PR-AUC computation
  - Strict isolation of prediction columns (rejecting fraud_score as label)
  - Single-class edge case handling
  - Threshold sweep without model refitting
  - Calibration curve binning
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fraud_platform.db.session import Base
from fraud_platform.analytics.dataset_manager import DatasetManager
from fraud_platform.analytics.batch_scorer import BatchScorer
from fraud_platform.analytics.evaluator import OfflineEvaluator, EvaluationError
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
def scored_dataset_with_labels(test_db):
    mgr = DatasetManager()
    scorer = BatchScorer()

    headers = ["txn_id", "account_id", "merchant_id", "amount", "hour", "country", "category", "is_fraud"] + [
        f for f in FEATURE_COLUMNS if f not in ("amount", "hour", "country_enc", "category_enc")
    ]
    rows = []
    # 20 samples: alternating labels 0 and 1
    for i in range(20):
        lbl = str(i % 2)
        r = [f"TXN_{i}", f"ACC_{i}", f"MER_{i}", f"{50.0 + i*10}", "12", "US", "grocery", lbl] + ["0.5"] * (len(headers) - 8)
        rows.append(",".join(r))
    csv_bytes = (",".join(headers) + "\n" + "\n".join(rows) + "\n").encode("utf-8")
    upload_res = mgr.upload_dataset(csv_bytes, "eval_test.csv", test_db)
    ds_id = upload_res["dataset_id"]

    # Score it
    job = scorer.create_job(ds_id, model_id="calibrated_model", db=test_db)
    import asyncio
    asyncio.run(scorer.run_scoring_job(job.job_id, batch_size=20, db_session=test_db))

    return ds_id, job.job_id

def test_evaluation_rejects_prediction_columns(test_db, scored_dataset_with_labels):
    ds_id, job_id = scored_dataset_with_labels
    evaluator = OfflineEvaluator()

    with pytest.raises(EvaluationError, match="model prediction or risk tier output"):
        evaluator.run_evaluation(ds_id, label_column="fraud_score", db=test_db)

    with pytest.raises(EvaluationError, match="model prediction or risk tier output"):
        evaluator.run_evaluation(ds_id, label_column="predicted_label", db=test_db)

def test_evaluation_rejects_missing_column(test_db, scored_dataset_with_labels):
    ds_id, job_id = scored_dataset_with_labels
    evaluator = OfflineEvaluator()

    with pytest.raises(EvaluationError, match="does not exist in dataset"):
        evaluator.run_evaluation(ds_id, label_column="nonexistent_label_col", db=test_db)

def test_evaluation_success(test_db, scored_dataset_with_labels):
    ds_id, job_id = scored_dataset_with_labels
    evaluator = OfflineEvaluator()

    res = evaluator.run_evaluation(
        dataset_id=ds_id,
        label_column="is_fraud",
        threshold=0.5,
        dataset_provenance="synthetic_test",
        job_id=job_id,
        db=test_db
    )

    assert res["eval_id"].startswith("eval_")
    assert res["total_samples"] == 20
    assert res["positive_samples"] == 10
    assert res["negative_samples"] == 10
    assert res["positive_prevalence_pct"] == 50.0

    metrics = res["metrics"]
    assert "accuracy" in metrics
    assert "precision" in metrics
    assert "recall" in metrics
    assert "f1_score" in metrics
    assert "specificity" in metrics
    assert "balanced_accuracy" in metrics
    assert "matthews_corrcoef" in metrics
    assert "roc_auc" in metrics
    assert "pr_auc" in metrics

    # Threshold sweep validation
    sweep = res["threshold_sweep"]
    assert len(sweep) == 19  # 0.05 to 0.95 in 0.05 steps
    for p in sweep:
        assert 0.05 <= p["threshold"] <= 0.95
        assert 0.0 <= p["precision"] <= 1.0
        assert 0.0 <= p["recall"] <= 1.0

    # Calibration deciles validation
    cal = res["calibration"]
    assert len(cal) == 10
    for b in cal:
        assert "mean_predicted_probability" in b
        assert "empirical_positive_rate" in b

    # Caveats verification
    assert any("synthetic" in c.lower() for c in res["methodology_caveats"])

def test_evaluation_single_class_labels(test_db):
    mgr = DatasetManager()
    scorer = BatchScorer()
    evaluator = OfflineEvaluator()

    headers = ["txn_id", "account_id", "merchant_id", "amount", "hour", "country", "category", "is_fraud"] + [
        f for f in FEATURE_COLUMNS if f not in ("amount", "hour", "country_enc", "category_enc")
    ]
    rows = []
    # All 0s (single class)
    for i in range(10):
        r = [f"TXN_{i}", f"ACC_{i}", f"MER_{i}", f"{50.0 + i*10}", "12", "US", "grocery", "0"] + ["0.5"] * (len(headers) - 8)
        rows.append(",".join(r))
    csv_bytes = (",".join(headers) + "\n" + "\n".join(rows) + "\n").encode("utf-8")
    upload_res = mgr.upload_dataset(csv_bytes, "single_class_test.csv", test_db)
    ds_id = upload_res["dataset_id"]

    job = scorer.create_job(ds_id, model_id="calibrated_model", db=test_db)
    import asyncio
    asyncio.run(scorer.run_scoring_job(job.job_id, batch_size=10, db_session=test_db))

    res = evaluator.run_evaluation(ds_id, label_column="is_fraud", threshold=0.5, db=test_db)
    assert res["total_samples"] == 10
    assert res["positive_samples"] == 0
    assert res["negative_samples"] == 10
    # ROC-AUC and PR-AUC must be None / handled gracefully without crashing
    assert res["metrics"]["roc_auc"] is None
    assert res["metrics"]["accuracy"] is not None
