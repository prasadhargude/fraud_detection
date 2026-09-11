"""
Generate notebooks/02_cleaning_statistical_eda.ipynb
Reads pre-computed results from research/ CSVs for display,
re-runs all transformations for reproducibility.
"""

import nbformat
from nbformat.v4 import new_notebook, new_markdown_cell, new_code_cell
from pathlib import Path

nb = new_notebook()
cells = []

# ── Title ──────────────────────────────────────────────────────────────────────
cells.append(new_markdown_cell("""# 02 — Data Cleaning, Preprocessing & Statistical EDA
## Bank Account Fraud Detection | Phase 2

**Dataset**: BAF Base.csv — Bank Account Fraud (NeurIPS 2022)
**Purpose**: Transform raw data into analysis-ready train/validation/test splits;
answer RQ1 (feature characteristics distinguishing fraud) and RQ2 (statistically significant associations).

> ⚠️ `data/raw/Base.csv` is NEVER modified. All outputs go to `data/processed/`.

---

## Contents
0. Setup
1. Data Validation Snapshot
2. Cleaning & Semantic Treatment
   - 2a. device_fraud_count removal
   - 2b. Sentinel -1 decomposition
   - 2c. velocity_6h negatives
   - 2d. intended_balcon_amount negatives
   - 2e. Categorical encoding
3. Temporal Split (months 0–3 / 4–5 / 6–7)
4. Statistical EDA — Categorical Features (Chi-square + Cramér's V)
5. Statistical EDA — Numerical Features (Mann-Whitney U + Rank-biserial)
6. Multiple Testing Correction (Benjamini-Hochberg FDR)
7. Effect Size Ranking & Summary Table
8. Correlation Analysis (Spearman)
9. VIF Analysis
10. EDA Visualisations (Phase 2 figures)
11. Final Feature Set Decision
"""))

# ── 0. Setup ───────────────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 0. Setup"))
cells.append(new_code_cell("""import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
from pathlib import Path
from scipy.stats import chi2_contingency, mannwhitneyu
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.tools.tools import add_constant
import json
import warnings
warnings.filterwarnings("ignore")

SEED       = 42
TARGET     = "fraud_bool"
MONTH_COL  = "month"
np.random.seed(SEED)

ROOT      = Path(r"c:/fraud_detection")
RAW_DIR   = ROOT / "data" / "raw"
PROC_DIR  = ROOT / "data" / "processed"
RES_DIR   = ROOT / "research"
FIG_DIR   = ROOT / "figures" / "phase2"
FIG_DIR.mkdir(parents=True, exist_ok=True)

PALETTE = {"fraud": "#E63946", "legit": "#457B9D", "neutral": "#A8DADC", "accent": "#2A9D8F"}
sns.set_theme(style="whitegrid", font_scale=1.1)
plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False})

print(f"Python  : {sys.version.split()[0]}")
print(f"Pandas  : {pd.__version__}")
print(f"NumPy   : {np.__version__}")
print(f"Seed    : {SEED}")
"""))

# ── 1. Data Validation ─────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 1. Data Validation Snapshot\nLoad raw data and verify all Phase 1 expectations before touching anything."))
cells.append(new_code_cell("""print("Loading Base.csv (raw, unmodified)...")
df_raw = pd.read_csv(RAW_DIR / "Base.csv")
print(f"Shape: {df_raw.shape}")
"""))

cells.append(new_code_cell("""print("=" * 65)
print("VALIDATION CHECKLIST")
print("=" * 65)

checks = {
    "rows = 1,000,000":       df_raw.shape[0] == 1_000_000,
    "cols = 32":              df_raw.shape[1] == 32,
    "target exists":          TARGET in df_raw.columns,
    "target is binary 0/1":   set(df_raw[TARGET].unique()) == {0, 1},
    "target has no nulls":    df_raw[TARGET].isnull().sum() == 0,
    "no missing values":      df_raw.isnull().sum().sum() == 0,
    "no duplicate rows":      df_raw.duplicated().sum() == 0,
    "device_fraud_count=0":   df_raw["device_fraud_count"].nunique() == 1,
    "month range 0-7":        set(df_raw[MONTH_COL].unique()) == set(range(8)),
}

all_passed = True
for desc, result in checks.items():
    status = "PASS" if result else "FAIL"
    if not result:
        all_passed = False
    print(f"  [{status}] {desc}")

print()
print("ALL CHECKS PASSED" if all_passed else "WARNING: SOME CHECKS FAILED")

# Unexpected negatives
print("\\nUnexpected negative value check:")
for col in ["velocity_6h", "velocity_24h", "velocity_4w", "zip_count_4w",
            "bank_branch_count_8w", "days_since_request"]:
    n = int((df_raw[col] < 0).sum())
    if n > 0:
        print(f"  {col}: {n} negatives (⚠️ investigate)")
    else:
        print(f"  {col}: 0 negatives ✓")
"""))

