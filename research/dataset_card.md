# Dataset Card — Bank Account Fraud Dataset Suite (BAF)

> **Version**: Phase 1 — verified against `Base.csv` and NeurIPS 2022 paper.
> **Last updated**: September 2026

---

## 1. Provenance

| Property | Value |
|----------|-------|
| **Dataset name** | Bank Account Fraud Dataset Suite (BAF) |
| **Short name** | BAF |
| **Authors** | Sérgio Jesus, José Pombal, Duarte Alves, André F. Cruz, Pedro Saleiro, Rita P. Ribeiro, João Gama, Pedro Bizarro |
| **Institution** | Feedzai (industry) + DCC Faculdade de Ciências, Universidade do Porto + LIAAD, INESC TEC, Universidade do Porto |
| **Publication venue** | 36th Conference on Neural Information Processing Systems (NeurIPS 2022) — Datasets and Benchmarks Track |
| **Year** | 2022 |
| **GitHub** | https://github.com/feedzai/bank-account-fraud |
| **Kaggle** | https://www.kaggle.com/datasets/sgpjesus/bank-account-fraud-dataset-neurips-2022 |

### Citation
```bibtex
@inproceedings{jesus2022turning,
  title={Turning the Tables: Biased, Imbalanced, Dynamic Tabular Datasets for ML Evaluation},
  author={Jesus, S{\'e}rgio and Pombal, Jos{\'e} and Alves, Duarte and Cruz, Andr{\'e} F
          and Saleiro, Pedro and Ribeiro, Rita P and Gama, Jo{\~a}o and Bizarro, Pedro},
  booktitle={36th Conference on Neural Information Processing Systems Datasets and Benchmarks Track},
  year={2022}
}
```

---

## 2. Why the Dataset Was Created

The BAF suite was created to address a critical gap in ML research infrastructure: **the absence of large-scale, realistic, privacy-preserving tabular datasets for benchmarking fairness and performance of ML models**.

Prior to BAF, the most widely used Fair ML datasets (UCI Adult, COMPAS, German Credit) suffered from:
- Outdated data (1970s–1990s era)
- Small sample sizes
- Documentation errors and unclear sensitive attributes
- No temporal dynamics or distribution shift
- Tasks disconnected from real-world use cases

BAF addresses all of these by providing:
- 1,000,000 observations per variant (large scale)
- A realistic bank account fraud detection use case (high-stakes domain)
- Temporal structure spanning 8 months (months 0–7)
- Known, controlled bias patterns across 6 variants
- Named, interpretable features (not PCA components)
- Protected demographic attributes (age, income, employment status)
- Privacy preservation via GAN-based synthetic generation

---

## 3. What Problem It Was Designed to Address

The real-world use case is **fraudulent online bank account opening detection**:

> Fraudsters attempt to either impersonate someone via identity theft or create a fictional individual in order to gain access to banking services. After being granted access to a new bank account, the fraudster quickly maxes out the accompanying line of credit or uses the account to receive illicit payments. All costs are sustained by the bank, as there is no way of tracing the fraudster's true identity. *(Jesus et al., 2022)*

A positive prediction (flagged as fraud) leads to **rejection of the application** (a punitive action). A false positive means a legitimate customer is wrongly denied banking services. This creates both:
- A **performance challenge**: maximize fraud detection without excessive false positives
- A **fairness challenge**: ensure rejection rates are not disproportionate across demographic groups

---

## 4. Data Generation Methodology

The dataset is **entirely synthetic** and was generated via the following pipeline:

### Step 1 — Feature Selection from Real Data
Starting from an anonymized real-world bank account fraud dataset, the top 30 most predictive and interpretable features were selected. This involved:
- Training 5 best-performing LightGBM models (out of 200 hyperparameter configurations via random search)
- Taking the union of the top-30 most important features from these 5 models
- Manually reducing from 43 to 30 features for interpretability and reduced redundancy

### Step 2 — Privacy Preservation
To protect individual applicant privacy:
- **Laplacian noise** was injected into the original dataset prior to GAN training (differential privacy mechanism)
- `age` and `income` were **categorized** (discretized into bins) before GAN training so the model never sees exact personal values
- Generated instances were guaranteed to not exactly match any original instance

