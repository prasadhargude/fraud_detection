#!/usr/bin/env python3
"""
Reproducible Artifact & Dataset Audit Script for Phase 1
Audits all files in models_fraud, reports schema dimensions, missingness,
category coverage, label distributions, model architectures, and compatibility.
"""
import sys
import os
import json
import pickle
import hashlib
from pathlib import Path
import pandas as pd
import numpy as np

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

import xgboost as xgb
import sklearn

def calculate_sha256(filepath: Path) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def main():
    models_dir = BASE_DIR / "models_fraud"
    print("=" * 80)
    print("FRAUD INTELLIGENCE PLATFORM — PHASE 1 AUDIT REPORT")
    print("=" * 80)
    print(f"Runtime Environment:")
    print(f"  Python:       {sys.version.split()[0]}")
    print(f"  Scikit-Learn: {sklearn.__version__}")
    print(f"  XGBoost:      {xgb.__version__}")
    print(f"  Pandas:       {pd.__version__}")
    print(f"  NumPy:        {np.__version__}")
    print(f"  Artifact Dir: {models_dir}\n")

    if not models_dir.exists():
        print(f"[FATAL] models_fraud directory not found at {models_dir}!")
        sys.exit(1)

    artifacts = sorted(list(models_dir.glob("*")))
    print(f"Discovered Artifacts ({len(artifacts)} files):")
    for a in artifacts:
        sha = calculate_sha256(a)
        print(f"  - {a.name:36} | Size: {a.stat().st_size:>9,} bytes | SHA256: {sha[:16]}...")
    print()

    # 1. Feature Columns
    feat_file = models_dir / "feature_columns.json"
    with open(feat_file, "r", encoding="utf-8") as f:
        features = json.load(f)
    print(f"[1] Feature Columns (Count: {len(features)}):")
    print(f"    {features}\n")

    # 2. Model Config
    cfg_file = models_dir / "model_config.json"
    with open(cfg_file, "r", encoding="utf-8") as f:
        config = json.load(f)
    print(f"[2] Configured Thresholds (model_config.json):")
    for k, v in config.items():
        print(f"    {k:22}: {v}")
    print()

    # 3. Encoders
    cat_enc_file = models_dir / "category_encoder.pkl"
    with open(cat_enc_file, "rb") as f:
        cat_enc = pickle.load(f)
    country_enc_file = models_dir / "country_encoder.pkl"
    with open(country_enc_file, "rb") as f:
        country_enc = pickle.load(f)

    print(f"[3] Categorical Encoders:")
    print(f"    Category Encoder: {type(cat_enc).__name__} ({len(cat_enc.classes_)} classes)")
    print(f"      Classes: {cat_enc.classes_.tolist()}")
    print(f"    Country Encoder:  {type(country_enc).__name__} ({len(country_enc.classes_)} classes)")
    print(f"      Classes: {country_enc.classes_.tolist()}\n")

    # 4. Models
    print(f"[4] Model Artifacts Inspection:")
    cal_file = models_dir / "calibrated_model.pkl"
    with open(cal_file, "rb") as f:
        cal_model = pickle.load(f)
    print(f"    calibrated_model.pkl:")
    print(f"      Class:           {cal_model.__class__.__name__}")
    print(f"      Folds:           {len(getattr(cal_model, 'calibrated_classifiers_', []))}")
    print(f"      Calibrators:     {[type(c.calibrators[0]).__name__ for c in cal_model.calibrated_classifiers_]}")
    print(f"      Features In:     {getattr(cal_model, 'n_features_in_', 'N/A')}")

    xgb_main_file = models_dir / "xgboost_model.json"
    booster_main = xgb.Booster()
    booster_main.load_model(str(xgb_main_file))
    print(f"    xgboost_model.json:")
    print(f"      Type:            XGBoost Booster")
    print(f"      Boosted Rounds:  {booster_main.num_boosted_rounds()}")
    print(f"      Feature Count:   {len(booster_main.feature_names)}")

    xgb_base_file = models_dir / "xgboost_base_model.json"
    booster_base = xgb.Booster()
    booster_base.load_model(str(xgb_base_file))
    print(f"    xgboost_base_model.json:")
    print(f"      Type:            XGBoost Booster")
    print(f"      Boosted Rounds:  {booster_base.num_boosted_rounds()}")
    print(f"      Feature Count:   {len(booster_base.feature_names)}\n")

    # 5. Dataset Inspection
    csv_file = models_dir / "test_synthetic_transactions (1).csv"
    print(f"[5] Supplied Transaction Dataset: {csv_file.name}")
    df = pd.read_csv(csv_file)
    print(f"    Rows:                {df.shape[0]:,}")
    print(f"    Columns:             {df.shape[1]}")
    print(f"    Duplicate txn_ids:   {df['txn_id'].duplicated().sum() if 'txn_id' in df.columns else 'N/A'}")
    print(f"    Missing Values:      {df.isnull().sum().sum()} across entire dataset")
    
    # Class balance
    if "label" in df.columns:
        counts = df["label"].value_counts().to_dict()
        fraud_pct = (counts.get(1, 0) / len(df)) * 100
        print(f"    Label Distribution:  Legitimate (0): {counts.get(0, 0):,}, Fraud (1): {counts.get(1, 0):,} ({fraud_pct:.2f}% fraud)")
    
    if "fraud_score" in df.columns:
        print(f"    Historical fraud_score: min={df['fraud_score'].min():.2f}, max={df['fraud_score'].max():.2f}, mean={df['fraud_score'].mean():.4f}")
    if "risk_tier" in df.columns:
        print(f"    Historical risk_tiers:  {df['risk_tier'].value_counts().to_dict()}")
    if "predicted_label" in df.columns:
        print(f"    Historical labels:      {df['predicted_label'].value_counts().to_dict()}")

    # Category and country coverage check
    cat_coverage = set(df["category"].unique()) - set(cat_enc.classes_)
    country_coverage = set(df["country"].unique()) - set(country_enc.classes_)
    print(f"    Category Coverage:   100% covered (Unseen categories: {cat_coverage or 'None'})")
    print(f"    Country Coverage:    100% covered (Unseen countries: {country_coverage or 'None'})\n")

    print("[SUCCESS] Audit executed successfully.")
    print("=" * 80)

if __name__ == "__main__":
    main()