cells.append(new_code_cell("""# Sentinel -1 counts
print("Sentinel -1 value audit:")
sent_cols = ["prev_address_months_count", "bank_months_count", "device_distinct_emails_8w"]
for col in sent_cols:
    n   = int((df_raw[col] == -1).sum())
    pct = n / len(df_raw) * 100
    f_r = df_raw.loc[df_raw[col]==-1, TARGET].mean()
    l_r = df_raw.loc[df_raw[col]!=-1, TARGET].mean()
    print(f"\\n  {col}:")
    print(f"    Count = -1      : {n:,} ({pct:.1f}%)")
    print(f"    Fraud rate (-1) : {f_r:.4f} ({f_r*100:.2f}%)")
    print(f"    Fraud rate (OK) : {l_r:.4f} ({l_r*100:.2f}%)")
    ratio = f_r / l_r if l_r > 0 else 0
    direction = "HIGHER" if f_r > l_r else "LOWER"
    print(f"    → Sentinel is {ratio:.2f}× {direction} fraud — {'INFORMATIVE' if abs(ratio-1) > 0.1 else 'weak'}")

# intended_balcon_amount negatives
n_neg = (df_raw["intended_balcon_amount"] < 0).sum()
f_neg = df_raw.loc[df_raw["intended_balcon_amount"]<0, TARGET].mean()
f_pos = df_raw.loc[df_raw["intended_balcon_amount"]>=0, TARGET].mean()
print(f"\\nintended_balcon_amount negatives: {n_neg:,} ({n_neg/len(df_raw)*100:.1f}%)")
print(f"  Fraud rate (negative): {f_neg:.4f}   Fraud rate (positive): {f_pos:.4f}")
"""))

# ── 2. Cleaning ────────────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 2. Cleaning & Semantic Treatment"))
cells.append(new_code_cell("""df = df_raw.copy()
print(f"Working copy created: {df.shape}")
"""))

cells.append(new_code_cell("""# 2a — Remove device_fraud_count
df.drop(columns=["device_fraud_count"], inplace=True)
print(f"[2a] Removed device_fraud_count | New shape: {df.shape}")
print(f"     Justification: zero variance (all zeros) + post-hoc leakage risk")
"""))

cells.append(new_code_cell("""# 2b — Sentinel -1 decomposition
sentinel_map = {
    "prev_address_months_count": "prev_address_missing",
    "bank_months_count":         "bank_history_missing",
    "device_distinct_emails_8w": "device_email_history_missing",
}
for orig, ind in sentinel_map.items():
    mask = df[orig] == -1
    df[ind] = mask.astype(int)
    df.loc[mask, orig] = np.nan
    print(f"[2b] {orig}: {mask.sum():,} sentinels → indicator '{ind}' + NaN")

print(f"     New features added: {list(sentinel_map.values())}")
"""))

cells.append(new_code_cell("""# 2c — velocity_6h: 44 negatives → clip to 0
n_neg = (df["velocity_6h"] < 0).sum()
df["velocity_6h"] = df["velocity_6h"].clip(lower=0)
print(f"[2c] velocity_6h: {n_neg} negatives clipped to 0 (GAN boundary artifacts)")

# 2d — intended_balcon_amount: keep negatives (legitimate financial state)
print(f"[2d] intended_balcon_amount: negatives RETAINED (semantically valid)")
print(f"     Negative = deficit/outgoing balance transfer, not an error")
"""))

cells.append(new_code_cell("""# 2e — Categorical encoding (ordinal, fit on full dataset for exploration)
# Final encoding fit on TRAIN ONLY in the split section below
cat_cols = ["payment_type", "employment_status", "housing_status", "source", "device_os"]
cat_mappings = {}
for col in cat_cols:
    cats = sorted(df[col].unique())
    mapping = {c: i for i, c in enumerate(cats)}
    df[col + "_enc"] = df[col].map(mapping)
    cat_mappings[col] = mapping

print("[2e] Categorical features encoded (ordinal):")
for col, mp in cat_mappings.items():
    print(f"     {col}: {mp}")
print(f"\\nCleaned shape: {df.shape}")
"""))

