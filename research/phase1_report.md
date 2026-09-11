# Phase 1 Report: Dataset & Problem Analysis
## Bank Account Fraud Detection using the BAF Dataset Suite

> **Authors**: [Your name]
> **Date**: September 2026
> **Status**: Phase 1 Complete
> **Dataset**: Bank Account Fraud Dataset Suite — Base.csv (NeurIPS 2022)

---

## Abstract

This report presents the results of Phase 1 of a research-quality machine learning pipeline for detecting fraudulent bank account opening applications. Drawing on the Bank Account Fraud (BAF) Dataset Suite introduced at NeurIPS 2022, we conduct a systematic dataset audit covering provenance, feature characterization, data quality, class imbalance, temporal structure, fairness considerations, and graph ML feasibility. The report establishes the scientific foundation for all subsequent modelling phases and concludes with eight formal Research Questions (RQ1–RQ8) that structure the project.

---

## 1. Problem Background

### 1.1 The Fraud Detection Problem

Bank account fraud — specifically fraudulent online account opening — is a growing financial crime in which malicious actors impersonate legitimate individuals (identity theft) or construct entirely fictional identities to gain unauthorized access to banking services. Once access is granted, fraudsters maximize credit line usage before the fraud is detected, leaving the financial institution to bear the losses.

From an ML perspective, this is a **binary classification problem**:
- **Input**: A set of observed features from a bank account opening application
- **Output**: A binary prediction — legitimate (0) or fraudulent (1)

A positive prediction leads to **application rejection** (a punitive outcome). A false positive — incorrectly rejecting a legitimate application — denies a customer access to essential financial services. In the European Union, access to a basic bank account is considered a fundamental right (EU Directive 2014/92/EU). This creates two competing imperatives: maximizing fraud detection while minimizing wrongful rejections.

### 1.2 Why This Problem is Challenging

Fraud detection exhibits several characteristics that make it particularly difficult:

**Severe class imbalance**: Fraud is rare — in the BAF Base dataset, only 1.10% of applications are fraudulent (89.7:1 ratio). Naive classifiers that predict all applications as legitimate achieve 98.9% accuracy while detecting zero fraud.

**Temporal dynamics**: Fraudsters adapt their behavior in response to detection. Features that distinguish fraud today may become obsolete as fraudsters learn to evade detection. Models trained on historical data degrade in production.

**Adversarial applicants**: Many application fields are self-reported by applicants. Fraudsters deliberately provide false information to increase approval probability.

**Fairness constraints**: Model decisions may disproportionately impact demographic groups. A model that rejects older applicants at significantly higher rates than younger applicants raises both ethical and legal concerns — even if it achieves high overall fraud detection.

**Selective labelling**: We only know the true label (fraud or legitimate) of applications that passed initial pre-screening. Rejected applications have unknown labels, creating potential selection bias.

---

## 2. Literature & Dataset Provenance

### 2.1 Research Context

Prior to BAF, the most widely-used fraud detection dataset for academic research was the European Credit Card Fraud dataset (Dal Pozzolo et al., 2015) — approximately 300,000 transactions with PCA-transformed features that preclude interpretation or fairness analysis. The PaySim dataset (Lopez-Rojas et al., 2016) offered synthetic mobile money transactions but contained no demographic attributes.

In the fairness ML literature, the dominant datasets (UCI Adult, COMPAS, German Credit) suffer from outdated data, small samples, and documentation errors. None were designed for the dynamic, temporally-evolving settings that characterize real fraud detection.

### 2.2 The BAF Dataset

**Full citation**: Jesus, S., Pombal, J., Alves, D., Cruz, A. F., Saleiro, P., Ribeiro, R. P., Gama, J., & Bizarro, P. (2022). Turning the Tables: Biased, Imbalanced, Dynamic Tabular Datasets for ML Evaluation. *36th Conference on Neural Information Processing Systems (NeurIPS 2022)*, Datasets and Benchmarks Track.

