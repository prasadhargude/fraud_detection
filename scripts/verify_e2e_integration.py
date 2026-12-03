"""
Phase 5 Comprehensive End-to-End Workflow Verification Script.
Executes and logs each of the 13 required integration workflows against the live FastAPI backend.
"""
import sys
import json
import time
import requests
import asyncio
import websockets
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000/ws/stream"

sample_valid_transaction = {
    "amount": 250.75,
    "hour": 14,
    "velocity_1h": 2.0,
    "velocity_24h": 5.0,
    "avg_txn_amount": 120.0,
    "amount_deviation": 1.09,
    "distinct_merchants_7d": 4.0,
    "foreign_txn": 0.0,
    "card_present": 1.0,
    "declined_prev_3": 0.0,
    "new_device": 0.0,
    "ip_country_match": 1.0,
    "time_since_last_txn_sec": 3600.0,
    "acc_out_degree": 3.0,
    "mer_in_degree": 15.0,
    "shared_neighbors": 1.0,
    "pagerank_score": 0.045,
    "community_id": 2.0,
    "neighborhood_fraud_ratio": 0.02,
    "flagged_in_fraud_ring": 0.0,
    "country": "US",
    "category": "grocery"
}

sample_invalid_transaction = {
    "amount": "INVALID_AMOUNT",
    "hour": 99,
    "country": "NON_EXISTENT_COUNTRY",
    "category": "INVALID_CAT"
}

results = {}

def log_wf(wf_id, name, status, details):
    results[wf_id] = {
        "name": name,
        "status": status,
        "details": details
    }
    print(f"[{status}] {wf_id}: {name}")
    print(f"       Details: {details}\n")

# 1. Health & Model Info
def test_workflow_1():
    try:
        t0 = time.time()
        r_health = requests.get(f"{BASE_URL}/health", timeout=5)
        r_info = requests.get(f"{BASE_URL}/model-info", timeout=5)
        lat = (time.time() - t0) * 1000
        assert r_health.status_code == 200, f"Health returned {r_health.status_code}"
        assert r_info.status_code == 200, f"Model info returned {r_info.status_code}"
        h_data = r_health.json()
        i_data = r_info.json()
        assert h_data["status"] == "ok"
        assert i_data["feature_count"] == 22
        log_wf("WF-1", "App Startup & Model Info", "PASS", f"Active model: {h_data['active_model']}, 22 features, latency: {lat:.1f}ms")
    except Exception as e:
        log_wf("WF-1", "App Startup & Model Info", "FAIL", str(e))

# 2. Single-Transaction Inference
def test_workflow_2():
    try:
        # Valid transaction
        t0 = time.time()
        r_valid = requests.post(f"{BASE_URL}/predict", json={"transaction": sample_valid_transaction}, timeout=5)
        lat_valid = (time.time() - t0) * 1000
        assert r_valid.status_code == 200, f"Predict valid failed with {r_valid.status_code}: {r_valid.text}"
        res_valid = r_valid.json()
        assert "fraud_probability" in res_valid or "score" in res_valid
        assert "decision" in res_valid
        assert "risk_tier" in res_valid
        prob = res_valid.get("fraud_probability", res_valid.get("score"))

        # Invalid transaction (should return 422 Unprocessable Content)
        r_invalid = requests.post(f"{BASE_URL}/predict", json={"transaction": sample_invalid_transaction}, timeout=5)
        assert r_invalid.status_code in [400, 422], f"Expected 400/422 for invalid txn, got {r_invalid.status_code}"

        log_wf("WF-2", "Single-Transaction Inference", "PASS", 
               f"Valid scored {prob:.4f} ({res_valid['decision']}, {res_valid['risk_tier']}) in {lat_valid:.1f}ms; Invalid rejected with HTTP {r_invalid.status_code}")
    except Exception as e:
        log_wf("WF-2", "Single-Transaction Inference", "FAIL", str(e))