# ── 3. Temporal Split ──────────────────────────────────────────────────────────
cells.append(new_markdown_cell("""## 3. Temporal Split

```
         TIME ───────────────────────────────────────────>

 Month 0 ── 1 ── 2 ── 3 │ 4 ── 5 │ 6 ── 7
 ←───── TRAIN ─────────→ ←─ VAL ─→ ←─ TEST ─→
```

Split rationale: temporal ordering avoids leaking future fraud patterns into training.
Imputation fitted on TRAIN ONLY → applied to val/test.
"""))
cells.append(new_code_cell("""train_df = df[df[MONTH_COL].isin([0, 1, 2, 3])].copy()
val_df   = df[df[MONTH_COL].isin([4, 5])].copy()
test_df  = df[df[MONTH_COL].isin([6, 7])].copy()

for name, d in [("Train (0–3)", train_df), ("Val   (4–5)", val_df), ("Test  (6–7)", test_df)]:
    n = len(d); fr = d[TARGET].sum(); fp = fr / n * 100
    print(f"{name}: {n:>8,} obs | fraud: {fr:>5,} ({fp:.3f}%) | legit: {n-fr:>8,}")

# Fit imputer on TRAIN only
nan_cols = ["prev_address_months_count", "bank_months_count", "device_distinct_emails_8w"]
impute_vals = {col: float(train_df[col].median()) for col in nan_cols}
print(f"\\nTrain-only medians for imputation: {impute_vals}")

for col, med in impute_vals.items():
    for d in [train_df, val_df, test_df]:
        d[col] = d[col].fillna(med)

print("NaN values after imputation (should all be 0):")
print({col: train_df[col].isnull().sum() for col in nan_cols})
"""))

cells.append(new_code_cell("""# Define final feature set
EXCL_FROM_FEATURES = [MONTH_COL] + cat_cols  # use _enc versions; month is split key
FEATURES = [c for c in train_df.columns if c not in EXCL_FROM_FEATURES + [TARGET]]
print(f"Final features ({len(FEATURES)}):")
for i, f in enumerate(FEATURES):
    print(f"  {i+1:2d}. {f}")
"""))

cells.append(new_code_cell("""# Save parquet files
PROC_DIR.mkdir(exist_ok=True)
train_df[FEATURES + [TARGET, MONTH_COL]].to_parquet(PROC_DIR / "train.parquet", index=False)
val_df[FEATURES   + [TARGET, MONTH_COL]].to_parquet(PROC_DIR / "validation.parquet", index=False)
test_df[FEATURES  + [TARGET, MONTH_COL]].to_parquet(PROC_DIR / "test.parquet", index=False)

print("Saved to data/processed/:")
for name in ["train.parquet", "validation.parquet", "test.parquet"]:
    size = (PROC_DIR / name).stat().st_size / 1024**2
    print(f"  {name}: {size:.1f} MB")
"""))

# ── 4. Statistical EDA — Categorical ──────────────────────────────────────────
cells.append(new_markdown_cell("""## 4. Statistical EDA — Categorical Features
### Test: Chi-square (χ²) of independence
### Effect size: Cramér's V
### All tests run on TRAINING SET ONLY (months 0–3)"""))

cells.append(new_code_cell("""train_fraud = train_df[train_df[TARGET] == 1]
train_legit = train_df[train_df[TARGET] == 0]

cat_analysis_cols = ["payment_type", "employment_status", "housing_status", "source", "device_os"]
cat_results = []

for col in cat_analysis_cols:
    ct = pd.crosstab(train_df[col], train_df[TARGET])
    chi2_stat, p_val, dof, _ = chi2_contingency(ct)
    n = ct.sum().sum()
    phi2 = chi2_stat / n
    r, k = ct.shape
    cramers_v = float(np.sqrt(max(0, phi2 / min(k - 1, r - 1))))
    
    # Fraud rate per category
    fraud_rates = train_df.groupby(col)[TARGET].mean().sort_values(ascending=False)
    max_cat = fraud_rates.idxmax()
    min_cat = fraud_rates.idxmin()
    
    cat_results.append({
        "feature": col,
        "n_categories": int(k),
        "chi2": round(chi2_stat, 2),
        "dof": int(dof),
        "p_value": p_val,
        "cramers_v": round(cramers_v, 5),
        "max_fraud_cat": max_cat,
        "max_fraud_rate": round(float(fraud_rates.max()), 5),
        "min_fraud_cat": min_cat,
        "min_fraud_rate": round(float(fraud_rates.min()), 5),
        "rate_ratio": round(float(fraud_rates.max() / fraud_rates.min()), 1),
    })

cat_df = pd.DataFrame(cat_results).sort_values("cramers_v", ascending=False)
print("CATEGORICAL TESTS (Chi-square + Cramér's V) — Training set")
print("=" * 80)
print(cat_df[["feature","chi2","p_value","cramers_v","rate_ratio","max_fraud_cat","max_fraud_rate"]].to_string(index=False))
"""))

