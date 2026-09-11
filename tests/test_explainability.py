import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pandas as pd
from backend.preprocessing import FraudPreprocessor
from backend.explainability import FraudExplainer

def test_explainability():
    # Load sample raw row
    raw_df = pd.read_csv('data/raw/Base.csv', nrows=1)
    raw_dict = raw_df.iloc[0].to_dict()
    
    # Preprocess
    preprocessor = FraudPreprocessor()
    x_proc = preprocessor.preprocess(raw_dict)
    
    # Explain
    explainer = FraudExplainer()
    explanations = explainer.explain(x_proc, top_n=3)
    
    assert len(explanations) == 3
    for exp in explanations:
        assert 'feature' in exp
        assert 'direction' in exp
        assert exp['direction'] in ['higher', 'lower']
        assert "contributed toward a" in exp['description']
        print(exp['description'])
        
    print("[SUCCESS] Explainability test passed.")

if __name__ == '__main__':
    test_explainability()