### Step 3 — GAN Training
A **CTGAN** (Conditional Tabular GAN) model was trained on the privatized, feature-selected dataset. The CTGAN was adapted to handle:
- Categorical variables (encoded via label encoding)
- Non-normally distributed continuous variables (CTGAN's mode-specific normalization)
- Temporal structure (by conditioning on the `month` column)
- 70 CTGAN models were trained (random hyperparameter search)
- Training was done on 4× Nvidia GeForce RTX 2080 Ti (~13 days total compute time)

### Step 4 — Sampling
2.5 million instances were generated. These were then down-sampled to 1 million observations per variant, such that the monthly observation distribution and fraud prevalence by month approximately matched the original dataset.

### Step 5 — Bias Injection (Variants I–V)
For each variant, controlled bias patterns were introduced through:
- **Group size disparity**: controlling the proportions of age groups
- **Prevalence disparity**: controlling fraud rate by age group
- **Separability disparity**: appending synthetic features with group-dependent correlations to the target

---

## 5. Dataset Structure

### Core Facts (verified from `Base.csv`)

| Property | Value |
|----------|-------|
| **Total records** | 1,000,000 |
| **Total columns** | 32 (30 features + `fraud_bool` target + `month` temporal index) |
| **Target column** | `fraud_bool` |
| **Temporal column** | `month` (values: 0–7, spanning 8 months, February–September) |
| **Total fraud cases** | 11,029 |
| **Total legitimate cases** | 988,971 |
| **Fraud prevalence** | ~1.10% overall |
| **Fraud rate range by month** | 0.87% (month 2) to 1.47% (month 7) |
| **Missing values** | **0** (no missing values in Base.csv) |
| **Duplicate rows** | Not confirmed at this stage |
| **Memory (estimate)** | ~200 MB on disk (CSV) |

### Class Imbalance

```
Total observations:   1,000,000
Legitimate (0):         988,971  (98.90%)
Fraud (1):               11,029   (1.10%)

Imbalance ratio (Legitimate : Fraud) = 89.7 : 1
```

This is a **severely imbalanced** dataset. Standard accuracy is misleading — a model predicting all-legitimate would achieve 98.9% accuracy. Evaluation must use AUPRC, F1, or TPR@fixed FPR.

---

## 6. Unit of Observation

**One row = one individual bank account opening application.**

Each application was made on an online platform where the applicant explicitly consented to data storage. The application includes:
- Information provided directly by the applicant (employment status, etc.)
- Information derived from the applicant's data (e.g., whether the provided phone number is valid)
- Aggregations of data from the platform (e.g., frequency of applications at the same zip code over the past 4 weeks)

---

## 7. Target Variable

| Property | Value |
|----------|-------|
| **Column name** | `fraud_bool` |
| **Type** | Binary integer (0 or 1) |
| **Values** | 0 = Legitimate application, 1 = Fraudulent application |
| **Note in paper** | Listed as `is_fraud` in the paper body; the actual column name in the data is `fraud_bool` |

**Fraud definition**: A fraudulent application is one where the applicant is either impersonating another person (identity theft) or creating a fictional identity to gain illegitimate access to banking services and credit.

**Important limitation (selective labelling)**: Labels are only available for applications that passed minimal pre-screening (regulatory checks, age ≥18, country of residence). Applications rejected by pre-screening rules have unknown true labels. This means the dataset may underrepresent certain fraud patterns caught by pre-screening rules, introducing selection bias. The authors note the pre-screening was minimal, so this bias is limited.

---

## 8. Features

### Feature Type Summary

| Type | Count | Examples |
|------|-------|---------|
| Continuous numerical | 8 | `name_email_similarity`, `days_since_request`, `velocity_6h/24h/4w`, `session_length_in_minutes`, `intended_balcon_amount` |
| Discrete/count integer | 10 | `prev_address_months_count`, `current_address_months_count`, `zip_count_4w`, `bank_branch_count_8w`, `date_of_birth_distinct_emails_4w`, `credit_risk_score`, `bank_months_count`, `device_distinct_emails_8w`, `device_fraud_count` |
| Categorical (encoded as object) | 5 | `payment_type`, `employment_status`, `housing_status`, `source`, `device_os` |
| Binary integer (0/1) | 7 | `email_is_free`, `phone_home_valid`, `phone_mobile_valid`, `has_other_cards`, `foreign_request`, `keep_alive_session` |
| Binned/discretized numerical | 3 | `income` (9 bins), `customer_age` (9 bins), `proposed_credit_limit` (12 values) |
| Temporal index | 1 | `month` (0–7) |
| Target | 1 | `fraud_bool` |

> **Note**: `income` and `customer_age` are discretized (binned) for privacy. They have 9 unique values each. `proposed_credit_limit` has 12 distinct values. These are not truly continuous despite being stored as floats/integers.

### Protected Attributes (from paper)

The paper explicitly identifies three variables usable as protected attributes for fairness analysis:
1. `customer_age` — Categorized into bins. Paper uses age>50 vs ≤50 as the binary group split (approximately 80/20 split; older group has ~2× higher fraud rate)
2. `income` — Binned by quantile
3. `employment_status` — 7 categories (CA–CG)

---

## 9. Temporal Information

| Property | Value |
|----------|-------|
| **Temporal column** | `month` |
| **Range** | 0 to 7 (8 months) |
| **Real-world period** | February to September (year not disclosed) |
| **Observations per month** | 96,843 (month 7) to 150,936 (month 3) |
| **Fraud rate by month** | 0.87% (month 2) to 1.47% (month 7) — **increases over time** |
| **Author-recommended split** | Months 0–5 (train), months 6–7 (test) |

**Key temporal finding**: Fraud rate increases monotonically from month 2 to month 7. This suggests **temporal drift** — the fraud landscape changes over the observation window. Random splitting would leak future information into training, making temporal splitting mandatory for realistic evaluation.

---

## 10. Dataset Variants

| Variant | Group Size Majority | Group Size Minority | Fraud Rate Majority | Fraud Rate Minority | Bias Type |
|---------|---------------------|---------------------|---------------------|---------------------|-----------|
| **Base** | 77% | 23% | 0.9% | 1.8% | Group size + prevalence disparity (natural) |
| **Variant I** | 90% | 10% | 1.1% | 1.1% | Aggravated group size disparity; no prevalence disparity |
| **Variant II** | 50% | 50% | 0.4% | 1.9% | Equal group size; steep prevalence disparity (5× ratio) |
| **Variant III** | 50% | 50% | 1.1% | 1.1% | Equal size & prevalence; **separability disparity** (majority group easier to classify) |
| **Variant IV** | 50% | 50% | 0.3% (train) / 1.5% (test) | 1.7% (train) / 1.5% (test) | Temporal prevalence disparity (present in training, disappears in test) |
| **Variant V** | 50% | 50% | 1.1% | 1.1% | Temporal separability disparity (present in training months, removed in test months) |

**Protected attribute definition**: Age group (young ≤50 = majority in Base/Original; old >50 = minority in Base/Original).

---

## 11. Known Limitations

### 1. Selective Labelling Bias
Only applications that passed regulatory/business pre-screening have labels. Applications rejected before reaching the fraud model have unknown fraud status. The pool is as wide as regulations allow (18+, specific country residents), but some selection bias is unavoidable.

### 2. Synthetic Data Fidelity
The data was generated by a CTGAN. While the authors validated statistical similarity, synthetic data may not perfectly capture all complex real-world patterns. Models trained on BAF should not be deployed in production.

### 3. Applicant Self-Reporting Bias
Many application fields are self-reported by applicants. Fraudsters may intentionally provide false information (e.g., incorrect employment status) to boost acceptance probability. Legitimate applicants may make honest errors. This noise is inherent to the domain and cannot be corrected.

### 4. No Differential Privacy Guarantees
The authors chose to apply Laplacian noise + categorization rather than strict differential-privacy-constrained GAN training, because DP-GAN methods (PATE-CTGAN, DPCTGAN) produced insufficiently useful data. Therefore, while re-identification is non-trivial, there are no formal differential privacy guarantees.

### 5. Anonymized Feature Names
Categorical features (`payment_type`, `employment_status`, `housing_status`) are anonymized with coded labels (CA, CB, CC...; BA, BB...; AA, AB...). The precise real-world meaning of each category cannot be recovered.

### 6. Age Threshold Arbitrariness
The paper defines age groups as ≤50 vs >50 for fairness evaluation. This is a specific design choice, not a universal truth. Different thresholds produce different group sizes and prevalence ratios.

### 7. `device_fraud_count` is Zero for All Records
In `Base.csv`, `device_fraud_count` has exactly 1 unique value (0). This feature carries no discriminative information in the Base variant and should be noted as a potential anomaly.

### 8. Country Not Disclosed
The data originates from a large consumer bank in a specific country (likely within the EU, given GDPR references and banking regulation mentions). The country is not disclosed, limiting geographic generalizability assessment.

---

## 12. Intended Research Use

The authors explicitly designed BAF for:
- Evaluating **predictive performance** of ML classifiers under imbalance and temporal dynamics
- Evaluating **algorithmic fairness** of ML classifiers across demographic groups
- Benchmarking **fairness-aware ML methods** (pre-, in-, and post-processing)
- Studying **temporal distribution shift** and its interaction with fairness

The authors **explicitly note** that models trained on BAF should NOT be deployed in real fraud detection systems.

---

## 13. Summary Statistics Table

| Property | Value (Base.csv) |
|----------|-----------------|
| Dataset | Bank Account Fraud Dataset Suite — Base |
| Domain | Financial fraud (bank account opening) |
| Task | Binary fraud classification |
| Unit of observation | Individual bank account opening application |
| Target | `fraud_bool` (0=legitimate, 1=fraud) |
| Number of records | 1,000,000 |
| Number of features | 30 (+ target + month = 32 columns total) |
| Continuous numerical | 8 |
| Discrete/count integer | 10 |
| Categorical (string) | 5 |
| Binary integer | 7 |
| Binned/discretized | 3 |
| Missing values | 0 (none) |
| Fraud cases | 11,029 (1.10%) |
| Legitimate cases | 988,971 (98.90%) |
| Class imbalance ratio | 89.7 : 1 (Legitimate : Fraud) |
| Temporal information | `month` column (0–7) |
| Protected attributes | `customer_age`, `income`, `employment_status` |
| Data provenance | Synthetic (CTGAN on anonymized real data) |
| Known limitations | Selective labelling, self-reporting noise, anonymized feature names, no formal DP guarantees |