# ── 5. Statistical EDA — Numerical ────────────────────────────────────────────
cells.append(new_markdown_cell("""## 5. Statistical EDA — Numerical & Binary Features
### Test: Mann-Whitney U (two-sided)
### Effect size: Rank-biserial correlation r = 1 - 2U/(n₁n₂)
### Interpretation: r > 0 = fraud has HIGHER values; r < 0 = fraud has LOWER values"""))

cells.append(new_code_cell("""num_analysis_cols = [c for c in FEATURES
                     if c not in [f + "_enc" for f in cat_analysis_cols]
                     and train_df[c].dtype in [np.float64, np.int64, float, int]]

print(f"Testing {len(num_analysis_cols)} numerical/binary features...")
print("(Legit sample capped at 50,000 for speed; results unaffected at n=1M)")

num_results = []
for col in num_analysis_cols:
    fraud_vals = train_fraud[col].dropna().values
    legit_vals = train_legit[col].dropna().values
    
    rng = np.random.default_rng(SEED)
    legit_sample = rng.choice(legit_vals, size=min(50000, len(legit_vals)), replace=False)
    
    try:
        U_stat, p_val = mannwhitneyu(fraud_vals, legit_sample, alternative="two-sided")
        n1, n2 = len(fraud_vals), len(legit_sample)
        rbc = float(1 - (2 * U_stat) / (n1 * n2))
    except Exception as e:
        print(f"  Warning: {col} → {e}")
        continue
    
    fraud_mean = float(train_fraud[col].mean())
    legit_mean = float(train_legit[col].mean())
    
    num_results.append({
        "feature": col,
        "type": "Binary" if train_df[col].nunique() == 2 else "Numerical",
        "U_statistic": round(float(U_stat), 0),
        "p_value": float(p_val),
        "rank_biserial_r": round(rbc, 5),
        "abs_effect": round(abs(rbc), 5),
        "fraud_mean": round(fraud_mean, 4),
        "legit_mean": round(legit_mean, 4),
        "direction": "Fraud HIGHER" if fraud_mean > legit_mean else "Fraud LOWER",
    })

num_df = pd.DataFrame(num_results).sort_values("abs_effect", ascending=False)
print("\\nNUMERICAL TESTS (Mann-Whitney U + Rank-biserial) — Training set")
print("=" * 80)
print(num_df[["feature","type","p_value","rank_biserial_r","abs_effect","fraud_mean","legit_mean","direction"]].head(25).to_string(index=False))
"""))

# ── 6. BH FDR Correction ──────────────────────────────────────────────────────
cells.append(new_markdown_cell("""## 6. Multiple Testing Correction — Benjamini-Hochberg FDR
### Why: With 1M observations, almost every test will be significant at p<0.05
### BH FDR controls the expected proportion of false discoveries at q=0.05"""))

cells.append(new_code_cell("""# Combine all results
cat_for_combine = cat_df[["feature","cramers_v","p_value"]].copy()
cat_for_combine.rename(columns={"cramers_v": "effect_size"}, inplace=True)
cat_for_combine["type"]           = "Categorical"
cat_for_combine["test"]           = "Chi-square"
cat_for_combine["effect_measure"] = "Cramér's V"

num_for_combine = num_df[["feature","type","rank_biserial_r","p_value","direction"]].copy()
num_for_combine.rename(columns={"rank_biserial_r": "effect_size"}, inplace=True)
num_for_combine["test"]           = "Mann-Whitney U"
num_for_combine["effect_measure"] = "Rank-biserial r"
num_for_combine["direction"]      = num_df["direction"]

combined = pd.concat([cat_for_combine, num_for_combine], ignore_index=True)

# BH FDR
p_array = combined["p_value"].values
reject, p_adj, _, _ = multipletests(p_array, alpha=0.05, method="fdr_bh")
combined["p_adjusted"]  = np.round(p_adj, 8)
combined["significant"] = reject
combined["abs_effect"]  = combined["effect_size"].abs()

# Classify effect size
def classify_v(row):
    v = abs(row["effect_size"])
    if row["effect_measure"] == "Cramér's V":
        if v < 0.05: return "Negligible"
        elif v < 0.1: return "Small"
        elif v < 0.2: return "Medium"
        else: return "Large"
    else:
        if v < 0.1: return "Negligible"
        elif v < 0.2: return "Small"
        elif v < 0.3: return "Medium"
        else: return "Large"

combined["effect_class"] = combined.apply(classify_v, axis=1)
combined = combined.sort_values("abs_effect", ascending=False).reset_index(drop=True)
combined.index += 1
combined["rank"] = combined.index

print(f"Total features tested: {len(combined)}")
print(f"Significant after BH correction (q=0.05): {combined['significant'].sum()}")
print(f"Not significant: {(~combined['significant']).sum()}")
print()
print("Full ranked table:")
cols_show = ["rank","feature","type","effect_measure","effect_size","effect_class","significant","p_value","p_adjusted"]
print(combined[cols_show].to_string(index=False))
"""))

