"""
Phase 2 Pipeline Script
=======================
Runs the complete Phase 2 pipeline:
  1. Data validation snapshot
  2. Sentinel analysis
  3. Cleaning & feature engineering
  4. Temporal split (months 0-3 train / 4-5 val / 6-7 test)
  5. Statistical EDA (chi-square, Mann-Whitney U, BH FDR correction)
  6. Correlation + VIF
  7. Save all outputs to research/ and data/processed/

All statistical tests are run on the TRAINING SET ONLY.
"""

import pandas as pd
import numpy as np
import warnings
from pathlib import Path
from scipy import stats
from scipy.stats import chi2_contingency, mannwhitneyu
from statsmodels.stats.multitest import multipletests
import json

warnings.filterwarnings("ignore")

# ─── Paths ────────────────────────────────────────────────────────────────────
ROOT        = Path(r"c:\fraud_detection")
RAW_DIR     = ROOT / "data" / "raw"
PROC_DIR    = ROOT / "data" / "processed"
RES_DIR     = ROOT / "research"
PROC_DIR.mkdir(exist_ok=True)

TARGET  = "fraud_bool"
MONTH   = "month"
SEED    = 42

# ═══════════════════════════════════════════════════════════════════════════════
print("=" * 70)
print("PHASE 2 — DATA PIPELINE")
print("=" * 70)

# ─── 1. Load raw data ─────────────────────────────────────────────────────────
print("\n[1/8] Loading Base.csv ...")
df_raw = pd.read_csv(RAW_DIR / "Base.csv")
print(f"  Shape: {df_raw.shape}")

# ═══════════════════════════════════════════════════════════════════════════════
# STAGE 1: VALIDATION SNAPSHOT
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[2/8] Data validation snapshot ...")

validation = {}
validation["shape_rows"]    = int(df_raw.shape[0])
validation["shape_cols"]    = int(df_raw.shape[1])
validation["target_exists"] = TARGET in df_raw.columns
validation["target_unique"] = sorted(df_raw[TARGET].unique().tolist())
validation["target_nulls"]  = int(df_raw[TARGET].isnull().sum())
validation["total_missing"] = int(df_raw.isnull().sum().sum())
validation["duplicate_rows"] = int(df_raw.duplicated().sum())

# Zero-variance columns
zero_var = [c for c in df_raw.columns if df_raw[c].nunique() <= 1]
validation["zero_variance_cols"] = zero_var

# Impossible values (negative where shouldn't be)
neg_checks = {}
for col in ["velocity_6h", "velocity_24h", "velocity_4w", "days_since_request",
            "zip_count_4w", "bank_branch_count_8w", "date_of_birth_distinct_emails_4w"]:
    n_neg = int((df_raw[col] < 0).sum())
    if n_neg > 0:
        neg_checks[col] = n_neg
validation["unexpected_negatives"] = neg_checks

# Sentinel -1 counts
sentinels = {
    "prev_address_months_count": int((df_raw["prev_address_months_count"] == -1).sum()),
    "bank_months_count":         int((df_raw["bank_months_count"] == -1).sum()),
    "device_distinct_emails_8w": int((df_raw["device_distinct_emails_8w"] == -1).sum()),
}
validation["sentinel_counts"] = sentinels

# intended_balcon_amount negatives (documented as potentially semantic)
n_neg_balcon = int((df_raw["intended_balcon_amount"] < 0).sum())
validation["intended_balcon_negatives"] = n_neg_balcon
validation["intended_balcon_neg_pct"]   = round(n_neg_balcon / len(df_raw) * 100, 2)

# Save validation snapshot
with open(RES_DIR / "validation_snapshot.json", "w") as f:
    json.dump(validation, f, indent=2)

print(f"  Rows: {validation['shape_rows']:,}  Cols: {validation['shape_cols']}")
print(f"  Duplicate rows: {validation['duplicate_rows']}")
print(f"  Total missing: {validation['total_missing']}")
print(f"  Zero-variance: {zero_var}")
print(f"  Unexpected negatives: {neg_checks}")
print(f"  Sentinel -1 counts: {sentinels}")
print(f"  intended_balcon_amount negatives: {n_neg_balcon:,} ({validation['intended_balcon_neg_pct']}%)")

