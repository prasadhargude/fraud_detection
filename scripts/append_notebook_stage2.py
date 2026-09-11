import nbformat as nbf
from pathlib import Path

def append_notebook():
    nb_path = Path('notebooks/03_supervised_modelling.ipynb')
    with open(nb_path, 'r', encoding='utf-8') as f:
        nb = nbf.read(f, as_version=4)
        
    cells = nb['cells']
    
    # ---------------------------------------------------------
    # Section 10 — Imbalance experiment (E6)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 10 — Imbalance experiment (E6)"))
    cells.append(nbf.v4.new_code_cell("""print("Running E6: Imbalance Handling (None vs Class Weights vs SMOTENC)...")
# We will use LightGBM as a representative, fast tree model for this experiment.
lgb_base = lgb.LGBMClassifier(n_estimators=100, max_depth=6, random_state=SEED, n_jobs=-1)

results_e6 = []

# 1. None
print("Training None...")
t0 = time.time()
lgb_base.fit(X_train, y_train)
y_probs_none = lgb_base.predict_proba(X_val)[:, 1]
res_none = evaluate_predictions(y_val, y_probs_none, threshold=0.5)
res_none["Strategy"] = "None"
res_none["Time"] = time.time() - t0
results_e6.append(res_none)

# 2. Class Weights
print("Training Class Weights...")
scale_pos_weight = (len(y_train) - y_train.sum()) / y_train.sum()
lgb_weight = lgb.LGBMClassifier(n_estimators=100, max_depth=6, scale_pos_weight=scale_pos_weight, random_state=SEED, n_jobs=-1)
t0 = time.time()
lgb_weight.fit(X_train, y_train)
y_probs_w = lgb_weight.predict_proba(X_val)[:, 1]
res_w = evaluate_predictions(y_val, y_probs_w, threshold=0.5)
res_w["Strategy"] = "Class Weights"
res_w["Time"] = time.time() - t0
results_e6.append(res_w)

# 3. SMOTENC
print("Training SMOTENC...")
t0 = time.time()
cat_indices = [X_train.columns.get_loc(c) for c in encoded_cat_cols]
smote_nc = SMOTENC(categorical_features=cat_indices, random_state=SEED, n_jobs=-1)

# ImbPipeline ensures SMOTENC is only applied during fit()
imb_pipeline = ImbPipeline([
    ('smote', smote_nc),
    ('model', lgb_base)
])
imb_pipeline.fit(X_train, y_train)
y_probs_smote = imb_pipeline.predict_proba(X_val)[:, 1]
res_smote = evaluate_predictions(y_val, y_probs_smote, threshold=0.5)
res_smote["Strategy"] = "SMOTENC"
res_smote["Time"] = time.time() - t0
results_e6.append(res_smote)

df_e6 = pd.DataFrame(results_e6)
df_e6.to_csv(RES_DIR / "imbalance_comparison.csv", index=False)
display(df_e6[["Strategy", "auprc", "roc_auc", "tpr_at_5fpr", "Time"]])

# Plot Imbalance
plt.figure(figsize=(8, 6))
sns.barplot(data=df_e6, x="Strategy", y="auprc", palette="viridis")
plt.title("AUPRC by Imbalance Strategy (E6)")
plt.ylabel("AUPRC")
plt.savefig(FIG_DIR / "imbalance_strategies.png")
plt.show()
"""))

    # ---------------------------------------------------------
    # Section 11 — Hyperparameter tuning (E7)
    # ---------------------------------------------------------
    cells.append(nbf.v4.new_markdown_cell("### Section 11 — Hyperparameter tuning (E7)"))
    cells.append(nbf.v4.new_code_cell("""from sklearn.model_selection import ParameterGrid

print("Running E7: Hyperparameter Tuning via Temporal Rolling CV...")
# Top 2 models generally: XGBoost and LightGBM
# Temporal rolling CV:
# Fold 1: Train 0, Val 1
# Fold 2: Train 0-1, Val 2
# Fold 3: Train 0-2, Val 3

def temporal_rolling_cv(model, param_grid, X, y, months, top_k=30):
    import random
    grid = list(ParameterGrid(param_grid))
    random.shuffle(grid)
    grid = grid[:top_k]
    
    best_params = None
    best_score = -1
    all_res = []
    
    folds = [
        {"train": [0], "val": 1},
        {"train": [0, 1], "val": 2},
        {"train": [0, 1, 2], "val": 3}
    ]
    
    for i, params in enumerate(grid):
        model.set_params(**params)
        fold_scores = []
        for fold in folds:
            tr_idx = months.isin(fold["train"])
            v_idx = months == fold["val"]
            X_tr, y_tr = X[tr_idx], y[tr_idx]
            X_v, y_v = X[v_idx], y[v_idx]
            
            model.fit(X_tr, y_tr)
            preds = model.predict_proba(X_v)[:, 1]
            precision_c, recall_c, _ = precision_recall_curve(y_v, preds)
            fold_scores.append(auc(recall_c, precision_c))
            
        avg_score = np.mean(fold_scores)
        all_res.append({"params": params, "cv_auprc": avg_score})
        if avg_score > best_score:
            best_score = avg_score
            best_params = params
            
        if (i+1) % 5 == 0:
            print(f"  Tested {i+1}/{len(grid)} grids. Best CV AUPRC so far: {best_score:.4f}")
            
    return best_params, best_score, pd.DataFrame(all_res)

lgb_grid = {
    'num_leaves': [31, 63, 127],
    'max_depth': [6, 8, 12],
    'learning_rate': [0.01, 0.05, 0.1],
    'subsample': [0.8, 1.0],
    'colsample_bytree': [0.8, 1.0]
}
lgb_model = lgb.LGBMClassifier(random_state=SEED, n_jobs=-1, n_estimators=150)
print("\\nTuning LightGBM...")
best_lgb_params, best_lgb_score, _ = temporal_rolling_cv(lgb_model, lgb_grid, X_train, y_train, train_df[MONTH], top_k=20)
print(f"Best LightGBM params: {best_lgb_params}")
print(f"Best CV AUPRC: {best_lgb_score:.4f}")

# Train tuned model on full 0-3
best_lgb_model = lgb.LGBMClassifier(**best_lgb_params, random_state=SEED, n_jobs=-1, n_estimators=200)
best_lgb_model.fit(X_train, y_train)
y_probs_tuned = best_lgb_model.predict_proba(X_val)[:, 1]
res_tuned = evaluate_predictions(y_val, y_probs_tuned)
print(f"Tuned LightGBM Val AUPRC: {res_tuned['auprc']:.4f}")
"""))

    nb['cells'] = cells
    
    with open(nb_path, 'w', encoding='utf-8') as f:
        nbf.write(nb, f)
        
    print(f"Appended E6 and E7 to {nb_path}")

if __name__ == "__main__":
    append_notebook()
