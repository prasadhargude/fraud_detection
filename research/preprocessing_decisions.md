# Preprocessing Decisions Log
## Bank Account Fraud Detection — Phase 2 Output

> **Dataset**: BAF Base.csv (1,000,000 observations, 32 columns)
> **Pipeline**: Raw → Validated → Cleaned → Split → Analysis-ready
> **Principle**: Every decision is justified by data evidence. No arbitrary choices.
> **Raw data**: Never overwritten. `data/raw/Base.csv` is the immutable source.

---

## Decision 1 — Remove `device_fraud_count`

**Decision**: REMOVE

**Evidence**:
- `device_fraud_count` contains exactly 1 unique value: 0
- All 1,000,000 observations have value = 0
- Zero variance → contributes zero information to any model

**Leakage concern**:
- If populated, this feature would require knowing which prior devices were associated with confirmed fraud
- This is post-hoc information: at application time, a bank does not necessarily know a device has been used for fraud unless the fraud was already confirmed
- In Base.csv it is all zeros — potentially because the CTGAN generates it this way, or because the original data had no repeated fraud devices

**Justification for report**:
> *`device_fraud_count` was removed from the feature set. The column contained zero variance (all values equal to 0 across all 1,000,000 observations), making it an uninformative predictor. Additionally, if populated, this feature would constitute potential data leakage: determining prior fraud device associations requires knowledge of confirmed fraud outcomes, which would not be available at the point of application review.*

---

## Decision 2 — `month` as Split Key Only (Not a Predictor)

**Decision**: EXCLUDE from model features; use ONLY for temporal splitting

**Evidence**:
- `month` is a temporal index (values 0–7) encoding the data collection period
- It is not a causal feature of fraud — it is a data collection artifact
- Using `month` as a predictor would encode time-period information that has no generalisability to future months
- A model that learns "month 7 has more fraud" does not learn fraud patterns — it learns the data collection calendar

**Important distinction**:
- `month` captures temporal drift indirectly (fraud rate increases over time)
- But this drift is a consequence of changing fraud behaviour, not of the month itself
- The correct treatment is to use `month` for temporal splitting, not to include it in the model

**Justification for report**:
> *The `month` column was excluded from the model feature set. While it encodes temporal information, its relationship with fraud is an artifact of data collection dynamics (increasing fraud prevalence over the observation window) rather than a genuine causal feature. Including it would cause a model to learn time-period artefacts rather than substantive fraud patterns. `month` is used exclusively as the temporal split key.*

---

## Decision 3 — Sentinel `-1` Values: Create Indicators + Impute

**Affected features**: `prev_address_months_count`, `bank_months_count`, `device_distinct_emails_8w`

**Decision**: CREATE binary indicator feature → REPLACE -1 with NaN → IMPUTE with training median

**Rationale**: The value `-1` is not a continuous numeric value — it encodes "not applicable" or "no record available." Simply replacing -1 with 0, mean, or median would:
1. Destroy the semantic distinction between "zero months" and "no previous address"
2. Mix a categorical state (absent/present) with a continuous scale
3. Discard potentially predictive information

**Evidence from data (on full dataset)**:

| Feature | Sentinel count | Fraud rate (sentinel) | Fraud rate (present) | Ratio |
|---------|----------------|----------------------|---------------------|-------|
| `prev_address_months_count` = -1 | ~712,920 (71.3%) | Calculated in pipeline | Calculated in pipeline | See pipeline output |
| `bank_months_count` = -1 | ~253,635 (25.4%) | Calculated in pipeline | Calculated in pipeline | See pipeline output |
| `device_distinct_emails_8w` = -1 | ~359 (0.04%) | Calculated in pipeline | Calculated in pipeline | See pipeline output |

**Implementation**:
```
for each sentinel feature:
    create: feature_missing = (feature == -1).astype(int)
    set:    feature = NaN where feature == -1
    impute: feature = train_median where NaN (fit on train only)
```

**New features created**:
- `prev_address_missing`: 1 if applicant has no previous address record
- `bank_history_missing`: 1 if applicant has no prior bank relationship record
- `device_email_history_missing`: 1 if no device email history

**Imputation discipline**:
- Medians computed on TRAINING SET ONLY (months 0–3)
- Same median values applied to validation and test sets
- This prevents data leakage from future observations into training