# ═══════════════════════════════════════════════════════════════════════════════
# STAGE 2: CLEANING & SEMANTIC TREATMENT
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[3/8] Cleaning & semantic treatment ...")

df = df_raw.copy()

# ── 2a. Remove device_fraud_count ─────────────────────────────────────────────
df.drop(columns=["device_fraud_count"], inplace=True)
print("  Removed: device_fraud_count (zero variance + leakage risk)")

# ── 2b. Sentinel -1 → indicator + NaN ─────────────────────────────────────────
sentinel_features = {
    "prev_address_months_count": "prev_address_missing",
    "bank_months_count":         "bank_history_missing",
    "device_distinct_emails_8w": "device_email_history_missing",
}
for orig_col, ind_col in sentinel_features.items():
    mask = df[orig_col] == -1
    df[ind_col] = mask.astype(int)
    df.loc[mask, orig_col] = np.nan
    n = mask.sum()
    fraud_sent = df.loc[mask, TARGET].mean() if n > 0 else 0
    fraud_pres = df.loc[~mask, TARGET].mean()
    print(f"  Sentinel {orig_col}: {n:,} -> indicator '{ind_col}' created")
    print(f"    Fraud rate (sentinel=1): {fraud_sent:.4f}  Fraud rate (sentinel=0): {fraud_pres:.4f}  Ratio: {fraud_sent/fraud_pres:.2f}x")

# ── 2c. velocity_6h: 44 negatives ─────────────────────────────────────────────
# These are data-generation artifacts (GAN synthesis). Clip to 0.
n_neg_v6h = (df["velocity_6h"] < 0).sum()
df["velocity_6h"] = df["velocity_6h"].clip(lower=0)
print(f"  velocity_6h: {n_neg_v6h} negative values clipped to 0 (GAN artifact)")

# ── 2d. intended_balcon_amount negatives ──────────────────────────────────────
# Negative values represent balance transfers from other accounts (deficit position)
# This is a legitimate financial state. Keep as-is.
n_neg_balcon = (df["intended_balcon_amount"] < 0).sum()
fraud_neg = df.loc[df["intended_balcon_amount"] < 0, TARGET].mean()
fraud_pos = df.loc[df["intended_balcon_amount"] >= 0, TARGET].mean()
print(f"  intended_balcon_amount: {n_neg_balcon:,} negatives KEPT (legitimate financial state)")
print(f"    Fraud rate (negative amount): {fraud_neg:.4f}  vs positive: {fraud_pos:.4f}")

# ── 2e. Categorical encoding ──────────────────────────────────────────────────
# Ordinal encoding (integer codes). Works for tree-based models.
# Store mapping for reproducibility.
cat_cols = ["payment_type", "employment_status", "housing_status", "source", "device_os"]
cat_mappings = {}
for col in cat_cols:
    cats = sorted(df[col].unique())
    mapping = {c: i for i, c in enumerate(cats)}
    df[col + "_enc"] = df[col].map(mapping)
    cat_mappings[col] = mapping

with open(RES_DIR / "categorical_encodings.json", "w") as f:
    json.dump(cat_mappings, f, indent=2)
print(f"  Categorical features encoded (ordinal): {cat_cols}")

print(f"  Final shape after cleaning: {df.shape}")

# ═══════════════════════════════════════════════════════════════════════════════
# STAGE 3: TEMPORAL SPLIT
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[4/8] Temporal split ...")

train_df = df[df[MONTH].isin([0, 1, 2, 3])].copy()
val_df   = df[df[MONTH].isin([4, 5])].copy()
test_df  = df[df[MONTH].isin([6, 7])].copy()

print(f"  Train   (months 0–3): {len(train_df):,} rows | fraud: {train_df[TARGET].sum():,} ({train_df[TARGET].mean()*100:.2f}%)")
print(f"  Val     (months 4–5): {len(val_df):,} rows | fraud: {val_df[TARGET].sum():,} ({val_df[TARGET].mean()*100:.2f}%)")
print(f"  Test    (months 6–7): {len(test_df):,} rows | fraud: {test_df[TARGET].sum():,} ({test_df[TARGET].mean()*100:.2f}%)")

