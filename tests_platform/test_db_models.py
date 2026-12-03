"""
Unit Tests for SQLAlchemy Database Models and Persistence
"""
import pytest
from datetime import datetime, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fraud_platform.db.session import Base
from fraud_platform.db.models import (
    ReplaySession,
    TransactionEvent,
    FraudAlert,
    ReviewCase,
    ReviewHistory
)

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine)
    db = TestingSessionLocal()
    yield db
    db.close()
    Base.metadata.drop_all(bind=engine)

def test_create_replay_session(test_db):
    session = ReplaySession(
        session_id="SESS_TEST_01",
        dataset_name="test.csv",
        model_id="calibrated_model",
        status="RUNNING",
        rate=25.0,
        total_rows=1000
    )
    test_db.add(session)
    test_db.commit()

    queried = test_db.query(ReplaySession).filter_by(session_id="SESS_TEST_01").first()
    assert queried is not None
    assert queried.rate == 25.0
    assert queried.status == "RUNNING"
    d = queried.to_dict()
    assert d["session_id"] == "SESS_TEST_01"

def test_create_event_with_relationships(test_db):
    session = ReplaySession(
        session_id="SESS_TEST_02",
        dataset_name="test.csv",
        model_id="calibrated_model"
    )
    test_db.add(session)
    test_db.commit()

    event = TransactionEvent(
        event_id="EVT_001",
        session_id="SESS_TEST_02",
        sequence=1,
        source_txn_id="TXN_123",
        account_id="ACC_1",
        merchant_id="MER_1",
        amount=150.0,
        hour=14,
        country="US",
        category="electronics",
        simulation_timestamp=datetime.now(timezone.utc),
        ingestion_timestamp=datetime.now(timezone.utc),
        prediction_timestamp=datetime.now(timezone.utc),
        model_id="calibrated_model",
        score=0.88,
        score_semantics="calibrated_probability",
        is_calibrated=True,
        decision="FRAUD",
        risk_tier="very_high",
        ground_truth_label=1
    )
    test_db.add(event)
    test_db.commit()

    queried_event = test_db.query(TransactionEvent).filter_by(event_id="EVT_001").first()
    assert queried_event is not None
    assert queried_event.ground_truth_label == 1
    assert queried_event.session.session_id == "SESS_TEST_02"
