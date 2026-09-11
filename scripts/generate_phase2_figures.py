"""
Generate Phase 2 figures from saved parquet and CSV files.
Saves 6 publication-quality PNG files to figures/phase2/
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
from pathlib import Path
import warnings
warnings.filterwarnings("ignore")

SEED   = 42
TARGET = "fraud_bool"
MONTH  = "month"

ROOT    = Path(r"c:\fraud_detection")
PROC    = ROOT / "data" / "processed"
RES     = ROOT / "research"
FIG_DIR = ROOT / "figures" / "phase2"
FIG_DIR.mkdir(parents=True, exist_ok=True)

PALETTE = {"fraud": "#E63946", "legit": "#457B9D", "neutral": "#A8DADC",
           "accent": "#2A9D8F", "warn": "#F4A261"}

sns.set_theme(style="whitegrid", font_scale=1.1)
plt.rcParams.update({"figure.dpi": 130,
                     "axes.spines.top":   False,
                     "axes.spines.right": False})

# ── Load data ────────────────────────────────────────────────────────────────
print("Loading data ...")
train = pd.read_parquet(PROC / "train.parquet")
val   = pd.read_parquet(PROC / "validation.parquet")
test  = pd.read_parquet(PROC / "test.parquet")

raw = pd.read_csv(ROOT / "data" / "raw" / "Base.csv")
train_raw = raw[raw[MONTH].isin([0,1,2,3])]
tr_fraud  = train[train[TARGET]==1]
tr_legit  = train[train[TARGET]==0]

FEATURES = [c for c in train.columns if c not in [TARGET, MONTH]]
cat_enc_cols = ["payment_type_enc","employment_status_enc","housing_status_enc","source_enc","device_os_enc"]
cat_raw_cols = ["payment_type","employment_status","housing_status","source","device_os"]

# Wait for statistical_results.csv to exist
import time
for _ in range(60):   # max 60s
    if (RES / "statistical_results.csv").exists():
        break
    time.sleep(1)

stats = pd.read_csv(RES / "statistical_results.csv") if (RES / "statistical_results.csv").exists() else None
print(f"Stats loaded: {len(stats)} features" if stats is not None else "Stats not yet available — plotting what we can")

# ═══════════════════════════════════════════════════════════════════════════════
# Figure 06 — Effect size ranking
# ═══════════════════════════════════════════════════════════════════════════════
if stats is not None:
    TOP_N = 20
    pdf = stats.head(TOP_N).copy()
    colors = [PALETTE["fraud"] if sig else PALETTE["neutral"] for sig in pdf["significant"]]

    fig, ax = plt.subplots(figsize=(11, 9))
    bars = ax.barh(pdf["feature"][::-1], pdf["abs_effect"][::-1],
                   color=list(reversed(colors)), edgecolor="white", linewidth=0.8)
    for bar, v in zip(bars, pdf["abs_effect"][::-1]):
        ax.text(v + 0.003, bar.get_y() + bar.get_height()/2,
                f"{v:.4f}", va="center", ha="left", fontsize=9)

    sig_patch   = mpatches.Patch(color=PALETTE["fraud"],   label="Significant (BH FDR q<0.05)")
    insig_patch = mpatches.Patch(color=PALETTE["neutral"], label="Not significant")
    ax.legend(handles=[sig_patch, insig_patch], fontsize=10, loc="lower right")
    ax.set_xlabel("Absolute Effect Size  (Cramér's V  |  Rank-biserial |r|)", fontsize=11)
    ax.set_title(f"Feature Effect Size Ranking — Top {TOP_N} Predictors\n"
                 "(Training set months 0–3, BH-corrected)",
                 fontsize=13, fontweight="bold")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "06_effect_size_ranking.png", bbox_inches="tight", dpi=150)
    plt.close()
    print("Saved: 06_effect_size_ranking.png")

# ═══════════════════════════════════════════════════════════════════════════════
# Figure 07 — Fraud rate by categorical features
# ═══════════════════════════════════════════════════════════════════════════════
fig, axes = plt.subplots(2, 3, figsize=(16, 10))
axes = axes.flatten()

for idx, col in enumerate(cat_raw_cols):
    ax = axes[idx]
    gr = train_raw.groupby(col)[TARGET].mean().sort_values(ascending=False) * 100
    overall = train_raw[TARGET].mean() * 100
    bar_colors = [PALETTE["fraud"] if v > overall else PALETTE["legit"] for v in gr.values]
    bars = ax.bar(gr.index, gr.values, color=bar_colors, edgecolor="white", linewidth=0.8, width=0.6)
    ax.axhline(overall, color="black", linestyle="--", linewidth=1.5, label=f"Overall: {overall:.2f}%")
    for bar, v in zip(bars, gr.values):
        ax.text(bar.get_x() + bar.get_width()/2, v + 0.04,
                f"{v:.2f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_title(f"Fraud rate by {col}", fontsize=11, fontweight="bold")
    ax.set_ylabel("Fraud rate (%)")
    ax.legend(fontsize=8)
    ax.tick_params(axis="x", rotation=20)

axes[5].set_visible(False)
plt.suptitle("Fraud Rate by Categorical Features (Training Set, Months 0–3)",
             fontsize=13, fontweight="bold", y=1.01)
plt.tight_layout()
plt.savefig(FIG_DIR / "07_categorical_fraud_rates.png", bbox_inches="tight", dpi=150)
plt.close()
print("Saved: 07_categorical_fraud_rates.png")

# ═══════════════════════════════════════════════════════════════════════════════
# Figure 08 — Top numerical predictors distributions
# ═══════════════════════════════════════════════════════════════════════════════
# Pick top 8 numerical/binary features by effect size
if stats is not None:
    top_num_feats = stats[stats["type"].isin(["Numerical","Binary"])].head(8)["feature"].tolist()
else:
    top_num_feats = ["credit_risk_score","proposed_credit_limit","prev_address_months_count",
                     "has_other_cards","phone_home_valid","keep_alive_session",
                     "income","name_email_similarity"]

fig, axes = plt.subplots(4, 2, figsize=(14, 18))
axes = axes.flatten()

for i, col in enumerate(top_num_feats):
    if col not in train.columns:
        continue
    ax = axes[i]
    fx = tr_fraud[col].dropna()
    lx = tr_legit[col].dropna().sample(min(15000, len(tr_legit)), random_state=SEED)
    ax.hist(lx, bins=55, density=True, alpha=0.6, color=PALETTE["legit"], label=f"Legit", edgecolor="none")
    ax.hist(fx, bins=55, density=True, alpha=0.75, color=PALETTE["fraud"], label=f"Fraud", edgecolor="none")
    if stats is not None and col in stats["feature"].values:
        eff  = float(stats.loc[stats["feature"]==col, "abs_effect"].values[0])
        cls  = stats.loc[stats["feature"]==col, "effect_class"].values[0]
        ax.set_title(f"{col}\n|r|={eff:.4f}  ({cls})", fontsize=10, fontweight="bold")
    else:
        ax.set_title(col, fontsize=10, fontweight="bold")
    ax.legend(fontsize=8)
    ax.set_ylabel("Density")

plt.suptitle("Top Numerical Predictors: Fraud vs Legitimate Distributions (Training Set)",
             fontsize=13, fontweight="bold", y=1.01)
plt.tight_layout()
plt.savefig(FIG_DIR / "08_numerical_distributions.png", bbox_inches="tight", dpi=150)
plt.close()
print("Saved: 08_numerical_distributions.png")

# ═══════════════════════════════════════════════════════════════════════════════
# Figure 09 — Correlation matrix
# ═══════════════════════════════════════════════════════════════════════════════
corr_num_cols = [c for c in FEATURES if c not in cat_enc_cols]
corr_mat = train[corr_num_cols + [TARGET]].corr(method="spearman")

fig, ax = plt.subplots(figsize=(18, 14))
mask = np.triu(np.ones_like(corr_mat, dtype=bool), k=1)
sns.heatmap(corr_mat.round(2), mask=mask, annot=True, fmt=".2f",
            cmap="RdBu_r", center=0, vmin=-1, vmax=1,
            linewidths=0.4, linecolor="white",
            annot_kws={"size": 7}, cbar_kws={"shrink": 0.6},
            square=True, ax=ax)
ax.set_title("Spearman Correlation Matrix — Numerical Features (Training Set)",
             fontsize=13, fontweight="bold", pad=12)
plt.tight_layout()
plt.savefig(FIG_DIR / "09_correlation_matrix.png", bbox_inches="tight", dpi=150)
plt.close()
print("Saved: 09_correlation_matrix.png")

# ═══════════════════════════════════════════════════════════════════════════════
# Figure 10 — Temporal split summary
# ═══════════════════════════════════════════════════════════════════════════════
split_info = {
    "Train\n(months 0–3)": train,
    "Validation\n(months 4–5)": val,
    "Test\n(months 6–7)": test,
}
names  = list(split_info.keys())
rates  = [d[TARGET].mean() * 100 for d in split_info.values()]
ns     = [len(d) for d in split_info.values()]
bar_c  = [PALETTE["legit"], PALETTE["neutral"], PALETTE["fraud"]]

fig, axes = plt.subplots(1, 2, figsize=(13, 5))
axes[0].bar(names, rates, color=bar_c, edgecolor="white", linewidth=1.2, width=0.5)
for x, r in enumerate(rates):
    axes[0].text(x, r + 0.03, f"{r:.3f}%", ha="center", va="bottom", fontsize=12, fontweight="bold")
axes[0].set_title("Fraud Rate per Split", fontsize=12, fontweight="bold")
axes[0].set_ylabel("Fraud Rate (%)")
axes[0].set_ylim(0, max(rates) * 1.3)

axes[1].bar(names, ns, color=bar_c, edgecolor="white", linewidth=1.2, width=0.5)
for x, n in enumerate(ns):
    axes[1].text(x, n + 2000, f"{n:,}", ha="center", va="bottom", fontsize=12, fontweight="bold")
axes[1].set_title("Observations per Split", fontsize=12, fontweight="bold")
axes[1].set_ylabel("Count")
axes[1].yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:,.0f}"))
axes[1].set_ylim(0, max(ns) * 1.15)

plt.suptitle("Temporal Split — Class Distribution and Volume", fontsize=13, fontweight="bold")
plt.tight_layout()
plt.savefig(FIG_DIR / "10_temporal_split.png", bbox_inches="tight", dpi=150)
plt.close()
print("Saved: 10_temporal_split.png")

# ═══════════════════════════════════════════════════════════════════════════════
# Figure 11 — VIF chart (if VIF file exists)
# ═══════════════════════════════════════════════════════════════════════════════
vif_path = RES / "vif_report.csv"
for _ in range(60):
    if vif_path.exists():
        break
    time.sleep(1)

if vif_path.exists():
    vif_df = pd.read_csv(vif_path)
    vif_plot = vif_df.sort_values("VIF", ascending=True).tail(20)
    colors_v = ["#E63946" if v>10 else "#F4A261" if v>=5 else "#2A9D8F" for v in vif_plot["VIF"]]

    fig, ax = plt.subplots(figsize=(9, 7))
    bars = ax.barh(vif_plot["feature"], vif_plot["VIF"], color=colors_v, edgecolor="white")
    ax.axvline(5,  color="#F4A261", linestyle="--", linewidth=1.5, label="VIF=5 (moderate)")
    ax.axvline(10, color="#E63946", linestyle="--", linewidth=1.5, label="VIF=10 (high)")
    for bar, v in zip(bars, vif_plot["VIF"]):
        ax.text(v + 0.05, bar.get_y() + bar.get_height()/2,
                f"{v:.1f}", va="center", fontsize=9)
    ax.set_xlabel("Variance Inflation Factor (VIF)")
    ax.set_title("Variance Inflation Factor — Numerical Features (Training Set)",
                 fontsize=12, fontweight="bold")
    ax.legend(fontsize=9)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "11_vif_chart.png", bbox_inches="tight", dpi=150)
    plt.close()
    print("Saved: 11_vif_chart.png")

print("\nAll Phase 2 figures generated in figures/phase2/")