# ── Impute NaN values: FIT ON TRAIN ONLY ─────────────────────────────────────
imputation_values = {}
nan_cols = ["prev_address_months_count", "bank_months_count", "device_distinct_emails_8w"]
for col in nan_cols:
    median_val = train_df[col].median()
    imputation_values[col] = float(median_val)
    train_df[col] = train_df[col].fillna(median_val)
    val_df[col]   = val_df[col].fillna(median_val)
    test_df[col]  = test_df[col].fillna(median_val)

with open(RES_DIR / "imputation_values.json", "w") as f:
    json.dump(imputation_values, f, indent=2)
print(f"  Imputation (train medians): {imputation_values}")

# ── Define clean feature set ──────────────────────────────────────────────────
# Exclude: month (split key), raw categoricals (use _enc versions)
EXCL = [MONTH] + cat_cols   # keep encoded versions
FEATURES = [c for c in train_df.columns if c not in EXCL + [TARGET]]

print(f"  Final feature count: {len(FEATURES)}")

# Save split info
split_info = {
    "train_months": [0, 1, 2, 3],
    "val_months":   [4, 5],
    "test_months":  [6, 7],
    "features":     FEATURES,
    "target":       TARGET,
    "n_train":      len(train_df),
    "n_val":        len(val_df),
    "n_test":       len(test_df),
    "fraud_train":  int(train_df[TARGET].sum()),
    "fraud_val":    int(val_df[TARGET].sum()),
    "fraud_test":   int(test_df[TARGET].sum()),
    "nan_imputation": imputation_values,
    "categorical_encodings": "research/categorical_encodings.json",
}
with open(RES_DIR / "split_info.json", "w") as f:
    json.dump(split_info, f, indent=2)

# Save parquet
train_df[FEATURES + [TARGET, MONTH]].to_parquet(PROC_DIR / "train.parquet", index=False)
val_df[FEATURES   + [TARGET, MONTH]].to_parquet(PROC_DIR / "validation.parquet", index=False)
test_df[FEATURES  + [TARGET, MONTH]].to_parquet(PROC_DIR / "test.parquet", index=False)
print("  Saved: train.parquet, validation.parquet, test.parquet")

# ═══════════════════════════════════════════════════════════════════════════════
# STAGE 4: STATISTICAL EDA — ALL TESTS ON TRAINING SET
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[5/8] Statistical EDA (training set only) ...")

train_fraud = train_df[train_df[TARGET] == 1]
train_legit = train_df[train_df[TARGET] == 0]

all_pvals   = []
all_results = []

# ── Chi-square for categorical (use encoded + original) ───────────────────────
cat_results = []
categorical_analysis_cols = cat_cols  # use original string columns (still in train_df)

for col in categorical_analysis_cols:
    ct = pd.crosstab(train_df[col], train_df[TARGET])
    chi2_stat, p_val, dof, expected = chi2_contingency(ct)
    n = ct.sum().sum()
    phi2 = chi2_stat / n
    r, k = ct.shape
    cramers_v = float(np.sqrt(max(0, phi2 / min(k - 1, r - 1))))
    cat_results.append({
        "feature": col,
        "type": "Categorical",
        "test": "Chi-square",
        "statistic": round(chi2_stat, 4),
        "dof": int(dof),
        "p_value": float(p_val),
        "effect_size": round(cramers_v, 6),
        "effect_measure": "Cramér's V",
    })
    all_pvals.append(float(p_val))
    all_results.append(cat_results[-1].copy())
    print(f"  {col}: χ²={chi2_stat:.1f}, p={p_val:.2e}, V={cramers_v:.4f}")

cat_df = pd.DataFrame(cat_results)

# ── Mann-Whitney U for numerical features ─────────────────────────────────────
# Use clean numerical features (excl categoricals, target, month, leakage cols)
num_analysis_cols = [c for c in FEATURES
                     if c not in [f + "_enc" for f in cat_cols]
                     and c not in ["prev_address_missing", "bank_history_missing",
                                   "device_email_history_missing"]
                     and train_df[c].nunique() > 2]

# Also test binary + indicator features with chi-square
binary_cols = [c for c in FEATURES
               if c not in [f + "_enc" for f in cat_cols]
               and train_df[c].nunique() == 2]

