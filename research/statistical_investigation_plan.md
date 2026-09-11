# Statistical Investigation Plan
## Bank Account Fraud Detection — Phase 1 Output

> **Purpose**: Define the statistical questions, appropriate tests, justifications, and interpretation guidelines for Phase 2 formal statistical EDA.
> **Status**: Phase 1 — to be executed in Phase 2.

---

## 1. Framework

### Evaluation principles
- Report **both** p-value and **effect size** for every test. Statistical significance alone is insufficient.
- Apply **multiple comparison correction** (Benjamini–Hochberg FDR) when testing all features simultaneously.
- Use **non-parametric tests by default** — BAF features are not normally distributed (confirmed by skewness values in data quality report).
- Significance threshold: α = 0.05 (pre-correction). After B-H correction, effective threshold will vary.

### Test selection guide
| Feature type | Question type | Test | Effect size |
|---|---|---|---|
| Categorical | Association with binary target | Chi-square (χ²) | Cramér's V |
| Continuous numerical | Distribution difference by target | Mann–Whitney U | Rank-biserial correlation (r) |
| Continuous numerical | Normality check | Shapiro–Wilk (small samples) / Kolmogorov–Smirnov | — |
| Binary feature | Proportion difference by target | Z-test for proportions / Chi-square | Phi coefficient |
| Discrete count | Distribution difference by target | Mann–Whitney U | Rank-biserial correlation (r) |

---

## 2. Research Questions and Planned Tests

### RQ1 — Categorical Feature Associations with Fraud

**Question**: Is each categorical feature statistically associated with fraud status?

---

#### Q1.1 — Payment Type × Fraud
- **Null hypothesis (H₀)**: Payment type is independent of fraud status.
- **Test**: Pearson Chi-square (χ²)
- **Justification**: Both variables are categorical. Chi-square tests independence in a contingency table.
- **Effect size**: Cramér's V
  - V < 0.1: Negligible
  - 0.1 ≤ V < 0.3: Small
  - 0.3 ≤ V < 0.5: Medium
  - V ≥ 0.5: Large
- **Expected outcome**: Observed fraud rates vary substantially (AC=1.67% vs AE=0.35%), so we expect H₀ to be rejected with small-to-medium Cramér's V.
- **Phase 1 observation**: Strong categorical variation in fraud rate. AC is highest-risk payment type.

---

#### Q1.2 — Employment Status × Fraud
- **Null hypothesis**: Employment status is independent of fraud status.
- **Test**: Chi-square (χ²)
- **Effect size**: Cramér's V
- **Expected outcome**: H₀ rejected. Observed fraud rate varies 13× across categories (CC=2.47% vs CF=0.19%).
- **Note**: Employment status is also a protected attribute → fairness implications if used as predictor.

---

#### Q1.3 — Housing Status × Fraud
- **Null hypothesis**: Housing status is independent of fraud status.
- **Test**: Chi-square (χ²)
- **Effect size**: Cramér's V
- **Expected outcome**: H₀ rejected strongly. BA category has 3.75% fraud rate vs BE at 0.34% (11× difference).

---

#### Q1.4 — Source (Channel) × Fraud
- **Null hypothesis**: Application channel (INTERNET vs TELEAPP) is independent of fraud status.
- **Test**: Chi-square (χ²) / Z-test for two proportions
- **Effect size**: Cramér's V or Phi coefficient (2×2 table)
- **Expected outcome**: H₀ likely rejected. TELEAPP has 1.59% fraud rate vs INTERNET 1.10%.

---

#### Q1.5 — Device OS × Fraud
- **Null hypothesis**: Device operating system is independent of fraud status.
- **Test**: Chi-square (χ²)
- **Effect size**: Cramér's V
- **Expected outcome**: H₀ rejected. Windows shows highest fraud rate (2.47%) vs Linux (0.52%).

---

### RQ2 — Numerical Feature Distributions by Fraud Status

**Question**: Is the distribution of each numerical feature significantly different between fraudulent and legitimate applications?

Test for all non-target numerical features using:

**Test**: **Mann–Whitney U (Wilcoxon rank-sum test)**
- **Justification**: Non-parametric. Does not assume normality. Appropriate for all numerical features in BAF (skewed distributions confirmed in data quality report). Tests whether the distribution of values is systematically higher in one group than the other.
- **Effect size**: Rank-biserial correlation (r = 2U / (n₁×n₂) - 1)
  - |r| < 0.1: Negligible
  - 0.1 ≤ |r| < 0.3: Small
  - 0.3 ≤ |r| < 0.5: Medium
  - |r| ≥ 0.5: Large

---

