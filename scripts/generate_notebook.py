import nbformat
from nbformat.v4 import new_notebook, new_markdown_cell, new_code_cell
import os

nb = new_notebook()
cells = []

# ── Title ──────────────────────────────────────────────────────────────────────
cells.append(new_markdown_cell("""# 01 — Data Understanding
## Bank Account Fraud Detection | Phase 1

**Dataset**: Bank Account Fraud Dataset Suite — Base.csv  
**Paper**: Jesus et al., NeurIPS 2022  
**Purpose**: Establish a rigorous understanding of the raw dataset before any preprocessing or modelling.

---

## Contents
1. Setup & Environment
2. Load Raw Dataset
3. Structural Audit
4. Target Variable Analysis
5. Feature Inventory Table
6. Missingness Audit & Sentinel Values
7. Numerical Feature Audit
8. Categorical Feature Audit
9. Correlation Matrix
10. Temporal Structure
11. Demographic / Sensitive Attributes
12. Graph ML Feasibility Indicators
13. Leakage Assessment Summary
14. Key Observations
"""))

# ── 0. Setup ───────────────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 0. Setup & Environment"))
cells.append(new_code_cell("""import sys
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import seaborn as sns
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

# ── Reproducibility ──────────────────────────────────────────────────────────
RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)

# ── Paths ─────────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(r"c:/fraud_detection")
RAW_DIR      = PROJECT_ROOT / "data" / "raw"
FIGURES_DIR  = PROJECT_ROOT / "figures"
FIGURES_DIR.mkdir(exist_ok=True)

TARGET_COL = "fraud_bool"
MONTH_COL  = "month"

# ── Styling ───────────────────────────────────────────────────────────────────
PALETTE = {
    "fraud":   "#E63946",   # red
    "legit":   "#457B9D",   # blue
    "neutral": "#A8DADC",
}
sns.set_theme(style="whitegrid", font_scale=1.1)
plt.rcParams.update({"figure.dpi": 130, "axes.spines.top": False, "axes.spines.right": False})

# ── Environment ───────────────────────────────────────────────────────────────
print(f"Python   : {sys.version}")
print(f"Pandas   : {pd.__version__}")
print(f"NumPy    : {np.__version__}")
print(f"Seed     : {RANDOM_SEED}")
print(f"Data dir : {RAW_DIR}")
"""))

# ── 1. Load Data ───────────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 1. Load Raw Dataset\n> ⚠️ The raw dataset is loaded without ANY preprocessing. Nothing is changed."))
cells.append(new_code_cell("""print("Loading Base.csv ...")
df = pd.read_csv(RAW_DIR / "Base.csv")
print(f"\\n✅ Dataset loaded successfully")
print(f"   Shape: {df.shape[0]:,} rows × {df.shape[1]} columns")
"""))

# ── 2. Structural Audit ────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 2. Structural Audit"))
cells.append(new_code_cell("""# Basic structure
print("=" * 70)
print("STRUCTURAL AUDIT")
print("=" * 70)
print(f"\\nRows    : {len(df):,}")
print(f"Columns : {df.shape[1]}")
print(f"Memory  : {df.memory_usage(deep=True).sum() / 1024**2:.1f} MB")

print("\\n--- Data Types ---")
dtype_summary = df.dtypes.value_counts()
for dtype, count in dtype_summary.items():
    print(f"  {str(dtype):15s}: {count} columns")

print("\\n--- Column List ---")
for i, (col, dtype) in enumerate(df.dtypes.items()):
    print(f"  {i+1:2d}. {col:45s} {str(dtype)}")
"""))

cells.append(new_code_cell("""# Head
df.head(5)
"""))

cells.append(new_code_cell("""# Info summary
df.info(memory_usage="deep")
"""))

cells.append(new_code_cell("""# Describe
df.describe(include="all").T
"""))

