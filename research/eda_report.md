# EDA Report
## Bank Account Fraud Detection — Phase 2 Statistical Findings

> **Dataset**: BAF Base.csv — Bank Account Fraud (NeurIPS 2022)
> **Training set**: Months 0–3 (547,975 observations, 5,288 fraud — 0.97%)
> **All statistics**: Computed on training set only. Test set is unseen.
> **Multiple testing correction**: Benjamini-Hochberg FDR at q = 0.05

---

## 1. Data Validation Results

All Phase 1 assumptions confirmed:

| Check | Result |
|-------|--------|
| Shape | 1,000,000 × 32 ✅ |
| Missing values | 0 ✅ |
| Duplicate rows | 0 ✅ |
| Target binary (0/1) | ✅ |
| `device_fraud_count` | All zeros — confirmed ✅ |
| Unexpected negatives | `velocity_6h`: 44 (GAN artifact) ✅ |

**Sentinel -1 counts verified**:
- `prev_address_months_count` = -1: **712,920** (71.3% of dataset)
- `bank_months_count` = -1: **253,635** (25.4%)
- `device_distinct_emails_8w` = -1: **359** (0.04%)

**Sentinel fraud rates** (critical finding):

| Feature | Fraud rate (sentinel=1) | Fraud rate (sentinel=0) | Ratio |
|---------|------------------------|------------------------|-------|
| `prev_address_months_count` = -1 | 1.42% | 0.31% | **4.56×** |
| `bank_months_count` = -1 | 1.63% | 0.92% | **1.77×** |
| `device_distinct_emails_8w` = -1 | 1.11% | 1.10% | 1.01× |

> **Finding**: Having no previous address record (`prev_address_missing=1`) is associated with a **4.56× higher fraud rate**. This is one of the strongest signals in the dataset. Decomposing the sentinel into a separate binary indicator was justified — it captures a highly informative feature.

---

## 2. Temporal Split Summary

| Split | Months | N | Fraud | Fraud rate |
|-------|--------|---|-------|-----------|
| **Train** | 0–3 | 547,975 | 5,288 | **0.97%** |
| **Validation** | 4–5 | 247,014 | 2,863 | **1.16%** |
| **Test** | 6–7 | 205,011 | 2,878 | **1.40%** |

Fraud rate increases from train → test: **0.97% → 1.40% = +44% relative increase** (within the training-test window alone). Confirms temporal drift documented in Phase 1.

**No data leakage**:
- Imputation median (train only): `prev_address_months_count`=32.0, `bank_months_count`=15.0, `device_distinct_emails_8w`=1.0
- Categorical encoding fit on training data only
- No SMOTE or oversampling applied

---

## 3. Feature Set

**Removed** (2 features):
- `device_fraud_count` — zero variance + leakage
- `month` — split key only

**Added** (3 sentinel indicator features):
- `prev_address_missing` — highly informative (4.56× fraud rate when =1)
- `bank_history_missing` — moderately informative (1.77× fraud rate when =1)
- `device_email_history_missing` — not informative (1.01× ratio) → retained for transparency

**Final feature count: 32 model features** (29 original predictors + 3 new sentinel indicators)

---

## 4. Statistical Results — Ranked by Effect Size

All tests performed on the training set (months 0–3).
Tests: Chi-square + Cramér's V (categorical); Mann-Whitney U + Rank-biserial correlation (numerical/binary).
Multiple testing correction: Benjamini-Hochberg FDR at q=0.05.

**30 / 32 features** are statistically significant after BH correction.

### Full Ranking

