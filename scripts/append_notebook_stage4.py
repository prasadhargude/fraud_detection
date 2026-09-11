import nbformat as nbf
from pathlib import Path

def append_notebook():
    nb_path = Path('notebooks/03_supervised_modelling.ipynb')
    with open(nb_path, 'r', encoding='utf-8') as f:
        nb = nbf.read(f, as_version=4)
        
    cells = nb['cells']
    
    # ---------------------------------------------------------
    # Section 15 & 16 — Feature Importance & SHAP (E11)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 15 & 16 — Feature Importance & SHAP (E11)"))
    cells.append(nbf.v4.new_code_cell("""import shap

print("Running E11: Feature Importance (Native & SHAP)...")

# Native LightGBM Importance (Gain)
importance_df = pd.DataFrame({
    'Feature': X_train.columns,
    'Importance': best_lgb_model.feature_importances_
}).sort_values('Importance', ascending=False)

plt.figure(figsize=(10, 8))
sns.barplot(data=importance_df.head(15), x='Importance', y='Feature', palette='viridis')
plt.title("Top 15 Features by LightGBM Native Gain (E11)")
plt.savefig(FIG_DIR / "native_importance.png")
plt.show()

# SHAP values (sampled for speed)
X_shap_sample = X_val.sample(n=min(5000, len(X_val)), random_state=SEED)
explainer = shap.TreeExplainer(best_lgb_model)
shap_values = explainer.shap_values(X_shap_sample)

plt.figure(figsize=(10, 8))
# SHAP library sometimes returns a list for classification
if isinstance(shap_values, list):
    shap.summary_plot(shap_values[1], X_shap_sample, show=False)
else:
    shap.summary_plot(shap_values, X_shap_sample, show=False)
plt.title("SHAP Summary Plot (E11)")
plt.savefig(FIG_DIR / "shap_summary.png", bbox_inches='tight')
plt.show()
"""))

    # ---------------------------------------------------------
    # Section 17 — Error analysis (E12)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 17 — Error analysis (E12)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E12: Error Analysis (FP/FN)...")
y_pred_tuned = (y_probs_tuned >= optimal_threshold).astype(int)

error_df = X_val.copy()
error_df['True'] = y_val
error_df['Predicted'] = y_pred_tuned
error_df['Prob'] = y_probs_tuned

error_df['Error_Type'] = 'True Negative'
error_df.loc[(error_df['True']==1) & (error_df['Predicted']==1), 'Error_Type'] = 'True Positive'
error_df.loc[(error_df['True']==0) & (error_df['Predicted']==1), 'Error_Type'] = 'False Positive'
error_df.loc[(error_df['True']==1) & (error_df['Predicted']==0), 'Error_Type'] = 'False Negative'

print(error_df['Error_Type'].value_counts())

# Compare continuous feature distributions among errors
cols_to_plot = ["customer_age", "income", "credit_risk_score"]
for col in cols_to_plot:
    if col in error_df.columns:
        plt.figure(figsize=(8, 5))
        sns.boxplot(data=error_df, x='Error_Type', y=col, order=["True Positive", "False Negative", "False Positive", "True Negative"])
        plt.title(f"Distribution of {col} by Error Type")
        plt.xticks(rotation=15)
        plt.savefig(FIG_DIR / f"error_analysis_{col}.png")
        plt.show()
"""))

    # ---------------------------------------------------------
    # Section 18 — Temporal robustness (E13)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 18 — Temporal robustness (E13)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E13: Temporal Robustness (Month by Month Decay)...")
months_val = val_df[MONTH].unique()
decay_res = []

for m in sorted(months_val):
    mask = val_df[MONTH] == m
    X_m = X_val[mask]
    y_m = y_val[mask]
    
    probs = best_lgb_model.predict_proba(X_m)[:, 1]
    ev = evaluate_predictions(y_m, probs, threshold=optimal_threshold)
    
    decay_res.append({
        "Month": m,
        "AUPRC": ev['auprc'],
        "ROC-AUC": ev['roc_auc'],
        "F1": ev['f1'],
        "Recall": ev['recall'],
        "Precision": ev['precision']
    })

decay_df = pd.DataFrame(decay_res)
display(decay_df)
"""))

    # ---------------------------------------------------------
    # Section 19 — Subgroup analysis (E14)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 19 — Subgroup analysis (E14)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E14: Subgroup Analysis (Age and Income)...")

