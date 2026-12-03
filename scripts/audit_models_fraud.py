import json
import os
import sys
import pickle
import hashlib
from pathlib import Path
import pandas as pd
import numpy as np
import xgboost as xgb
import sklearn

def get_file_hash(filepath: Path) -> str:
    hasher = hashlib.sha256()
    with open(filepath, 'rb') as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def audit():
    models_dir = Path("models_fraud")
    print(f"=== AUDIT OF MODELS_FRAUD ARTIFACTS ===")
    print(f"Python Version: {sys.version}")
    print(f"NumPy Version: {np.__version__}")
    print(f"Pandas Version: {pd.__version__}")
    print(f"Scikit-Learn Version: {sklearn.__version__}")
    print(f"XGBoost Version: {xgb.__version__}\n")

    files = list(models_dir.glob("*"))
    print(f"Found {len(files)} files in {models_dir}:")
    for f in sorted(files):
        print(f" - {f.name}: {f.stat().st_size:,} bytes | SHA256: {get_file_hash(f)[:16]}...")
    print()

    # 1. Feature columns
    feat_path = models_dir / "feature_columns.json"
    with open(feat_path, 'r') as f:
        features = json.load(f)
    print(f"[1] Feature Columns ({len(features)} features):")
    print(f"    {features}\n")

    # 2. Model Config
    cfg_path = models_dir / "model_config.json"
    with open(cfg_path, 'r') as f:
        config = json.load(f)
    print(f"[2] Model Config:")
    print(f"    {json.dumps(config, indent=2)}\n")

    # 3. Encoders
    cat_enc_path = models_dir / "category_encoder.pkl"
    with open(cat_enc_path, 'rb') as f:
        cat_encoder = pickle.load(f)
    print(f"[3A] Category Encoder:")
    print(f"    Type: {type(cat_encoder)}")
    print(f"    Attributes: {dir(cat_encoder)}")
    if hasattr(cat_encoder, 'classes_'):
        print(f"    Classes count: {len(cat_encoder.classes_)}")
        print(f"    Classes: {cat_encoder.classes_.tolist()}")

    country_enc_path = models_dir / "country_encoder.pkl"
    with open(country_enc_path, 'rb') as f:
        country_encoder = pickle.load(f)
    print(f"\n[3B] Country Encoder:")
    print(f"    Type: {type(country_encoder)}")
    if hasattr(country_encoder, 'classes_'):
        print(f"    Classes count: {len(country_encoder.classes_)}")
        print(f"    Classes: {country_encoder.classes_.tolist()}")
    print()

    # 4. Calibrated Model
    cal_path = models_dir / "calibrated_model.pkl"
    with open(cal_path, 'rb') as f:
        cal_model = pickle.load(f)
    print(f"[4] Calibrated Model:")
    print(f"    Type: {type(cal_model)}")
    print(f"    Class: {cal_model.__class__.__name__}")
    if hasattr(cal_model, 'estimator'):
        print(f"    Base Estimator: {cal_model.estimator}")
    elif hasattr(cal_model, 'base_estimator'):
        print(f"    Base Estimator (legacy): {cal_model.base_estimator}")
    if hasattr(cal_model, 'calibrated_classifiers_'):
        print(f"    Calibrated Classifiers count: {len(cal_model.calibrated_classifiers_)}")
        for i, clf in enumerate(cal_model.calibrated_classifiers_):
            print(f"      [{i}] estimator: {clf.estimator}, calibrator: {type(clf.calibrators[0])}")
    if hasattr(cal_model, 'feature_names_in_'):
        print(f"    feature_names_in_ ({len(cal_model.feature_names_in_)}): {cal_model.feature_names_in_.tolist()}")
    if hasattr(cal_model, 'n_features_in_'):
        print(f"    n_features_in_: {cal_model.n_features_in_}")
    print()

    # 5. XGBoost JSON Models
    xgb_base_path = models_dir / "xgboost_base_model.json"
    booster_base = xgb.Booster()
    booster_base.load_model(str(xgb_base_path))
    print(f"[5A] XGBoost Base Model (xgboost_base_model.json):")
    print(f"    Feature names ({len(booster_base.feature_names) if booster_base.feature_names else 0}): {booster_base.feature_names}")
    print(f"    Num boosted rounds / trees: {booster_base.num_boosted_rounds()}")
    
    xgb_path = models_dir / "xgboost_model.json"
    booster_main = xgb.Booster()
    booster_main.load_model(str(xgb_path))
    print(f"[5B] XGBoost Main Model (xgboost_model.json):")
    print(f"    Feature names ({len(booster_main.feature_names) if booster_main.feature_names else 0}): {booster_main.feature_names}")
    print(f"    Num boosted rounds / trees: {booster_main.num_boosted_rounds()}")

    # Compare the two JSON files
    with open(xgb_base_path, 'r') as f:
        base_json = json.load(f)
    with open(xgb_path, 'r') as f:
        main_json = json.load(f)
    print(f"    Comparison between xgboost_base_model.json and xgboost_model.json:")
    print(f"    base_json keys: {list(base_json.keys())}")
    print(f"    main_json keys: {list(main_json.keys())}")
    print(f"    Are JSON contents identical? {base_json == main_json}")
    if base_json != main_json:
        # Check differences
        for k in base_json:
            if k in main_json:
                if base_json[k] != main_json[k]:
                    print(f"    Difference in key '{k}'")
            else:
                print(f"    Key '{k}' only in base_json")
    print()

    # 6. CSV Inspection
    csv_file = models_dir / "test_synthetic_transactions (1).csv"
    print(f"[6] Dataset Inspection: {csv_file.name}")
    df = pd.read_csv(csv_file)
    print(f"    Dimensions: {df.shape[0]} rows, {df.shape[1]} columns")
    print(f"    Columns: {df.columns.tolist()}")
    print(f"    Duplicate txn_id count: {df['txn_id'].duplicated().sum() if 'txn_id' in df.columns else 'N/A'}")
    print(f"    Total duplicate rows: {df.duplicated().sum()}")
    print(f"\n    Missing Values per column:")
    nulls = df.isnull().sum()
    if nulls.sum() == 0:
        print("      No missing values found in any column.")
    else:
        for col, count in nulls[nulls > 0].items():
            print(f"      {col}: {count} ({count/len(df):.2%})")

    # Label & Prediction-related columns
    print(f"\n    Label & Historical Output Columns:")
    for col in ['label', 'fraud_score', 'risk_tier', 'predicted_label']:
        if col in df.columns:
            print(f"      {col} distribution:")
            print(f"        dtype: {df[col].dtype}")
            print(f"        unique: {df[col].nunique()}")
            if df[col].nunique() <= 10:
                print(f"        counts:\n{df[col].value_counts(dropna=False).to_dict()}")
            else:
                print(f"        min: {df[col].min()}, max: {df[col].max()}, mean: {df[col].mean():.4f}")
    
    # Check category & country coverage vs encoders
    if 'category' in df.columns and hasattr(cat_encoder, 'classes_'):
        csv_cats = set(df['category'].dropna().unique())
        enc_cats = set(cat_encoder.classes_)
        diff_cats = csv_cats - enc_cats
        print(f"\n    Category coverage:")
        print(f"      Unique categories in CSV ({len(csv_cats)}): {sorted(list(csv_cats))}")
        print(f"      In encoder ({len(enc_cats)}): {sorted(list(enc_cats))}")
        print(f"      Categories in CSV but NOT in encoder: {diff_cats}")

    if 'country' in df.columns and hasattr(country_encoder, 'classes_'):
        csv_countries = set(df['country'].dropna().unique())
        enc_countries = set(country_encoder.classes_)
        diff_countries = csv_countries - enc_countries
        print(f"\n    Country coverage:")
        print(f"      Unique countries in CSV ({len(csv_countries)}): {sorted(list(csv_countries))}")
        print(f"      In encoder ({len(enc_countries)}): {sorted(list(enc_countries))}")
        print(f"      Countries in CSV but NOT in encoder: {diff_countries}")

    # Check whether category_enc and country_enc already exist in CSV
    if 'category_enc' in df.columns and 'category' in df.columns:
        print(f"\n    Checking category vs category_enc in CSV:")
        sample_map = df[['category', 'category_enc']].drop_duplicates().head(5)
        print(f"      Sample pairs:\n{sample_map.to_string(index=False)}")

    # Graph-derived features
    graph_cols = ['acc_out_degree', 'mer_in_degree', 'shared_neighbors', 'pagerank_score', 
                  'community_id', 'neighborhood_fraud_ratio', 'flagged_in_fraud_ring']
    print(f"\n    Graph-derived features summary:")
    print(df[graph_cols].describe().T[['count', 'mean', 'std', 'min', 'max']].to_string())

    # Inference test with calibrated_model and xgboost_model
    print(f"\n[7] Testing Inference Pipeline on first 5 rows...")
    X_sample = df[features].copy()
    
    # 7A. Calibrated model
    try:
        cal_probs = cal_model.predict_proba(X_sample)[:, 1]
        print(f"    CalibratedModel predict_proba first 5: {cal_probs[:5]}")
    except Exception as e:
        print(f"    CalibratedModel predict_proba ERROR: {e}")

    # 7B. XGBoost models
    try:
        dmat = xgb.DMatrix(X_sample)
        xgb_base_preds = booster_base.predict(dmat)
        xgb_main_preds = booster_main.predict(dmat)
        print(f"    XGBoost Base Model preds first 5: {xgb_base_preds[:5]}")
        print(f"    XGBoost Main Model preds first 5: {xgb_main_preds[:5]}")
        print(f"    Max abs diff between Base and Main XGBoost preds: {np.max(np.abs(xgb_base_preds - xgb_main_preds))}")
        print(f"    Max abs diff between Calibrated and Main XGBoost preds: {np.max(np.abs(cal_probs - xgb_main_preds))}")
    except Exception as e:
        print(f"    XGBoost predict ERROR: {e}")

    # Check historical fraud_score vs our model preds
    if 'fraud_score' in df.columns:
        diff_cal_hist = np.max(np.abs(cal_probs[:5] - df['fraud_score'].values[:5]))
        print(f"    Max abs diff between Calibrated preds and CSV 'fraud_score' (first 5): {diff_cal_hist}")
        all_cal_probs = cal_model.predict_proba(df[features])[:, 1]
        all_diff = np.max(np.abs(all_cal_probs - df['fraud_score'].values))
        print(f"    Max abs diff across ALL {len(df)} rows between Calibrated preds and CSV 'fraud_score': {all_diff:.6e}")
        all_xgb_diff = np.max(np.abs(booster_main.predict(xgb.DMatrix(df[features])) - df['fraud_score'].values))
        print(f"    Max abs diff across ALL {len(df)} rows between XGBoost Main preds and CSV 'fraud_score': {all_xgb_diff:.6e}")

if __name__ == "__main__":
    audit()