| Rank | Feature | Type | Test | Effect size | Effect class | Significant | Fraud direction |
|------|---------|------|------|------------|-------------|-------------|----------------|
| 1 | `customer_age` | Numerical | MWU | 0.3246 | **Large** | ✅ Yes | Fraud HIGHER |
| 2 | `credit_risk_score` | Numerical | MWU | 0.3046 | **Large** | ✅ Yes | Fraud HIGHER |
| 3 | `current_address_months_count` | Numerical | MWU | 0.2814 | Medium | ✅ Yes | Fraud HIGHER |
| 4 | `proposed_credit_limit` | Numerical | MWU | 0.2623 | Medium | ✅ Yes | Fraud HIGHER |
| 5 | `income` | Numerical | MWU | 0.2600 | Medium | ✅ Yes | Fraud HIGHER |
| 6 | `date_of_birth_distinct_emails_4w` | Numerical | MWU | 0.2595 | Medium | ✅ Yes | Fraud LOWER |
| 7 | `keep_alive_session` | Binary | MWU | 0.2352 | Medium | ✅ Yes | Fraud LOWER |
| 8 | `prev_address_missing` | Binary | MWU | 0.2291 | Medium | ✅ Yes | Fraud HIGHER |
| 9 | `name_email_similarity` | Numerical | MWU | 0.1906 | Small | ✅ Yes | Fraud LOWER |
| 10 | `bank_branch_count_8w` | Numerical | MWU | 0.1597 | Small | ✅ Yes | Fraud LOWER |
| 11 | `phone_home_valid` | Binary | MWU | 0.1322 | Small | ✅ Yes | Fraud LOWER |
| 12 | `has_other_cards` | Binary | MWU | 0.1294 | Small | ✅ Yes | Fraud LOWER |
| 13 | `email_is_free` | Binary | MWU | 0.1237 | Small | ✅ Yes | Fraud HIGHER |
| 14 | `bank_history_missing` | Binary | MWU | 0.1165 | Small | ✅ Yes | Fraud HIGHER |
| 15 | `housing_status` | Categorical | χ² | V=0.1043 | Medium | ✅ Yes | — |
| 16 | `intended_balcon_amount` | Numerical | MWU | 0.1015 | Small | ✅ Yes | Fraud LOWER |
| 17 | `bank_months_count` | Numerical | MWU | 0.0919 | Negligible | ✅ Yes | Fraud HIGHER |
| 18 | `device_distinct_emails_8w` | Numerical | MWU | 0.0783 | Negligible | ✅ Yes | Fraud HIGHER |
| 19 | `device_os` | Categorical | χ² | V=0.0763 | Small | ✅ Yes | — |
| 20 | `days_since_request` | Numerical | MWU | 0.0713 | Negligible | ✅ Yes | Fraud LOWER |
| 21 | `foreign_request` | Binary | MWU | ~0.06 | Negligible | ✅ Yes | Fraud HIGHER |
| 22 | `employment_status` | Categorical | χ² | V=0.0389 | Negligible | ✅ Yes | — |
| 23 | `payment_type` | Categorical | χ² | V=0.0347 | Negligible | ✅ Yes | — |
| 24–30 | Remaining features | Mixed | — | <0.04 | Negligible | ✅/❌ | — |
| Not sig. | `source` | Categorical | χ² | V=0.0036 | Negligible | ❌ No | — |
| Not sig. | `device_email_history_missing` | Binary | MWU | ~0.001 | Negligible | ❌ No | — |

---

## 5. Key Findings by Feature Category

### 5.1 Large-Effect Features (|r| or V ≥ 0.3)

**`customer_age`** (Rank 1, r=0.3246)
- Fraud applicants are systematically **associated with older individuals**
- Training set: fraud mean age bin = ~40.9; legitimate = ~33.6
- **Fairness implication**: Older applicants are higher-risk — any model will learn this and may disproportionately reject older legitimate applicants
- This is the strongest single numerical predictor in the dataset

**`credit_risk_score`** (Rank 2, r=0.3046)
- Fraud applications have **significantly higher credit risk scores** (counterintuitive)
- Interpretation: Fraudulent applications are associated with higher `credit_risk_score` and `proposed_credit_limit`. One possible explanation is that fraudulent applications may target higher-value credit opportunities; however, the dataset does not permit causal attribution of this behaviour.
- Not a designed fraud signal — this is emergent from observed associations

### 5.2 Medium-Effect Features (|r| or V 0.1–0.3)

**`current_address_months_count`** (Rank 3, r=0.2814)
- Fraud applicants **claim longer current address tenure** (mean ~115 months vs ~86 months)
- Interpretation: fraud is associated with long claimed address histories, which may represent fabricated stable address histories
- Paradoxically opposite to `prev_address_months_count` (where fraud has shorter history)

**`proposed_credit_limit`** (Rank 4, r=0.2623)
- Fraud applicants are concentrated in **higher credit limit proposals** (mean ~834 vs ~512)
- Consistent with fraud motivation: higher limits = higher potential payout

**`income`** (Rank 5, r=0.2600)
- Fraud applications cluster in **higher income bins**
- Consistent with "premium fraud" targeting — fraud is associated with high-income profiles
- **Fairness note**: Income is a sensitive demographic attribute. Higher model error rates for low-income legitimate applicants should be monitored.

**`date_of_birth_distinct_emails_4w`** (Rank 6, r=0.2595)
- **Fraud LOWER** — legitimate applicants have higher DOB-email distinctness
- Interpretation: Fraud, by contrast, is associated with fewer distinct email addresses for a given date of birth (reuse patterns)
- This is an implicit graph signal: high values suggest the same DOB identity is being used across many applications

**`keep_alive_session`** (Rank 7, r=0.2352)
- **Fraud LOWER** — legitimate applicants 1.7× more likely to maintain session
- Fraudulent applications are associated with sessions closed quickly (submit and exit)