**GitHub**: https://github.com/feedzai/bank-account-fraud

**Institutions**: Feedzai (a financial crime prevention company) + University of Porto (DCC and LIAAD/INESC TEC)

The BAF suite was generated from an anonymized real-world bank account opening fraud detection dataset from a large European consumer bank. The generation process applied:
1. **Feature selection** via LightGBM feature importance (top 30 of 43 selected features)
2. **Privacy preservation** via Laplacian noise injection and categorization of sensitive fields (age, income)
3. **Synthetic generation** via CTGAN (Conditional Tabular GAN), trained on the privatized dataset
4. **Sampling** to match original monthly observation counts and fraud prevalence per month

The resulting datasets are fully synthetic yet statistically faithful to the original — validated via predictive performance and distributional similarity metrics.

---

## 3. Dataset Description

### 3.1 Core Facts

| Property | Value |
|----------|-------|
| Total records | 1,000,000 |
| Total columns | 32 (30 features + target + month) |
| Target | `fraud_bool` (0=legitimate, 1=fraud) |
| Fraud cases | 11,029 (1.10%) |
| Legitimate cases | 988,971 (98.90%) |
| Imbalance ratio | 89.7:1 (Legitimate:Fraud) |
| Missing values | 0 (none in Base.csv) |
| Temporal span | 8 months (indexed 0–7; February–September) |
| Protected attributes | `customer_age`, `income`, `employment_status` |

### 3.2 Unit of Observation