#### Q2.1 — Income × Fraud
- **H₀**: Income distribution is the same for fraud and legitimate applications.
- **Expected**: H₀ rejected. fraud_mean=0.69 vs legit_mean=0.56. Higher-income applicants appear more frequently in fraud.
- **Note**: Income is a protected attribute → fairness implications.

---

#### Q2.2 — Name–Email Similarity × Fraud
- **H₀**: Name–email similarity distribution is identical across groups.
- **Expected**: H₀ rejected. fraud_mean=0.39 vs legit_mean=0.49. Fraudsters have less similar names and emails (using generic/throwaway emails).

---

#### Q2.3 — Previous Address Duration × Fraud
- **H₀**: Distribution of months at previous address is the same across groups.
- **Expected**: H₀ rejected strongly. fraud_mean=5.9 vs legit_mean=16.8. Fraudsters have much shorter previous address history.

---

#### Q2.4 — Current Address Duration × Fraud
- **H₀**: Distribution of months at current address is the same across groups.
- **Expected**: H₀ rejected. Paradoxically: fraud_mean=114.8 vs legit_mean=86.3. Fraudsters claim longer current address tenure.

---

#### Q2.5 — Customer Age × Fraud
- **H₀**: Age distribution is the same across groups.
- **Expected**: H₀ rejected. fraud_mean=40.9 vs legit_mean=33.6. Older applicants are more likely to be fraud targets.
- **Note**: Protected attribute — fairness-critical finding.

---

#### Q2.6 — Credit Risk Score × Fraud
- **H₀**: Credit risk score distribution is the same across groups.
- **Expected**: H₀ rejected strongly. fraud_mean=177.6 vs legit_mean=130.5. This is a designed risk signal — expected discriminator.

---

#### Q2.7 — Proposed Credit Limit × Fraud
- **H₀**: Proposed credit limit is distributed identically across groups.
- **Expected**: H₀ rejected. fraud_mean=834 vs legit_mean=512. Fraudsters are associated with higher credit limits (consistent with fraud motivation).

---

#### Q2.8 — Has Other Cards × Fraud
- **H₀**: Whether applicant holds other cards is independent of fraud status.
- **Test**: Chi-square (binary feature)
- **Expected**: H₀ rejected. fraud_mean=0.084 vs legit_mean=0.225. Legitimate applicants are 2.7× more likely to already hold cards.

---

#### Q2.9 — Phone Home Valid × Fraud
- **H₀**: Home phone validity is independent of fraud status.
- **Test**: Chi-square
- **Expected**: H₀ rejected. fraud_mean=0.253 vs legit_mean=0.419. Strong signal — fraudsters less likely to have valid home phone.

---

#### Q2.10 — Email Is Free × Fraud
- **H₀**: Whether email is free is independent of fraud status.
- **Test**: Chi-square
- **Expected**: H₀ rejected. fraud_mean=0.661 vs legit_mean=0.528.

---

#### Q2.11 — Keep Alive Session × Fraud
- **H₀**: Session persistence is independent of fraud status.
- **Test**: Chi-square
- **Expected**: H₀ rejected. fraud_mean=0.342 vs legit_mean=0.580. Strong signal.

---

#### Q2.12 — Foreign Request × Fraud
- **H₀**: Foreign application origin is independent of fraud status.
- **Test**: Chi-square
- **Expected**: H₀ rejected. fraud_mean=0.050 vs legit_mean=0.025. 2× higher foreign request rate for fraud.

---

#### Q2.13 — Days Since Request × Fraud
- **H₀**: Application initiation timing is identical across groups.
- **Expected**: Possibly not rejected. fraud_mean≈legit_mean. Weak or no signal.

---

#### Q2.14 — Intended Balance Amount × Fraud
- **H₀**: Intended balance amounts are similarly distributed.
- **Expected**: H₀ rejected. fraud_mean=3.96 vs legit_mean=8.71. Large negative values may be key signal.

---

#### Q2.15 — Velocity Features (6h, 24h, 4w) × Fraud
- **H₀**: Application velocity is identical across groups.
- **Expected**: Possibly weak signal. fraud_mean slightly lower across all velocity features.

---

#### Q2.16 — Session Length × Fraud
- **H₀**: Session length is identically distributed.
- **Expected**: Possibly weak. fraud_mean=8.2 vs legit_mean=7.5.

---

### RQ3 — Temporal Analysis

**Question**: Does fraud rate change significantly across months?

---

#### Q3.1 — Fraud Rate over Time
- **H₀**: Fraud rate is constant across months 0–7.
- **Test**: Chi-square test of homogeneity (monthly fraud rates vs expected constant rate)
- **Alternatively**: Cochran–Armitage trend test for monotonic trend in proportions
- **Expected**: H₀ rejected. Fraud rate increases from 0.87% (month 2) to 1.47% (month 7) — a 69% relative increase.
- **Implication**: Temporal drift is real → temporal splitting is mandatory.