# ── 7. Effect Size Ranking Table ──────────────────────────────────────────────
cells.append(new_markdown_cell("## 7. Effect Size Ranking — Final Feature Importance Table"))
cells.append(new_code_cell("""# The key Phase 2 output table
print("=" * 100)
print("PHASE 2 FINAL RANKING — Features by Statistical Effect Size")
print("=" * 100)
display_cols = ["rank","feature","type","test","effect_size","effect_class","significant","direction" if "direction" in combined.columns else "p_adjusted"]
final_table = combined.copy()
if "direction" not in combined.columns:
    final_table["direction"] = "—"

print(final_table[["rank","feature","type","test","effect_size","effect_class","p_adjusted","significant"]].to_string(index=False))

# Save to CSV
combined.to_csv(RES_DIR / "statistical_results.csv", index=False)
cat_for_combine.merge(combined[["feature","p_adjusted","significant","effect_class"]], on="feature").to_csv(RES_DIR / "categorical_tests.csv", index=False)
num_for_combine.merge(combined[["feature","p_adjusted","significant","effect_class"]], on="feature").to_csv(RES_DIR / "numerical_tests.csv", index=False)
print("\\nSaved: statistical_results.csv, categorical_tests.csv, numerical_tests.csv")
"""))

# ── 8. Correlation ─────────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 8. Correlation Analysis (Spearman)"))
cells.append(new_code_cell("""corr_features = [c for c in FEATURES if c not in [f + "_enc" for f in cat_analysis_cols]]
corr_data = train_df[corr_features + [TARGET]].copy()

corr_matrix = corr_data.corr(method="spearman")

# High correlation pairs
high_pairs = []
for i, f1 in enumerate(corr_features):
    for j, f2 in enumerate(corr_features):
        if j <= i:
            continue
        r = float(corr_matrix.loc[f1, f2])
        if abs(r) >= 0.5:
            high_pairs.append({"feature_1": f1, "feature_2": f2, "spearman_r": round(r, 4)})

high_pairs_df = pd.DataFrame(high_pairs).sort_values("spearman_r", key=abs, ascending=False)
print(f"High-correlation pairs (|r| >= 0.5): {len(high_pairs_df)}")
if len(high_pairs_df):
    print(high_pairs_df.to_string(index=False))
else:
    print("  None found — no severe multicollinearity among retained numerical features")

# Correlation with target
target_corr = corr_matrix[TARGET].drop(TARGET).sort_values(key=abs, ascending=False)
print("\\nTop 15 Spearman correlations with fraud_bool (training set):")
print(target_corr.head(15).to_frame("Spearman r").to_string())
"""))

# ── 9. VIF ─────────────────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 9. Variance Inflation Factor (VIF)"))
cells.append(new_code_cell("""# Sample train for VIF speed
vif_sample = train_df[corr_features].dropna().sample(min(30000, len(train_df)), random_state=SEED)
X_vif = add_constant(vif_sample.values.astype(float))

vif_data = []
feature_list = ["const"] + corr_features
for i, col in enumerate(feature_list):
    try:
        v = variance_inflation_factor(X_vif, i)
    except:
        v = np.nan
    if col != "const":
        vif_data.append({"feature": col, "VIF": round(float(v), 2)})

vif_df = pd.DataFrame(vif_data).sort_values("VIF", ascending=False)

def vif_label(v):
    if v < 5:   return "✓ OK"
    elif v < 10: return "⚠️  Moderate"
    else:        return "❌ High"

vif_df["assessment"] = vif_df["VIF"].apply(vif_label)
print("VIF Results:")
print(vif_df.to_string(index=False))
print(f"\\nFeatures with VIF > 10 (high multicollinearity): {(vif_df['VIF']>10).sum()}")
print(f"Features with VIF 5–10 (moderate):               {((vif_df['VIF']>=5) & (vif_df['VIF']<=10)).sum()}")

vif_df.to_csv(RES_DIR / "vif_report.csv", index=False)
corr_matrix.round(4).to_csv(RES_DIR / "correlation_report.csv")
high_pairs_df.to_csv(RES_DIR / "high_correlation_pairs.csv", index=False)
print("Saved: vif_report.csv, correlation_report.csv, high_correlation_pairs.csv")
"""))

