import nbformat as nbf
from pathlib import Path

def append_notebook():
    nb_path = Path('notebooks/03_supervised_modelling.ipynb')
    with open(nb_path, 'r', encoding='utf-8') as f:
        nb = nbf.read(f, as_version=4)
        
    cells = nb['cells']
    
    # ---------------------------------------------------------
    # Section 12 — Random vs temporal (E8)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 12 — Random vs temporal (E8)"))
    cells.append(nbf.v4.new_code_cell("""from sklearn.model_selection import train_test_split

print("Running E8: Temporal vs Random Split Comparison...")
# Combine Train (0-3) and Val (4-5)
X_combined = pd.concat([X_train, X_val], ignore_index=True)
y_combined = pd.concat([y_train, y_val], ignore_index=True)

# Create 80/20 Random Stratified Split on the exact same data
X_r_train, X_r_val, y_r_train, y_r_val = train_test_split(
    X_combined, y_combined, test_size=0.2, random_state=SEED, stratify=y_combined
)

# Train LightGBM on Random
lgb_random = lgb.LGBMClassifier(**best_lgb_params, random_state=SEED, n_jobs=-1, n_estimators=200)
lgb_random.fit(X_r_train, y_r_train)
y_probs_r = lgb_random.predict_proba(X_r_val)[:, 1]
res_r = evaluate_predictions(y_r_val, y_probs_r)
print(f"Random Split AUPRC: {res_r['auprc']:.4f}")
print(f"Temporal Split AUPRC (from E7): {res_tuned['auprc']:.4f}")

df_e8 = pd.DataFrame([
    {"Split": "Temporal (0-3 -> 4-5)", "AUPRC": res_tuned['auprc']},
    {"Split": "Random (80/20)", "AUPRC": res_r['auprc']}
])

plt.figure(figsize=(6, 5))
sns.barplot(data=df_e8, x="Split", y="AUPRC", palette="magma")
plt.title("Performance Decay: Temporal vs Random Split (E8)")
plt.savefig(FIG_DIR / "temporal_vs_random.png")
plt.show()
"""))

    # ---------------------------------------------------------
    # Section 13 — Feature ablation (E9)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 13 — Feature ablation (E9)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E9: Feature Set Ablation...")
# Use best_lgb_params
ablation_res = []

def run_ablation(name, features_to_keep):
    X_tr_ab = X_train[features_to_keep]
    X_v_ab = X_val[features_to_keep]
    m = lgb.LGBMClassifier(**best_lgb_params, random_state=SEED, n_jobs=-1, n_estimators=100)
    m.fit(X_tr_ab, y_train)
    probs = m.predict_proba(X_v_ab)[:, 1]
    ev = evaluate_predictions(y_val, probs)
    return {"Feature Set": name, "AUPRC": ev['auprc'], "ROC-AUC": ev['roc_auc']}

# Baseline (All 32)
ablation_res.append(run_ablation("1. All Features (32)", X_train.columns))

# Remove Velocity
no_vel = [c for c in X_train.columns if "velocity" not in c]
ablation_res.append(run_ablation("2. No Velocity", no_vel))

# Remove Sentinels
no_sent = [c for c in X_train.columns if "missing" not in c]
ablation_res.append(run_ablation("3. No Sentinel Indicators", no_sent))

# Only Categoricals
cat_only = encoded_cat_cols
ablation_res.append(run_ablation("4. Only Categoricals", cat_only))

df_ablation = pd.DataFrame(ablation_res)
display(df_ablation)
"""))

    # ---------------------------------------------------------
    # Section 14 — Threshold analysis (E10)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 14 — Threshold analysis (E10)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E10: Threshold Analysis (Identifying ~5% FPR point)...")
# We use the y_probs_tuned from E7
fprs, tprs, thresholds = roc_curve(y_val, y_probs_tuned)

# Filter for reasonable thresholds
mask = (fprs > 0.001) & (fprs < 0.20)
f_sub, t_sub, th_sub = fprs[mask], tprs[mask], thresholds[mask]

plt.figure(figsize=(10, 6))
plt.plot(th_sub, f_sub, label="FPR", color="red")
plt.plot(th_sub, t_sub, label="TPR (Recall)", color="green")
plt.axhline(0.05, color="gray", linestyle="--", label="5% FPR Target")

# Find threshold where FPR is ~0.05
idx = np.where(fprs <= 0.05)[0][-1]
optimal_threshold = thresholds[idx]
plt.axvline(optimal_threshold, color="blue", linestyle=":", label=f"Optimal Threshold = {optimal_threshold:.4f}")

plt.title("FPR and TPR vs Threshold (Validation Set)")
plt.xlabel("Threshold")
plt.ylabel("Rate")
plt.legend()
plt.grid(True, alpha=0.3)
plt.savefig(FIG_DIR / "threshold_analysis.png")
plt.show()

print(f"\\nChosen operating threshold for ~5% FPR: {optimal_threshold:.4f}")
print(f"At this threshold: TPR = {tprs[idx]:.4f}, FPR = {fprs[idx]:.4f}")
"""))

    nb['cells'] = cells
    
    with open(nb_path, 'w', encoding='utf-8') as f:
        nbf.write(nb, f)
        
    print(f"Appended E8, E9, E10 to {nb_path}")

if __name__ == "__main__":
    append_notebook()