---

#### Q3.2 — Observation Volume over Time
- **H₀**: Number of applications per month is constant.
- **Test**: Chi-square goodness of fit vs uniform distribution
- **Expected**: H₀ rejected. Month volumes range from 96,843 to 150,936 (56% variation).

---

### RQ4 — Missingness vs Fraud

**Question**: For features with sentinel values (e.g., -1 in `prev_address_months_count`, `bank_months_count`, `device_distinct_emails_8w`), is the presence of the sentinel value associated with fraud?

---

#### Q4.1 — prev_address_months_count = -1 × Fraud
- **H₀**: Having no previous address (value = -1) is independent of fraud.
- **Test**: Chi-square on indicator (is -1 vs not -1)
- **Expected**: H₀ likely rejected. -1 may indicate new applicant / missing address history — risky profile.

---

#### Q4.2 — bank_months_count = -1 × Fraud
- **H₀**: No prior bank relationship (-1 value) is independent of fraud.
- **Test**: Chi-square on indicator
- **Expected**: Possibly rejected. No prior relationship could indicate fraudster.

---

#### Q4.3 — device_distinct_emails_8w = -1 × Fraud
- **H₀**: Sentinel value in device email count is independent of fraud.
- **Test**: Chi-square on indicator
- **Expected**: Investigate.

---

### RQ5 — Protected Attribute Associations

**Question**: Are protected attributes associated with fraud rates (confirming the bias patterns described in the paper)?

---

#### Q5.1 — Age Group × Fraud Rate
- **H₀**: Fraud rate is the same for age ≤50 and age >50.
- **Test**: Z-test for two proportions / Chi-square
- **Expected**: H₀ rejected. Older applicants have higher fraud rates (paper confirms ~2× in Base).

---

#### Q5.2 — Income Group × Fraud Rate
- **H₀**: Fraud rate is the same across income bins.
- **Test**: Chi-square across all income bins
- **Expected**: H₀ likely rejected. Higher income bins show higher fraud.

---

#### Q5.3 — Employment Status Group × Fraud Rate
- **H₀**: Fraud rate is constant across employment status categories.
- **Test**: Chi-square
- **Expected**: H₀ rejected strongly. 13× variation observed in Phase 1.

---

## 3. Multiple Comparison Correction

When running all tests simultaneously, we apply **Benjamini–Hochberg (BH) False Discovery Rate control** at q=0.05:
- Sort p-values in ascending order
- For rank i (out of m total tests): corrected threshold = (i/m) × q
- A test at rank i is significant if its p-value ≤ (i/m) × q

This is preferred over Bonferroni (which is overly conservative for large sets of correlated tests).

---

## 4. Effect Size Interpretation Reference

| Measure | Negligible | Small | Medium | Large |
|---------|-----------|-------|--------|-------|
| Cramér's V | < 0.1 | 0.1–0.3 | 0.3–0.5 | > 0.5 |
| Rank-biserial r | < 0.1 | 0.1–0.3 | 0.3–0.5 | > 0.5 |
| Phi (φ) | < 0.1 | 0.1–0.3 | 0.3–0.5 | > 0.5 |
| Cohen's d | < 0.2 | 0.2–0.5 | 0.5–0.8 | > 0.8 |

> **Important**: A large p-value with trivial effect size is not useful. A small p-value with negligible effect size is also not useful. Report both, always.

---

## 5. Priority Features for Phase 2 Investigation

Based on Phase 1 mean comparisons, the following features are **highest priority** for formal statistical investigation:

| Feature | Phase 1 Observation | Priority |
|---------|---------------------|---------|
| `housing_status` | 11× fraud rate variation across categories | ⭐⭐⭐ |
| `employment_status` | 13× fraud rate variation | ⭐⭐⭐ |
| `credit_risk_score` | 36% higher mean for fraud | ⭐⭐⭐ |
| `proposed_credit_limit` | 63% higher mean for fraud | ⭐⭐⭐ |
| `prev_address_months_count` | 3× lower for fraud | ⭐⭐⭐ |
| `has_other_cards` | 2.7× lower rate for fraud | ⭐⭐⭐ |
| `phone_home_valid` | 1.7× lower rate for fraud | ⭐⭐⭐ |
| `keep_alive_session` | 1.7× lower rate for fraud | ⭐⭐⭐ |
| `customer_age` | 21% higher mean for fraud | ⭐⭐ |
| `name_email_similarity` | 21% lower for fraud | ⭐⭐ |
| `email_is_free` | 25% higher rate for fraud | ⭐⭐ |
| `income` | 22% higher mean for fraud | ⭐⭐ |
| `device_os` | 5× variation across OS | ⭐⭐ |