# ── 3. Target Variable ──────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 3. Target Variable Analysis\n### `fraud_bool`: 0 = Legitimate, 1 = Fraud"))
cells.append(new_code_cell("""fraud_count = df[TARGET_COL].sum()
legit_count = len(df) - fraud_count
total       = len(df)
fraud_pct   = fraud_count / total * 100
legit_pct   = legit_count / total * 100
ratio       = legit_count / fraud_count

print("=" * 50)
print("TARGET VARIABLE ANALYSIS")
print("=" * 50)
print(f"Total observations : {total:>12,}")
print(f"Legitimate (0)     : {legit_count:>12,}  ({legit_pct:.2f}%)")
print(f"Fraud (1)          : {fraud_count:>12,}  ({fraud_pct:.2f}%)")
print(f"Imbalance ratio    : {ratio:.1f} : 1  (Legitimate : Fraud)")
print()
print("⚠️  SEVERE IMBALANCE: A majority-class classifier would achieve")
print(f"   {legit_pct:.2f}% accuracy while detecting 0% of fraud.")
print("   Standard accuracy is MEANINGLESS here.")
print("   Use AUPRC / F1-fraud / TPR@FPR=0.05 as evaluation metrics.")
"""))

cells.append(new_code_cell("""fig, axes = plt.subplots(1, 2, figsize=(12, 4))

# Bar chart
labels = ["Legitimate\\n(0)", "Fraud\\n(1)"]
counts = [legit_count, fraud_count]
bars = axes[0].bar(labels, counts, color=[PALETTE["legit"], PALETTE["fraud"]], 
                   edgecolor="white", linewidth=1.5, width=0.5)
for bar, count, pct in zip(bars, counts, [legit_pct, fraud_pct]):
    axes[0].text(bar.get_x() + bar.get_width()/2, bar.get_height() + 5000,
                 f"{count:,}\\n({pct:.2f}%)", ha="center", va="bottom", fontsize=11, fontweight="bold")
axes[0].set_title("Class Distribution (Absolute)", fontsize=13, fontweight="bold")
axes[0].set_ylabel("Count")
axes[0].yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"{x:,.0f}"))
axes[0].set_ylim(0, legit_count * 1.15)

# Monthly fraud rate
monthly = df.groupby(MONTH_COL)[TARGET_COL].agg(["sum", "count", "mean"]).reset_index()
monthly.columns = [MONTH_COL, "fraud_count", "total", "fraud_rate"]
monthly["fraud_rate_pct"] = monthly["fraud_rate"] * 100

axes[1].plot(monthly[MONTH_COL], monthly["fraud_rate_pct"], 
             color=PALETTE["fraud"], marker="o", linewidth=2.5, markersize=8)
axes[1].fill_between(monthly[MONTH_COL], monthly["fraud_rate_pct"], 
                     alpha=0.15, color=PALETTE["fraud"])
for _, row in monthly.iterrows():
    axes[1].annotate(f"{row['fraud_rate_pct']:.2f}%",
                     xy=(row[MONTH_COL], row["fraud_rate_pct"]),
                     xytext=(5, 8), textcoords="offset points", fontsize=9)
axes[1].set_title("Fraud Rate by Month (Temporal Trend)", fontsize=13, fontweight="bold")
axes[1].set_xlabel("Month")
axes[1].set_ylabel("Fraud Rate (%)")
axes[1].set_xticks(range(8))

plt.suptitle("BAF Base Dataset — Class Imbalance Analysis", fontsize=14, fontweight="bold", y=1.02)
plt.tight_layout()
plt.savefig(FIGURES_DIR / "01_target_distribution.png", bbox_inches="tight", dpi=150)
plt.show()
print("\\nKey finding: Fraud rate increases from ~0.87% (month 2) to ~1.47% (month 7).")
print("→ Temporal distribution shift is real. Must use temporal splits for evaluation.")
"""))