Each row represents **one individual bank account opening application**. Applications were made through an online platform with explicit consent to data storage. The dataset covers the widest possible pool of applicants permitted by banking regulations (18+ years of age, residents of the bank's country of operation).

### 3.3 Target Variable

The target column `fraud_bool` contains binary labels: 1 for a fraudulent application, 0 for a legitimate application. Importantly, **labels are only available for applications that passed minimal pre-screening** (regulatory and business checks). Applications rejected at pre-screening have no label and are excluded from the dataset. This selective labelling is an inherent limitation of the domain — it is impossible to know whether rejected applications would have been fraudulent.

### 3.4 Dataset Variants

The BAF suite contains 6 variants, each introducing different controlled bias patterns:

| Variant | Key bias | Use case |
|---------|---------|---------|
| **Base** | Natural group size + prevalence disparity | General benchmark |
| **Variant I** | Aggravated group size disparity (90%/10%) | Small minority group robustness |
| **Variant II** | Steep prevalence disparity (5× fraud rate difference) | Prevalence disparity stress test |
| **Variant III** | Separability disparity (majority group is easier to classify) | Nuanced fairness intervention testing |
| **Variant IV** | Temporal prevalence disparity (bias only in training months) | Temporal bias evolution |
| **Variant V** | Temporal separability disparity | Adversarial concept drift |

**Protected attribute**: Age group (≤50 = majority, >50 = minority in Base/Original).

All analyses in Phase 1 use **Base.csv** as the primary dataset. Variants I–V are used in Phase 5 fairness analysis.

---

## 4. Feature Dictionary Summary

A complete feature-by-feature inventory is provided in [`research/feature_dictionary.csv`](feature_dictionary.csv). Key findings:

### Feature type breakdown

| Type | Count | Examples |
|------|-------|---------|
| Continuous numerical | 8 | `name_email_similarity`, `velocity_6h/24h/4w`, `session_length_in_minutes` |
| Discrete integer / count | 10 | `credit_risk_score`, `zip_count_4w`, `prev_address_months_count` |
| Categorical (string, anonymized) | 5 | `payment_type` (AA–AE), `employment_status` (CA–CG), `housing_status` (BA–BG) |
| Binary integer (0/1) | 7 | `email_is_free`, `phone_home_valid`, `has_other_cards`, `foreign_request` |
| Binned / discretized numerical | 3 | `income` (9 bins), `customer_age` (9 bins), `proposed_credit_limit` (12 values) |
| Temporal index | 1 | `month` (0–7) |
| Target | 1 | `fraud_bool` |

### Anomalous features

**`device_fraud_count`**: All 1,000,000 values are zero in Base.csv. This feature has zero variance and contributes nothing as a predictor. Additionally, if populated, it would constitute data leakage (prior knowledge of fraud requires post-hoc information). **Decision: remove in Phase 2**.

**`month`**: This is a temporal index, not a predictive feature. Using it as a predictor would encode data collection artifacts rather than genuine fraud signals. **Decision: use for splitting only**.

### Sentinel values

Three features use -1 as a sentinel value meaning "not applicable":
- `prev_address_months_count` = -1: No previous address (712,920 records, 71.3%)
- `bank_months_count` = -1: No prior bank relationship (253,635 records, 25.4%)
- `device_distinct_emails_8w` = -1: No device ID (359 records, 0.04%)

These sentinels encode meaningful information and must be treated carefully in Phase 2 — not as regular numeric values. The presence of a sentinel may itself be predictive (see Section 6).

---

## 5. Data Quality Assessment

Complete metrics are in [`research/data_quality_report.csv`](data_quality_report.csv).

### 5.1 Missingness
No genuine missing values exist in Base.csv. The dataset is complete by design (GAN generation fills all cells). Sentinel values (-1) serve as "logical missingness" indicators.

### 5.2 Outliers
Several features show substantial outliers under the IQR rule:

| Feature | Outlier count | Outlier% | Skewness | Note |
|---------|---------------|---------|---------|------|
| `fraud_bool` (target) | 11,029 | 1.10% | 9.36 | Expected (positive class) |
| `days_since_request` | 94,834 | 9.48% | 9.28 | Long-tailed — some very late submissions |
| `intended_balcon_amount` | 222,702 | 22.3% | 2.51 | Highly skewed; 74% negative values |
| `prev_address_months_count` | 157,320 | 15.7% | 4.06 | Right skewed; -1 sentinel distorts IQR |
| `bank_branch_count_8w` | 175,243 | 17.5% | 2.75 | Right skewed |
| `velocity_6h` | 9,005 | 0.90% | 0.56 | 44 negative values — investigate |

### 5.3 Negative values
`velocity_6h` contains 44 negative values. `intended_balcon_amount` contains 742,523 negative values (74.3% of the column). These are likely not true negatives — the intended balance field may use negative values to indicate debt or overdraft. Investigation required in Phase 2.

### 5.4 Zero-variance features
`device_fraud_count` = 0 for all records. Zero information content. Remove.

### 5.5 High-cardinality features
`name_email_similarity` (998,861 unique), `days_since_request` (989,330 unique), `velocity_6h/24h/4w` (~998K unique each), `session_length_in_minutes` (994,887 unique) — these are effectively continuous features.

---

## 6. Class Imbalance Analysis

```
Class Distribution (Base.csv):
─────────────────────────────────────────────
Legitimate (0):   988,971   98.90%
Fraud (1):         11,029    1.10%
─────────────────────────────────────────────
Imbalance ratio:  89.7 : 1
─────────────────────────────────────────────
```

This is severe imbalance. For context:
- A majority-class classifier: 98.90% accuracy, 0% recall for fraud
- Random predictions proportional to class frequency: ~1.1% fraud precision
- The fraudulent class represents the economically critical minority

**Implications for modelling (Phase 3)**:
1. **Evaluation metric must be AUPRC**, not ROC-AUC or accuracy
2. **Class weighting** (`class_weight='balanced'`) or **oversampling** (SMOTE, ADASYN) required
3. **Decision threshold** must be tuned — not defaulted to 0.5
4. The paper recommends **TPR @ 5% FPR** as the primary operating point metric

---

## 7. Initial EDA Findings

### 7.1 Strongest categorical predictors

| Feature | Category | Fraud rate | vs Overall (1.10%) |
|---------|---------|-----------|-------------------|
| `housing_status` | BA | 3.75% | **3.4× above average** |
| `employment_status` | CC | 2.47% | **2.2× above average** |
| `device_os` | Windows | 2.47% | **2.2× above average** |
| `payment_type` | AC | 1.67% | **1.5× above average** |
| `source` | TELEAPP | 1.59% | **1.4× above average** |
| `housing_status` | BE | 0.34% | **3.2× below average** |
| `employment_status` | CF | 0.19% | **5.8× below average** |
| `payment_type` | AE | 0.35% | **3.1× below average** |

### 7.2 Strongest numerical predictors

| Feature | Fraud mean | Legit mean | Ratio | Direction |
|---------|-----------|-----------|-------|-----------|
| `proposed_credit_limit` | 834.0 | 512.3 | 1.63× | Fraud higher |
| `credit_risk_score` | 177.6 | 130.5 | 1.36× | Fraud higher |
| `income` | 0.687 | 0.561 | 1.22× | Fraud higher |
| `current_address_months_count` | 114.8 | 86.3 | 1.33× | Fraud claims longer residency |
| `customer_age` | 40.9 | 33.6 | 1.22× | Fraud older |
| `prev_address_months_count` | 5.9 | 16.8 | 0.35× | Fraud shorter prior address |
| `name_email_similarity` | 0.39 | 0.49 | 0.79× | Fraud lower similarity |

### 7.3 Strong binary signal features

| Feature | Fraud mean | Legit mean | Interpretation |
|---------|-----------|-----------|----------------|
| `has_other_cards` | 0.084 | 0.225 | Fraudsters rarely hold existing cards |
| `phone_home_valid` | 0.253 | 0.419 | Fraudsters less likely to have valid home phone |
| `keep_alive_session` | 0.342 | 0.580 | Fraudsters less likely to maintain session |
| `email_is_free` | 0.661 | 0.528 | Fraudsters slightly more likely to use free email |
| `foreign_request` | 0.050 | 0.025 | Fraudsters 2× more likely to apply from abroad |

### 7.4 Temporal trend

Fraud rate increases monotonically from 0.87% (month 2) to 1.47% (month 7) — a 69% relative increase over 8 months. This constitutes meaningful **temporal drift**. Observation volumes also vary (96,843 in month 7 to 150,936 in month 3). Both patterns make random splitting invalid for realistic evaluation.

---

## 8. Statistical Questions

Formal hypothesis tests are planned for Phase 2. Full details are in [`research/statistical_investigation_plan.md`](statistical_investigation_plan.md).

**For categorical features**: Chi-square test of independence with Cramér's V effect size.
**For numerical features**: Mann–Whitney U test with rank-biserial correlation effect size.
**Multiple comparison correction**: Benjamini–Hochberg FDR at q=0.05.

Priority investigations (by effect size magnitude expected):
1. `housing_status` × fraud (expected large Cramér's V)
2. `employment_status` × fraud (expected large Cramér's V)
3. `credit_risk_score` × fraud (expected medium-large r)
4. `proposed_credit_limit` × fraud (expected medium-large r)
5. `prev_address_months_count` × fraud (expected medium r)
6. `has_other_cards` × fraud (expected medium Phi)
7. Age group (>50 vs ≤50) × fraud (expected medium-large r)

---

## 9. Bias & Fairness Considerations

The paper explicitly positions BAF as a fairness ML benchmark. Phase 1 confirms the following fairness-relevant patterns in Base.csv:

### Protected attributes
1. **`customer_age`**: Applicants over 50 have ~2× higher fraud rate than those ≤50. A fairness-blind model will likely have a higher FPR for the younger (majority) group — or a higher TPR for the older (minority) group — creating disparate impact.

2. **`income`**: Higher-income applicants are associated with higher fraud rates (fraud_mean=0.69 vs legit_mean=0.56). This is counter-intuitive and may reflect that fraudsters impersonate high-income profiles to obtain larger credit limits.

3. **`employment_status`**: Category CC has 13× higher fraud rate than CF. If employment status correlates with demographic groups, model errors may be unevenly distributed across socioeconomic groups.

### Fairness metric (paper recommendation)
**Predictive equality**: ratio of FPR between demographic groups. A ratio close to 1.0 = fair; the paper reports top LightGBM models achieve ~0.3 FPR ratio (legitimate applicants over 50 are >3× more likely to be wrongly rejected than those under 50).

### Phase 5 plan
- Compute group-level FPR, TPR, AUPRC for all demographic groups
- Measure predictive equality at 5% FPR operating point
- Test fairness-aware interventions (threshold optimization, reweighting)
- Use Variants II–V for fairness stress testing

---

## 10. Temporal Considerations

### 10.1 Evidence for temporal drift
- Fraud rate: +69% over 8 months (monotonic increase)
- Observation volumes vary by ±56% across months
- The paper explicitly states fraud patterns evolve over time

### 10.2 Splitting strategy
**Random split (INCORRECT for this dataset)**: Mixes future and past data. Produces optimistic performance estimates that will not replicate in production.

**Temporal split (CORRECT)**: Train on months 0–5 (80% of data, 600,000+ observations), test on months 6–7 (20%, 205,011 observations). This matches the paper's recommended split and reflects real-world deployment.

### 10.3 Implications for modelling
Models must be evaluated under temporal splits to produce honest performance estimates. Random split AUPRC will be compared to temporal split AUPRC as a measure of distributional shift effect (RQ4).

---

## 11. Graph ML Feasibility

Full assessment in [`research/graph_feasibility.md`](graph_feasibility.md).

**Conclusion**: The BAF dataset does **not** support meaningful graph construction. Privacy-by-design removed all entity identifiers (device IDs, email addresses, phone numbers, zip codes, dates of birth), replacing them with aggregation counts. Without identifiers, applicants cannot be linked into a graph.

**Decision**:
- BAF is treated as a purely tabular dataset for Phases 2–5
- RQ7 (Graph ML) is addressed using the **Elliptic++ Bitcoin transaction graph** as a separate experiment, if Graph ML is a required project component

**Note on implicit graph signals**: The velocity and aggregation features (`velocity_6h`, `date_of_birth_distinct_emails_4w`, etc.) encode relational information without constructing an explicit graph. This "relational aggregation" approach is already embedded in the feature set and likely captures most of the graph signal that a GNN would learn.

---

## 12. Dataset Limitations

1. **Selective labelling**: Only post-screening applicants have labels. Pre-screening rejections are unknown.
2. **Synthetic data**: Generated by CTGAN. May not perfectly replicate all real-world patterns.
3. **Self-reporting bias**: Application fields are applicant-provided. Fraudsters may falsify information.
4. **No formal DP guarantees**: Laplacian noise applied, but no strict differential privacy bound.
5. **Anonymized categories**: `payment_type`, `employment_status`, `housing_status` codes are not interpretable without the original mapping.
6. **`device_fraud_count` = 0**: This feature is non-informative in Base.csv; may behave differently in other variants.
7. **Fixed age threshold**: Paper's fairness evaluation uses age>50 as minority. Other definitions yield different results.
8. **Country not disclosed**: Limits geographic generalizability assessment.
9. **Production disclaimer**: Models trained on BAF should NOT be deployed in real fraud detection systems.

---

## 13. Research Questions

Eight Research Questions are documented in full detail in [`research/research_questions.md`](research_questions.md):

| RQ | Question | Phase |
|----|---------|-------|
| **RQ1** | What characteristics distinguish fraudulent from legitimate applications? | 2 |
| **RQ2** | Which features show statistically significant associations with fraud? | 2 |
| **RQ3** | Which ML approach performs best under 89.7:1 class imbalance? | 3 |
| **RQ4** | How does temporal distribution shift affect model performance? | 3 |
| **RQ5** | Does model performance differ across demographic groups? | 5 |
| **RQ6** | Can unsupervised anomaly detection identify fraud without labels? | 4 |
| **RQ7** | Can graph-based information improve detection? (Elliptic++ / conditional) | 6 |
| **RQ8** | Can model predictions be reliably explained using XAI? | 5 |

---

## 14. Plan for Phase 2

Phase 2 — **Data Cleaning, Preprocessing & Exploratory Data Analysis** — will:

1. **Design preprocessing pipeline** based on Phase 1 findings:
   - Remove `device_fraud_count` (zero variance + leakage risk)
   - Treat `month` as split key only (not predictor)
   - Create binary indicator features for sentinel values (-1) in `prev_address_months_count`, `bank_months_count`, `device_distinct_emails_8w`
   - Investigate negative values in `intended_balcon_amount` and `velocity_6h`
   - Encode categorical features appropriately (ordinal vs one-hot)
   - Apply feature scaling where required

2. **Implement temporal split**: train=months 0–5, test=months 6–7 (with optional validation from months 4–5)

3. **Execute formal statistical EDA** (all planned tests from `statistical_investigation_plan.md`):
   - Chi-square + Cramér's V for all categorical features
   - Mann–Whitney U + rank-biserial r for all numerical features
   - Benjamini–Hochberg correction
   - Effect size ranking of all features

4. **Multicollinearity analysis**: Spearman correlation + VIF

5. **Save analysis-ready dataset** to `data/processed/` (train.parquet, validation.parquet, test.parquet)

6. **Produce EDA report** (`research/eda_report.md`) with all statistical findings

---

## Appendix A — Phase 1 Deliverables

| # | Deliverable | File | Status |
|---|-------------|------|--------|
| 1 | Dataset Card | `research/dataset_card.md` | ✅ Complete |
| 2 | Feature Dictionary | `research/feature_dictionary.csv` | ✅ Complete |
| 3 | Data Quality Report | `research/data_quality_report.csv` | ✅ Complete |
| 4 | Target Analysis | Section 3 of notebook + `figures/01_target_distribution.png` | ✅ Complete |
| 5 | EDA Notebook | `notebooks/01_data_understanding.ipynb` | ✅ Complete |
| 6 | Statistical Investigation Plan | `research/statistical_investigation_plan.md` | ✅ Complete |
| 7 | Graph Feasibility Assessment | `research/graph_feasibility.md` | ✅ Complete |
| 8 | Research Question Matrix | `research/research_questions.md` | ✅ Complete |
| + | Phase 1 Report (this document) | `research/phase1_report.md` | ✅ Complete |
| + | Phase Guide | `research/phase_guide.md` | ✅ Complete |
| + | README | `README.md` | ✅ Complete |
| + | Requirements | `requirements.txt` | ✅ Complete |
| + | Config | `config.py` | ✅ Complete |

---

## Appendix B — Phase 1 Completion Criteria

✅ What does one row represent? → One bank account opening application  
✅ What is fraud in this dataset? → Identity theft or fictional identity for credit access  
✅ What does every feature mean? → Documented in `feature_dictionary.csv`  
✅ Which features have missing values? → None (Base.csv has 0 missing values; sentinel -1 values documented)  
✅ How severe is the imbalance? → 89.7:1 (Legitimate:Fraud); 1.10% fraud rate  
✅ Which features risk leakage? → `device_fraud_count` (HIGH), `month` (HIGH if predictor), velocity features (Medium)  
✅ Which variables may introduce fairness concerns? → `customer_age`, `income`, `employment_status`  
✅ Does time matter? → Yes. 69% increase in fraud rate over 8 months. Temporal split mandatory.  
✅ What relationships exist between observations? → Implicit via velocity/aggregation features  
✅ Can we construct a meaningful graph? → No. Privacy-by-design removed all entity identifiers.  
✅ What statistical questions can we test? → Documented in `statistical_investigation_plan.md`  
✅ What are the dataset's limitations? → Documented in `dataset_card.md` and Section 12  
✅ What research questions structure the project? → RQ1–RQ8 in `research_questions.md`  

**Phase 1 is COMPLETE. ✅ Proceeding to Phase 2.**