num_results = []

for col in num_analysis_cols + binary_cols:
    fraud_vals = train_fraud[col].dropna().values
    legit_vals = train_legit[col].dropna().values

    if len(fraud_vals) < 5 or len(legit_vals) < 5:
        continue

    # Sample legit for speed (Mann-Whitney on 980k pairs is slow)
    if len(legit_vals) > 50000:
        rng = np.random.default_rng(SEED)
        legit_sample = rng.choice(legit_vals, size=50000, replace=False)
    else:
        legit_sample = legit_vals

    try:
        U_stat, p_val = mannwhitneyu(fraud_vals, legit_sample, alternative="two-sided")
        n1, n2 = len(fraud_vals), len(legit_sample)
        # Rank-biserial correlation: r = 1 - 2U/(n1*n2)
        rbc = float(1 - (2 * U_stat) / (n1 * n2))
        feat_type = "Binary" if col in binary_cols else "Numerical"
        num_results.append({
            "feature": col,
            "type": feat_type,
            "test": "Mann-Whitney U",
            "statistic": round(float(U_stat), 2),
            "dof": None,
            "p_value": float(p_val),
            "effect_size": round(rbc, 6),
            "effect_measure": "Rank-biserial r",
        })
        all_pvals.append(float(p_val))
        all_results.append(num_results[-1].copy())
    except Exception as e:
        print(f"  Warning: {col} failed — {e}")

num_df = pd.DataFrame(num_results)
print(f"  Tested {len(cat_results)} categorical + {len(num_results)} numerical/binary features")

# ── Also test encoded categoricals with Mann-Whitney ──────────────────────────
for col in [c + "_enc" for c in cat_cols]:
    fraud_vals = train_fraud[col].dropna().values
    legit_vals = train_legit[col].dropna().values
    rng = np.random.default_rng(SEED)
    legit_sample = rng.choice(legit_vals, size=min(50000, len(legit_vals)), replace=False)
    try:
        U_stat, p_val = mannwhitneyu(fraud_vals, legit_sample, alternative="two-sided")
        n1, n2 = len(fraud_vals), len(legit_sample)
        rbc = float(1 - (2 * U_stat) / (n1 * n2))
    except:
        p_val = 1.0
        rbc = 0.0

# ─── Benjamini-Hochberg FDR correction ───────────────────────────────────────
print("\n[6/8] Applying Benjamini-Hochberg FDR correction ...")

combined_df = pd.concat([cat_df, num_df], ignore_index=True).copy()
p_vals_array = combined_df["p_value"].values

reject, pvals_corrected, _, _ = multipletests(p_vals_array, alpha=0.05, method="fdr_bh")

combined_df["p_adjusted"]   = np.round(pvals_corrected, 8)
combined_df["significant"]  = reject

# Effect size magnitude classification
def classify_effect(row):
    v = abs(row["effect_size"])
    if row["effect_measure"] == "Cramér's V":
        if v < 0.1: return "Negligible"
        elif v < 0.2: return "Small"
        elif v < 0.4: return "Medium"
        else: return "Large"
    else:  # rank-biserial
        if v < 0.1: return "Negligible"
        elif v < 0.2: return "Small"
        elif v < 0.3: return "Medium"
        else: return "Large"

combined_df["effect_class"] = combined_df.apply(classify_effect, axis=1)
combined_df["abs_effect"]   = combined_df["effect_size"].abs()
combined_df = combined_df.sort_values("abs_effect", ascending=False).reset_index(drop=True)
combined_df["rank"] = range(1, len(combined_df) + 1)

# Add fraud direction for numerical features
def fraud_direction(row):
    col = row["feature"]
    if col not in train_df.columns:
        return "—"
    s = train_df[col]
    if s.dtype == object:
        return "—"
    fm = pd.to_numeric(train_fraud[col], errors='coerce').mean()
    lm = pd.to_numeric(train_legit[col], errors='coerce').mean()
    if pd.isna(fm) or pd.isna(lm):
        return "—"
    if fm > lm:
        return "Fraud HIGHER"
    elif fm < lm:
        return "Fraud LOWER"
    return "Equal"

