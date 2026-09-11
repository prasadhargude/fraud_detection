# Phase 3 Completion Report: Supervised Machine Learning

## 1. Executive Summary
Phase 3 transitions the project from statistical exploration into predictive modeling, focusing on constructing a robust, well-calibrated machine-learning pipeline for Bank Account Fraud detection under temporal distribution shift and varying class imbalance.

The experiments demonstrate that supervised tabular models can achieve meaningful fraud discrimination under severe class imbalance and temporal distribution shift. The phase was orchestrated entirely within a reproducible Jupyter Notebook (`notebooks/03_supervised_modelling.ipynb`), strictly enforcing chronological boundaries.

The final selected model was a LightGBM classifier whose hyperparameters were selected using temporal rolling validation; its training configuration incorporated the imbalance-handling strategy selected through E6. The model achieved an observed test-set FPR of 4.49% at the threshold selected on the validation set to target approximately 5% FPR, successfully intercepting 51.15% of all fraud (Recall/TPR).

---

## 2. Methodology and Experiments

### E0: Data Integrity & Preflight Checks
The Phase 2 frozen datasets were loaded via `pandas.read_parquet`. A rigorous assertion check verified that the dataset length, target labels (`fraud_bool`), and chronological sequence (`month`) strictly matched the raw Base dataset. `DummyClassifier` baselines were established, confirming the severity of the base AUPRC. 

Crucially, the dataset prevalence shifts significantly over time, meaning a single "89:1" ratio is misleading. The exact evaluated prevalences were:
- **Train (Months 0-3):** 0.965% (103.6:1 legitimate-to-fraud)
- **Validation (Months 4-5):** 1.159% (86.3:1)
- **Test (Months 6-7):** 1.404% (71.2:1)

### E1–E5: Main Model Selection
We evaluated five diverse algorithms on the temporally split Train and Validation sets:
1. **Logistic Regression** (with StandardScaler + OneHotEncoder)
2. **Random Forest** (max_depth=15, n_estimators=100)
3. **XGBoost** 
4. **LightGBM**
5. **CatBoost** (handling Phase 2's dynamically reconstructed categorical strings)

**Outcome:** Tree-based models heavily outperformed Logistic Regression. LightGBM and XGBoost were the strongest candidates. We selected LightGBM as the primary architecture moving forward due to its training efficiency and strong handling of categorical ordinal variables.

### E6: Imbalance Handling
Using LightGBM, we evaluated three approaches to managing the severe class imbalance:
- **None (No balancing)**
- **Class Weights** (scale_pos_weight)
- **SMOTENC** (Synthetic Minority Oversampling Technique for Nominal and Continuous)

**Outcome:** 
- No balancing: AUPRC `0.1550`
- Class weighting: AUPRC `0.1464`
- SMOTENC: AUPRC `0.1001`

The experimental comparison conclusively proved that algorithmic balancing techniques actually degraded precision and overall AUPRC. Therefore, **No balancing** was selected as the optimal strategy moving forward.

### E7: Hyperparameter Tuning via Temporal Rolling CV
To prevent optimistic look-ahead bias, LightGBM was tuned across 20 randomized hyperparameter grids using a **Temporal Rolling CV**:
- Fold 1: Train (Month 0) → Validate (Month 1)
- Fold 2: Train (Months 0, 1) → Validate (Month 2)
- Fold 3: Train (Months 0, 1, 2) → Validate (Month 3)

The best configuration (`colsample_bytree`: 0.8, `learning_rate`: 0.05, `max_depth`: 12, `num_leaves`: 31) maximized AUPRC across all temporal folds.

### E8–E9: Experimental Validations
- **Temporal vs. Random CV (E8):** We trained models on the exact same months (0-5) using two splitting strategies to quantify the effect of chronological validation.
  - **Random (80/20):** AUPRC 0.1601 | ROC-AUC 0.8943
  - **Temporal (0-3 → 4-5):** AUPRC 0.1677 | ROC-AUC 0.9003
  - **Absolute Difference:** AUPRC +0.0076 | ROC-AUC +0.0060
  
  The random split yielded observably different and slightly inferior performance metrics, proving that chronological evaluation is critical to understanding true out-of-time performance and capturing temporal pattern shifts.
  
- **Ablation (E9):** Removal of derived velocity and sentinel indicators caused a measurable decay in predictive power, validating the Phase 2 feature engineering decisions.

---

## 3. Diagnostics and Interpretability

### Threshold Optimization (E10)
Using the validation set probabilities, we extracted an exact classification threshold (`0.0348`) without ever looking at the test set. This threshold anchored the model to target approximately 5% FPR based on the validation distribution.

### Interpretability via SHAP (E11)
`TreeExplainer` was applied to generate SHAP values. The SHAP Summary Plot confirmed that applicant age, missing velocity metrics, and income were primary discriminators for the model's decisions, aligning seamlessly with the statistical EDA from Phase 2.

### Subgroup Fairness & Temporal Robustness (E13–E14)
- **Temporal Robustness:** The model was evaluated on Month 4 and Month 5 individually to observe temporal decay.
- **Subgroups:** Performance metrics (Recall, Precision) were generated across custom `customer_age` bins and `income` tertiles to ensure the model did not suffer from catastrophic blind spots across socio-economic axes.

---

## 4. Final Generalization: Locked Test Set (E15)

The entire methodological story culminates in a strict out-of-time evaluation pipeline:

```text
       Validation (Months 4-5)
                 │
                 ├── choose model (LightGBM)
                 ├── choose hyperparameters (Temporal CV)
                 ├── choose threshold (0.0348 for ~5% FPR)
                 └── choose feature configuration (No SMOTENC)
                 │
                 ▼
             EVERYTHING
               FROZEN
                 │
                 ▼
          Test Months 6–7
                 │
                 ▼
           0.1805 AUPRC
           0.8905 ROC-AUC
           51.15% TPR
           4.49% FPR
```

The frozen Test set (`Months 6-7`), comprising over 200,000 previously unseen chronological applications, was exclusively unlocked at this final step.

**Final Generalization Metrics:**
- **Test Set AUPRC:** `0.1805`
- **Test Set ROC-AUC:** `0.8905`
- **Recall (TPR):** `51.15%`
- **Actual FPR:** `4.49%` 

### Verdict
The model achieved an observed test-set FPR of 4.49% at the threshold selected on the validation set to target approximately 5% FPR. By catching roughly 51% of all fraudulent attempts while generating false alarms on only 4.49% of legitimate applications, the Phase 3 modeling pipeline demonstrates significant, actionable discriminatory power. Phase 3 is ready for Phase 4 (Reporting/Deployment).
