import nbformat as nbf
from pathlib import Path

def create_notebook():
    nb = nbf.v4.new_notebook()
    cells = []
    
    # ---------------------------------------------------------
    # Introduction
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("""# Phase 3: Supervised Machine Learning
    
This notebook executes the 16 controlled experiments (E0–E15) for the Bank Account Fraud detection project.
It follows the exact 22-section structure requested, evaluating models under severe class imbalance and temporal distribution drift."""))

    # ---------------------------------------------------------
    # Section 1 — Experiment configuration
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 1 — Experiment configuration"))
    cells.append(nbf.v4.new_code_cell("""import sys
import os
from pathlib import Path
import json
import time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Sklearn
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    precision_recall_curve, auc, roc_auc_score, f1_score,
    matthews_corrcoef, confusion_matrix, precision_score, recall_score, roc_curve
)

# Boosters
import xgboost as xgb
import lightgbm as lgb
from catboost import CatBoostClassifier

# Imblearn
from imblearn.over_sampling import SMOTENC
from imblearn.pipeline import Pipeline as ImbPipeline

# Paths & Config
ROOT = Path("c:/fraud_detection")
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
RES_DIR = ROOT / "research"
FIG_DIR = ROOT / "figures" / "phase3"
FIG_DIR.mkdir(parents=True, exist_ok=True)

TARGET = "fraud_bool"
MONTH = "month"
SEED = 42

def set_seed(seed=SEED):
    np.random.seed(seed)
    # Set other seeds if needed

set_seed()"""))

    # ---------------------------------------------------------
    # Section 2 — Load frozen data
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 2 — Load frozen data"))
    cells.append(nbf.v4.new_code_cell("""print("Loading frozen Phase 2 Parquet files...")
train_df = pd.read_parquet(PROC_DIR / "train.parquet")
val_df = pd.read_parquet(PROC_DIR / "validation.parquet")

# TEST SET LOCK: Do not load test data here.

print(f"Train (months 0-3): {len(train_df):,} rows | Fraud: {train_df[TARGET].sum():,} ({train_df[TARGET].mean()*100:.2f}%)")
print(f"Val (months 4-5): {len(val_df):,} rows | Fraud: {val_df[TARGET].sum():,} ({val_df[TARGET].mean()*100:.2f}%)")
"""))

    # ---------------------------------------------------------
    # Section 3 — Data verification
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 3 — Data verification"))
    cells.append(nbf.v4.new_code_cell("""print("Running Phase 3 Preflight Check...")

# 1. Basic shape & columns
assert train_df.shape[1] == 34, f"Expected 34 columns in train, got {train_df.shape[1]}"
assert val_df.shape[1] == 34, f"Expected 34 columns in val, got {val_df.shape[1]}"
assert TARGET in train_df.columns, "Missing target column"
assert MONTH in train_df.columns, "Missing month column"

# 2. Temporal splits
assert set(train_df[MONTH].unique()).issubset({0, 1, 2, 3}), "Train contains invalid months"
assert set(val_df[MONTH].unique()).issubset({4, 5}), "Validation contains invalid months"

# 3. Features
features = [c for c in train_df.columns if c not in [TARGET, MONTH]]
assert len(features) == 32, f"Expected 32 features, got {len(features)}"

# 4. CatBoost deterministic alignment check
raw_train = pd.read_csv(RAW_DIR / "Base.csv")
raw_train = raw_train[raw_train[MONTH].isin([0, 1, 2, 3])]
assert len(raw_train) == len(train_df), "CatBoost Row count mismatch"
assert (raw_train[TARGET].values == train_df[TARGET].values).all(), "CatBoost Target mismatch"
assert (raw_train[MONTH].values == train_df[MONTH].values).all(), "CatBoost Month mismatch"

CAT_COLS = ["payment_type", "employment_status", "housing_status", "source", "device_os"]
cb_train = train_df.copy()
for col in CAT_COLS:
    cb_train[col] = raw_train[col].values
    cb_train = cb_train.drop(columns=[f"{col}_enc"])

print("[PASS] All Preflight Checks Passed! Data is clean and verified.")"""))

    # ---------------------------------------------------------
    # Utilities: Metrics & CSV logging
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Shared Utilities"))
    cells.append(nbf.v4.new_code_cell("""def calculate_tpr_at_fpr(y_true, y_probs, target_fpr=0.05):
    fprs, tprs, thresholds = roc_curve(y_true, y_probs)
    idx = np.where(fprs <= target_fpr)[0][-1]
    return float(tprs[idx]), float(fprs[idx]), float(thresholds[idx])

def evaluate_predictions(y_true, y_probs, threshold=None):
    res = {}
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
    path = RES_DIR / file_name
    df_new = pd.DataFrame([results_dict])
    if os.path.exists(path):
        df_existing = pd.read_csv(path)
        df_combined = pd.concat([df_existing, df_new], ignore_index=True)
    else:
        df_combined = df_new
    df_combined.to_csv(path, index=False)
"""))

    # ---------------------------------------------------------
    # Section 4 — Baseline (E0)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 4 — Baseline (E0)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E0: Dummy Baselines...")