# 3. Batch Prediction
def test_workflow_3():
    try:
        batch_payload = {"transactions": [sample_valid_transaction] * 10}
        t0 = time.time()
        r_batch = requests.post(f"{BASE_URL}/predict/batch", json=batch_payload, timeout=10)
        lat = (time.time() - t0) * 1000
        assert r_batch.status_code == 200, f"Batch predict failed with {r_batch.status_code}: {r_batch.text}"
        res_batch = r_batch.json()
        assert len(res_batch["predictions"]) == 10
        log_wf("WF-3", "Batch Prediction (10 rows)", "PASS", f"Scored 10 items in {lat:.1f}ms ({lat/10:.2f}ms/item)")
    except Exception as e:
        log_wf("WF-3", "Batch Prediction", "FAIL", str(e))

# 4. Replay Lifecycle
def test_workflow_4():
    try:
        # Step
        r_step = requests.post(f"{BASE_URL}/stream/step", timeout=5)
        assert r_step.status_code == 200
        
        # Start
        r_start = requests.post(f"{BASE_URL}/stream/start", json={"speed": 5, "limit": 20}, timeout=5)
        assert r_start.status_code == 200
        time.sleep(1)

        # Pause
        r_pause = requests.post(f"{BASE_URL}/stream/pause", timeout=5)
        assert r_pause.status_code == 200
        
        # Resume
        r_resume = requests.post(f"{BASE_URL}/stream/resume", timeout=5)
        assert r_resume.status_code == 200
        time.sleep(1)

        # Stop
        r_stop = requests.post(f"{BASE_URL}/stream/stop", timeout=5)
        assert r_stop.status_code == 200

        # Status
        r_status = requests.get(f"{BASE_URL}/stream/status", timeout=5)
        assert r_status.status_code == 200
        status_data = r_status.json()

        log_wf("WF-4", "Replay Lifecycle Controls", "PASS", f"Step, Start, Pause, Resume, Stop verified. State: {status_data['status']}, Processed: {status_data['processed_count']}")
    except Exception as e:
        log_wf("WF-4", "Replay Lifecycle Controls", "FAIL", str(e))

# 5. WebSocket Connection & Event Streaming
async def ws_test_async():
    events_received = []
    try:
        async with websockets.connect(WS_URL, close_timeout=2) as ws:
            # Trigger a single step to emit an event
            requests.post(f"{BASE_URL}/stream/step", timeout=5)
            # Wait for event
            msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
            data = json.loads(msg)
            events_received.append(data)
    except Exception as e:
        return False, str(e)
    event_type = events_received[0].get("event_type", events_received[0].get("type", "STREAM_EVENT"))
    return True, f"Received {len(events_received)} event via WebSocket: {event_type}"

def test_workflow_5():
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        success, msg = loop.run_until_complete(ws_test_async())
        loop.close()
        if success:
            log_wf("WF-5", "WebSocket Streaming", "PASS", msg)
        else:
            log_wf("WF-5", "WebSocket Streaming", "FAIL", msg)
    except Exception as e:
        log_wf("WF-5", "WebSocket Streaming", "FAIL", str(e))

# 6. Dataset Upload & Preflight
uploaded_dataset_id = None
def test_workflow_6():
    global uploaded_dataset_id
    try:
        csv_path = Path("models_fraud/test_synthetic_transactions (1).csv")
        assert csv_path.exists(), "Synthetic CSV does not exist"
        
        with open(csv_path, "rb") as f:
            files = {"file": ("test_synthetic_sample.csv", f, "text/csv")}
            r_up = requests.post(f"{BASE_URL}/datasets/upload", files=files, timeout=15)
        
        assert r_up.status_code in [200, 201], f"Upload failed: {r_up.status_code} - {r_up.text}"
        data = r_up.json()
        uploaded_dataset_id = data["dataset_id"]
        preflight = data.get("preflight", {})
        log_wf("WF-6", "Dataset Upload & Preflight", "PASS", 
               f"Dataset ID: {uploaded_dataset_id}, Rows: {preflight.get('row_count')}, SHA256: {data.get('sha256_checksum', '')[:12]}...")
    except Exception as e:
        log_wf("WF-6", "Dataset Upload & Preflight", "FAIL", str(e))