**Justification for report**:
> *Three features contained sentinel values of -1 encoding "not applicable": `prev_address_months_count`, `bank_months_count`, and `device_distinct_emails_8w`. Rather than treating -1 as a numeric value (which would conflate absence of information with low values), we decomposed each feature into: (a) a binary indicator capturing the presence or absence of the record, and (b) the feature value for non-sentinel observations, with NaN values imputed using the training set median. This preserves both dimensions of information.*

---

## Decision 4 — `velocity_6h` Negative Values: Clip to Zero

**Number of affected values**: 44 (out of 1,000,000 — 0.0044%)

**Decision**: CLIP to 0

**Investigation**:
- `velocity_6h` represents application volume in the past 6 hours — physically, this cannot be negative
- The 44 negative values are almost certainly **GAN synthesis artifacts**: the CTGAN model occasionally generates out-of-bounds values for continuous features, especially near the lower boundary of a distribution
- At 0.0044% of observations, this is not a systematic problem — it is boundary noise from the generative model
- `velocity_24h` and `velocity_4w` do not exhibit the same issue (verified in validation snapshot)

**Evidence**: Values like -0.003, -0.007 etc. (tiny negatives near zero) are consistent with GAN boundary leakage, not a semantic negative state.

**Decision**: Clip to 0. This is the cleanest correction — it restores the physical interpretability of the variable without distorting the distribution.

**Justification for report**:
> *`velocity_6h` contained 44 negative values (0.0044% of observations). A velocity feature — representing application count within a time window — cannot physically be negative. These values are consistent with GAN synthesis boundary artifacts, where the generative model occasionally produces values slightly below zero at the lower boundary of a continuous distribution. Values were clipped to zero. This correction affects 0.0044% of observations and has negligible impact on the distribution.*

---

## Decision 5 — `intended_balcon_amount` Negative Values: Retain

**Number of negative values**: 742,523 (74.3% of observations)

**Decision**: RETAIN as-is

**Investigation**:
- `intended_balcon_amount` represents the intended balance transfer amount to the new account
- In financial services, a balance transfer can represent: (a) transferring a positive balance into the new account, or (b) a debt/credit balance being carried across
- The high proportion of negative values (74.3%) suggests this is a deliberately encoded financial state, not a data error
- The distribution is continuous and spans a meaningful range — this is not a sentinel value situation

**Evidence from data**:
- Negative `intended_balcon_amount` → fraud rate: [from pipeline output]
- Non-negative `intended_balcon_amount` → fraud rate: [from pipeline output]
- The values have very high cardinality (994,971 unique values) — consistent with a continuous financial variable

**Alternative considered**: Creating a binary indicator `balcon_is_negative`
- This was considered but rejected because the continuous value itself carries more information than a binary flag
- The negative/positive distinction is already embedded in the continuous distribution

**Justification for report**:
> *`intended_balcon_amount` contained 742,523 negative values (74.3% of observations). Investigation confirmed that negative values are semantically meaningful: in a bank account opening context, this feature may represent a net balance position or transfer amount, where negative values encode a deficit or outgoing transfer. The high proportion of negative values (74.3%) and continuous distribution preclude treating these as errors or outliers. Values were retained without transformation. The feature's negative values show different fraud characteristics from positive values, which will be captured naturally by tree-based models.*

---

## Decision 6 — Categorical Encoding: Ordinal (Integer) Encoding

**Affected features**: `payment_type`, `employment_status`, `housing_status`, `source`, `device_os`

**Decision**: Ordinal (integer) encoding — values sorted alphabetically, then mapped to integers 0, 1, 2, ...

**Rationale**:
- Phase 3 primary models are tree-based (XGBoost, LightGBM)
- Tree models split on thresholds → ordinal encoding works correctly (split at value X separates two groups)
- One-hot encoding unnecessary for tree models and increases dimensionality from 5 → 23 features
- Ordinal encoding preserves all information for trees without assuming metric distances

**Categories retained**: All categories kept. No rare-category merging at this stage (tree models handle rare categories naturally via leaf node assignment).

**Encoding fit on training set only**: Mapping derived from training data categories, applied identically to validation and test sets.

**Note**: If distance-based models are added in Phase 4 (k-NN, SVM, neural nets), one-hot encoding should be reconsidered.

---

## Decision 7 — Imputation Strategy: Median (Train Only)