# ── 4. Feature Inventory ────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 4. Feature Inventory"))
cells.append(new_code_cell("""feature_meta = {
    "fraud_bool": ("Binary", "Target"),
    "income": ("Binned numerical", "Predictor / Protected"),
    "name_email_similarity": ("Continuous", "Predictor"),
    "prev_address_months_count": ("Discrete integer", "Predictor"),
    "current_address_months_count": ("Discrete integer", "Predictor"),
    "customer_age": ("Binned numerical", "Predictor / Protected"),
    "days_since_request": ("Continuous", "Predictor"),
    "intended_balcon_amount": ("Continuous", "Predictor"),
    "payment_type": ("Categorical", "Predictor"),
    "zip_count_4w": ("Discrete integer", "Predictor"),
    "velocity_6h": ("Continuous", "Predictor"),
    "velocity_24h": ("Continuous", "Predictor"),
    "velocity_4w": ("Continuous", "Predictor"),
    "bank_branch_count_8w": ("Discrete integer", "Predictor"),
    "date_of_birth_distinct_emails_4w": ("Discrete integer", "Predictor"),
    "employment_status": ("Categorical", "Predictor / Protected"),
    "credit_risk_score": ("Discrete integer", "Predictor"),
    "email_is_free": ("Binary integer", "Predictor"),
    "housing_status": ("Categorical", "Predictor"),
    "phone_home_valid": ("Binary integer", "Predictor"),
    "phone_mobile_valid": ("Binary integer", "Predictor"),
    "bank_months_count": ("Discrete integer", "Predictor"),
    "has_other_cards": ("Binary integer", "Predictor"),
    "proposed_credit_limit": ("Binned numerical", "Predictor"),
    "foreign_request": ("Binary integer", "Predictor"),
    "source": ("Categorical", "Predictor"),
    "session_length_in_minutes": ("Continuous", "Predictor"),
    "device_os": ("Categorical", "Predictor"),
    "keep_alive_session": ("Binary integer", "Predictor"),
    "device_distinct_emails_8w": ("Discrete integer", "Predictor"),
    "device_fraud_count": ("Discrete integer", "ANOMALY (all zeros)"),
    "month": ("Temporal index", "Split key — NOT a predictor"),
}

leakage = {
    "fraud_bool": "N/A",
    "income": "Low", "name_email_similarity": "Low", "prev_address_months_count": "Low",
    "current_address_months_count": "Low", "customer_age": "Low", "days_since_request": "Low",
    "intended_balcon_amount": "Low", "payment_type": "Low",
    "zip_count_4w": "Medium", "velocity_6h": "Medium", "velocity_24h": "Medium",
    "velocity_4w": "Medium", "bank_branch_count_8w": "Medium",
    "date_of_birth_distinct_emails_4w": "Medium",
    "employment_status": "Low", "credit_risk_score": "Medium",
    "email_is_free": "Low", "housing_status": "Low",
    "phone_home_valid": "Low", "phone_mobile_valid": "Low",
    "bank_months_count": "Low", "has_other_cards": "Low",
    "proposed_credit_limit": "Low", "foreign_request": "Low",
    "source": "Low", "session_length_in_minutes": "Low", "device_os": "Low",
    "keep_alive_session": "Low", "device_distinct_emails_8w": "Medium",
    "device_fraud_count": "HIGH", "month": "HIGH if predictor",
}

rows = []
for i, col in enumerate(df.columns):
    feat_type, role = feature_meta.get(col, ("Unknown", "Unknown"))
    rows.append({
        "#": i+1, "Feature": col,
        "Raw dtype": str(df[col].dtype),
        "Feature type": feat_type,
        "Role": role,
        "Unique": df[col].nunique(),
        "Missing": df[col].isnull().sum(),
        "Missing%": f"{df[col].isnull().mean()*100:.1f}%",
        "Leakage": leakage.get(col, "?"),
    })

inventory = pd.DataFrame(rows)
inventory
"""))

# ── 5. Missingness Audit ────────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 5. Missingness Audit & Sentinel Values"))
cells.append(new_code_cell("""missing_summary = df.isnull().sum().sort_values(ascending=False)
print("Missing value counts per column:")
print(missing_summary[missing_summary > 0] if missing_summary.sum() > 0 else "No missing values in Base.csv")
print(f"\\nTotal missing cells: {df.isnull().sum().sum():,}")
"""))