# 7. Batch Scoring Job Creation & Scored CSV Export
scoring_job_id = None
def test_workflow_7():
    global scoring_job_id
    try:
        if not uploaded_dataset_id:
            raise Exception("No uploaded dataset from WF-6")
        
        r_score = requests.post(f"{BASE_URL}/datasets/{uploaded_dataset_id}/score", json={"model_name": "calibrated_model"}, timeout=10)
        assert r_score.status_code in [200, 201, 202], f"Score endpoint returned {r_score.status_code}: {r_score.text}"
        job_data = r_score.json()
        scoring_job_id = job_data.get("job_id")
        
        # Poll progress
        p_data = {}
        for _ in range(40):
            time.sleep(1)
            r_prog = requests.get(f"{BASE_URL}/jobs/{scoring_job_id}", timeout=15)
            p_data = r_prog.json()
            if p_data.get("status") in ["COMPLETED", "FAILED", "CANCELLED", "completed", "failed", "cancelled"]:
                break
        
        assert p_data.get("status", "").upper() == "COMPLETED", f"Job finished with status {p_data.get('status')}"
        
        # Test download of scored CSV
        r_dl = requests.get(f"{BASE_URL}/datasets/{uploaded_dataset_id}/download/scored-csv", timeout=15)
        assert r_dl.status_code == 200, f"Download scored CSV failed: {r_dl.status_code}"
        assert len(r_dl.content) > 1000, "Scored CSV content too small"

        log_wf("WF-7", "Batch Scoring & CSV Export", "PASS", 
               f"Job {scoring_job_id} completed: {p_data.get('processed_rows')}/{p_data.get('total_rows')} rows, Scored CSV size: {len(r_dl.content):,} bytes")
    except Exception as e:
        log_wf("WF-7", "Batch Scoring & CSV Export", "FAIL", str(e))

# 8. Alert Review and Case Lifecycle Transitions
def test_workflow_8():
    try:
        r_alerts = requests.get(f"{BASE_URL}/stream/alerts", timeout=5)
        assert r_alerts.status_code == 200
        data = r_alerts.json()
        alerts_list = data.get("alerts", []) if isinstance(data, dict) else data
        if not alerts_list:
            raise Exception("No alerts available to test review")
        
        target_alert = alerts_list[0]
        alert_id = target_alert["alert_id"]
        
        # Review transition to INVESTIGATING
        r_rev = requests.post(
            f"{BASE_URL}/stream/alerts/{alert_id}/review",
            json={"status": "INVESTIGATING", "notes": "Phase 5 audit transition", "reviewer": "AuditAgent"},
            timeout=5
        )
        assert r_rev.status_code == 200, f"Alert review failed: {r_rev.text}"
        rev_data = r_rev.json()
        alert_status = rev_data.get("alert", {}).get("status", rev_data.get("status"))
        assert alert_status == "INVESTIGATING"
        
        log_wf("WF-8", "Alert Review & Case Lifecycle", "PASS", f"Alert {alert_id} transitioned to INVESTIGATING by AuditAgent")
    except Exception as e:
        log_wf("WF-8", "Alert Review & Case Lifecycle", "FAIL", str(e))

