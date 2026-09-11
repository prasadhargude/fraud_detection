import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.risk_scorer import RiskScorer

def test_risk_scorer():
    scorer = RiskScorer(threshold=0.0348)
    
    # 1. Test Low Risk Boundary
    res = scorer.score(0.0099)
    assert res['risk_band'] == 'LOW'
    assert res['decision'] == 'APPROVE'
    
    # 2. Test Moderate Risk Boundary
    res = scorer.score(0.01)
    assert res['risk_band'] == 'MODERATE'
    assert res['decision'] == 'REVIEW'
    
    # 3. Test High Risk / Flag Boundary
    res = scorer.score(0.0347)
    assert res['risk_band'] == 'MODERATE'
    assert res['decision'] == 'REVIEW'
    
    res = scorer.score(0.0348)
    assert res['risk_band'] == 'HIGH'
    assert res['decision'] == 'FLAG'
    
    res = scorer.score(0.99)
    assert res['risk_band'] == 'HIGH'
    assert res['decision'] == 'FLAG'
    
    print("[SUCCESS] All risk scorer boundary tests passed.")

if __name__ == '__main__':
    test_risk_scorer()