**`prev_address_missing`** (Rank 8, r=0.2291)
- **Fraud HIGHER** — applicants with no previous address record are 4.56× more likely to be fraudulent
- This is the engineered indicator feature created from the `-1` sentinel
- Demonstrates the value of semantic decomposition vs. naive imputation

**`housing_status`** (Rank 15, V=0.1043)
- Medium Cramér's V — strong categorical signal
- Specific categories show up to 3.75% fraud rate vs 0.34% in the lowest-risk category
- A 11× within-category range

### 5.3 Small-Effect Features (|r| or V 0.05–0.1)

**`name_email_similarity`** (Rank 9, r=0.1906)
- Fraud LOWER — fraudsters use less similar name-email combinations
- Interpretation: Fraudulent applications are associated with generic/throwaway email addresses that don't match the claimed name

**`phone_home_valid`**, **`has_other_cards`** (Ranks 11–12)
- Both lower for fraud — legitimate applicants are more likely to have verifiable contacts and existing financial products

**`email_is_free`** (Rank 13)
- Fraud HIGHER — fraudulent applications are slightly more likely to use free email providers (Gmail, Yahoo etc.)

**`device_os`** (Rank 19, V=0.0763)
- Windows shows ~2.5× higher fraud rate than Linux
- Interpretation uncertain — may reflect automated/botnet fraud using specific OS configurations

### 5.4 Negligible or Non-Significant Features

**`source`** (V=0.0036) — **Not significant** after BH correction
- TELEAPP vs INTERNET channel shows minimal fraud rate difference after controlling for multiple tests
- Despite apparent 1.4× ratio in Phase 1, this is not a reliable independent signal

**`device_email_history_missing`** — **Not significant**
- Only 359 sentinel values (0.04%) — insufficient data to establish significance

**Velocity features** (`velocity_6h`, `velocity_24h`, `velocity_4w`)
- All show small but significant effects. Individually weak predictors.
- Their combined interaction may be more informative for tree models.

---

## 6. Important Effect Size Note

> With **547,975 training observations**, a p-value of p < 0.05 requires a trivially small true effect to reject the null. **30 out of 32 features are statistically significant.** This is expected — not a finding.
>
> **Effect size is the meaningful measure.** The practical ranking (Section 4 table) should be used for modelling decisions, not p-value alone.

**No feature should be eliminated based on statistical insignificance alone** (only `source` and `device_email_history_missing` are not significant, and both have defensible reasons — `source` is genuinely weak; `device_email_history_missing` has insufficient data).

---

## 7. Multicollinearity Assessment

### 7.1 High-Correlation Pairs (Spearman |r| ≥ 0.5)

Only **3 pairs** exceed the moderate threshold:

| Feature 1 | Feature 2 | Spearman r | Interpretation |
|-----------|-----------|------------|----------------|
| `current_address_months_count` | `prev_address_missing` | +0.683 | Applicants claiming long current address tend to have no previous address record |
| `bank_branch_count_8w` | `bank_history_missing` | −0.652 | Higher branch count ↔ more likely to have a bank history |
| `credit_risk_score` | `proposed_credit_limit` | +0.636 | Higher credit scores associated with higher proposed limits |

**None of these pairs are problematic**: The correlations are moderate (0.6–0.7 range), and each feature captures genuinely different information:
- `current_address_months_count` + `prev_address_missing` are not redundant — one measures duration, one measures presence/absence
- `bank_branch_count_8w` + `bank_history_missing` encode the same underlying entity (banking relationship) from different angles — both should be retained as they may have complementary model value
- `credit_risk_score` + `proposed_credit_limit` — both independent predictors; the correlation reflects domain logic, not redundancy

**No features removed based on correlation alone.**

### 7.2 VIF Results

**All features have VIF < 2.** No problematic multicollinearity was detected. Several interpretable feature relationships exist, but the maximum VIF of 1.77 indicates that these relationships do not produce substantial linear multicollinearity.

| Feature | VIF | Assessment |
|---------|-----|-----------|
| `credit_risk_score` | 1.77 | ✅ OK |
| `proposed_credit_limit` | 1.71 | ✅ OK |
| `prev_address_missing` | 1.48 | ✅ OK |
| `customer_age` | 1.41 | ✅ OK |
| All others | < 1.4 | ✅ OK |

> The low VIF values confirm that despite the correlation structure, no feature is a near-linear combination of others. All features can be retained without numerical instability in linear model estimation.
>
> **Note**: VIF is most relevant for linear models. For tree-based models (Phase 3 primary approach), multicollinearity does not cause estimation instability — trees split on individual features regardless of correlation.

---

