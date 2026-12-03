"""
Unit Tests for ReplayEngine Lifecycle, Dynamic Controls, and Data Integrity
"""
import pytest
import asyncio
from pathlib import Path
from fraud_platform.stream.replay_engine import ReplayEngine
from fraud_platform.db.session import SessionLocal
from fraud_platform.db.models import TransactionEvent, ReplaySession

@pytest.fixture
def engine():
    eng = ReplayEngine()
    yield eng

@pytest.mark.asyncio
async def test_replay_step_execution(engine):
    # Process a single transaction step
    event = await engine.step()
    assert event is not None
    assert "event_id" in event
    assert "score" in event
    assert "decision" in event
    assert 0.0 <= event["score"] <= 1.0

@pytest.mark.asyncio
async def test_replay_dynamic_speed_and_limit(engine):
    # Test setting speed
    status = await engine.set_speed(45.0)
    assert status["rate_events_per_sec"] == 45.0
    assert engine.rate == 45.0

    # Test setting limit
    status = await engine.set_limit(50)
    assert status["total_rows"] == 50
    assert engine.max_events == 50

    # Test removing limit
    status = await engine.set_limit(None)
    assert engine.max_events is None

@pytest.mark.asyncio
async def test_replay_pause_and_resume_lifecycle(engine):
    # Start with max 3 events at fast rate
    await engine.start(rate=50.0, max_events=10)
    assert engine.status == "RUNNING"

    # Pause
    await engine.pause()
    assert engine.status == "PAUSED"

    # Resume
    await engine.resume()
    assert engine.status == "RUNNING"

    # Stop
    await engine.stop()
    assert engine.status == "STOPPED"

@pytest.mark.asyncio
async def test_reset_does_not_delete_database(engine):
    # Run a few steps to ensure records exist
    await engine.step()
    await engine.step()

    db = SessionLocal()
    initial_count = db.query(TransactionEvent).count()
    assert initial_count > 0
    db.close()

    # Call reset
    await engine.reset()
    assert engine._current_index == 0
    assert engine.active_session_id is None

    # Check that database records remain completely intact!
    db = SessionLocal()
    after_count = db.query(TransactionEvent).count()
    assert after_count == initial_count, "Reset must NEVER delete historical database records!"
    db.close()

@pytest.mark.asyncio
async def test_ground_truth_label_isolation(engine):
    # Step a row
    event_data = await engine.step()
    event_id = event_data["event_id"]

    db = SessionLocal()
    event_record = db.query(TransactionEvent).filter_by(event_id=event_id).first()
    assert event_record is not None
    # ground_truth_label is preserved in database for offline audit
    # But event_data sent over WebSocket and to model did NOT include ground_truth_label as an input feature
    raw_meta = event_record.to_dict()
    assert "label" not in raw_meta["metadata"]
    db.close()
