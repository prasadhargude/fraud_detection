"""
API Integration Tests for Streaming and Monitoring Endpoints
"""
import pytest
from fastapi.testclient import TestClient
from fraud_platform.api.app import app
from fraud_platform.stream.replay_engine import replay_engine

@pytest.fixture
def client():
    return TestClient(app)

def test_stream_status_endpoint(client):
    response = client.get("/stream/status")
    assert response.status_code == 200
    data = response.json()
    assert "status" in data
    assert "rate_events_per_sec" in data
    assert "processed_count" in data

def test_stream_step_endpoint(client):
    response = client.post("/stream/step")
    assert response.status_code == 200
    data = response.json()
    assert "event_id" in data
    assert "score" in data
    assert "decision" in data
    assert "risk_tier" in data

def test_stream_dynamic_speed_endpoint(client):
    response = client.post("/stream/speed", json={"rate": 30.0})
    assert response.status_code == 200
    data = response.json()
    assert data["rate_events_per_sec"] == 30.0

def test_stream_dynamic_speed_invalid(client):
    response = client.post("/stream/speed", json={"rate": -5.0})
    assert response.status_code == 422

def test_stream_dynamic_limit_endpoint(client):
    response = client.post("/stream/limit", json={"limit": 100})
    assert response.status_code == 200
    assert response.json()["total_rows"] == 100

def test_stream_metrics_endpoint(client):
    response = client.get("/stream/metrics")
    assert response.status_code == 200
    data = response.json()
    assert "operational_metrics" in data
    assert "total_processed" in data["operational_metrics"]
    assert "latency_stats_ms" in data["operational_metrics"]

def test_stream_events_pagination(client):
    # Ensure at least one event exists
    client.post("/stream/step")
    response = client.get("/stream/events?limit=10&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] > 0
    assert len(data["events"]) > 0
    assert "event_id" in data["events"][0]

def test_stream_alerts_and_review(client):
    # Step a few events to trigger alerts
    for _ in range(5):
        client.post("/stream/step")
    
    response = client.get("/stream/alerts?limit=10")
    assert response.status_code == 200
    data = response.json()
    alerts = data["alerts"]
    if alerts:
        target_alert = alerts[0]
        alert_id = target_alert["alert_id"]
        
        # Test review state transition: PENDING_REVIEW -> INVESTIGATING
        rev_res = client.post(
            f"/stream/alerts/{alert_id}/review",
            json={"status": "INVESTIGATING", "actor": "tester_agent", "notes": "Automated verification"}
        )
        assert rev_res.status_code == 200
        assert rev_res.json()["alert"]["status"] == "INVESTIGATING"

def test_websocket_stream_connection(client):
    with client.websocket_connect("/ws/stream") as websocket:
        # Initial snapshot is delivered on connect
        data = websocket.receive_json()
        assert data["type"] == "INITIAL_SNAPSHOT"
        assert "status" in data["data"]
        assert "metrics" in data["data"]

def test_stream_demo_endpoint(client):
    response = client.get("/stream/demo")
    assert response.status_code == 200
    assert "Live Stream Console" in response.text
    assert "WebSocket" in response.text