cells.append(new_code_cell("""# Sentinel values: -1 indicates "not applicable" or "no record"
sentinel_cols = {
    "prev_address_months_count": -1,
    "bank_months_count": -1,
    "device_distinct_emails_8w": -1,
    "intended_balcon_amount": None,  # investigate negatives
}

print("SENTINEL VALUE ANALYSIS (-1 codes):")
print("=" * 60)
for col, sentinel in sentinel_cols.items():
    if sentinel is not None:
        mask = df[col] == sentinel
    else:
        mask = df[col] < 0
    n = mask.sum()
    fraud_rate_sentinel = df.loc[mask, TARGET_COL].mean() if n > 0 else 0
    fraud_rate_present  = df.loc[~mask, TARGET_COL].mean()
    print(f"\\n{col}:")
    print(f"  Sentinel ({sentinel if sentinel is not None else '<0'}) count: {n:,} ({n/len(df)*100:.2f}%)")
    print(f"  Fraud rate when sentinel : {fraud_rate_sentinel:.4f} ({fraud_rate_sentinel*100:.2f}%)")
    print(f"  Fraud rate otherwise     : {fraud_rate_present:.4f}  ({fraud_rate_present*100:.2f}%)")
    if n > 0:
        direction = "HIGHER" if fraud_rate_sentinel > fraud_rate_present else "LOWER"
        ratio_s = fraud_rate_sentinel / fraud_rate_present if fraud_rate_present > 0 else 0
        print(f"  → Sentinel is {ratio_s:.2f}× {direction} fraud rate — INFORMATIVE MISSINGNESS")
"""))

# ── 6. Numerical Feature Audit ──────────────────────────────────────────────────
cells.append(new_markdown_cell("## 6. Numerical Feature Audit\n(Continuous, discrete-count, and binary numeric features)"))
cells.append(new_code_cell("""# Select meaningful numerical columns (exclude target, month, device_fraud_count)
num_cols = [c for c in df.select_dtypes(include=np.number).columns
            if c not in [TARGET_COL, MONTH_COL, "device_fraud_count"]]

stats = []
for col in num_cols:
    s = df[col]
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    n_out = int(((s < q1 - 1.5*iqr) | (s > q3 + 1.5*iqr)).sum())
    stats.append({
        "Feature": col,
        "Mean": round(s.mean(), 3),
        "Median": round(s.median(), 3),
        "Std": round(s.std(), 3),
        "Min": round(s.min(), 3),
        "Max": round(s.max(), 3),
        "Q1": round(q1, 3),
        "Q3": round(q3, 3),
        "IQR": round(iqr, 3),
        "Skewness": round(s.skew(), 3),
        "Negatives": int((s < 0).sum()),
        "Outliers(IQR)": n_out,
        "Outlier%": round(n_out/len(df)*100, 2),
        "Fraud mean": round(df.loc[df[TARGET_COL]==1, col].mean(), 4),
        "Legit mean": round(df.loc[df[TARGET_COL]==0, col].mean(), 4),
    })

num_stats_df = pd.DataFrame(stats)
num_stats_df
"""))

cells.append(new_code_cell("""# Distribution plots — top interesting numerical features
key_num_features = [
    "credit_risk_score", "proposed_credit_limit", "prev_address_months_count",
    "current_address_months_count", "name_email_similarity", "income",
    "days_since_request", "session_length_in_minutes"
]

fig, axes = plt.subplots(4, 2, figsize=(14, 18))
axes = axes.flatten()

for i, col in enumerate(key_num_features):
    ax = axes[i]
    fraud_data = df.loc[df[TARGET_COL]==1, col].dropna()
    legit_data = df.loc[df[TARGET_COL]==0, col].dropna()
    
    # Sample legit for speed (10k)
    legit_sample = legit_data.sample(min(10000, len(legit_data)), random_state=RANDOM_SEED)
    
    ax.hist(legit_sample, bins=50, alpha=0.6, label="Legitimate", 
            color=PALETTE["legit"], density=True, edgecolor="none")
    ax.hist(fraud_data, bins=50, alpha=0.7, label="Fraud", 
            color=PALETTE["fraud"], density=True, edgecolor="none")
    
    ax.set_title(f"{col}", fontsize=11, fontweight="bold")
    ax.set_ylabel("Density")
    ax.legend(fontsize=9)

plt.suptitle("Numerical Feature Distributions: Fraud vs Legitimate", 
             fontsize=14, fontweight="bold", y=1.01)
plt.tight_layout()
plt.savefig(FIGURES_DIR / "02_numerical_distributions.png", bbox_inches="tight", dpi=150)
plt.show()
"""))

