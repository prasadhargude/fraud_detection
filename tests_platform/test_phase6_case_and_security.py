"""
Phase 6C Case Management Relational Lifecycle, End-to-End Investigation Workflows (A-E),
Error/Edge Handling, and Phase 6H Security (JWT, API Keys, RBAC, CORS, Rate Limiting,
WebSocket Auth, Header Redaction) Integration Tests.
"""
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.websockets import WebSocketDisconnect

from fraud_platform.api.app import app
from fraud_platform.api.security import (
    create_jwt,
    verify_jwt,
    redact_sensitive_headers,
    rate_limiter,
)
from fraud_platform.config import settings
from fraud_platform.db.models import (
    Base,
    DatasetRecord,
    BatchScoringJob,
    BatchScoringResult,
    ReplaySession,
    TransactionEvent,
    FraudAlert,
    ReviewCase,
    CaseAlertLink,
    CaseTransactionLink,
    CaseEntityLink,
    CaseEvidence,
    CaseNote,
    ReviewHistory,
)
from fraud_platform.db.session import get_db


SYNTHETIC_CSV_PATH = Path(__file__).resolve().parent.parent / "models_fraud" / "test_synthetic_transactions (1).csv"


@pytest.fixture()
def isolated_app(tmp_path, monkeypatch):
    db_file = tmp_path / "test_phase6_cases_sec.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    uploads_dir = tmp_path / "uploads"
    exports_dir = tmp_path / "exports"
    reports_dir = tmp_path / "reports"
    uploads_dir.mkdir()
    exports_dir.mkdir()
    reports_dir.mkdir()

    monkeypatch.setattr(settings, "uploads_dir", uploads_dir)
    monkeypatch.setattr(settings, "exports_dir", exports_dir)
    monkeypatch.setattr(settings, "reports_dir", reports_dir)
    monkeypatch.setattr(settings, "auth_required", False)
    monkeypatch.setattr(settings, "jwt_secret", "test_secret_phase6_32bytes_minimum!")
    monkeypatch.setattr(settings, "api_keys_raw", "viewer-key-1:viewer,analyst-key-1:analyst,admin-key-1:admin")
    monkeypatch.setattr(settings, "rate_limit_enabled", True)
    monkeypatch.setattr(settings, "rate_limit_default_rpm", 300)
    monkeypatch.setattr(settings, "rate_limit_heavy_rpm", 120)
    rate_limiter.reset()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    db = TestingSession()
    try:
        yield {"client": client, "db": db, "tmp_path": tmp_path, "uploads_dir": uploads_dir}
    finally:
        db.close()
        app.dependency_overrides.clear()
        engine.dispose()