combined_df["fraud_direction"] = combined_df.apply(fraud_direction, axis=1)

print(f"  Significant (BH corrected): {combined_df['significant'].sum()} / {len(combined_df)} features")
print("\n  Effect size ranking (top 20):")
print(combined_df[["rank","feature","type","test","effect_size","effect_class","significant","fraud_direction"]].head(20).to_string(index=False))

# Save results
combined_df.to_csv(RES_DIR / "statistical_results.csv", index=False)
cat_df_out = combined_df[combined_df["type"] == "Categorical"].copy()
num_df_out = combined_df[combined_df["type"].isin(["Numerical","Binary"])].copy()
cat_df_out.to_csv(RES_DIR / "categorical_tests.csv", index=False)
num_df_out.to_csv(RES_DIR / "numerical_tests.csv", index=False)
print("  Saved: statistical_results.csv, categorical_tests.csv, numerical_tests.csv")

# ═══════════════════════════════════════════════════════════════════════════════
# STAGE 5: CORRELATION + VIF
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[7/8] Correlation & VIF analysis ...")

# Numerical features for correlation (non-categorical, non-sentinel-indicator)
corr_features = [c for c in FEATURES
                 if c not in [f + "_enc" for f in cat_cols]]

corr_matrix = train_df[corr_features + [TARGET]].corr(method="spearman")
corr_matrix.round(4).to_csv(RES_DIR / "correlation_report.csv")

# High correlation pairs
high_corr_pairs = []
for i, f1 in enumerate(corr_features):
    for j, f2 in enumerate(corr_features):
        if j <= i:
            continue
        r = float(corr_matrix.loc[f1, f2])
        if abs(r) >= 0.5:
            high_corr_pairs.append({"feature_1": f1, "feature_2": f2, "spearman_r": round(r, 4),
                                     "abs_r": round(abs(r), 4)})

high_corr_df = pd.DataFrame(high_corr_pairs).sort_values("abs_r", ascending=False)
high_corr_df.to_csv(RES_DIR / "high_correlation_pairs.csv", index=False)
print(f"  High correlation pairs (|r|≥0.5): {len(high_corr_df)}")
if len(high_corr_df) > 0:
    print(high_corr_df.head(10).to_string(index=False))

# ── VIF ───────────────────────────────────────────────────────────────────────
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tools.tools import add_constant

# Use a sample for VIF speed
vif_sample = train_df[corr_features].dropna().sample(min(50000, len(train_df)), random_state=SEED)
X_vif = add_constant(vif_sample.values)

vif_data = []
for i, col in enumerate(["const"] + corr_features):
    try:
        vif_val = variance_inflation_factor(X_vif, i)
    except Exception:
        vif_val = np.nan
    if col != "const":
        vif_data.append({"feature": col, "VIF": round(float(vif_val), 2)})

vif_df = pd.DataFrame(vif_data).sort_values("VIF", ascending=False)
vif_df.to_csv(RES_DIR / "vif_report.csv", index=False)
print(f"\n  VIF (top 15):")
print(vif_df.head(15).to_string(index=False))

# ═══════════════════════════════════════════════════════════════════════════════
# DONE
# ═══════════════════════════════════════════════════════════════════════════════
print("\n[8/8] Saving pipeline summary ...")

summary = {
    "train_rows":  len(train_df),
    "val_rows":    len(val_df),
    "test_rows":   len(test_df),
    "n_features":  len(FEATURES),
    "features":    FEATURES,
    "removed":     ["device_fraud_count"],
    "split_key":   "month",
    "new_features": list(sentinel_features.values()),
    "significant_features": combined_df[combined_df["significant"]]["feature"].tolist(),
    "top_5_by_effect": combined_df.head(5)["feature"].tolist(),
}
with open(RES_DIR / "phase2_summary.json", "w") as f:
    json.dump(summary, f, indent=2)

print("\n✅ Phase 2 pipeline complete.")
print(f"   Train: {len(train_df):,}  Val: {len(val_df):,}  Test: {len(test_df):,}")
print(f"   Features: {len(FEATURES)}")
print(f"   Significant: {combined_df['significant'].sum()} / {len(combined_df)}")
print(f"   Top predictors: {combined_df.head(5)['feature'].tolist()}")