X_train = train_df.drop(columns=[TARGET, MONTH])
y_train = train_df[TARGET]
X_val = val_df.drop(columns=[TARGET, MONTH])
y_val = val_df[TARGET]

baselines = [
    {"name": "Dummy-Majority", "strategy": "most_frequent"},
    {"name": "Dummy-Random", "strategy": "stratified"}
]

for b in baselines:
    print(f"Training {b['name']}...")
    model = DummyClassifier(strategy=b["strategy"], random_state=SEED)
    
    t0 = time.time()
    model.fit(X_train, y_train)
    train_time = time.time() - t0
    
    t1 = time.time()
    if b["strategy"] == "most_frequent":
        y_probs = np.zeros(len(X_val))
    else:
        y_probs = model.predict_proba(X_val)[:, 1]
    infer_time = time.time() - t1
    
    metrics = evaluate_predictions(y_val, y_probs, threshold=0.5)
    
    res = {
        "experiment_id": "E0",
        "model": b["name"],
        "feature_set": "Full",
        "balancing_strategy": "None",
        "split_strategy": "Temporal",
        "random_seed": SEED,
        "hyperparameters": str({"strategy": b["strategy"]}),
        "n_train": len(X_train),
        "n_validation": len(X_val),
        "fraud_train": int(y_train.sum()),
        "fraud_validation": int(y_val.sum()),
        "training_time": round(train_time, 4),
        "inference_time": round(infer_time, 4)
    }
    res.update(metrics)
    save_results("baseline_results.csv", res)
    save_results("model_comparison.csv", res)
    print(f"  AUPRC: {res['auprc']:.4f} | ROC-AUC: {res['roc_auc']:.4f}")
"""))

    # ---------------------------------------------------------
    # Section 5 — Model preprocessing
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 5 — Model preprocessing"))
    cells.append(nbf.v4.new_code_cell("""print("Setting up model-specific preprocessing pipelines...")

encoded_cat_cols = [c + "_enc" for c in CAT_COLS]
num_cols = [c for c in X_train.columns if c not in encoded_cat_cols]