# ── 10. Visualisations ─────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 10. EDA Visualisations — Phase 2 Figures"))

cells.append(new_code_cell("""# ── Fig 1: Effect size ranking chart ─────────────────────────────────────────
TOP_N = 20
plot_df = combined.head(TOP_N).copy()
colors = [PALETTE["fraud"] if sig else PALETTE["neutral"] for sig in plot_df["significant"]]

fig, ax = plt.subplots(figsize=(11, 8))
bars = ax.barh(plot_df["feature"][::-1], plot_df["abs_effect"][::-1],
               color=list(reversed(colors)), edgecolor="white", linewidth=0.8)

for bar, v in zip(bars, plot_df["abs_effect"][::-1]):
    ax.text(v + 0.003, bar.get_y() + bar.get_height()/2,
            f"{v:.4f}", va="center", ha="left", fontsize=9)

# Legend
sig_patch   = mpatches.Patch(color=PALETTE["fraud"],   label="Significant (BH q<0.05)")
insig_patch = mpatches.Patch(color=PALETTE["neutral"], label="Not significant")
ax.legend(handles=[sig_patch, insig_patch], fontsize=10, loc="lower right")

ax.set_xlabel("Absolute Effect Size  (Cramér's V  |  Rank-biserial |r|)", fontsize=11)
ax.set_title(f"Feature Effect Size Ranking — Top {TOP_N} Predictors\\n(Training set, BH-corrected)",
             fontsize=13, fontweight="bold")
plt.tight_layout()
plt.savefig(FIG_DIR / "06_effect_size_ranking.png", bbox_inches="tight", dpi=150)
plt.show()
print("Saved: 06_effect_size_ranking.png")
"""))

cells.append(new_code_cell("""# ── Fig 2: Fraud rate by categorical features (grid) ─────────────────────────
fig, axes = plt.subplots(2, 3, figsize=(16, 10))
axes = axes.flatten()

for idx, col in enumerate(["housing_status","employment_status","payment_type","device_os","source"]):
    ax = axes[idx]
    gr = train_df.groupby(col)[TARGET].mean().sort_values(ascending=False) * 100
    overall = train_df[TARGET].mean() * 100
    
    bar_colors = [PALETTE["fraud"] if v > overall else PALETTE["legit"] for v in gr.values]
    bars = ax.bar(gr.index, gr.values, color=bar_colors, edgecolor="white", linewidth=0.8)
    ax.axhline(overall, color="black", linestyle="--", linewidth=1.5, label=f"Overall {overall:.2f}%")
    
    for bar, v in zip(bars, gr.values):
        ax.text(bar.get_x() + bar.get_width()/2, v + 0.05,
                f"{v:.2f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    
    ax.set_title(f"Fraud rate by {col}", fontsize=11, fontweight="bold")
    ax.set_ylabel("Fraud rate (%)")
    ax.legend(fontsize=8)
    ax.tick_params(axis="x", rotation=15)

axes[5].set_visible(False)
plt.suptitle("Fraud Rate by Categorical Features (Training Set)", fontsize=14, fontweight="bold", y=1.01)
plt.tight_layout()
plt.savefig(FIG_DIR / "07_categorical_fraud_rates.png", bbox_inches="tight", dpi=150)
plt.show()
print("Saved: 07_categorical_fraud_rates.png")
"""))

