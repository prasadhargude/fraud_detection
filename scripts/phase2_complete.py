"""
Phase 2 Completion Script
Resumes from the statistical results (already computed) and finishes:
- BH FDR correction with fixed fraud_direction
- Effect size classification
- Correlation + VIF (loading from parquet files already saved)
- Save all remaining CSVs
"""

import pandas as pd
import numpy as np
import warnings
from pathlib import Path
from scipy.stats import chi2_contingency, mannwhitneyu
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tools.tools import add_constant
import json

warnings.filterwarnings("ignore")

ROOT    = Path(r"c:\fraud_detection")
PROC    = ROOT / "data" / "processed"
RES     = ROOT / "research"
TARGET  = "fraud_bool"
MONTH   = "month"
SEED    = 42

print("Loading processed parquet files ...")
train_df = pd.read_parquet(PROC / "train.parquet")
val_df   = pd.read_parquet(PROC / "validation.parquet")
test_df  = pd.read_parquet(PROC / "test.parquet")
print(f"  Train: {len(train_df):,}  Val: {len(val_df):,}  Test: {len(test_df):,}")

FEATURES = [c for c in train_df.columns if c not in [TARGET, MONTH]]
train_fraud = train_df[train_df[TARGET] == 1]
train_legit = train_df[train_df[TARGET] == 0]

cat_cols = ["payment_type", "employment_status", "housing_status", "source", "device_os"]

# Re-run statistical tests using the encoded features and original data
# Need to reload original for categorical string tests
raw_df = pd.read_csv(ROOT / "data" / "raw" / "Base.csv")
# Reconstruct train indices (months 0-3)
train_raw = raw_df[raw_df["month"].isin([0,1,2,3])].copy()
tr_fraud = train_raw[train_raw[TARGET]==1]
tr_legit = train_raw[train_raw[TARGET]==0]

print("\nRunning categorical tests ...")
cat_results = []
for col in cat_cols:
    ct = pd.crosstab(train_raw[col], train_raw[TARGET])
    chi2_stat, p_val, dof, _ = chi2_contingency(ct)
    n = ct.sum().sum()
    phi2 = chi2_stat / n
    r, k = ct.shape
    cramers_v = float(np.sqrt(max(0, phi2 / min(k - 1, r - 1))))
    fraud_rates = train_raw.groupby(col)[TARGET].mean()
    cat_results.append({
        "feature": col,
        "type": "Categorical",
        "test": "Chi-square",
        "statistic": round(chi2_stat, 4),
        "p_value": float(p_val),
        "effect_size": round(cramers_v, 6),
        "effect_measure": "Cramers V",
        "fraud_direction": "—",
        "fraud_mean": None,
        "legit_mean": None,
    })
    print(f"  {col}: chi2={chi2_stat:.1f}, p={p_val:.2e}, V={cramers_v:.4f}")

print("\nRunning numerical/binary tests ...")
num_results = []
num_cols = [c for c in FEATURES if c not in [f + "_enc" for f in cat_cols]]

for col in num_cols:
    fv = train_fraud[col].dropna().values
    lv = train_legit[col].dropna().values
    if len(fv) < 2 or len(lv) < 2:
        continue
    rng = np.random.default_rng(SEED)
    lv_s = rng.choice(lv, size=min(50000, len(lv)), replace=False)
    try:
        U, p = mannwhitneyu(fv, lv_s, alternative="two-sided")
        n1, n2 = len(fv), len(lv_s)
        rbc = float(1 - 2 * U / (n1 * n2))
    except:
        continue
    fm = float(train_fraud[col].mean())
    lm = float(train_legit[col].mean())
    feat_type = "Binary" if train_df[col].nunique() == 2 else "Numerical"
    num_results.append({
        "feature": col,
        "type": feat_type,
        "test": "Mann-Whitney U",
        "statistic": round(float(U), 0),
        "p_value": float(p),
        "effect_size": round(rbc, 6),
        "effect_measure": "Rank-biserial r",
        "fraud_direction": "Fraud HIGHER" if fm > lm else "Fraud LOWER",
        "fraud_mean": round(fm, 4),
        "legit_mean": round(lm, 4),
    })

print(f"  Tested {len(num_results)} numerical/binary features")