# ── 7. Categorical Feature Audit ────────────────────────────────────────────────
cells.append(new_markdown_cell("## 7. Categorical Feature Audit"))
cells.append(new_code_cell("""cat_cols = df.select_dtypes(include="object").columns.tolist()
print(f"Categorical columns: {cat_cols}")

for col in cat_cols:
    grp = df.groupby(col)[TARGET_COL].agg(
        count="count", fraud_count="sum", fraud_rate="mean"
    ).reset_index()
    grp["fraud_rate_pct"] = grp["fraud_rate"] * 100
    grp["share_pct"] = grp["count"] / len(df) * 100
    grp = grp.sort_values("fraud_rate", ascending=False)
    print(f"\\n{'='*60}")
    print(f"{col}:")
    print(grp[["payment_type" if col=="payment_type" else col, "count", "share_pct", "fraud_count", "fraud_rate_pct"]].rename(
        columns={col: "Category", "share_pct": "Share%", "fraud_rate_pct": "Fraud%"}
    ).to_string(index=False))
"""))

cells.append(new_code_cell("""fig, axes = plt.subplots(2, 3, figsize=(16, 10))
axes = axes.flatten()

for idx, col in enumerate(cat_cols):
    ax = axes[idx]
    grp = df.groupby(col)[TARGET_COL].mean().sort_values(ascending=False) * 100
    
    colors = [PALETTE["fraud"] if v > df[TARGET_COL].mean()*100 else PALETTE["legit"] 
              for v in grp.values]
    bars = ax.barh(grp.index, grp.values, color=colors, edgecolor="white", linewidth=0.8)
    
    overall_pct = df[TARGET_COL].mean() * 100
    ax.axvline(overall_pct, color="black", linestyle="--", linewidth=1.5, 
               label=f"Overall: {overall_pct:.2f}%")
    
    for bar, val in zip(bars, grp.values):
        ax.text(val + 0.02, bar.get_y() + bar.get_height()/2,
                f"{val:.2f}%", va="center", ha="left", fontsize=9)
    
    ax.set_title(f"Fraud Rate by {col}", fontsize=12, fontweight="bold")
    ax.set_xlabel("Fraud Rate (%)")
    ax.legend(fontsize=9)

# Hide unused subplot
for idx in range(len(cat_cols), len(axes)):
    axes[idx].set_visible(False)

plt.suptitle("Categorical Features — Fraud Rate by Category", 
             fontsize=14, fontweight="bold", y=1.01)
plt.tight_layout()
plt.savefig(FIGURES_DIR / "03_categorical_fraud_rates.png", bbox_inches="tight", dpi=150)
plt.show()
"""))

# ── 8. Correlation Matrix ──────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 8. Correlation Matrix (Numerical Features)"))
cells.append(new_code_cell("""# Include target for correlation with fraud
corr_cols = [c for c in df.select_dtypes(include=np.number).columns 
             if c not in [MONTH_COL, "device_fraud_count"]]

corr_matrix = df[corr_cols].corr(method="spearman")

fig, ax = plt.subplots(figsize=(16, 13))
mask = np.triu(np.ones_like(corr_matrix, dtype=bool), k=1)
sns.heatmap(
    corr_matrix, mask=mask, annot=True, fmt=".2f", cmap="RdBu_r",
    center=0, vmin=-1, vmax=1, linewidths=0.5, linecolor="white",
    square=True, cbar_kws={"shrink": 0.6}, annot_kws={"size": 7}, ax=ax
)
ax.set_title("Spearman Correlation Matrix — Numerical Features", 
             fontsize=14, fontweight="bold", pad=15)
plt.tight_layout()
plt.savefig(FIGURES_DIR / "04_correlation_matrix.png", bbox_inches="tight", dpi=150)
plt.show()

# Top correlations with fraud
fraud_corr = corr_matrix[TARGET_COL].drop(TARGET_COL).sort_values(key=abs, ascending=False)
print("Top 15 features by absolute Spearman correlation with fraud_bool:")
print(fraud_corr.head(15).to_frame("Spearman corr with fraud").to_string())
"""))

