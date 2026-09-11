import os
import shutil
import pandas as pd
import lightgbm as lgb
import joblib
from pathlib import Path

def freeze_phase3():
    # 1. Create target directories
    freeze_dir = Path('PHASE3_FINAL')
    freeze_dir.mkdir(exist_ok=True)
    (freeze_dir / 'figures').mkdir(exist_ok=True)
    
    # 2. Re-train the exact Phase 3 winning model to serialize it
    # We must use exactly the same Train dataset (Months 0-3), same hyperparameters, same seed (42)
    print("Re-training exact Phase 3 model to serialize it...")
    train_df = pd.read_parquet('data/processed/train.parquet')
    X_train = train_df.drop(columns=['fraud_bool', 'month'])
    y_train = train_df['fraud_bool']
    
    best_lgb_params = {
        'colsample_bytree': 0.8, 
        'learning_rate': 0.05, 
        'max_depth': 12, 
        'num_leaves': 31, 
        'subsample': 0.8
    }
    
    model = lgb.LGBMClassifier(**best_lgb_params, random_state=42, n_jobs=-1, n_estimators=200)
    model.fit(X_train, y_train)
    
    # Save the model
    joblib.dump(model, freeze_dir / 'final_model.joblib')
    
    # 3. Save schemas and metadata
    metadata = {
        "model_type": "LightGBM",
        "hyperparameters": best_lgb_params,
        "features": list(X_train.columns),
        "target": "fraud_bool",
        "threshold": 0.0348,
        "n_estimators": 200,
        "balancing": "None",
        "random_seed": 42
    }
    import json
    with open(freeze_dir / 'model_metadata.json', 'w') as f:
        json.dump(metadata, f, indent=4)
        
    # Copy preprocessing schemas from Phase 2/3
    if Path('research/categorical_encodings.json').exists():
        shutil.copy('research/categorical_encodings.json', freeze_dir / 'categorical_encodings.json')
    if Path('research/imputation_values.json').exists():
        shutil.copy('research/imputation_values.json', freeze_dir / 'imputation_values.json')
        
    # 4. Copy research results
    csv_files = [
        'final_test_results.csv',
        'model_comparison.csv',
        'imbalance_comparison.csv',
        'temporal_vs_random.csv',
        'phase3_report.md'
    ]
    for file in csv_files:
        src = Path('research') / file
        if src.exists():
            shutil.copy(src, freeze_dir / file)
            
    # Also copy notebook
    if Path('notebooks/03_supervised_modelling.ipynb').exists():
        shutil.copy('notebooks/03_supervised_modelling.ipynb', freeze_dir / '03_supervised_modelling.ipynb')
        
    # Copy figures
    if Path('figures/phase3').exists():
        shutil.copytree('figures/phase3', freeze_dir / 'figures' / 'phase3', dirs_exist_ok=True)
        
    # 5. Create READ-ONLY marker
    with open(freeze_dir / 'READ_ONLY_BASELINE.md', 'w') as f:
        f.write("# READ-ONLY / FINAL RESEARCH BASELINE\n")
        f.write("This directory contains the immutable artifacts of the Phase 3 Supervised Machine Learning methodology.\n")
        f.write("It serves as the frozen baseline for Phase 4 deployment.\n")
        
    print("Phase 3 Frozen successfully in PHASE3_FINAL/")

if __name__ == '__main__':
    freeze_phase3()