# Combine + BH FDR
print("\nApplying BH FDR correction ...")
combined = pd.DataFrame(cat_results + num_results)
pvals = combined["p_value"].values
reject, padj, _, _ = multipletests(pvals, alpha=0.05, method="fdr_bh")
combined["p_adjusted"]  = np.round(padj, 10)
combined["significant"] = reject

def classify_effect(row):
    v = abs(row["effect_size"])
    if row["effect_measure"] == "Cramers V":
        if v < 0.05: return "Negligible"
        elif v < 0.1: return "Small"
        elif v < 0.2: return "Medium"
        else: return "Large"
    else:
        if v < 0.1: return "Negligible"
        elif v < 0.2: return "Small"
        elif v < 0.3: return "Medium"
        else: return "Large"

combined["effect_class"] = combined.apply(classify_effect, axis=1)
combined["abs_effect"]   = combined["effect_size"].abs()
combined = combined.sort_values("abs_effect", ascending=False).reset_index(drop=True)
combined.index += 1
combined["rank"] = combined.index

print(f"  Significant (BH q<0.05): {combined['significant'].sum()} / {len(combined)}")
print("\nTop 20 features by effect size:")
print(combined[["rank","feature","type","effect_size","effect_class","significant","fraud_direction","p_adjusted"]].head(20).to_string(index=False))

# Save CSVs
combined.to_csv(RES / "statistical_results.csv", index=False)
combined[combined["type"]=="Categorical"].to_csv(RES / "categorical_tests.csv", index=False)
combined[combined["type"].isin(["Numerical","Binary"])].to_csv(RES / "numerical_tests.csv", index=False)
print("\nSaved: statistical_results.csv, categorical_tests.csv, numerical_tests.csv")

# Correlation matrix
print("\nComputing Spearman correlation ...")
corr_cols = [c for c in FEATURES if c not in [f+"_enc" for f in cat_cols]]
corr_mat  = train_df[corr_cols + [TARGET]].corr(method="spearman")
corr_mat.round(4).to_csv(RES / "correlation_report.csv")

high_pairs = []
for i, f1 in enumerate(corr_cols):
    for j, f2 in enumerate(corr_cols):
        if j <= i: continue
        r = float(corr_mat.loc[f1, f2])
        if abs(r) >= 0.5:
            high_pairs.append({"feature_1": f1, "feature_2": f2, "spearman_r": round(r, 4)})
hpdf = pd.DataFrame(high_pairs).sort_values("spearman_r", key=abs, ascending=False)
hpdf.to_csv(RES / "high_correlation_pairs.csv", index=False)
print(f"  High-correlation pairs (|r|>=0.5): {len(hpdf)}")
if len(hpdf): print(hpdf.to_string(index=False))

# VIF
print("\nComputing VIF ...")
vif_sample = train_df[corr_cols].dropna().sample(min(30000, len(train_df)), random_state=SEED)
X_vif = add_constant(vif_sample.values.astype(float))
vif_rows = []
for i, col in enumerate(["const"] + corr_cols):
    try:
        v = variance_inflation_factor(X_vif, i)
    except:
        v = np.nan
    if col != "const":
        vif_rows.append({"feature": col, "VIF": round(float(v), 2)})
vif_df = pd.DataFrame(vif_rows).sort_values("VIF", ascending=False)
vif_df.to_csv(RES / "vif_report.csv", index=False)
print(f"  Features with VIF > 10: {(vif_df['VIF'] > 10).sum()}")
print(vif_df.head(15).to_string(index=False))

# Summary
summary = {
    "n_features": len(FEATURES),
    "features": list(FEATURES),
    "significant": combined[combined["significant"]]["feature"].tolist(),
    "top_5": combined.head(5)["feature"].tolist(),
    "high_corr_pairs": len(hpdf),
    "high_vif_features": vif_df[vif_df["VIF"] > 10]["feature"].tolist(),
}
with open(RES / "phase2_summary.json", "w") as f:
    json.dump(summary, f, indent=2)

print("\n✅ Phase 2 statistical pipeline COMPLETE")
print(f"  Features: {len(FEATURES)}")
print(f"  Significant: {combined['significant'].sum()}/{len(combined)}")
print(f"  Top predictors: {combined.head(5)['feature'].tolist()}")
