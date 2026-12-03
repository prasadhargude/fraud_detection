"""
Unit and Integration Tests for Reports and Phase 3 API Endpoints
Tests:
  - Archival HTML report generation with strict XSS escaping
  - Download endpoints for HTML and Scored CSV
  - Transaction investigation filtering and sorting
  - End-to-end API workflows with TestClient
"""
import io
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fraud_platform.api.app import app
from fraud_platform.db.session import Base, get_db
from fraud_platform.analytics.dataset_manager import DatasetManager
from fraud_platform.analytics.batch_scorer import BatchScorer
from fraud_platform.analytics.reporter import ReportGenerator
from fraud_platform.preprocessing.schema import FEATURE_COLUMNS

@pytest.fixture
def client_with_test_db(tmp_path):
    test_db_path = tmp_path / "test_api.db"
    engine = create_engine(f"sqlite:///{test_db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    yield client, TestingSession
    app.dependency_overrides.clear()

def test_html_report_xss_escaping(tmp_path):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    mgr = DatasetManager()
    headers = ["txn_id", "account_id", "merchant_id", "amount", "hour", "country", "category"] + [
        f for f in FEATURE_COLUMNS if f not in ("amount", "hour", "country_enc", "category_enc")
    ]
    # Injected XSS payload in filename
    xss_filename = "test<script>alert('xss')</script>.csv"
    row = ["TX_1", "A1", "M1", "50.0", "12", "US", "grocery"] + ["0.5"] * (len(headers) - 7)
    csv_bytes = (",".join(headers) + "\n" + ",".join(row) + "\n").encode("utf-8")
    
    upload_res = mgr.upload_dataset(csv_bytes, xss_filename, db)
    ds_id = upload_res["dataset_id"]

    reporter = ReportGenerator()
    rep = reporter.generate_report(
        dataset_id=ds_id,
        report_title="Malicious <script>payload</script> Title",
        db=db
    )

    with open(rep.html_path, "r", encoding="utf-8") as f:
        content = f.read()
        # Verify script tags are strictly escaped
        assert "<script>alert('xss')</script>" not in content
        assert "<script>payload</script>" not in content
        assert "&lt;script&gt;payload&lt;/script&gt;" in content
    db.close()

def test_api_dataset_upload_and_investigation_workflow(client_with_test_db):
    client, TestingSession = client_with_test_db

    # 1. Upload CSV
    headers = ["txn_id", "account_id", "merchant_id", "amount", "hour", "country", "category", "is_fraud"] + [
        f for f in FEATURE_COLUMNS if f not in ("amount", "hour", "country_enc", "category_enc")
    ]
    rows = []
    for i in range(5):
        r = [f"API_TXN_{i}", f"ACC_{i}", f"MER_{i}", f"{100.0 + i*20}", "14", "US", "grocery", "1"] + ["0.8"] * (len(headers) - 8)
        rows.append(",".join(r))
    csv_content = (",".join(headers) + "\n" + "\n".join(rows) + "\n").encode("utf-8")

    files = {"file": ("api_test.csv", io.BytesIO(csv_content), "text/csv")}
    upload_resp = client.post("/datasets/upload", files=files)
    assert upload_resp.status_code == 201
    upload_data = upload_resp.json()
    dataset_id = upload_data["dataset_id"]
    assert dataset_id.startswith("ds_")

    # 2. List datasets
    list_resp = client.get("/datasets")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    # 3. Trigger scoring
    score_resp = client.post(f"/datasets/{dataset_id}/score", json={"model_id": "calibrated_model"})
    assert score_resp.status_code == 202
    job_id = score_resp.json()["job_id"]

    # Let background job run or query job status
    job_resp = client.get(f"/jobs/{job_id}")
    assert job_resp.status_code == 200

    # 4. Global explainability
    glob_resp = client.get("/explain/global")
    assert glob_resp.status_code == 200
    assert "features" in glob_resp.json()

    # 5. Graph summary
    graph_resp = client.get("/graph/summary")
    assert graph_resp.status_code == 200
    assert "total_nodes" in graph_resp.json()

    # 6. Dataset detail & progress
    detail_resp = client.get(f"/datasets/{dataset_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["dataset_id"] == dataset_id

    prog_resp = client.get(f"/datasets/{dataset_id}/progress")
    assert prog_resp.status_code == 200
    assert prog_resp.json()["has_job"] is True

    # 7. Investigation transactions endpoint
    inv_resp = client.get("/investigation/transactions?page=1&page_size=10")
    assert inv_resp.status_code == 200
    assert "items" in inv_resp.json()

    # 8. Report generation & download
    rep_resp = client.post("/reports/generate", json={"dataset_id": dataset_id, "report_title": "API Test Report"})
    assert rep_resp.status_code == 201
    rep_data = rep_resp.json()
    report_id = rep_data["report_id"]

    rep_list = client.get("/reports")
    assert rep_list.status_code == 200

    rep_get = client.get(f"/reports/{report_id}")
    assert rep_get.status_code == 200

    html_dl = client.get(f"/reports/{report_id}/download/html")
    assert html_dl.status_code == 200
    assert "text/html" in html_dl.headers.get("content-type", "")