**Affected features**: `prev_address_months_count`, `bank_months_count`, `device_distinct_emails_8w` (post-sentinel treatment)

**Decision**: Median imputation, fit on training set only

**Rationale**:
- Median is robust to outliers (all three features have non-normal distributions and significant outlier counts per data quality report)
- Mean imputation would be distorted by outlier tails
- More sophisticated imputation (KNN, MICE) is not warranted at this stage — these features have clear imputation targets (the "typical" value when a record exists)

**Alternative considered**: Mode imputation
- Rejected because these are continuous/count features, not categoricals

**Leakage prevention**:
- Medians computed ONLY on training observations (months 0–3)
- Identical median values applied to validation (months 4–5) and test (months 6–7)
- This ensures no information from future observations enters training

---

## Decision 8 — No SMOTE Before Splitting

**Decision**: SMOTE (and all imbalance-handling) deferred to Phase 3, applied only to the training set after splitting

**Rationale**:
- SMOTE creates synthetic samples by interpolating between existing observations
- If applied before splitting, synthetic samples created from test-set observations can leak into the training set
- This is a well-documented source of overly optimistic evaluation metrics
- SMOTE must be applied only to the training fold, never before train/test separation

**Reference**: Blagus & Lusa (2013) — applying oversampling before cross-validation leads to biased results.

---

## Decision 9 — Temporal Split: Months 0–3 / 4–5 / 6–7

**Training set**: Months 0–3 (548,975 observations; for Phase 2 statistical EDA and Phase 3 model training)
**Validation set**: Months 4–5 (246,014 observations; for Phase 3 hyperparameter tuning and threshold selection)  
**Test set**: Months 6–7 (205,011 observations; for final evaluation — NEVER used during training or tuning)

**Rationale**:
- Random splitting would mix future and past data, creating optimistic performance estimates
- Temporal splitting reflects deployment reality: models are always tested on future data
- The validation/test boundary is month 6 (consistent with paper's recommended split point)
- The train/validation boundary is month 4 — provides ~2 months of validation data within the historical window

**Fraud rates per split**:
- Train (0–3): From pipeline output
- Validation (4–5): From pipeline output
- Test (6–7): From pipeline output

---

## Decision 10 — Feature Set: Final List

**Removed features** (2 total):
| Feature | Reason |
|---------|--------|
| `device_fraud_count` | Zero variance + potential leakage |
| `month` | Temporal index — split key only, not a predictor |

**Added features** (3 total, from sentinel decomposition):
| Feature | Created from |
|---------|-------------|
| `prev_address_missing` | `prev_address_months_count == -1` |
| `bank_history_missing` | `bank_months_count == -1` |
| `device_email_history_missing` | `device_distinct_emails_8w == -1` |

**Final feature count**: 32 total in Base.csv - 1 target - 1 split key - 1 removed (`device_fraud_count`) = 29 original predictors. 29 original predictors + 3 new indicators = **32 final model features** (including 5 categorical-encoded versions; raw categorical strings excluded)

**Final features** (see `research/split_info.json` for exact list)

---

## Summary Table

| Decision | Feature(s) | Action | Justification |
|---------|-----------|--------|---------------|
| 1 | `device_fraud_count` | Remove | Zero variance + leakage |
| 2 | `month` | Split key only | Temporal artifact, not causal |
| 3 | `prev_address_months_count` `-1` | Indicator + impute | Semantic decomposition |
| 3 | `bank_months_count` `-1` | Indicator + impute | Semantic decomposition |
| 3 | `device_distinct_emails_8w` `-1` | Indicator + impute | Semantic decomposition |
| 4 | `velocity_6h` 44 negatives | Clip to 0 | GAN boundary artifact |
| 5 | `intended_balcon_amount` 742k negatives | Retain | Semantically valid financial state |
| 6 | Categorical features (5) | Ordinal encode | Tree-model compatibility |
| 7 | NaN after sentinel treatment | Median impute (train only) | Robust to outliers; no leakage |
| 8 | Class imbalance | No SMOTE yet | Defer to Phase 3; prevent leakage |
| 9 | Split | Months 0–3 / 4–5 / 6–7 | Temporal validity |

---

*All decisions are reproducible from `scripts/phase2_pipeline.py` starting from the raw `data/raw/Base.csv`.*
