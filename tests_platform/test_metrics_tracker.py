"""
Unit Tests for IncrementalMetricsTracker
"""
import pytest
from fraud_platform.stream.metrics import IncrementalMetricsTracker

@pytest.fixture
def tracker():
    return IncrementalMetricsTracker(window_size=100)

def test_initial_metrics_state(tracker):
    summary = tracker.get_summary()
    op = summary["operational_metrics"]
    assert op["total_processed"] == 0
    assert op["total_amount"] == 0.0
    assert op["total_alerts"] == 0
    assert summary["simulation_oracle_metrics"] is None

def test_recording_events_and_percentiles(tracker):
    # Add 10 events with varying latencies
    latencies = [10.0, 12.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 50.0, 100.0]
    for i, lat in enumerate(latencies):
        tracker.record_event(
            amount=50.0,
            decision="REAL" if i < 7 else "FRAUD",
            risk_tier="low" if i < 7 else "high",
            latency_ms=lat,
            is_alert=(i >= 7),
            ground_truth_label=0 if i < 7 else 1
        )

    summary = tracker.get_summary()
    op = summary["operational_metrics"]
    assert op["total_processed"] == 10
    assert op["total_amount"] == 500.0
    assert op["total_alerts"] == 3
    assert op["decision_distribution"]["REAL"] == 7
    assert op["decision_distribution"]["FRAUD"] == 3
    
    # Check latencies
    lat_stats = op["latency_stats_ms"]
    assert lat_stats["sample_size"] == 10
    assert lat_stats["p50"] > 0
    assert lat_stats["p95"] >= lat_stats["p50"]

    # Check oracle metrics
    oracle = summary["simulation_oracle_metrics"]
    assert oracle is not None
    assert oracle["total_evaluated"] == 10
    assert oracle["confusion_matrix"]["tp"] == 3
    assert oracle["confusion_matrix"]["tn"] == 7
    assert oracle["precision"] == 1.0
    assert oracle["recall"] == 1.0