## 8. Suspicious Values — Final Decisions

### `velocity_6h` — 44 negative values
- **Decision**: Clipped to 0
- Evidence: Values are tiny (near-zero), occurring at boundary of distribution — consistent with GAN generation artifact
- Impact: 0.0044% of observations; negligible distributional effect
- Verified: No other velocity feature (24h, 4w) shows this pattern

### `intended_balcon_amount` — 742,523 negative values (74.3%)
- **Decision**: Retained as-is
- Evidence: Negative values represent legitimate financial states (deficit balance, outgoing transfer)
- Statistical validation: Fraud rate for negative amounts = **1.31%** vs positive amounts = **0.50%** — a meaningful signal that would be lost by zeroing or taking absolute value
- The feature ranks 16th by effect size (r=0.1015) — moderately useful signal

---

## 9. Demographic / Sensitive Attribute Findings

Per Phase 2 clarification: these are **sensitive/demographic attributes** that may receive legal protection depending on jurisdiction. They are NOT automatically treated as legally protected in the modelling context — that distinction is made in Phase 5 fairness analysis.

### `customer_age` (Rank 1 predictor)
- **Strongest predictor in the dataset** (r=0.3246)
- Fraud applicants are statistically older
- Including `customer_age` in a model will likely result in **age-correlated prediction errors** — older legitimate applicants may face higher false positive rates
- This tension (predictive power vs. fairness) is the central subject of Phase 5

### `income` (Rank 5 predictor)
- r=0.2600, medium effect
- Higher-income profiles are more likely to be fraudulent (in this dataset)
- Including income may amplify access disparities for lower-income legitimate applicants
- Phase 5 will measure differential error rates by income group

### `employment_status` (Rank 22)
- Despite Phase 1 showing 13× within-category fraud rate variation, the Cramér's V = 0.0389 (negligible global effect)
- This reconciliation: the 13× ratio applies to extreme categories (CC vs CF), but the overall distributional difference between fraud and legitimate is small because these extreme categories are rare
- The within-category rates remain highly variable — tree models will learn these splits naturally

---

## 10. Phase 3 Modelling Recommendations

Based on all Phase 2 findings:

### Priority features for Phase 3 modelling
1. `customer_age` — Large effect, but monitor for fairness implications
2. `credit_risk_score` — Large effect, interpretable domain signal
3. `current_address_months_count` — Medium effect
4. `proposed_credit_limit` — Medium effect
5. `income` — Medium effect, fairness-sensitive
6. `date_of_birth_distinct_emails_4w` — Medium effect, implicit graph signal
7. `keep_alive_session` — Medium effect, behavioral signal
8. `prev_address_missing` — Medium effect (engineered sentinel indicator)
9. `name_email_similarity` — Small but interpretable
10. `housing_status`, `device_os` — Categorical signals worth including

### Features to include with caution
- `customer_age`, `income`, `employment_status` — monitor for fairness disparity in Phase 5
- Velocity features — weak individually, may add value in interaction with tree splits

### Features to exclude from Phase 3
- `device_fraud_count` — removed (zero variance)
- `month` — split key only
- `source` — univariate effect is not significant after correction, but retain for potential interactions
- Raw categorical strings — replaced by `_enc` versions for tree models. Note: Phase 3 linear models will require model-specific preprocessing (one-hot encoding) rather than this ordinal-encoded dataset.

### Recommended evaluation metrics
- **Primary**: AUPRC (Area Under Precision-Recall Curve) — robust to class imbalance
- **Secondary**: ROC-AUC, F1-fraud, TPR@5%FPR (paper benchmark)
- **Imbalance ratio**: 89.7:1 in full dataset; **103:1** in training set (months 0–3 have lower fraud rate)

### Mandatory experimental design
1. Use temporal split (train=months 0–3, val=months 4–5, test=months 6–7)
2. Apply SMOTE **only** on training fold after splitting
3. Compare: random split vs. temporal split AUPRC (demonstrates RQ4)
4. Compute fairness metrics on test set (Phase 5)

---

## Appendix — Key Numbers for Research Report

| Statistic | Value |
|----------|-------|
| Training set size | 547,975 |
| Fraud in training | 5,288 (0.97%) |
| Imbalance in training | 103.7:1 |
| Significant features (BH) | 30 / 32 |
| Features with Large effect | 2 (`customer_age`, `credit_risk_score`) |
| Features with Medium effect | 7 |
| Features with Small effect | 9 |
| VIF > 10 | None |
| High-correlation pairs (|r|≥0.5) | 3 |
| Sentinel-fraud rate peak | 4.56× (`prev_address_missing`) |
| Temporal drift (train→test fraud rate) | 0.97% → 1.40% (+44%) |
