# Research Question Matrix
## Bank Account Fraud Detection — Phase 1 Output

> These 8 Research Questions (RQs) were generated from Phase 1 dataset analysis and literature review. They structure the entire subsequent project and ensure every modelling decision is driven by a scientific question.

---

## RQ1 — Feature Characteristics

### Question
**What characteristics distinguish fraudulent from legitimate bank account opening applications?**

### Motivation (from Phase 1)
Phase 1 identified large mean differences across multiple features:
- `housing_status` BA category: 3.75% fraud rate vs BE: 0.34% (11× difference)
- `employment_status` CC: 2.47% vs CF: 0.19% (13× difference)
- `prev_address_months_count`: fraud mean 5.9 months vs legitimate mean 16.8 months
- `credit_risk_score`: fraud mean 177.6 vs legitimate 130.5
- `proposed_credit_limit`: fraud mean 834 vs legitimate 512

However, Phase 1 means do not establish statistical significance or effect sizes.

### Phase 2 technique
- Mann–Whitney U tests for numerical features
- Chi-square for categorical features
- Rank-biserial correlation and Cramér's V as effect sizes
- Benjamini–Hochberg multiple comparison correction
- KDE overlay plots (fraud vs legitimate distributions)

### Phase where answered
**Phase 2 — Statistical EDA**

### Expected finding
Multiple features will show statistically significant and practically meaningful differences between fraud and legitimate groups, most notably credit risk score, housing status, employment status, proposed credit limit, and phone validity.

---

## RQ2 — Statistical Feature Associations

### Question
**Which features show statistically significant associations with fraud status, after correcting for multiple comparisons?**

### Motivation (from Phase 1)
Phase 1 identified ~20 potential predictors from mean comparisons alone. But with 30 features tested simultaneously, some apparent differences may be spurious. We need formal hypothesis testing with multiple comparison correction to identify genuinely significant associations.

### Phase 2 technique
- Chi-square (χ²) + Cramér's V for all categorical features
- Mann–Whitney U + rank-biserial r for all numerical features
- Benjamini–Hochberg FDR correction (q = 0.05)
- Results table: feature | test | statistic | p-value | corrected-p | effect-size | significance

### Phase where answered
**Phase 2 — Statistical EDA**

### Expected finding
~15–20 features will show statistically significant associations. The strongest predictors will likely be: `housing_status`, `employment_status`, `credit_risk_score`, `proposed_credit_limit`, `prev_address_months_count`, `has_other_cards`, `phone_home_valid`, `keep_alive_session`.

---

## RQ3 — Best ML Approach Under Class Imbalance

### Question
**Which machine-learning approach provides the best fraud-detection performance under severe class imbalance (89.7:1 ratio)?**

### Motivation (from Phase 1)
The class imbalance ratio is 89.7:1 — exceptionally severe. A naive majority-class classifier achieves 98.9% accuracy while detecting 0% of fraud. Standard accuracy is therefore a meaningless metric. We need to determine:
1. Which evaluation metrics are appropriate (AUPRC, TPR@FPR=0.05)
2. Which imbalance-handling strategies help (SMOTE, class weighting, cost-sensitive learning)
3. Which model families perform best (logistic regression → tree ensembles → boosting)

### Phase 3 technique
- Dummy baseline → Logistic Regression → Decision Tree → Random Forest → XGBoost → LightGBM
- Imbalance strategies: no handling / class_weight='balanced' / SMOTE / ADASYN
- Evaluation: AUPRC (primary), ROC-AUC, F1-fraud, MCC, Precision@Recall=0.80
- Hyperparameter tuning: Optuna on validation set

### Phase where answered
**Phase 3 — Baseline Modelling**

### Expected finding
Tree ensemble models (XGBoost, LightGBM) with class weighting or SMOTE will significantly outperform logistic regression. AUPRC will be the discriminating metric (ROC-AUC less sensitive to imbalance). The optimal strategy will likely be class_weight + XGBoost/LightGBM.

---

## RQ4 — Temporal/Distribution Shift

### Question
**How does temporal distribution shift affect model performance when training on early months and testing on later months?**

### Motivation (from Phase 1)
Phase 1 revealed a clear temporal pattern: fraud rate increases monotonically from 0.87% (month 2) to 1.47% (month 7) — a 69% relative increase. Monthly observation volumes also vary substantially. This suggests the data distribution is not stationary.

The paper explicitly uses months 0–5 for training and months 6–7 for testing — not a random split.

### Phase 3 technique
- Implement temporal split: train=months 0–5, test=months 6–7
- Compare temporal split AUPRC vs random split AUPRC for the same model
- Measure performance degradation from distribution shift
- Optionally: sliding window re-training experiments

### Phase where answered
**Phase 3 — Baseline Modelling (comparison section)**

### Expected finding
Random split will significantly overestimate model performance compared to temporal split. The performance gap quantifies the temporal distribution shift effect. Models must be evaluated on temporal splits to produce honest performance estimates.

---

## RQ5 — Algorithmic Fairness

### Question
**Does model performance differ across demographic groups defined by age, income, and employment status, and can fairness-aware interventions reduce these disparities?**

### Motivation (from Phase 1)
The paper explicitly designs BAF for fairness research. Phase 1 confirmed:
- Older applicants (>50) have ~2× higher fraud rate than younger applicants (≤50)
- Employment status categories vary 13× in fraud rate
- Income is correlated with fraud rate

This raises a fairness concern: a model trained on these patterns may disproportionately reject legitimate applications from older or lower-income applicants.

