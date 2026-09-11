import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pandas as pd
import numpy as np
import joblib
from pathlib import Path
from backend.inference_pipeline import FraudPredictor

def test_inference_parity():
    print("Testing WP2 Inference Parity against Phase 3...")
    
    # 1. Load the frozen model from Phase 3 directly
    frozen_model = joblib.load('PHASE3_FINAL/final_model.joblib')
    
    # 2. Load the exact frozen TEST set (months 6-7) that the model was evaluated on
    test_processed = pd.read_parquet('data/processed/test.parquet')
    X_test_proc = test_processed.drop(columns=['fraud_bool', 'month'])
    
    # 3. Load the RAW Base.csv, filter to months 6-7 to get the exact matching raw data
    raw_df = pd.read_csv('data/raw/Base.csv')
    raw_test = raw_df[raw_df['month'].isin([6, 7])].reset_index(drop=True)
    
    assert len(raw_test) == len(X_test_proc), "Row count mismatch between raw and processed test sets!"
    
    # 4. Initialize our new backend predictor
    predictor = FraudPredictor()
    
    # We will sample 1,000 random rows for parity testing to speed it up
    sample_indices = np.random.choice(len(raw_test), size=1000, replace=False)
    
    max_diff = 0.0
    mismatches = 0
    
    print("Running 1,000 samples through pipeline...")
    for idx in sample_indices:
        # A. Predict via WP2 Backend (raw JSON -> preprocess -> predict)
        raw_dict = raw_test.iloc[idx].to_dict()
        pred_backend = predictor.predict(raw_dict)['fraud_probability']
        
        # B. Predict via Phase 3 Direct Model (pre-processed vector -> predict)
        # We must reorder the exact frozen schema just in case
        x_proc_vector = X_test_proc.iloc[idx:idx+1][predictor.preprocessor.expected_features]
        pred_phase3 = float(frozen_model.predict_proba(x_proc_vector)[0, 1])
        
        diff = abs(pred_backend - pred_phase3)
        if diff > max_diff:
            max_diff = diff
            
        # We consider a mismatch if probability differs by more than 1e-6
        if diff > 1e-6:
            mismatches += 1
            print(f"Mismatch at index {idx}: Backend={pred_backend:.6f}, Phase3={pred_phase3:.6f}")
            print("Raw Data:", raw_dict)
            print("Backend Features:", predictor.preprocessor.preprocess(raw_dict).iloc[0].to_dict())
            print("Phase3 Features:", x_proc_vector.iloc[0].to_dict())
            break
            
    print(f"Max Absolute Difference: {max_diff:.10f}")
    if mismatches == 0:
        print("[SUCCESS] INFERENCE PARITY ACHIEVED: WP2 Pipeline perfectly mirrors Phase 3 frozen logic.")
    else:
        print(f"[FAILED] Found {mismatches} mismatches.")

if __name__ == '__main__':
    test_inference_parity()
