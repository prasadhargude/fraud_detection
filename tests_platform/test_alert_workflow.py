"""
Unit Tests for Fraud Alerts and Investigation Review State Machine
"""
import pytest
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fraud_platform.db.session import Base
from fraud_platform.db.models import ReplaySession, TransactionEvent, FraudAlert, ReviewCase
from fraud_platform.stream.alert_manager import AlertManager

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine)
    db = TestingSessionLocal()
    yield db
    db.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def alert_mgr():
    return AlertManager()

def create_sample_event(db, decision="FRAUD", score=0.85, risk_tier="very_high", event_id="EVT_ALERT_TEST"):
    session = ReplaySession(session_id="SESS_ALERT", dataset_name="test.csv", model_id="calibrated_model")
    db.add(session)
    db.commit()

    event = TransactionEvent(
        event_id=event_id,
        session_id="SESS_ALERT",
        sequence=1,
        source_txn_id="TXN_ALT_1",
        amount=500.0,
        hour=2,
        country="US",
        category="luxury",
        simulation_timestamp=datetime.now(timezone.utc),
        ingestion_timestamp=datetime.now(timezone.utc),
        prediction_timestamp=datetime.now(timezone.utc),
        model_id="calibrated_model",
        score=score,
        score_semantics="calibrated_probability",
        is_calibrated=True,
        decision=decision,
        risk_tier=risk_tier
    )
    db.add(event)
    db.commit()
    return event

def test_alert_generation_fraud(test_db, alert_mgr):
    event = create_sample_event(test_db, decision="FRAUD", score=0.85, risk_tier="very_high")
    alert = alert_mgr.evaluate_and_create_alert(test_db, event)
    test_db.commit()

    assert alert is not None
    assert alert.severity == "CRITICAL"
    assert alert.status == "PENDING_REVIEW"
    assert alert.event_id == event.event_id

    # Verify ReviewCase was linked
    case = test_db.query(ReviewCase).filter_by(alert_id=alert.alert_id).first()
    assert case is not None
    assert case.status == "PENDING_REVIEW"

def test_alert_generation_idempotency(test_db, alert_mgr):
    event = create_sample_event(test_db, event_id="EVT_IDEMPOTENT")
    alert1 = alert_mgr.evaluate_and_create_alert(test_db, event)
    test_db.commit()

    # Second call must return the existing alert without creating a duplicate
    alert2 = alert_mgr.evaluate_and_create_alert(test_db, event)
    assert alert1.alert_id == alert2.alert_id
    assert test_db.query(FraudAlert).filter_by(event_id=event.event_id).count() == 1

def test_review_state_transitions(test_db, alert_mgr):
    event = create_sample_event(test_db, event_id="EVT_STATE_TEST")
    alert = alert_mgr.evaluate_and_create_alert(test_db, event)
    test_db.commit()

    # Allowed: PENDING_REVIEW -> INVESTIGATING
    alert, case = alert_mgr.transition_case_status(
        test_db, alert.alert_id, "INVESTIGATING", actor="agent_smith", notes="Started deep dive"
    )
    assert alert.status == "INVESTIGATING"
    assert case.status == "INVESTIGATING"

    # Allowed: INVESTIGATING -> CONFIRMED_FRAUD
    alert, case = alert_mgr.transition_case_status(
        test_db, alert.alert_id, "CONFIRMED_FRAUD", actor="senior_auditor", notes="Identity theft confirmed"
    )
    assert alert.status == "CONFIRMED_FRAUD"

    # Allowed: CONFIRMED_FRAUD -> CLEARED (appeal)
    alert, case = alert_mgr.transition_case_status(
        test_db, alert.alert_id, "CLEARED", actor="appeals_board", notes="Cardholder verified charge"
    )
    assert alert.status == "CLEARED"

def test_forbidden_state_transitions(test_db, alert_mgr):
    event = create_sample_event(test_db, event_id="EVT_FORBIDDEN_TEST")
    alert = alert_mgr.evaluate_and_create_alert(test_db, event)
    test_db.commit()

    # Move to CONFIRMED_FRAUD
    alert, case = alert_mgr.transition_case_status(test_db, alert.alert_id, "CONFIRMED_FRAUD")

    # Forbidden: CONFIRMED_FRAUD cannot go directly back to PENDING_REVIEW
    with pytest.raises(ValueError) as exc:
        alert_mgr.transition_case_status(test_db, alert.alert_id, "PENDING_REVIEW")
    assert "Forbidden state transition" in str(exc.value)