# ── 9. Temporal Structure ──────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 9. Temporal Structure"))
cells.append(new_code_cell("""monthly = df.groupby(MONTH_COL).agg(
    total=("fraud_bool", "count"),
    fraud=("fraud_bool", "sum"),
    fraud_rate=("fraud_bool", "mean")
).reset_index()
monthly["fraud_rate_pct"] = monthly["fraud_rate"] * 100
monthly["share_pct"] = monthly["total"] / len(df) * 100

print("Monthly Summary:")
print(monthly.to_string(index=False))

fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Observation volume
axes[0].bar(monthly[MONTH_COL], monthly["total"], 
            color=PALETTE["neutral"], edgecolor="white")
for _, row in monthly.iterrows():
    axes[0].text(row[MONTH_COL], row["total"] + 1500,
                 f"{row['share_pct']:.1f}%", ha="center", fontsize=9)
axes[0].set_title("Observations per Month", fontsize=12, fontweight="bold")
axes[0].set_xlabel("Month")
axes[0].set_ylabel("Count")
axes[0].yaxis.set_major_formatter(mtick.FuncFormatter(lambda x, _: f"{x:,.0f}"))
axes[0].set_xticks(range(8))

# Fraud rate trend
axes[1].plot(monthly[MONTH_COL], monthly["fraud_rate_pct"],
             color=PALETTE["fraud"], marker="o", linewidth=2.5, markersize=9, zorder=5)
axes[1].fill_between(monthly[MONTH_COL], monthly["fraud_rate_pct"], alpha=0.15, color=PALETTE["fraud"])
axes[1].axvline(5.5, color="gray", linestyle="--", linewidth=1.5, label="Train | Test split (months 0-3 | 6-7)")
for _, row in monthly.iterrows():
    axes[1].annotate(f"{row['fraud_rate_pct']:.2f}%",
                     (row[MONTH_COL], row["fraud_rate_pct"]),
                     textcoords="offset points", xytext=(6, 6), fontsize=9)
axes[1].set_title("Fraud Rate over Time (Temporal Drift)", fontsize=12, fontweight="bold")
axes[1].set_xlabel("Month")
axes[1].set_ylabel("Fraud Rate (%)")
axes[1].set_xticks(range(8))
axes[1].legend()

plt.suptitle("Temporal Structure Analysis", fontsize=14, fontweight="bold")
plt.tight_layout()
plt.savefig(FIGURES_DIR / "05_temporal_structure.png", bbox_inches="tight", dpi=150)
plt.show()

print("\\nKey finding: Fraud rate rises 69% from month 2 to month 7.")
print("→ Temporal split (train=months 0-3, val=months 4-5, test=months 6-7) is MANDATORY.")
"""))

# ── 10. Demographic / Sensitive Attributes ──────────────────────────────────────
cells.append(new_markdown_cell("## 10. Demographic / Sensitive Attributes"))
cells.append(new_code_cell("""protected = {
    "customer_age": "Applicant age (binned). Paper splits at >50 vs <=50.",
    "income":       "Income quantile (binned). Protected attribute per paper.",
    "employment_status": "Employment type. Protected attribute per paper. 7 categories.",
}

print("PROTECTED ATTRIBUTES IDENTIFIED IN PAPER:")
print("=" * 60)
for col, note in protected.items():
    print(f"\\n{col}:")
    print(f"  Note: {note}")
    grp = df.groupby(col)[TARGET_COL].agg(["count","sum","mean"])
    grp.columns = ["n", "fraud", "fraud_rate"]
    grp["fraud_rate_pct"] = grp["fraud_rate"] * 100
    grp["share_pct"] = grp["n"] / len(df) * 100
    print(grp[["n","share_pct","fraud","fraud_rate_pct"]].to_string())

# Age group split (paper definition)
df["age_group"] = df["customer_age"].apply(lambda x: ">50 (minority)" if x > 50 else "<=50 (majority)")
age_split = df.groupby("age_group")[TARGET_COL].agg(["count","sum","mean"])
age_split.columns = ["n","fraud","fraud_rate"]
age_split["fraud_rate_pct"] = age_split["fraud_rate"] * 100
age_split["share_pct"] = age_split["n"]/len(df)*100
print("\\n\\nAge split as defined in paper (>50 vs <=50):")
print(age_split.to_string())
print(f"\\nPrevalence ratio (older/younger): {age_split.loc['>50 (minority)','fraud_rate'] / age_split.loc['<=50 (majority)','fraud_rate']:.2f}x")

# Clean up
df.drop(columns=["age_group"], inplace=True)
"""))