def _seed_investigation_fixtures(db, csv_path: Path):
    df = pd.read_csv(SYNTHETIC_CSV_PATH).head(25)
    df.to_csv(csv_path, index=False)

    ds = DatasetRecord(
        dataset_id="ds_inv_1",
        filename="inv_slice.csv",
        file_path=str(csv_path),
        sha256_checksum="sha_inv_1",
        file_size_bytes=csv_path.stat().st_size,
        row_count=len(df),
        column_count=len(df.columns),
        columns=json.dumps(list(df.columns)),
        has_labels=True,
        has_historical_predictions=True,
    )
    job = BatchScoringJob(
        job_id="job_inv_1",
        dataset_id="ds_inv_1",
        model_id="calibrated_model",
        status="COMPLETED",
        total_rows=len(df),
        processed_rows=len(df),
    )
    sess = ReplaySession(
        session_id="sess_inv_1",
        dataset_name="inv_slice.csv",
        model_id="calibrated_model",
        rate=5.0,
        status="COMPLETED",
        total_rows=2,
        processed_count=2,
        current_sequence=2,
    )
    ev1 = TransactionEvent(
        event_id="ev_inv_1",
        session_id="sess_inv_1",
        sequence=1,
        source_txn_id=str(df.iloc[0]["txn_id"]),
        account_id="ACC_RING_1",
        merchant_id="MER_RING_1",
        amount=float(df.iloc[0]["amount"]),
        hour=int(df.iloc[0]["hour"]),
        country=str(df.iloc[0]["country"]),
        category=str(df.iloc[0]["category"]),
        simulation_timestamp=datetime.now(timezone.utc),
        model_id="calibrated_model",
        score=0.93,
        score_semantics="calibrated_probability",
        is_calibrated=True,
        decision="FRAUD",
        risk_tier="very_high",
        latency_ms=1.1,
        full_features_json=json.dumps({
            "amount": float(df.iloc[0]["amount"]),
            "hour": int(df.iloc[0]["hour"]),
            "country": str(df.iloc[0]["country"]),
            "category": str(df.iloc[0]["category"]),
        }),
    )
    ev2 = TransactionEvent(
        event_id="ev_inv_2",
        session_id="sess_inv_1",
        sequence=2,
        source_txn_id=str(df.iloc[1]["txn_id"]),
        account_id="ACC_RING_1",
        merchant_id="MER_RING_2",
        amount=float(df.iloc[1]["amount"]),
        hour=int(df.iloc[1]["hour"]),
        country=str(df.iloc[1]["country"]),
        category=str(df.iloc[1]["category"]),
        simulation_timestamp=datetime.now(timezone.utc),
        model_id="calibrated_model",
        score=0.88,
        score_semantics="calibrated_probability",
        is_calibrated=True,
        decision="FRAUD",
        risk_tier="very_high",
        latency_ms=1.2,
    )
    al1 = FraudAlert(
        alert_id="al_inv_1",
        event_id="ev_inv_1",
        session_id="sess_inv_1",
        severity="CRITICAL",
        decision="FRAUD",
        risk_tier="very_high",
        score=0.93,
        reason_codes=json.dumps(["HIGH_RISK_SCORE"]),
        status="PENDING_REVIEW",
    )
    al2 = FraudAlert(
        alert_id="al_inv_2",
        event_id="ev_inv_2",
        session_id="sess_inv_1",
        severity="HIGH",
        decision="FRAUD",
        risk_tier="very_high",
        score=0.88,
        reason_codes=json.dumps(["VELOCITY_SPIKE"]),
        status="PENDING_REVIEW",
    )

    batch_rows = [
        BatchScoringResult(
            result_id=f"bres_{i}",
            job_id="job_inv_1",
            dataset_id="ds_inv_1",
            row_index=i,
            source_txn_id=str(row["txn_id"]),
            account_id="ACC_RING_1" if i < 3 else str(row["account_id"]),
            merchant_id="MER_RING_1" if i < 2 else str(row["merchant_id"]),
            amount=float(row["amount"]),
            country=str(row["country"]),
            category=str(row["category"]),
            score=0.91 if i < 2 else float(row["fraud_score"]),
            score_semantics="calibrated_probability",
            decision="FRAUD" if i < 2 else ("REAL" if float(row["fraud_score"]) <= 0.35 else "UNCERTAIN"),
            risk_tier="very_high" if i < 2 else str(row["risk_tier"]),
            latency_ms=1.0,
            ground_truth_label=int(row["label"]),
        )
        for i, row in df.iterrows()
    ]

    db.add_all([ds, job, sess, ev1, ev2, al1, al2] + batch_rows)
    db.commit()