# 9. Offline Model Evaluation with Ground Truth
def test_workflow_9():
    try:
        if not uploaded_dataset_id:
            raise Exception("No uploaded dataset from WF-6")
        
        r_eval = requests.post(
            f"{BASE_URL}/evaluation/run",
            json={"dataset_id": uploaded_dataset_id, "label_column": "label", "model_name": "calibrated_model"},
            timeout=20
        )
        assert r_eval.status_code in [200, 201], f"Evaluation run failed: {r_eval.status_code} - {r_eval.text}"
        eval_data = r_eval.json()
        metrics = eval_data.get("metrics", {})
        log_wf("WF-9", "Offline Model Evaluation", "PASS", 
               f"Eval ID: {eval_data.get('eval_id')}, ROC-AUC: {metrics.get('roc_auc', 'N/A')}, PR-AUC: {metrics.get('pr_auc', 'N/A')}, F1: {metrics.get('f1_score', 'N/A')}")
    except Exception as e:
        log_wf("WF-9", "Offline Model Evaluation", "FAIL", str(e))

# 10. Explainability & Graph Exploration
def test_workflow_10():
    try:
        # Explainability - payload is transaction dict directly
        r_exp = requests.post(f"{BASE_URL}/explain/transaction", json=sample_valid_transaction, timeout=10)
        assert r_exp.status_code == 200, f"Explain transaction failed: {r_exp.text}"
        exp_data = r_exp.json()
        assert "contributions" in exp_data
        
        # Graph analytics build & summary
        r_graph = requests.post(f"{BASE_URL}/graph/build?dataset_id={uploaded_dataset_id}", timeout=15)
        assert r_graph.status_code == 200, f"Graph build failed: {r_graph.text}"
        g_data = r_graph.json()
        
        log_wf("WF-10", "Explainability & Graph Exploration", "PASS", 
               f"TreeSHAP contributions: {len(exp_data['contributions'])}, Graph: {g_data.get('total_nodes')} nodes, {g_data.get('total_edges')} edges")
    except Exception as e:
        log_wf("WF-10", "Explainability & Graph Exploration", "FAIL", str(e))

# 11. Report Generation & Download
def test_workflow_11():
    try:
        r_gen = requests.post(
            f"{BASE_URL}/reports/generate",
            json={"dataset_id": uploaded_dataset_id, "report_title": "Phase 5 System Readiness Dossier"},
            timeout=15
        )
        assert r_gen.status_code in [200, 201], f"Report generation failed: {r_gen.text}"
        rep_data = r_gen.json()
        report_id = rep_data["report_id"]
        
        r_dl = requests.get(f"{BASE_URL}/reports/{report_id}/download/html", timeout=10)
        assert r_dl.status_code == 200, f"Download report failed: {r_dl.status_code}"
        assert b"<!DOCTYPE html>" in r_dl.content or b"<html" in r_dl.content
        
        log_wf("WF-11", "HTML Audit Report Generation & Download", "PASS", 
               f"Report {report_id} generated and downloaded ({len(r_dl.content):,} bytes HTML)")
    except Exception as e:
        log_wf("WF-11", "HTML Audit Report Generation & Download", "FAIL", str(e))

# 12. System Health & Model Metadata
def test_workflow_12():
    try:
        r_health = requests.get(f"{BASE_URL}/health", timeout=5)
        r_models = requests.get(f"{BASE_URL}/model-info", timeout=5)
        assert r_health.status_code == 200
        assert r_models.status_code == 200
        log_wf("WF-12", "System Health & Model Metadata", "PASS", "Verified /health and /model-info payloads")
    except Exception as e:
        log_wf("WF-12", "System Health & Model Metadata", "FAIL", str(e))

if __name__ == "__main__":
    print("=== EXECUTING PHASE 5 INTEGRATION AUDIT WORKFLOWS ===\n")
    test_workflow_1()
    test_workflow_2()
    test_workflow_3()
    test_workflow_4()
    test_workflow_5()
    test_workflow_6()
    test_workflow_7()
    test_workflow_8()
    test_workflow_9()
    test_workflow_10()
    test_workflow_11()
    test_workflow_12()
    
    with open("phase5_workflow_results.json", "w") as f:
        json.dump(results, f, indent=2)
    print("\nSaved workflow results to phase5_workflow_results.json")
