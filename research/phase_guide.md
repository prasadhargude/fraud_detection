# 📋 Fraud Detection Project — Phase Guide

> **Project**: Bank Account Fraud Detection using the BAF Dataset Suite (NeurIPS 2022)
> **Goal**: Research-quality fraud detection system covering statistical analysis, classical ML, XAI, anomaly detection, fairness analysis, and Graph ML.
> **Maintained by**: Updated at the completion of each phase.

---

## Table of Contents

1. [Phase 1 — Research & Dataset Understanding](#phase-1)
2. [Phase 2 — Data Cleaning, Preprocessing & EDA](#phase-2)
3. [Phase 3 — Baseline Modelling & Evaluation](#phase-3)
4. [Phase 4 — Advanced Modelling](#phase-4)
5. [Phase 5 — Explainability & Fairness](#phase-5)
6. [Phase 6 — Graph ML (Conditional)](#phase-6)
7. [Phase 7 — Reporting & Dashboard](#phase-7)

---

<a name="phase-1"></a>
## Phase 1 — Research & Dataset Understanding

**Status**: ✅ Complete
**Primary objective**: Establish a rigorous scientific foundation before any modelling. Understand the dataset deeply enough that every subsequent data science decision can be justified with evidence.

### What is done in this phase

#### 1.1 Research Background Establishment
We begin by reading the original NeurIPS 2022 paper *"Turning the Tables: Biased, Imbalanced, Dynamic Tabular Datasets for ML Evaluation"* by Jesus et al. We document:
- Full provenance: authors, institution, publication venue, year, DOI
- The real-world problem motivating the dataset (bank account fraud in financial services)
- The synthetic data generation methodology (based on real transaction data, anonymized and extended using copula-based synthesis)
- Why synthetic data was chosen (privacy preservation + controlled bias injection)

This ensures our project has proper academic grounding and we can correctly situate the dataset within the fraud detection literature.

#### 1.2 Dataset Variant Documentation
The BAF suite contains 6 dataset variants: **Base** and **Variants I–V**. Each variant introduces a different type of dataset challenge:
- **Base**: Clean, unmodified baseline dataset (~1M observations)
- **Variant I**: Introduces temporal drift (concept drift over time)
- **Variant II**: Introduces label noise (some fraud labels flipped)
- **Variant III**: Introduces class imbalance changes
- **Variant IV**: Introduces feature drift
- **Variant V**: Combined challenges

Understanding what each variant represents is essential for designing the correct evaluation strategy in later phases (e.g., using Variant I requires temporal validation, not random splits).

#### 1.3 Dataset Card Creation (`research/dataset_card.md`)
A structured summary of the dataset covering provenance, unit of observation, target definition, feature types, class imbalance, missing values, sensitive attributes, and known limitations. This serves as the formal dataset description for the project report.

#### 1.4 Raw Data Loading & Structural Audit
We load `Base.csv` (the primary dataset) without any preprocessing and establish basic structural facts:
- Number of observations and features
- Data types per column
- Memory usage
- First look at feature names and values

This is the raw, unmodified ground truth from which all decisions are made. We do not change anything at this stage.

#### 1.5 Feature Inventory (`research/feature_dictionary.csv`)
A complete, verified feature-by-feature inventory documenting:
- Feature name, data type, role (predictor/target/identifier)
- Semantic meaning (what the variable represents in the real world)
- Cardinality (number of unique values)
- Missing value count and percentage
- Leakage risk classification (Low / Medium / High) with reasoning

This is critical because: (a) we need to understand what we're modelling, and (b) some features may have been generated after the fraud event and cannot legitimately be used for prediction.

#### 1.6 Data Quality Report (`research/data_quality_report.csv`)
A per-feature quality audit covering:
- Missing values (count and percentage)
- Zero counts
- Negative value detection
- Outlier counts (IQR method)
- Cardinality
- Min/max/range

This feeds directly into Phase 2 preprocessing decisions.

#### 1.7 Target Variable Analysis
We quantify the class imbalance:
- Total observations
- Fraud count and percentage
- Legitimate count and percentage
- Imbalance ratio (Legitimate : Fraud)

BAF is specifically designed to be imbalanced. Understanding the exact ratio determines which techniques we'll use in Phase 3 (SMOTE, class weighting, precision-recall focus, etc.).

#### 1.8 Missingness Audit
We audit every feature's missing value pattern:
- Generate a missingness heatmap
- Check whether missingness is random (MCAR) or systematic (MAR/MNAR)
- Crucially: test whether features that are missing have a different fraud rate than features that are present

This "missingness as a signal" analysis can generate additional binary indicator features in Phase 2.

#### 1.9 Numerical Feature Audit
For every numerical variable, we compute:
- Descriptive statistics (mean, median, std, min, max, Q1, Q3, IQR)
- Skewness
- Outlier count (IQR-based)
- Distributional plots (histograms + boxplots), overlaid by fraud vs legitimate

The goal is not to fix distributions yet — it's to understand the data-generating process.

#### 1.10 Categorical Feature Audit
For every categorical variable:
- Category frequencies
- Rare category identification
- Fraud rate per category

High-fraud-rate categories become candidate predictors in Phase 3.

#### 1.11 Temporal Structure Investigation
The BAF dataset contains a `month` column indicating the time period of the application. We:
- Plot the number of observations per month
- Plot fraud rate over time
- Assess whether fraud patterns change (drift) over the observation window

This directly determines whether we need temporal train/test splits in Phase 3.

#### 1.12 Sensitive Attribute Identification
We identify variables that may represent protected demographic characteristics (age, income, employment status, housing, geographic information). These are documented but **not removed** — in Phase 5 we will evaluate model fairness across these groups.

#### 1.13 Graph ML Feasibility Assessment (`research/graph_feasibility.md`)
We inspect whether the BAF dataset contains repeated entity identifiers — device IDs, email domains, phone numbers, addresses, etc. — that would naturally connect applications into a graph. If applicant A and applicant B share a device fingerprint, that is a potential edge. We assess:
- What entity types are present
- Whether entities repeat across applications
- What graph structure would look like
- Whether Graph ML would be genuine (data-driven) or artificial (forced)

This determines whether Phase 6 proceeds.

#### 1.14 Statistical Investigation Plan (`research/statistical_investigation_plan.md`)
We define the statistical questions for Phase 2, including the appropriate test for each question (Chi-square for categorical associations, Mann–Whitney U for non-normal numerical differences, effect size measures alongside p-values).

#### 1.15 Research Question Matrix (`research/research_questions.md`)
Eight formal Research Questions (RQ1–RQ8) that structure the entire subsequent project:
- RQ1: Feature characteristics distinguishing fraud from legitimate
- RQ2: Statistically significant feature associations
- RQ3: Best ML approach under severe class imbalance
- RQ4: Temporal/distribution shift effects on model performance
- RQ5: Demographic fairness of model predictions
- RQ6: Anomaly detection without supervision
- RQ7: Graph-based information value
- RQ8: XAI reliability and explanations

#### 1.16 Phase 1 Report (`research/phase1_report.md`)
A 5–10 page synthesis document integrating all of the above into a structured academic-style report. This is the primary deliverable of Phase 1 and feeds directly into the project paper.

### What is NOT done in this phase
- ❌ No model training
- ❌ No feature engineering or transformation
- ❌ No SMOTE or imbalance handling
- ❌ No hyperparameter tuning
- ❌ No claim that any feature is "the most important"
- ❌ No removal of columns without documented justification
- ❌ No dashboard building

### Key outputs
| File | Purpose |
|------|---------|
| `research/dataset_card.md` | Formal dataset description |
| `research/feature_dictionary.csv` | Per-feature inventory |
| `research/data_quality_report.csv` | Per-feature quality metrics |
| `research/statistical_investigation_plan.md` | Planned statistical tests |
| `research/graph_feasibility.md` | Graph ML decision |
| `research/research_questions.md` | RQ1–RQ8 |
| `research/phase1_report.md` | Phase 1 synthesis report |
| `notebooks/01_data_understanding.ipynb` | Full EDA notebook |
| `requirements.txt` | Pinned Python environment |
| `README.md` | Project overview & reproducibility |
| `config.py` | Central configuration |

### Completion criteria
Phase 1 is complete when you can answer all of:
- What does one row represent?
- What exactly is fraud in this dataset?
- What does every feature mean?
- Which features have missing values?
- How severe is the class imbalance (exact ratio)?
- Which features risk data leakage?
- Which variables may introduce fairness concerns?
- Does time matter for modelling?
- What relationships exist between observations?
- Can we construct a meaningful graph?
- What statistical questions can we test in Phase 2?
- What are the dataset's limitations?
- What 8 Research Questions structure the project?

---

<a name="phase-2"></a>
## Phase 2 — Data Cleaning, Preprocessing & Exploratory Data Analysis

**Status**: ✅ Complete
**Depends on**: Phase 1 complete

### Purpose

Phase 2 transforms the raw audited dataset from Phase 1 into **validated, analysis-ready train/validation/test splits** and conducts formal statistical EDA that provides the evidence base for every Phase 3 modelling decision. The guiding question is: *what can the data itself tell us about fraud before any model is trained?*

---

### Stage 2.1 — Data Validation Snapshot

Before modifying anything, we verify all Phase 1 assumptions against the actual data:
- Shape (1,000,000 × 32), target existence, binary target, no nulls in target
- Duplicate rows (none found)
- Zero-variance features (`device_fraud_count` confirmed)
- Unexpected negative values (`velocity_6h`: 44)
- Sentinel -1 value counts per feature

**The raw dataset is never overwritten.** `data/raw/Base.csv` remains the immutable source.

**Validation results**:
- All 1,000,000 rows and 32 columns confirmed
- No missing values, no duplicate rows
- `device_fraud_count` = 0 for all rows — zero variance confirmed
- `velocity_6h` has 44 negative values (GAN boundary artifact)
- `intended_balcon_amount` has 742,523 negative values (74.3%) — semantically valid

---

### Stage 2.2 — Cleaning & Semantic Treatment

**Principle**: Every cleaning action requires documented justification. Nothing is changed arbitrarily.

**Actions taken**:

| Action | Feature | Justification |
|--------|---------|---------------|
| Remove | `device_fraud_count` | Zero variance + potential post-hoc leakage |
| Split key only | `month` | Temporal index, not a causal predictor |
| Create indicator + NaN | `prev_address_months_count` = -1 | No previous address: 4.56× higher fraud rate |
| Create indicator + NaN | `bank_months_count` = -1 | No bank history: 1.77× higher fraud rate |
| Create indicator + NaN | `device_distinct_emails_8w` = -1 | Insufficient data for signal (0.04% of rows) |
| Clip to 0 | `velocity_6h` 44 negatives | GAN boundary artifact near distribution minimum |
| Retain as-is | `intended_balcon_amount` negatives | Valid financial state (fraud rate 1.31% vs 0.50% positive) |
| Ordinal encode | 5 categorical features | Tree-model compatibility; fit on training set only |
| Median impute | 3 NaN features post-sentinel | Robust to outliers; fit on training set only |

**Sentinel fraud rate analysis** (key finding):
- `prev_address_missing = 1`: **1.42% fraud** vs 0.31% when present = **4.56× ratio** — new indicator is one of the strongest predictors
- `bank_history_missing = 1`: **1.63% fraud** vs 0.92% = **1.77× ratio** — informative
- `device_email_history_missing = 1`: 1.11% vs 1.10% = 1.01× — not informative (retained for documentation)

Full rationale documented in [`research/preprocessing_decisions.md`](preprocessing_decisions.md).

---

### Stage 2.3 — Temporal Split

```
Time →  Month 0 ── 1 ── 2 ── 3 ┃ 4 ── 5 ┃ 6 ── 7
         ←──────── TRAIN ────────→ ←── VAL ──→ ←─ TEST ─→
```

| Split | Months | N | Fraud | Fraud rate |
|-------|--------|---|-------|------------|
| Train | 0–3 | 547,975 | 5,288 | 0.97% |
| Validation | 4–5 | 247,014 | 2,863 | 1.16% |
| Test | 6–7 | 205,011 | 2,878 | 1.40% |

**Leakage prevention**:
- Imputation medians fitted on TRAIN ONLY, applied to val/test
- Categorical encoding fitted on TRAIN ONLY
- No SMOTE applied here — deferred to Phase 3 (applying before splitting causes leakage)

**Fraud rate drift**: 0.97% (train) → 1.40% (test) = **+44% relative increase** across the train-test boundary.

Files saved: `data/processed/train.parquet`, `validation.parquet`, `test.parquet`

---

### Stage 2.4 — Formal Statistical EDA

All tests run on the **training set only**.

**Tests**:
- Categorical features: Pearson Chi-square (χ²) + Cramér's V
- Numerical/binary features: Mann-Whitney U + Rank-biserial correlation (r)
- Multiple testing: Benjamini-Hochberg FDR correction at q = 0.05

**Results**:
- **30 / 32 features** are statistically significant after BH correction
- 2 features with Large effect: `customer_age` (|r|=0.325), `credit_risk_score` (|r|=0.305)
- 7 features with Medium effect (0.1 ≤ |r| < 0.3)
- 9 features with Small effect
- Not significant: `source` (V=0.004), `device_email_history_missing` (insufficient data)

**Top 5 predictors by effect size**:
1. `customer_age` — r=0.325, Large — Fraud HIGHER (older applicants more likely to be fraud)
2. `credit_risk_score` — r=0.305, Large — Fraud HIGHER (fraudsters target high-credit applications)
3. `current_address_months_count` — r=0.281, Medium — Fraud HIGHER (fabricated long address history)
4. `proposed_credit_limit` — r=0.262, Medium — Fraud HIGHER (higher-limit applications targeted)
5. `income` — r=0.260, Medium — Fraud HIGHER (fraudsters impersonate high-income profiles)

> **Important note on p-values**: With 547,975 training observations, statistical significance is trivially achieved. **Effect size** is the meaningful metric. The ranked table in `research/eda_report.md` is the primary output, not p-values alone.

---

### Stage 2.5 — Multicollinearity & Correlation

**Spearman correlation**:
- Only 3 pairs show |r| ≥ 0.5 (moderate threshold):
  - `current_address_months_count` ↕ `prev_address_missing`: r=0.683
  - `bank_branch_count_8w` ↕ `bank_history_missing`: r=−0.652
  - `credit_risk_score` ↕ `proposed_credit_limit`: r=0.636
- None of these pairs are truly redundant — all retained with justification

**VIF**:
- All features: VIF < 2
- Maximum VIF: 1.77 (`credit_risk_score`)
- **No multicollinearity concern** for the feature set

**Decision**: No features removed based on multicollinearity. All 32 features enter Phase 3.

---

### Stage 2.6 — Phase 2 Figures (Publication-quality)

| Figure | File | Description |
|--------|------|-------------|
| 06 | `06_effect_size_ranking.png` | Top 20 features ranked by |effect size| |
| 07 | `07_categorical_fraud_rates.png` | Fraud rate per category for all 5 categorical features |
| 08 | `08_numerical_distributions.png` | KDE overlay: fraud vs legitimate for top 8 numerical features |
| 09 | `09_correlation_matrix.png` | Spearman correlation heatmap (numerical features) |
| 10 | `10_temporal_split.png` | Fraud rate and N per train/val/test split |
| 11 | `11_vif_chart.png` | VIF bar chart for all numerical features |

---

### What is NOT done in this phase
- ❌ No model training
- ❌ No SMOTE or oversampling
- ❌ No hyperparameter selection
- ❌ No feature selection (features removed only for leakage/zero-variance reasons)
- ❌ No test set exploration (test parquet is saved, never analysed)

---

### Key outputs

| File | Purpose |
|------|---------|
| `data/processed/train.parquet` | Training set (months 0–3, 547,975 rows) |
| `data/processed/validation.parquet` | Validation set (months 4–5, 247,014 rows) |
| `data/processed/test.parquet` | Test set (months 6–7, 205,011 rows) |
| `research/preprocessing_decisions.md` | 10 documented cleaning decisions with justifications |
| `research/eda_report.md` | Full statistical EDA report |
| `research/statistical_results.csv` | All 32 features: test statistic, p-value, BH-adjusted p, effect size, rank |
| `research/categorical_tests.csv` | Categorical subset |
| `research/numerical_tests.csv` | Numerical/binary subset |
| `research/correlation_report.csv` | Full Spearman matrix |
| `research/high_correlation_pairs.csv` | Pairs with |r| ≥ 0.5 |
| `research/vif_report.csv` | VIF per feature |
| `research/validation_snapshot.json` | Machine-readable validation results |
| `research/split_info.json` | Split metadata and feature list |
| `research/categorical_encodings.json` | Category-to-integer mappings |
| `research/imputation_values.json` | Train-set medians used for NaN imputation |
| `notebooks/02_cleaning_statistical_eda.ipynb` | Full executed Phase 2 notebook |
| `figures/phase2/` | 6 publication-quality plots |

### Phase 2 success criteria — all met ✅
- ✅ Raw data internally consistent? Yes — all validation checks pass
- ✅ Sentinel -1 values semantically treated? Yes — decomposed into indicator + imputed
- ✅ Suspicious negatives investigated? Yes — velocity clipped, balcon retained
- ✅ Zero-variance columns removed with justification? Yes — `device_fraud_count`
- ✅ Every feature's association with fraud measured? Yes — all 32 tested, 30 significant
- ✅ Effect sizes calculated and ranked? Yes — `statistical_results.csv`
- ✅ Multiple testing correction applied? Yes — BH FDR q=0.05
- ✅ Multicollinearity assessed? Yes — VIF < 2 for all features
- ✅ Temporal drift confirmed? Yes — 0.97% → 1.40% fraud rate (+44%)
- ✅ Train/val/test parquet files saved? Yes
- ✅ Preprocessing pipeline reproducible? Yes — from `scripts/phase2_pipeline.py`
- ✅ Final feature set documented? Yes — 32 features, justified

---


### What will be done in this phase

Phase 2 transforms the raw, audited dataset from Phase 1 into an **analysis-ready dataset** and conducts the formal statistical EDA that generates the insights driving modelling decisions. Everything done here must be justified by Phase 1 findings.

#### 2.1 Preprocessing Pipeline Design
Based on Phase 1 findings, we design a formal preprocessing pipeline covering:
- **Missing value imputation**: Strategy per feature (median, mode, indicator flag, or removal), justified by missingness type discovered in Phase 1
- **Outlier treatment**: Decision per feature (cap/floor, transform, or leave) based on Phase 1 outlier audit
- **Feature encoding**: Binary, ordinal, or one-hot encoding per categorical feature, based on cardinality and order
- **Feature scaling**: Standardisation or normalisation for features that require it
- **Leakage removal**: Remove or quarantine features identified as high leakage risk in Phase 1

All decisions are documented in a Preprocessing Decision Log.

#### 2.2 Missingness Indicator Features
For features where Phase 1 showed that missingness correlates with fraud rate, we create binary indicator columns (`feature_X_is_missing`). These become engineered features.

#### 2.3 Temporal Feature Engineering
Based on Phase 1 temporal analysis, we may extract temporal features from the `month` column (e.g., quarter, application recency) if meaningful variation was found.

#### 2.4 Formal Statistical EDA
Execute the Statistical Investigation Plan from Phase 1:
- **Chi-square tests** for all categorical feature × fraud associations, with effect sizes (Cramér's V)
- **Mann–Whitney U tests** for all numerical feature × fraud associations, with effect sizes (rank-biserial correlation)
- Multiple comparison correction (Bonferroni or Benjamini–Hochberg)
- Feature-level summary: p-value, effect size, significance classification

#### 2.5 Distribution Analysis
Formal distributional comparison of every feature between fraud and legitimate groups:
- KDE plots (fraud vs legitimate overlay)
- Q-Q plots for normality assessment
- Variance ratio tests

#### 2.6 Multicollinearity Analysis
- Correlation matrix (Pearson + Spearman)
- Variance Inflation Factor (VIF) for numerical features
- Identify and document highly correlated feature pairs

This informs feature selection in Phase 3.

#### 2.7 Train/Validation/Test Split Design
Design and implement the data split strategy:
- **Option A**: Random stratified split (80/10/10)
- **Option B**: Temporal split (train on early months, test on later months)
- Document both; implement temporal split as primary based on Phase 1 findings

#### 2.8 Analysis-Ready Dataset
Save the clean, processed dataset to `data/processed/`:
- `train.parquet`
- `validation.parquet`
- `test.parquet`
- `preprocessing_pipeline.pkl`

#### 2.9 EDA Report
Create `notebooks/02_eda.ipynb` and `research/eda_report.md` containing the full statistical and visual EDA findings that will appear in the project paper.

### Key outputs
| File | Purpose |
|------|---------|
| `data/processed/train.parquet` | Training set |
| `data/processed/validation.parquet` | Validation set |
| `data/processed/test.parquet` | Test set |
| `research/preprocessing_decisions.md` | Documented decisions log |
| `research/eda_report.md` | Statistical EDA findings |
| `notebooks/02_eda.ipynb` | Full EDA notebook |

---

<a name="phase-3"></a>
## Phase 3 — Baseline Modelling & Evaluation

**Status**: ⬜ Not started
**Depends on**: Phase 2 complete

### What will be done in this phase

Phase 3 trains and evaluates a progression of models from simple baselines to strong classifiers, always under the constraint of severe class imbalance and using the evaluation framework appropriate for fraud detection.

#### 3.1 Evaluation Framework
Establish the correct metrics for imbalanced fraud detection:
- **Primary**: AUPRC (Area Under Precision-Recall Curve) — appropriate for imbalanced classification
- **Secondary**: ROC-AUC, F1-score (macro and fraud class), Matthews Correlation Coefficient
- **Business-relevant**: Precision at fixed recall thresholds (e.g., Precision @ Recall=0.80)
- **Not primary**: Accuracy (misleading under imbalance)

#### 3.2 Baseline Models
- Dummy classifier (majority class, stratified)
- Logistic Regression (with and without class weighting)
- Decision Tree (shallow, interpretable)

#### 3.3 Imbalance Handling Strategies
For each model, compare:
- No handling (class_weight='balanced')
- SMOTE oversampling
- ADASYN
- Cost-sensitive learning

Document the effect of each strategy on AUPRC vs recall.

#### 3.4 Tree-Based Ensemble Models
- Random Forest
- XGBoost (primary strong model)
- LightGBM

With proper hyperparameter tuning using Optuna on the validation set.

#### 3.5 Temporal Validation
Re-evaluate all models using temporal train/test split (RQ4).
Compare: random split AUPRC vs temporal split AUPRC.
Document performance degradation.

#### 3.6 Model Comparison Table
Produce a formal comparison table of all models across all metrics.

### Key outputs
| File | Purpose |
|------|---------|
| `models/` | Serialised model files |
| `results/model_comparison.csv` | Cross-model evaluation |
| `notebooks/03_baseline_modelling.ipynb` | Training notebook |
| `research/modelling_report.md` | Modelling decisions & results |

---

<a name="phase-4"></a>
## Phase 4 — Advanced Modelling

**Status**: ⬜ Not started
**Depends on**: Phase 3 complete

### What will be done in this phase

Phase 4 extends Phase 3 with anomaly detection (unsupervised), semi-supervised learning, and potentially neural approaches, addressing RQ6.

#### 4.1 Anomaly Detection (Unsupervised)
- Isolation Forest
- Local Outlier Factor
- Autoencoder-based anomaly detection

Evaluate: can we detect fraud patterns without using fraud labels?

#### 4.2 Semi-supervised Learning
Explore whether we can leverage unlabelled data to improve detection.

#### 4.3 Stacking / Ensembling
Combine best Phase 3 models using stacking.

### Key outputs
| File | Purpose |
|------|---------|
| `notebooks/04_advanced_modelling.ipynb` | Advanced model notebook |
| `research/advanced_modelling_report.md` | Advanced modelling findings |

---

<a name="phase-5"></a>
## Phase 5 — Explainability & Fairness

**Status**: ⬜ Not started
**Depends on**: Phase 3 complete

### What will be done in this phase

Phase 5 addresses two critical research questions: what makes the model predict fraud (XAI), and does it treat demographic groups equally (fairness).

#### 5.1 Explainability (XAI)
- SHAP values for the best Phase 3 model (XGBoost/LightGBM)
- Feature importance plots (global)
- Individual prediction explanations (local SHAP)
- SHAP interaction values for key feature pairs
- Comparison: SHAP feature importance vs model's native feature importance

#### 5.2 Fairness Analysis
Using sensitive attributes identified in Phase 1:
- Group-level performance metrics (AUPRC by demographic group)
- Disparate impact ratio
- Equal opportunity difference
- Equalized odds difference
- Fairness/accuracy tradeoff analysis

#### 5.3 Bias Mitigation (if needed)
If significant fairness gaps are found, explore:
- Reweighting
- Threshold optimization per group
- In-processing fairness constraints

### Key outputs
| File | Purpose |
|------|---------|
| `notebooks/05_xai_fairness.ipynb` | XAI & fairness notebook |
| `research/xai_report.md` | Explainability findings |
| `research/fairness_report.md` | Fairness analysis results |

---

<a name="phase-6"></a>
## Phase 6 — Graph ML (Conditional)

**Status**: ⬜ Not started — **conditional on Phase 1 Graph Feasibility Decision**
**Depends on**: Phase 1 feasibility decision + Phase 3 complete

### What will be done in this phase

**This phase only proceeds if Phase 1 determines that a meaningful graph can be constructed from BAF data.** If not, we may substitute an experiment using the Elliptic++ Bitcoin transaction graph dataset instead.

#### 6.1 Graph Construction
If BAF supports a graph:
- Build a graph where nodes = applications (and/or shared entities)
- Define edges via shared entity identifiers (device, email domain, address, etc.)
- Assign node features from BAF feature set
- Create node-level fraud prediction task

#### 6.2 Graph ML Models
- Graph Convolutional Network (GCN)
- Graph Attention Network (GAT)
- GraphSAGE (inductive, handles unseen nodes)
- Potentially: Relational Graph Convolutional Network if multi-entity

#### 6.3 Comparison
GNN performance vs best tabular model from Phase 3.
Does graph structure add information beyond individual features?

### Key outputs
| File | Purpose |
|------|---------|
| `notebooks/06_graph_ml.ipynb` | Graph ML notebook |
| `research/graph_ml_report.md` | Graph ML findings |
| `models/gnn_*.pt` | Trained GNN model weights |

---

<a name="phase-7"></a>
## Phase 7 — Reporting & Dashboard

**Status**: ⬜ Not started
**Depends on**: All prior phases complete

### What will be done in this phase

Phase 7 synthesises all findings into a final academic paper and an interactive dashboard for result exploration.

#### 7.1 Final Project Report
A full academic-style paper (20–30 pages) covering:
- Abstract
- Introduction & Problem Statement
- Related Work
- Dataset & Data Processing
- Methodology
- Experimental Results
- XAI & Fairness Analysis
- Graph ML Results
- Discussion & Limitations
- Conclusion & Future Work
- References

#### 7.2 Interactive Dashboard
Using Plotly Dash or Streamlit:
- Dataset exploration (feature distributions, fraud rates)
- Model performance comparison
- Individual prediction explanation (SHAP)
- Fairness metrics by demographic group

#### 7.3 Reproducibility Package
- Clean, documented codebase
- Docker container for full reproducibility
- Published dataset card and model cards

### Key outputs
| File | Purpose |
|------|---------|
| `research/final_report.pdf` | Academic paper |
| `dashboard/` | Interactive web app |
| `Dockerfile` | Reproducibility container |

---

## Project Directory Structure

```
fraud_detection/
├── config.py                          # Central configuration
├── requirements.txt                   # Pinned Python dependencies
├── README.md                          # Project overview & setup
│
├── data/
│   ├── raw/                           # Original, unmodified BAF files
│   │   ├── Base.csv
│   │   ├── Variant I.csv
│   │   ├── Variant II.csv
│   │   ├── Variant III.csv
│   │   ├── Variant IV.csv
│   │   └── Variant V.csv
│   └── processed/                     # Phase 2 output: clean splits
│       ├── train.parquet
│       ├── validation.parquet
│       └── test.parquet
│
├── notebooks/
│   ├── 01_data_understanding.ipynb    # Phase 1: EDA & audit
│   ├── 02_eda.ipynb                   # Phase 2: Statistical EDA
│   ├── 03_baseline_modelling.ipynb    # Phase 3: Baseline models
│   ├── 04_advanced_modelling.ipynb    # Phase 4: Advanced models
│   ├── 05_xai_fairness.ipynb         # Phase 5: XAI & fairness
│   └── 06_graph_ml.ipynb             # Phase 6: Graph ML
│
├── research/
│   ├── phase_guide.md                 # ← This file: phase descriptions
│   ├── dataset_card.md               # Phase 1: Dataset card
│   ├── feature_dictionary.csv        # Phase 1: Feature inventory
│   ├── data_quality_report.csv       # Phase 1: Quality metrics
│   ├── statistical_investigation_plan.md  # Phase 1: Planned tests
│   ├── graph_feasibility.md          # Phase 1: Graph ML decision
│   ├── research_questions.md         # Phase 1: RQ1–RQ8
│   ├── phase1_report.md              # Phase 1: Synthesis report
│   ├── preprocessing_decisions.md    # Phase 2: Decision log
│   ├── eda_report.md                 # Phase 2: Statistical EDA
│   ├── modelling_report.md           # Phase 3: Results
│   ├── xai_report.md                 # Phase 5: XAI findings
│   ├── fairness_report.md            # Phase 5: Fairness analysis
│   ├── graph_ml_report.md            # Phase 6: Graph ML results
│   └── final_report.pdf              # Phase 7: Academic paper
│
├── figures/                           # All saved plots (PNG)
├── models/                            # Serialised model files
├── results/                           # CSVs of evaluation metrics
└── dashboard/                         # Phase 7: Interactive app
```

---

*Last updated: Phase 2 execution complete — September 2026*