# Linear models (LR) need One-Hot Encoding and Scaling
lr_preprocessor = ColumnTransformer(
    transformers=[
        ("num", StandardScaler(), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore"), encoded_cat_cols)
    ]
)

# Trees (RF, XGB, LGBM) can use the ordinal features directly
# CatBoost will use the dynamically reconstructed categorical strings
"""))

    # ---------------------------------------------------------
    # Section 6 — Baseline model training (E1-E5)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 6 — Baseline model training (E1-E5)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E1-E5: Train Main Supervised Models...")
val_probs = {}

def train_and_evaluate(model, X_tr, y_tr, X_v, y_v, exp_id, model_name, hyperparameters=None):
    print(f"\\nTraining {model_name}...")
    t0 = time.time()
    model.fit(X_tr, y_tr)
    train_time = time.time() - t0
    
    t1 = time.time()
    y_probs = model.predict_proba(X_v)[:, 1]
    infer_time = time.time() - t1
    
    metrics = evaluate_predictions(y_v, y_probs, threshold=0.5)
    
    res = {
        "experiment_id": exp_id,
        "model": model_name,
        "feature_set": "Full",
        "balancing_strategy": "None",
        "split_strategy": "Temporal",
        "random_seed": SEED,
        "hyperparameters": str(hyperparameters) if hyperparameters else "",
        "n_train": len(X_tr),
        "n_validation": len(X_v),
        "fraud_train": int(y_tr.sum()),
        "fraud_validation": int(y_v.sum()),
        "training_time": round(train_time, 4),
        "inference_time": round(infer_time, 4)
    }
    res.update(metrics)
    print(f"  {model_name} - AUPRC: {res['auprc']:.4f} | ROC-AUC: {res['roc_auc']:.4f} | TPR@5%FPR: {res['tpr_at_5fpr']:.4f}")
    save_results("model_comparison.csv", res)
    return y_probs

# ---------------------------------------------------------
# E1: Logistic Regression
# ---------------------------------------------------------
lr_params = {"max_iter": 1000, "random_state": SEED, "n_jobs": -1}
lr_pipeline = Pipeline([
    ("preprocessor", lr_preprocessor),
    ("classifier", LogisticRegression(**lr_params))
])
val_probs["Logistic Regression"] = train_and_evaluate(lr_pipeline, X_train, y_train, X_val, y_val, "E1", "Logistic Regression", lr_params)

# ---------------------------------------------------------
# E2: Random Forest
# ---------------------------------------------------------
rf_params = {"n_estimators": 100, "max_depth": 15, "min_samples_leaf": 10, "random_state": SEED, "n_jobs": -1}
rf_model = RandomForestClassifier(**rf_params)
val_probs["Random Forest"] = train_and_evaluate(rf_model, X_train, y_train, X_val, y_val, "E2", "Random Forest", rf_params)

# ---------------------------------------------------------
# E3: XGBoost
# ---------------------------------------------------------
xgb_params = {"n_estimators": 200, "max_depth": 6, "learning_rate": 0.1, "random_state": SEED, "n_jobs": -1, "eval_metric": "aucpr"}
xgb_model = xgb.XGBClassifier(**xgb_params)
val_probs["XGBoost"] = train_and_evaluate(xgb_model, X_train, y_train, X_val, y_val, "E3", "XGBoost", xgb_params)

# ---------------------------------------------------------
# E4: LightGBM
# ---------------------------------------------------------
lgb_params = {"n_estimators": 200, "max_depth": 6, "learning_rate": 0.1, "random_state": SEED, "n_jobs": -1}
lgb_model = lgb.LGBMClassifier(**lgb_params)
val_probs["LightGBM"] = train_and_evaluate(lgb_model, X_train, y_train, X_val, y_val, "E4", "LightGBM", lgb_params)

# ---------------------------------------------------------
# E5: CatBoost
# ---------------------------------------------------------
X_train_cb = cb_train.drop(columns=[TARGET, MONTH])
y_train_cb = cb_train[TARGET]

cb_val = val_df.copy()
raw_val = pd.read_csv(RAW_DIR / "Base.csv")
raw_val = raw_val[raw_val[MONTH].isin([4, 5])]
for col in CAT_COLS:
    cb_val[col] = raw_val[col].values
    cb_val = cb_val.drop(columns=[f"{col}_enc"])

X_val_cb = cb_val.drop(columns=[TARGET, MONTH])
y_val_cb = cb_val[TARGET]

cb_params = {"iterations": 300, "depth": 6, "learning_rate": 0.1, "random_seed": SEED, "thread_count": -1, "verbose": 0}
cb_model = CatBoostClassifier(cat_features=CAT_COLS, **cb_params)
val_probs["CatBoost"] = train_and_evaluate(cb_model, X_train_cb, y_train_cb, X_val_cb, y_val_cb, "E5", "CatBoost", cb_params)

# Save probabilities for later plotting
np.savez(RES_DIR / "val_probabilities_E1_E5.npz", **val_probs, y_val=y_val.values)
print("\\nSaved validation probabilities for PR/ROC curves.")
"""))

    # ---------------------------------------------------------
    # Sections 7, 8, 9 — Evaluation, PR, ROC Curves
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Sections 7-9 — Evaluation, PR Curves, ROC Curves"))
    cells.append(nbf.v4.new_code_cell("""data = np.load(RES_DIR / "val_probabilities_E1_E5.npz")
y_val_true = data["y_val"]
models = [k for k in data.files if k != "y_val"]

plt.figure(figsize=(10, 8))
for model in models:
    y_probs = data[model]
    precision, recall, _ = precision_recall_curve(y_val_true, y_probs)
    pr_auc = auc(recall, precision)
    plt.plot(recall, precision, lw=2, label=f"{model} (AUPRC = {pr_auc:.4f})")

prevalence = y_val_true.mean()
plt.plot([0, 1], [prevalence, prevalence], 'k--', lw=2, label=f'Random Baseline (AUPRC = {prevalence:.4f})')

plt.xlabel('Recall (True Positive Rate)', fontsize=12)
plt.ylabel('Precision', fontsize=12)
plt.title('Precision-Recall Curves (Validation Set, Months 4-5)', fontsize=14)
plt.legend(loc='upper right')
plt.grid(True, alpha=0.3)
plt.savefig(FIG_DIR / "pr_curves.png", dpi=300, bbox_inches='tight')
plt.show()

plt.figure(figsize=(10, 8))
for model in models:
    y_probs = data[model]
    fpr, tpr, _ = roc_curve(y_val_true, y_probs)
    roc_auc = auc(fpr, tpr)
    plt.plot(fpr, tpr, lw=2, label=f"{model} (AUC = {roc_auc:.4f})")
    
plt.plot([0, 1], [0, 1], 'k--', lw=2, label='Random Baseline (AUC = 0.5000)')

plt.xlabel('False Positive Rate', fontsize=12)
plt.ylabel('True Positive Rate', fontsize=12)
plt.title('ROC Curves (Validation Set, Months 4-5)', fontsize=14)
plt.legend(loc='lower right')
plt.grid(True, alpha=0.3)
plt.savefig(FIG_DIR / "roc_curves.png", dpi=300, bbox_inches='tight')
plt.show()"""))

    nb['cells'] = cells

    
    nb_path = Path('notebooks/03_supervised_modelling.ipynb')
    nb_path.parent.mkdir(parents=True, exist_ok=True)
    with open(nb_path, 'w', encoding='utf-8') as f:
        nbf.write(nb, f)
        
    print(f"Created {nb_path}")

if __name__ == "__main__":
    create_notebook()
