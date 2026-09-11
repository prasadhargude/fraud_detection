import sys
import json
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.metrics import (
    precision_recall_curve, auc, roc_auc_score, f1_score,
    matthews_corrcoef, confusion_matrix, precision_score, recall_score
)

ROOT = Path("c:/fraud_detection")
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
RES_DIR = ROOT / "research"

TARGET = "fraud_bool"
MONTH = "month"
SEED = 42

CAT_COLS = ["payment_type", "employment_status", "housing_status", "source", "device_os"]

def set_seed(seed=SEED):
    np.random.seed(seed)

def _is_test_locked():
    """Ensure that test data cannot be accessed before E15."""
    caller = sys.argv[0]
    # Only p3_12_evaluate_final.py is allowed to load test data
    if "p3_12_evaluate_final.py" not in caller:
        return True
    return False

def load_train():
    return pd.read_parquet(PROC_DIR / "train.parquet")

def load_validation():
    return pd.read_parquet(PROC_DIR / "validation.parquet")

def load_test_locked():
    if _is_test_locked():
        raise PermissionError("TEST SET IS LOCKED. It can only be accessed from p3_12_evaluate_final.py.")
    return pd.read_parquet(PROC_DIR / "test.parquet")

def load_catboost_data(split="train"):
    """
    Deterministically reconstructs CatBoost data by replacing ordinal encodings
    with raw categorical strings from Base.csv, while preserving Phase 2 
    sentinel missingness logic and numeric imputations.
    """
    if split == "test" and _is_test_locked():
        raise PermissionError("TEST SET IS LOCKED. It can only be accessed from p3_12_evaluate_final.py.")

    processed = pd.read_parquet(PROC_DIR / f"{split}.parquet")
    raw = pd.read_csv(RAW_DIR / "Base.csv")
    
    # Filter raw to the exact same month split
    if split == "train":
        raw = raw[raw[MONTH].isin([0, 1, 2, 3])]
    elif split == "validation":
        raw = raw[raw[MONTH].isin([4, 5])]
    elif split == "test":
        raw = raw[raw[MONTH].isin([6, 7])]
        
    # Hard assertions for deterministic row alignment
    assert len(raw) == len(processed), f"Row count mismatch for {split}"
    assert (raw[TARGET].values == processed[TARGET].values).all(), f"Target mismatch for {split}"
    assert (raw[MONTH].values == processed[MONTH].values).all(), f"Month mismatch for {split}"
    
    # Additional check: verify an arbitrary numeric column matches exactly
    assert (raw["customer_age"].values == processed["customer_age"].values).all(), f"Numeric feature mismatch for {split}"

    cb_df = processed.copy()
    
    # Replace ordinal encodings with raw strings
    for col in CAT_COLS:
        cb_df[col] = raw[col].values
        cb_df = cb_df.drop(columns=[f"{col}_enc"])
        
    return cb_df

def preflight_check():
    """Validates the Phase 2 data pipeline before running E0-E5."""
    print("Running Phase 3 Preflight Check...")
    
    train = load_train()
    val = load_validation()
    
    assert train.shape[1] == 34, f"Expected 34 columns in train, got {train.shape[1]}"
    assert val.shape[1] == 34, f"Expected 34 columns in validation, got {val.shape[1]}"
    
    assert TARGET in train.columns, "Missing target column"
    assert MONTH in train.columns, "Missing month column"
    
    assert set(train[MONTH].unique()).issubset({0, 1, 2, 3}), "Train contains invalid months"
    assert set(val[MONTH].unique()).issubset({4, 5}), "Validation contains invalid months"
    
    features = [c for c in train.columns if c not in [TARGET, MONTH]]
    assert len(features) == 32, f"Expected 32 features, got {len(features)}"
    
    # Test loading catboost
    cb_train = load_catboost_data("train")
    cb_val = load_catboost_data("validation")
    assert cb_train.shape[1] == 34
    
    print("[PASS] All Preflight Checks Passed!")

def calculate_tpr_at_fpr(y_true, y_probs, target_fpr=0.05):
    """Finds the threshold and TPR where FPR is approximately target_fpr."""
    from sklearn.metrics import roc_curve
    fprs, tprs, thresholds = roc_curve(y_true, y_probs)
    
    # Find index where FPR is closest to target_fpr from below
    idx = np.where(fprs <= target_fpr)[0][-1]
    
    return float(tprs[idx]), float(fprs[idx]), float(thresholds[idx])

def evaluate_predictions(y_true, y_probs, threshold=None):
    """
    Evaluates binary classification predictions. 
    If threshold is None, computes AUPRC and ROC-AUC only (threshold-independent).
    If threshold is provided, computes F1, MCC, Precision, Recall, Specificity.
    """
    res = {}
    
    # Threshold-independent metrics
    precision_c, recall_c, _ = precision_recall_curve(y_true, y_probs)
    res["auprc"] = float(auc(recall_c, precision_c))
    res["roc_auc"] = float(roc_auc_score(y_true, y_probs))
    
    tpr_at_5, fpr_at_5, thr_at_5 = calculate_tpr_at_fpr(y_true, y_probs, 0.05)
    res["tpr_at_5fpr"] = tpr_at_5
    res["fpr_at_5fpr_actual"] = fpr_at_5
    res["threshold_at_5fpr"] = thr_at_5
    
    if threshold is not None:
        y_pred = (y_probs >= threshold).astype(int)
        res["threshold_used"] = threshold
        res["f1"] = float(f1_score(y_true, y_pred))
        res["mcc"] = float(matthews_corrcoef(y_true, y_pred))
        res["precision"] = float(precision_score(y_true, y_pred, zero_division=0))
        res["recall"] = float(recall_score(y_true, y_pred))
        
        cm = confusion_matrix(y_true, y_pred)
        if cm.shape == (2, 2):
            tn, fp, fn, tp = cm.ravel()
            res["specificity"] = float(tn / (tn + fp))
        else:
            res["specificity"] = 0.0
            
    return res

def save_results(file_name, results_dict):
    """Appends experiment result dict to CSV."""
    import os
    path = RES_DIR / file_name
    df_new = pd.DataFrame([results_dict])
    
    if os.path.exists(path):
        df_existing = pd.read_csv(path)
        df_combined = pd.concat([df_existing, df_new], ignore_index=True)
    else:
        df_combined = df_new
        
    df_combined.to_csv(path, index=False)