The paper's fairness metric is **Predictive Equality** (ratio of FPRs between groups), measuring whether legitimate applicants from different groups are rejected at different rates.

### Phase 5 technique
- Compute model performance metrics by demographic group: AUPRC, FPR, TPR, F1
- Compute predictive equality (FPR ratio) at the paper-recommended operating point (5% FPR)
- Test fairness interventions: threshold optimization per group, reweighting
- Visualize fairness–accuracy tradeoffs
- Use Variants II–V to stress-test fairness properties

### Phase where answered
**Phase 5 — Explainability & Fairness**

### Expected finding
The best-performing model will show meaningful FPR disparities across age groups (consistent with paper's finding that top LightGBM models achieve only ~0.3 FPR ratio). This is a substantive fairness problem requiring mitigation.

---

## RQ6 — Anomaly Detection Without Supervision

### Question
**Can unsupervised anomaly detection methods identify fraudulent applications without using fraud labels during training?**

### Motivation (from Phase 1)
In real-world fraud detection, the most dangerous scenario is detecting **novel fraud patterns** not seen during training. Unsupervised methods don't rely on labeled fraud examples and may generalize better to new fraud types. Additionally, the selective labelling problem (we only know fraud status for accepted applications) makes unsupervised detection theoretically interesting.

### Phase 4 technique
- Isolation Forest
- Local Outlier Factor (LOF)
- Autoencoder-based anomaly detection (reconstruction error as anomaly score)
- Evaluation: use fraud labels only at evaluation time (not during training)
- Compare to supervised baseline from Phase 3

### Phase where answered
**Phase 4 — Advanced Modelling**

### Expected finding
Unsupervised methods will underperform supervised models (expected in a domain with labeled data). However, they may identify different subsets of fraud cases, suggesting complementary value for catching novel fraud types.

---

## RQ7 — Graph-Based Information

### Question
**Can graph-based relational information improve fraud detection over conventional tabular models?**

### Motivation (from Phase 1)
Phase 1 graph feasibility assessment determined that the BAF dataset does NOT support direct graph construction due to privacy-by-design (entity identifiers replaced by aggregation counts). Therefore, RQ7 will be addressed using the **Elliptic++ Bitcoin transaction graph** dataset as a separate experiment.

The research value is: do GNNs outperform tabular models when genuine graph structure is available?

### Phase 6 technique (if pursued)
- Dataset: Elliptic++ (Bitcoin transaction graph, node classification)
- Models: GCN, GraphSAGE, GAT
- Comparison: GNN performance vs tabular XGBoost on same dataset
- Evaluation: AUPRC, F1 (fraud class), ROC-AUC

### Phase where answered
**Phase 6 — Graph ML (Conditional)**

### Decision from Phase 1
Graph ML on BAF is not feasible. RQ7 is **conditional** — it will be addressed using Elliptic++ as a supplementary experiment if Graph ML is a required project component. If the project scope is BAF-only, RQ7 is answered by the graph feasibility analysis itself.

---

## RQ8 — Model Explainability

### Question
**Can the predictions of the best-performing fraud detection model be reliably explained using XAI methods, and are the explanations consistent with domain knowledge?**

### Motivation (from Phase 1)
Fraud detection is a high-stakes domain where model decisions (rejection of a bank account application) must be legally defensible. EU regulations (GDPR Article 22) grant individuals the right to explanation for automated decisions. Phase 1 identified several features with strong domain-justified signals (e.g., credit risk score, housing status, phone validity) — we want to verify that the model learns these expected patterns.

Additionally, SHAP-based explanations will help identify any unexpected or problematic feature importance patterns (e.g., heavy reliance on age — a protected attribute).

### Phase 5 technique
- SHAP values for best Phase 3 model (XGBoost or LightGBM)
- Global SHAP summary plots (feature importance)
- SHAP beeswarm plots (value × direction)
- SHAP dependence plots for top-5 features
- Local SHAP explanations for individual predictions (fraud case examples)
- SHAP interaction values for key feature pairs
- Comparison: SHAP importance vs model native importance

### Phase where answered
**Phase 5 — Explainability & Fairness**

### Expected finding
SHAP analysis will confirm that the top global predictors align with Phase 1 and Phase 2 statistical findings (credit risk score, housing status, employment status, proposed credit limit, phone validity). Any divergence from expected patterns should be investigated as a potential data issue or model artefact.

---

## Summary Matrix

| RQ | Question (short) | Key technique | Phase | Primary metric |
|----|-----------------|---------------|-------|----------------|
| RQ1 | Feature characteristics | Statistical tests + KDE plots | 2 | Effect sizes (Cramér's V, r) |
| RQ2 | Statistically significant associations | Chi-square + Mann-Whitney + B-H correction | 2 | Corrected p-value + effect size |
| RQ3 | Best ML under imbalance | XGBoost/LightGBM + SMOTE | 3 | AUPRC |
| RQ4 | Temporal drift impact | Temporal split comparison | 3 | ΔAUPRC (random vs temporal) |
| RQ5 | Demographic fairness | Group-level FPR + threshold optimization | 5 | Predictive equality (FPR ratio) |
| RQ6 | Unsupervised anomaly detection | Isolation Forest + Autoencoder | 4 | AUPRC (labels at eval only) |
| RQ7 | Graph ML value | GNN on Elliptic++ (conditional) | 6 | AUPRC vs tabular baseline |
| RQ8 | XAI reliability | SHAP on best model | 5 | Consistency with domain knowledge |