def test_end_to_end_workflows_a_through_e_and_case_lifecycle(isolated_app):
    """
    Tests Workflows A-E:
    A) Dataset -> Scoped Graph
    B) Graph Cluster -> Case Creation -> Relational Evidence Persistence
    C) Multi-Alert -> Case -> Lifecycle Transitions -> Notes -> Case Closure
    D) Transaction Investigation -> Linked Cases & Related Txns + TreeSHAP Explainability
    E) Evidence Linking / Audited Unlinking & Case HTML Report Generation / Download
    """
    client = isolated_app["client"]
    db = isolated_app["db"]
    _seed_investigation_fixtures(db, isolated_app["uploads_dir"] / "inv_slice.csv")

    # Workflow A: Build Graph for dataset
    gb = client.post("/graph/build", json={"scope_type": "dataset", "scope_id": "ds_inv_1"})
    assert gb.status_code == 200
    assert gb.json()["total_nodes"] > 0

    # Workflow B: Create case from graph cluster evidence
    clusters = client.get("/graph/suspicious-clusters?min_cluster_size=2&min_fraud_ratio=0.05").json()
    assert clusters["total_clusters_detected"] >= 1
    cl = clusters["clusters"][0]
    cluster_case = client.post("/investigation/cases", json={
        "title": "Cluster Evidence Escalation",
        "origin_type": "GRAPH_CLUSTER",
        "origin_ref": cl["cluster_id"],
        "priority": "HIGH",
        "account_ids": cl["account_ids"][:3],
        "merchant_ids": cl["merchant_ids"][:3],
        "transaction_ids": cl["transaction_ids"][:5],
        "cluster_id": cl["cluster_id"],
        "initial_note": "Opened from Graph Explorer suspicious cluster.",
    })
    assert cluster_case.status_code == 201
    c_body = cluster_case.json()
    assert c_body["origin_type"] == "GRAPH_CLUSTER"
    assert len(c_body["accounts"]) > 0
    assert len(c_body["transactions"]) > 0
    assert len(c_body["notes_list"]) == 1
    assert c_body["case_reference"].startswith("CASE-")

    # Workflow C: Multi-Alert case + duplicate guard + lifecycle transitions
    multi_case = client.post("/investigation/cases", json={
        "title": "Coordinated Ring Multi-Alert Case",
        "origin_type": "MULTI_ALERT",
        "priority": "CRITICAL",
        "assignee": "senior_investigator",
        "alert_ids": ["al_inv_1", "al_inv_2"],
        "initial_note": "Grouped two correlated high-risk alerts.",
    })
    assert multi_case.status_code == 201
    mc = multi_case.json()
    mc_id = mc["case_id"]
    assert len(mc["alerts"]) == 2
    assert len(mc["transactions"]) >= 2
    assert any(a["entity_id"] == "ACC_RING_1" for a in mc["accounts"])

    # Guard: duplicate single-alert creation is idempotent and returns the same case (no duplicate ReviewCase row)
    dup = client.post("/investigation/cases", json={
        "title": "Duplicate Attempt",
        "origin_type": "ALERT",
        "alert_ids": ["al_inv_1"],
    })
    assert dup.status_code in (200, 201)
    assert dup.json()["case_id"] == mc_id

    # Valid transitions: PENDING_REVIEW -> INVESTIGATING -> ESCALATED -> CONFIRMED_FRAUD -> CLOSED
    t1 = client.post(f"/investigation/cases/{mc_id}/transition", json={"status": "INVESTIGATING", "actor": "analyst_1"})
    assert t1.status_code == 200
    assert t1.json()["status"] == "INVESTIGATING"

    # Invalid transition guard: CONFIRMED_FRAUD -> PENDING_REVIEW forbidden; first move to CONFIRMED_FRAUD
    t2 = client.post(f"/investigation/cases/{mc_id}/transition", json={
        "status": "CONFIRMED_FRAUD",
        "actor": "analyst_1",
        "disposition": "CONFIRMED_FRAUD",
        "notes": "Confirmed ring via shared merchant pattern.",
    })
    assert t2.status_code == 200
    assert t2.json()["status"] == "CONFIRMED_FRAUD"

    bad_t = client.post(f"/investigation/cases/{mc_id}/transition", json={"status": "PENDING_REVIEW", "actor": "analyst_1"})
    assert bad_t.status_code == 400

    # Add note + link & unlink evidence
    n_res = client.post(f"/investigation/cases/{mc_id}/notes", json={"author": "lead_qa", "content": "Verified merchant settlement logs."})
    assert n_res.status_code == 201
    assert len(n_res.json()["notes_list"]) == 2

    ev_res = client.post(f"/investigation/cases/{mc_id}/evidence", json={
        "evidence_type": "merchant",
        "reference_id": "MER_RING_2",
        "title": "Secondary Ring Merchant",
        "actor": "analyst_1",
    })
    assert ev_res.status_code == 201
    added_ev_id = [e["evidence_id"] for e in ev_res.json()["evidence_items"] if e["reference_id"] == "MER_RING_2"][0]

    del_ev = client.delete(f"/investigation/cases/{mc_id}/evidence/{added_ev_id}?actor=analyst_1")
    assert del_ev.status_code == 200
    assert not any(e["evidence_id"] == added_ev_id for e in del_ev.json()["evidence_items"])

    # Patch metadata
    p_res = client.patch(f"/investigation/cases/{mc_id}", json={"priority": "HIGH", "assignee": "director_ops", "actor": "lead_qa"})
    assert p_res.status_code == 200
    assert p_res.json()["priority"] == "HIGH"
    assert p_res.json()["assignee"] == "director_ops"

    # Workflow E: Close case & verify evidence/alerts/history remain intact + generate Case HTML Report
    close_res = client.post(f"/investigation/cases/{mc_id}/transition", json={
        "status": "CLOSED",
        "actor": "director_ops",
        "disposition": "REFERRED_TO_COMPLIANCE",
        "notes": "Closed with SAR.",
    })
    assert close_res.status_code == 200
    closed_case = close_res.json()
    assert closed_case["status"] == "CLOSED"
    assert closed_case["closed_at"] is not None
    assert len(closed_case["alerts"]) == 2
    assert len(closed_case["history"]) >= 5

    rep_res = client.post(f"/investigation/cases/{mc_id}/report", json={"report_title": "SAR Case Dossier"})
    assert rep_res.status_code == 201
    rep_id = rep_res.json()["report_id"]
    dl_html = client.get(f"/reports/{rep_id}/download/html")
    assert dl_html.status_code == 200
    assert "SAR Case Dossier" in dl_html.text

    # Workflow D: Transaction investigation -> linked cases, related txns, TreeSHAP
    tx_query = client.get("/investigation/transactions?source=all&account_id=ACC_RING_1")
    assert tx_query.status_code == 200
    items = tx_query.json()["items"]
    assert any(it["source_type"] == "stream" for it in items)
    assert any(it["source_type"] == "batch" for it in items)

    detail = client.get("/investigation/transactions/ev_inv_1")
    assert detail.status_code == 200
    det_json = detail.json()
    assert any(c["case_id"] == mc_id for c in det_json["linked_cases"])
    assert len(det_json["related_transactions"]) >= 1

    batch_detail = client.get("/investigation/transactions/bres_0")
    assert batch_detail.status_code == 200
    rf = batch_detail.json()["raw_features"]
    assert len(rf) >= 10  # reconstructed 22 features from source CSV row
    assert "label" not in rf
    assert "fraud_score" not in rf

    shap_res = client.post("/explain/transaction", json=rf)
    assert shap_res.status_code == 200
    assert len(shap_res.json()["contributions"]) > 0
    assert shap_res.json()["explanation_method"] in ("TreeSHAP", "PerturbationFallback")

    shap_by_id = client.get("/investigation/transactions/bres_0")
    assert shap_by_id.status_code == 200

    shap_ev = client.get("/explain/transaction/bres_0")
    assert shap_ev.status_code == 200
    assert len(shap_ev.json()["contributions"]) > 0