def eval_subgroup(df_features, df_target, split_col, bins, labels=None):
    if labels is None:
        groups = pd.cut(df_features[split_col], bins=bins)
    else:
        groups = pd.cut(df_features[split_col], bins=bins, labels=labels)
        
    res = []
    for g in groups.cat.categories:
        mask = groups == g
        if not mask.any(): continue
        
        X_g = df_features[mask]
        y_g = df_target[mask]
        
        if len(y_g.unique()) < 2:
            continue
            
        probs = best_lgb_model.predict_proba(X_g)[:, 1]
        ev = evaluate_predictions(y_g, probs, threshold=optimal_threshold)
        
        res.append({
            "Subgroup": f"{split_col}_{g}",
            "N": len(y_g),
            "Fraud_Count": y_g.sum(),
            "TPR": ev['recall'],
            "FPR": 1 - ev['specificity'],
            "Precision": ev['precision']
        })
    return pd.DataFrame(res)

if 'customer_age' in X_val.columns:
    age_bins = [0, 30, 50, 100]
    age_labels = ["<30", "30-49", "50+"]
    age_res = eval_subgroup(X_val, y_val, 'customer_age', age_bins, age_labels)
    display(age_res)

if 'income' in X_val.columns:
    # Use tertiles from train
    income_bins = [X_train['income'].min()-1, X_train['income'].quantile(0.33), X_train['income'].quantile(0.66), X_train['income'].max()+1]
    income_labels = ["Low", "Medium", "High"]
    inc_res = eval_subgroup(X_val, y_val, 'income', income_bins, income_labels)
    display(inc_res)
"""))

    # ---------------------------------------------------------
    # Section 20-22 — Final Evaluation (E15) & Conclusions
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 20-22 — Final Model & Locked Test Evaluation (E15)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E15: Locked Test Set Evaluation...")
# WE ARE NOW UNLOCKING THE TEST SET.
# NO FURTHER MODEL CHANGES CAN BE MADE AFTER THIS POINT.
try:
    test_df = pd.read_parquet(PROC_DIR / "test.parquet")
    print(f"Test Set Loaded: {len(test_df):,} rows (Months 6-7)")
    
    X_test = test_df.drop(columns=[TARGET, MONTH])
    y_test = test_df[TARGET]
    
    t0 = time.time()
    y_probs_test = best_lgb_model.predict_proba(X_test)[:, 1]
    infer_time = time.time() - t0
    
    metrics = evaluate_predictions(y_test, y_probs_test, threshold=optimal_threshold)
    
    res = {
        "experiment_id": "E15",
        "model": "Final LightGBM",
        "feature_set": "Full",
        "balancing_strategy": "None",
        "split_strategy": "Temporal",
        "random_seed": SEED,
        "hyperparameters": str(best_lgb_params),
        "n_train": len(X_train),
        "n_validation": len(X_test),  # storing test len here for schema
        "fraud_train": int(y_train.sum()),
        "fraud_validation": int(y_test.sum()),
        "training_time": 0.0,
        "inference_time": round(infer_time, 4)
    }
    res.update(metrics)
    save_results("final_test_results.csv", res)
    
    print(f"FINAL TEST SET RESULTS:")
    print(f"  AUPRC:       {res['auprc']:.4f}")
    print(f"  ROC-AUC:     {res['roc_auc']:.4f}")
    print(f"  TPR@5%FPR:   {res['tpr_at_5fpr']:.4f}")
    print(f"  Threshold:   {optimal_threshold:.4f}")
    print(f"  F1 Score:    {res['f1']:.4f}")
    print(f"  Precision:   {res['precision']:.4f}")
    print(f"  Recall(TPR): {res['recall']:.4f}")
    print(f"  Specificity: {res['specificity']:.4f}")
    print(f"  Actual FPR:  {1 - res['specificity']:.4f}")
    
except Exception as e:
    print(f"Could not load test set: {e}")
    
print("\\nPhase 3 Supervised Machine Learning Complete!")
"""))

    nb['cells'] = cells
    
    with open(nb_path, 'w', encoding='utf-8') as f:
        nbf.write(nb, f)
        
    print(f"Appended E11-E15 to {nb_path}")

if __name__ == "__main__":
    append_notebook()
