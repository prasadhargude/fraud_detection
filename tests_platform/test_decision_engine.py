"""
Tests for DecisionEngine and Threshold Behavior
"""
import pytest
from fraud_platform.decision.risk_engine import DecisionEngine

@pytest.fixture
def engine():
    return DecisionEngine(
        fraud_threshold=0.6,
        real_threshold=0.4,
        uncertainty_threshold=0.5,
        alpha=0.6
    )

def test_decision_boundaries(engine):
    # REAL boundary (<= 0.40)
    decision, _ = engine.classify_score(0.10)
    assert decision == "REAL"
    decision, _ = engine.classify_score(0.40)
    assert decision == "REAL"

    # UNCERTAIN boundary (0.40 < score < 0.60)
    decision, _ = engine.classify_score(0.4001)
    assert decision == "UNCERTAIN"
    decision, _ = engine.classify_score(0.50)
    assert decision == "UNCERTAIN"
    decision, _ = engine.classify_score(0.5999)
    assert decision == "UNCERTAIN"

    # FRAUD boundary (>= 0.60)
    decision, _ = engine.classify_score(0.60)
    assert decision == "FRAUD"
    decision, _ = engine.classify_score(0.95)
    assert decision == "FRAUD"

def test_risk_tiers(engine):
    assert engine.classify_score(0.15)[1] == "very_low"
    assert engine.classify_score(0.20)[1] == "very_low"
    assert engine.classify_score(0.35)[1] == "low"
    assert engine.classify_score(0.40)[1] == "low"
    assert engine.classify_score(0.45)[1] == "medium"
    assert engine.classify_score(0.60)[1] == "medium"
    assert engine.classify_score(0.75)[1] == "high"
    assert engine.classify_score(0.80)[1] == "high"
    assert engine.classify_score(0.85)[1] == "very_high"

def test_invalid_threshold_ordering():
    with pytest.raises(ValueError):
        # real > fraud
        DecisionEngine(fraud_threshold=0.3, real_threshold=0.7)