def test_error_and_edge_cases(isolated_app):
    client = isolated_app["client"]

    # 404 on unknown IDs
    assert client.get("/investigation/cases/nonexistent_case").status_code == 404
    assert client.post("/investigation/cases/nonexistent_case/transition", json={"status": "INVESTIGATING"}).status_code == 404
    assert client.get("/investigation/transactions/nonexistent_txn").status_code == 404
    assert client.get("/reports/nonexistent_rep").status_code == 404

    # Empty CSV upload fails validation cleanly
    empty_file = io.BytesIO(b"")
    r_empty = client.post("/datasets/upload", files={"file": ("empty.csv", empty_file, "text/csv")})
    assert r_empty.status_code in (400, 422)

    # Non-CSV extension rejected
    bad_ext = io.BytesIO(b"hello")
    r_bad = client.post("/datasets/upload", files={"file": ("bad.txt", bad_ext, "text/plain")})
    assert r_bad.status_code in (400, 422)


def test_security_jwt_apikey_rbac_cors_ratelimit_ws_and_redaction(isolated_app, monkeypatch):
    client = isolated_app["client"]
    monkeypatch.setattr(settings, "auth_required", True)
    monkeypatch.setenv("FRAUD_AUTH_REQUIRED", "true")
    monkeypatch.setenv("FRAUD_JWT_SECRET", "test_secret_phase6_32bytes_minimum!")

    # 1. Unauthenticated access rejected with 401
    r_unauth = client.get("/investigation/cases")
    assert r_unauth.status_code == 401

    # 2. Invalid/expired JWT rejected
    expired_jwt = create_jwt("alice", "analyst", "test_secret_phase6_32bytes_minimum!", ttl_seconds=-10)
    r_exp = client.get("/investigation/cases", headers={"Authorization": f"Bearer {expired_jwt}"})
    assert r_exp.status_code == 401

    bad_sig_jwt = create_jwt("alice", "admin", "wrong_secret_1234567890")
    r_bad = client.get("/investigation/cases", headers={"Authorization": f"Bearer {bad_sig_jwt}"})
    assert r_bad.status_code == 401

    # 3. API-Key & RBAC: viewer can GET, denied 403 on analyst & admin routes
    r_v_get = client.get("/investigation/cases", headers={"X-API-Key": "viewer-key-1"})
    assert r_v_get.status_code == 200

    r_v_post = client.post("/investigation/cases", headers={"X-API-Key": "viewer-key-1"}, json={
        "title": "Unauthorized Write",
        "origin_type": "MANUAL",
    })
    assert r_v_post.status_code == 403

    r_v_graph = client.post("/graph/build", headers={"X-API-Key": "viewer-key-1"}, json={
        "scope_type": "stream", "scope_id": "all",
    })
    assert r_v_graph.status_code == 403

    # 4. Analyst JWT succeeds on analyst routes, denied 403 on admin (/stream/reset)
    analyst_jwt = create_jwt("bob_analyst", "analyst", "test_secret_phase6_32bytes_minimum!")
    r_a_case = client.post(
        "/investigation/cases",
        headers={"Authorization": f"Bearer {analyst_jwt}"},
        json={"title": "RBAC Authorized Case", "origin_type": "MANUAL"},
    )
    assert r_a_case.status_code == 201
    cid = r_a_case.json()["case_id"]

    r_a_admin = client.post("/stream/reset", headers={"Authorization": f"Bearer {analyst_jwt}"})
    assert r_a_admin.status_code == 403

    # Admin API key succeeds on admin route
    r_adm = client.post("/stream/reset", headers={"X-API-Key": "admin-key-1"})
    assert r_adm.status_code == 200

    # Check viewer also blocked on PATCH case
    r_v_patch = client.patch(f"/investigation/cases/{cid}", headers={"X-API-Key": "viewer-key-1"}, json={"priority": "CRITICAL"})
    assert r_v_patch.status_code == 403

    # 5. WebSocket authentication: rejected (1008) without token, accepted with valid JWT
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws/stream"):
            pass
    assert exc_info.value.code == 1008

    with client.websocket_connect(f"/ws/stream?token={analyst_jwt}") as ws:
        snap = ws.receive_json()
        assert snap["type"] == "INITIAL_SNAPSHOT"

    # 6. Restricted CORS headers & security headers
    r_cors_ok = client.get("/health", headers={"Origin": "http://localhost:5173", "X-API-Key": "viewer-key-1"})
    assert r_cors_ok.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert r_cors_ok.headers.get("x-content-type-options") == "nosniff"
    assert r_cors_ok.headers.get("x-frame-options") == "DENY"

    r_cors_deny = client.get("/health", headers={"Origin": "https://evil.example.com", "X-API-Key": "viewer-key-1"})
    assert "access-control-allow-origin" not in r_cors_deny.headers

    # 7. Rate limiting returns 429 after threshold
    monkeypatch.setattr(settings, "rate_limit_default_rpm", 2)
    rate_limiter.reset()
    assert client.get("/investigation/cases", headers={"X-API-Key": "viewer-key-1"}).status_code == 200
    assert client.get("/investigation/cases", headers={"X-API-Key": "viewer-key-1"}).status_code == 200
    r_limited = client.get("/investigation/cases", headers={"X-API-Key": "viewer-key-1"})
    assert r_limited.status_code == 429
    assert "Rate limit exceeded" in r_limited.json()["detail"]

    # 8. Header redaction protects Authorization, X-API-Key, Cookie
    redacted = redact_sensitive_headers({
        "Authorization": "Bearer super_secret_token",
        "X-API-Key": "admin-key-1",
        "Cookie": "session=xyz",
        "User-Agent": "pytest",
    })
    assert redacted["Authorization"] == "[REDACTED]"
    assert redacted["X-API-Key"] == "[REDACTED]"
    assert redacted["Cookie"] == "[REDACTED]"
    assert redacted["User-Agent"] == "pytest"