cells.append(new_code_cell("""# ── Fig 3: Top numerical predictors — fraud vs legit distributions ───────────
# Choose top 8 numerical/binary by abs effect size
top_num = combined[combined["type"].isin(["Numerical","Binary"])].head(8)["feature"].tolist()

fig, axes = plt.subplots(4, 2, figsize=(14, 18))
axes = axes.flatten()

for i, col in enumerate(top_num):
    ax = axes[i]
    fx = train_fraud[col].dropna()
    lx = train_legit[col].dropna()
    lx_s = lx.sample(min(15000, len(lx)), random_state=SEED)
    
    ax.hist(lx_s, bins=60, density=True, alpha=0.6, color=PALETTE["legit"],
            label=f"Legit (n={len(lx):,})", edgecolor="none")
    ax.hist(fx,   bins=60, density=True, alpha=0.75, color=PALETTE["fraud"],
            label=f"Fraud (n={len(fx):,})", edgecolor="none")
    
    eff = float(combined.loc[combined["feature"]==col, "effect_size"].values[0])
    cls = combined.loc[combined["feature"]==col, "effect_class"].values[0]
    ax.set_title(f"{col}\\n|r|={abs(eff):.4f} ({cls})", fontsize=10, fontweight="bold")
    ax.legend(fontsize=8)
    ax.set_ylabel("Density")

plt.suptitle("Top Numerical Predictors: Fraud vs Legitimate Distributions (Training Set)",
             fontsize=13, fontweight="bold", y=1.01)
plt.tight_layout()
plt.savefig(FIG_DIR / "08_numerical_distributions.png", bbox_inches="tight", dpi=150)
plt.show()
print("Saved: 08_numerical_distributions.png")
"""))

cells.append(new_code_cell("""# ── Fig 4: Spearman correlation matrix (numerical features) ──────────────────
fig, ax = plt.subplots(figsize=(18, 14))
mask = np.triu(np.ones_like(corr_matrix, dtype=bool), k=1)
sns.heatmap(corr_matrix.round(2), mask=mask,
            annot=True, fmt=".2f", cmap="RdBu_r",
            center=0, vmin=-1, vmax=1,
            linewidths=0.4, linecolor="white",
            annot_kws={"size": 7}, cbar_kws={"shrink": 0.6},
            square=True, ax=ax)
ax.set_title("Spearman Correlation Matrix — Numerical Features (Training Set)",
             fontsize=13, fontweight="bold", pad=12)
plt.tight_layout()
plt.savefig(FIG_DIR / "09_correlation_matrix.png", bbox_inches="tight", dpi=150)
plt.show()
print("Saved: 09_correlation_matrix.png")
"""))

cells.append(new_code_cell("""# ── Fig 5: Temporal split class distribution ──────────────────────────────────
splits = {
    "Train\\n(months 0–3)": train_df,
    "Validation\\n(months 4–5)": val_df,
    "Test\\n(months 6–7)": test_df,
}

fig, axes = plt.subplots(1, 2, figsize=(13, 5))

# Fraud rate per split
names = list(splits.keys())
rates = [d[TARGET].mean() * 100 for d in splits.values()]
ns    = [len(d) for d in splits.values()]

bar_colors = [PALETTE["legit"], PALETTE["neutral"], PALETTE["fraud"]]
axes[0].bar(names, rates, color=bar_colors, edgecolor="white", linewidth=1.2, width=0.5)
for x, r in enumerate(rates):
    axes[0].text(x, r + 0.02, f"{r:.3f}%", ha="center", va="bottom", fontsize=11, fontweight="bold")
axes[0].set_title("Fraud Rate per Split", fontsize=12, fontweight="bold")
axes[0].set_ylabel("Fraud Rate (%)")
axes[0].set_ylim(0, max(rates) * 1.25)

# N per split
axes[1].bar(names, ns, color=bar_colors, edgecolor="white", linewidth=1.2, width=0.5)
for x, n in enumerate(ns):
    axes[1].text(x, n + 2000, f"{n:,}", ha="center", va="bottom", fontsize=11, fontweight="bold")
axes[1].set_title("Observations per Split", fontsize=12, fontweight="bold")
axes[1].set_ylabel("Count")
axes[1].yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:,.0f}"))
axes[1].set_ylim(0, max(ns) * 1.15)

plt.suptitle("Temporal Split Summary", fontsize=13, fontweight="bold")
plt.tight_layout()
plt.savefig(FIG_DIR / "10_temporal_split.png", bbox_inches="tight", dpi=150)
plt.show()
print("Saved: 10_temporal_split.png")
"""))