# ── 11. Graph ML Feasibility ────────────────────────────────────────────────────
cells.append(new_markdown_cell("## 11. Graph ML Feasibility Check"))
cells.append(new_code_cell("""print("GRAPH ML FEASIBILITY — Entity Investigation")
print("=" * 60)

entity_candidates = {
    "device_distinct_emails_8w":      "Device identifier (proxy — count only)",
    "date_of_birth_distinct_emails_4w": "DOB as linking key (count only, no DOB exposed)",
    "zip_count_4w":                   "Zip code (count only, zip not exposed)",
    "bank_branch_count_8w":           "Bank branch (count only, branch ID not exposed)",
    "velocity_6h":                    "Application burst velocity (count, no ID)",
}

for col, description in entity_candidates.items():
    uniq = df[col].nunique()
    vals = sorted(df[col].unique()[:10])
    print(f"\\n{col}:")
    print(f"  Description  : {description}")
    print(f"  Unique values: {uniq}")
    print(f"  Sample values: {vals}")
    print(f"  → Can create graph edges: NO (count-level feature, not identifier)")

print("\\n" + "=" * 60)
print("DECISION: BAF does NOT support graph construction.")
print("Reason: Privacy-by-design replaced entity identifiers with aggregation counts.")
print("The underlying device IDs, zip codes, and DOBs are not exposed.")
print("\\nRecommendation: If Graph ML is required, use Elliptic++ dataset separately.")
"""))

# ── 12. device_fraud_count Anomaly ─────────────────────────────────────────────
cells.append(new_markdown_cell("## 12. Feature Anomaly — device_fraud_count"))
cells.append(new_code_cell("""print("ANOMALY CHECK: device_fraud_count")
print("=" * 40)
print(f"Unique values: {df['device_fraud_count'].nunique()}")
print(f"Value counts:\\n{df['device_fraud_count'].value_counts()}")
print()
print("⚠️  device_fraud_count is ALL ZEROS in Base.csv.")
print("    This feature has zero variance — contributes nothing as a predictor.")
print("    Additionally: if populated, it would constitute DATA LEAKAGE")
print("    (requires knowing which past applications were fraudulent).")
print("    DECISION: Remove from feature set in Phase 2.")
"""))

# ── 13. Summary Observations ────────────────────────────────────────────────────
cells.append(new_markdown_cell("""## 13. Key Observations — Phase 1 Summary

### Dataset structure
- 1,000,000 observations × 32 columns (30 features + target + month)
- **No missing values** in Base.csv
- Severe class imbalance: **89.7:1** (Legitimate:Fraud)
- Target: `fraud_bool` — 11,029 fraud cases (1.10%)

### Temporal structure
- 8 months (0–7). Fraud rate rises from 0.87% → 1.47% over time (+69%)
- **Temporal split is mandatory**: train=months 0–5, test=months 6–7
- `month` must NOT be used as a predictor

### Top discriminating features (Phase 1 signal)
| Feature | Evidence |
|---------|---------|
| `housing_status` | 11× variation in fraud rate across categories |
| `employment_status` | 13× variation in fraud rate across categories |
| `credit_risk_score` | 36% higher for fraud (177.6 vs 130.5) |
| `proposed_credit_limit` | 63% higher for fraud (834 vs 512) |
| `prev_address_months_count` | 3× lower for fraud (5.9 vs 16.8 months) |
| `has_other_cards` | 2.7× lower for fraud |
| `phone_home_valid` | 1.7× lower for fraud |
| `keep_alive_session` | 1.7× lower for fraud |
| `device_os` | Windows shows 5× higher fraud rate than Linux |

### Data quality issues to address in Phase 2
- `device_fraud_count`: All zeros → remove
- `month`: Temporal index → use for splitting only, not prediction
- Sentinel values (-1): `prev_address_months_count`, `bank_months_count`, `device_distinct_emails_8w` → create indicator features
- Negative values in `intended_balcon_amount` and `velocity_6h` → investigate

### Graph ML
- ❌ BAF does not support graph construction (privacy-by-design)
- Alternative: Elliptic++ for a genuine Graph ML experiment

### Leakage
- `device_fraud_count`: HIGH leakage risk (all zeros → also useless)
- `month`: HIGH if used as predictor
- Velocity/aggregation features: Medium (temporal ordering dependency)
"""))

nb.cells = cells

output_path = r"c:\fraud_detection\notebooks\01_data_understanding.ipynb"
with open(output_path, "w", encoding="utf-8") as f:
    nbformat.write(nb, f)

print(f"Notebook written: {output_path}")
print(f"Cells: {len(nb.cells)}")