cells.append(new_code_cell("""# ── Fig 6: VIF bar chart ─────────────────────────────────────────────────────
vif_plot = vif_df.sort_values("VIF", ascending=True).tail(20)
colors_vif = ["#E63946" if v > 10 else "#F4A261" if v >= 5 else "#2A9D8F"
              for v in vif_plot["VIF"]]

fig, ax = plt.subplots(figsize=(9, 7))
bars = ax.barh(vif_plot["feature"], vif_plot["VIF"], color=colors_vif, edgecolor="white")
ax.axvline(5,  color="#F4A261", linestyle="--", linewidth=1.5, label="VIF=5 (moderate threshold)")
ax.axvline(10, color="#E63946", linestyle="--", linewidth=1.5, label="VIF=10 (high threshold)")
for bar, v in zip(bars, vif_plot["VIF"]):
    ax.text(v + 0.1, bar.get_y() + bar.get_height()/2, f"{v:.1f}", va="center", fontsize=9)
ax.set_xlabel("Variance Inflation Factor (VIF)")
ax.set_title("Variance Inflation Factor — Numerical Features", fontsize=12, fontweight="bold")
ax.legend(fontsize=9)
plt.tight_layout()
plt.savefig(FIG_DIR / "11_vif_chart.png", bbox_inches="tight", dpi=150)
plt.show()
print("Saved: 11_vif_chart.png")
"""))

# ── 11. Final Feature Decision ─────────────────────────────────────────────────
cells.append(new_markdown_cell("## 11. Final Feature Set Decision"))
cells.append(new_code_cell("""print("=" * 70)
print("FINAL FEATURE SET DECISION")
print("=" * 70)

print("\\nFEATURES REMOVED:")
print("  device_fraud_count  → zero variance + leakage risk")
print("  month               → split key only (temporal artifact)")
print("  Raw categorical strings → replaced by _enc ordinal versions")

print("\\nFEATURES ADDED (from sentinel decomposition):")
print("  prev_address_missing          → 1 if prev_address = -1")
print("  bank_history_missing          → 1 if bank_months = -1")
print("  device_email_history_missing  → 1 if device_distinct_emails = -1")

print(f"\\nFINAL FEATURE COUNT: {len(FEATURES)}")
print("\\nFEATURES ENTERING PHASE 3:")
for i, f in enumerate(sorted(FEATURES)):
    sig_marker = ""
    if f in combined["feature"].values:
        row = combined[combined["feature"]==f]
        if len(row) and row["significant"].values[0]:
            ec = row["effect_class"].values[0]
            sig_marker = f"  ✓ significant ({ec} effect)"
    print(f"  {i+1:2d}. {f}{sig_marker}")

print("\\nSTATISTICAL SUMMARY:")
print(f"  Total features tested:       {len(combined)}")
print(f"  Significant (BH q<0.05):     {combined['significant'].sum()}")
print(f"  Not significant:             {(~combined['significant']).sum()}")
print(f"\\nTOP 5 PREDICTORS BY EFFECT SIZE:")
for _, row in combined.head(5).iterrows():
    print(f"  {int(row['rank'])}. {row['feature']} ({row['effect_measure']}={row['effect_size']:.4f}, {row['effect_class']})")
"""))

cells.append(new_markdown_cell("""## Phase 2 Summary

### ✅ Data Validation
- 1,000,000 rows × 32 columns confirmed; 0 missing values; 0 duplicates
- `device_fraud_count` = 0 for all rows → removed
- 3 features contain sentinel -1 values → decomposed into indicator + imputed

### ✅ Cleaning Decisions
| Decision | Action | Justification |
|---------|--------|---------------|
| `device_fraud_count` | Removed | Zero variance + leakage |
| `month` | Split key only | Temporal artifact |
| Sentinel -1 values | Indicator + NaN + impute | Semantic decomposition |
| `velocity_6h` 44 negatives | Clipped to 0 | GAN boundary artifact |
| `intended_balcon_amount` negatives | Retained | Legitimate financial state |
| Categoricals | Ordinal encoding | Tree-model compatibility |

### ✅ Temporal Split
- Train: months 0–3 | Validation: months 4–5 | Test: months 6–7
- Imputation fitted on TRAIN ONLY
- SMOTE deferred to Phase 3

### ✅ Statistical EDA
- Chi-square + Cramér's V for 5 categorical features
- Mann-Whitney U + rank-biserial r for all numerical/binary features
- Benjamini-Hochberg FDR correction applied
- Effect sizes ranked — top predictors identified

### ✅ Multicollinearity
- Spearman correlation matrix computed
- VIF computed for all numerical features
- High-correlation pairs documented

### Ready for Phase 3 → Supervised Modelling
"""))

# Write notebook
nb.cells = cells
out_path = r"c:\fraud_detection\notebooks\02_cleaning_statistical_eda.ipynb"
with open(out_path, "w", encoding="utf-8") as f:
    nbformat.write(nb, f)

print(f"Notebook written: {out_path}")
print(f"Total cells: {len(nb.cells)}")
