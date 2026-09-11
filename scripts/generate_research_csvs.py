import pandas as pd
import numpy as np
import os

df = pd.read_csv(r"c:\fraud_detection\data\raw\Base.csv")

# ── Feature Dictionary ────────────────────────────────────────────────────────
feature_info = {
    "fraud_bool": {
        "type": "Binary", "role": "Target",
        "meaning": "Fraud label. 1 = fraudulent application, 0 = legitimate application.",
        "leakage_risk": "N/A", "leakage_reason": "This is the target — not a predictor.",
        "notes": "Ground truth labels. Only available for applicants passing minimal pre-screening."
    },
    "income": {
        "type": "Binned numerical", "role": "Predictor / Protected attribute",
        "meaning": "Applicant's self-reported income, binned by quantile for privacy. 9 discrete bins (0.1–0.9).",
        "leakage_risk": "Low", "leakage_reason": "Provided by applicant at application time.",
        "notes": "Protected attribute per paper. Binned prior to GAN training for differential privacy."
    },
    "name_email_similarity": {
        "type": "Continuous numerical", "role": "Predictor",
        "meaning": "Similarity score between the applicant's name and their email address. Higher = more similar.",
        "leakage_risk": "Low", "leakage_reason": "Computed at application time from applicant-provided info.",
        "notes": "Fraud cases show lower mean (0.39 vs 0.49 for legitimate) — potential discriminator."
    },
    "prev_address_months_count": {
        "type": "Discrete integer", "role": "Predictor",
        "meaning": "Number of months at previous address. -1 likely indicates no previous address / missing.",
        "leakage_risk": "Low", "leakage_reason": "Provided by applicant at application time.",
        "notes": "Strong signal: fraud_mean=5.9 vs legit_mean=16.8. Fraudsters have shorter address history. -1 values need investigation."
    },
    "current_address_months_count": {
        "type": "Discrete integer", "role": "Predictor",
        "meaning": "Number of months at current address.",
        "leakage_risk": "Low", "leakage_reason": "Provided by applicant at application time.",
        "notes": "Counter-intuitive: fraud_mean=114.8 vs legit_mean=86.3. Fraudsters claim longer current address tenancy."
    },
    "customer_age": {
        "type": "Binned numerical", "role": "Predictor / Protected attribute",
        "meaning": "Applicant age, categorized into 9 bins (e.g., 20, 30, 40... 80) for privacy.",
        "leakage_risk": "Low", "leakage_reason": "Provided by applicant at application time.",
        "notes": "Protected attribute. Paper splits at age>50 for fairness evaluation. fraud_mean=40.9 vs legit_mean=33.6 — older applicants more often flagged."
    },
    "days_since_request": {
        "type": "Continuous numerical", "role": "Predictor",
        "meaning": "Number of days since the application was originally requested/initiated before submission.",
        "leakage_risk": "Low", "leakage_reason": "Computed from application timing, available at decision time.",
        "notes": "Minimal difference between fraud and legitimate means. May relate to application urgency."
    },
    "intended_balcon_amount": {
        "type": "Continuous numerical", "role": "Predictor",
        "meaning": "Intended balance transfer amount to the new bank account (balance on account). Can be negative.",
        "leakage_risk": "Low", "leakage_reason": "Declared by applicant at application time.",
        "notes": "fraud_mean=3.96 vs legit_mean=8.71. Contains negative values — likely a meaningful signal (e.g., -1 as sentinel). Requires investigation."
    },
    "payment_type": {
        "type": "Categorical (string)", "role": "Predictor",
        "meaning": "Type of payment method associated with the application. 5 categories: AA, AB, AC, AD, AE (anonymized).",
        "leakage_risk": "Low", "leakage_reason": "Provided at application time.",
        "notes": "Fraud rates vary significantly: AC=1.67% vs AE=0.35%. Strong categorical signal."
    },
    "zip_count_4w": {
        "type": "Discrete integer", "role": "Predictor",
        "meaning": "Number of applications made with the same zip code in the last 4 weeks. An aggregation feature.",
        "leakage_risk": "Medium", "leakage_reason": "Aggregation over 4 weeks. If computed only from applications within the 4-week window ending at this application's date, it is valid. If it includes future applications, it would be leakage.",
        "notes": "fraud_mean=1622 vs legit_mean=1572. Slight difference. Aggregation features need careful temporal treatment."
    },
    "velocity_6h": {
        "type": "Continuous numerical", "role": "Predictor",
        "meaning": "Number of applications (or related events) in the last 6 hours from the same source/device context.",
        "leakage_risk": "Medium", "leakage_reason": "Velocity feature — valid if computed at decision time using only past events. Risk if it includes future events.",
        "notes": "Counter-intuitive: fraud_mean lower (5184 vs 5671). May indicate fraudsters use less-active sources."
    },
    "velocity_24h": {
        "type": "Continuous numerical", "role": "Predictor",
        "meaning": "Number of applications (or related events) in the last 24 hours.",
        "leakage_risk": "Medium", "leakage_reason": "Same as velocity_6h — depends on whether future events are included.",
        "notes": "fraud_mean=4613 vs legit_mean=4772. Small difference."
    },
    "velocity_4w": {
        "type": "Continuous numerical", "role": "Predictor",
        "meaning": "Number of applications (or related events) in the last 4 weeks.",
        "leakage_risk": "Medium", "leakage_reason": "Same velocity aggregation concern.",
        "notes": "fraud_mean=4756 vs legit_mean=4857. Minimal difference."
    },
    "bank_branch_count_8w": {
        "type": "Discrete integer", "role": "Predictor",
        "meaning": "Number of applications at the same bank branch in the last 8 weeks. Aggregation feature.",
        "leakage_risk": "Medium", "leakage_reason": "Aggregation window — same temporal concern as velocity features.",
        "notes": "fraud_mean=134 vs legit_mean=185. Fraudsters tend to use branches with fewer applications."
    },
    "date_of_birth_distinct_emails_4w": {
        "type": "Discrete integer", "role": "Predictor",
        "meaning": "Number of distinct email addresses used by applicants sharing the same date of birth in the last 4 weeks.",
        "leakage_risk": "Medium", "leakage_reason": "Aggregation feature — temporal concern. Also, this links applicants via shared DOB, which is a graph-like connection.",
        "notes": "fraud_mean=7.4 vs legit_mean=9.5. Important for graph ML: links applicants with same DOB. Note: this uses DOB for aggregation, which is sensitive."
    },
    "employment_status": {
        "type": "Categorical (string)", "role": "Predictor / Protected attribute",
        "meaning": "Applicant's employment status. 7 categories: CA, CB, CC, CD, CE, CF, CG (anonymized).",
        "leakage_risk": "Low", "leakage_reason": "Self-reported at application time.",
        "notes": "Protected attribute per paper. Strong signal: CC=2.47% fraud rate vs CF=0.19%. 13× difference across categories."
    },
    "credit_risk_score": {
        "type": "Discrete integer", "role": "Predictor",
        "meaning": "A credit risk score derived from the applicant's information. Higher = higher risk.",
        "leakage_risk": "Medium", "leakage_reason": "If computed by a credit bureau using real-time data, it is available at decision time. However, if it incorporates future behavior, it would leak. The sign of the fraud_mean vs legit_mean strongly suggests it is valid.",
        "notes": "Strong signal: fraud_mean=177.6 vs legit_mean=130.5. Higher credit risk score correlates with fraud — consistent with a legitimate risk score."
    },
    "email_is_free": {
        "type": "Binary integer", "role": "Predictor",
        "meaning": "Whether the applicant used a free email provider (e.g., Gmail, Hotmail). 1=free, 0=non-free.",
        "leakage_risk": "Low", "leakage_reason": "Derived from applicant-provided email at application time.",
        "notes": "fraud_mean=0.661 vs legit_mean=0.528. Fraudsters slightly more likely to use free email."
    },
    "housing_status": {
        "type": "Categorical (string)", "role": "Predictor",
        "meaning": "Applicant's housing status. 7 categories: BA, BB, BC, BD, BE, BF, BG (anonymized).",
        "leakage_risk": "Low", "leakage_reason": "Self-reported at application time.",
        "notes": "Very strong signal: BA=3.75% fraud rate vs BE=0.34%. 11× difference. BA is likely renter or temporary housing."
    },
    "phone_home_valid": {
        "type": "Binary integer", "role": "Predictor",
        "meaning": "Whether the provided home phone number is valid/verifiable. 1=valid, 0=invalid.",
        "leakage_risk": "Low", "leakage_reason": "Derived from applicant-provided data at application time.",
        "notes": "Strong signal: fraud_mean=0.253 vs legit_mean=0.419. Fraudsters much less likely to have a valid home phone."
    },
    "phone_mobile_valid": {
        "type": "Binary integer", "role": "Predictor",
        "meaning": "Whether the provided mobile phone number is valid/verifiable. 1=valid, 0=invalid.",
        "leakage_risk": "Low", "leakage_reason": "Derived from applicant-provided data at application time.",
        "notes": "fraud_mean=0.851 vs legit_mean=0.890. Small difference — most applicants (fraud+legit) have valid mobile numbers."
    },
    "bank_months_count": {
        "type": "Discrete integer", "role": "Predictor",
        "meaning": "Number of months the applicant has been a customer at the bank (bank relationship tenure). -1 may indicate no prior relationship.",
        "leakage_risk": "Low", "leakage_reason": "Available from bank's customer database at application time.",
        "notes": "fraud_mean=10.5 vs legit_mean=10.8. Minimal difference. Contains -1 values."
    },
    "has_other_cards": {
        "type": "Binary integer", "role": "Predictor",
        "meaning": "Whether the applicant already holds other cards (credit/debit). 1=yes, 0=no.",
        "leakage_risk": "Low", "leakage_reason": "Available from bank records at application time.",
        "notes": "Strong signal: fraud_mean=0.084 vs legit_mean=0.225. Fraudsters far less likely to hold existing cards."
    },
    "proposed_credit_limit": {
        "type": "Binned numerical", "role": "Predictor",
        "meaning": "The proposed credit limit for the new account (12 discrete values: 200–2000). Requested or assigned.",
        "leakage_risk": "Low", "leakage_reason": "Set at application time based on applicant profile.",
        "notes": "Strong signal: fraud_mean=834 vs legit_mean=512. Fraudsters request/are assigned significantly higher credit limits. This is consistent with the fraud motivation (maxing out credit)."
    },
    "foreign_request": {
        "type": "Binary integer", "role": "Predictor",
        "meaning": "Whether the application was made from outside the bank's home country. 1=foreign, 0=domestic.",
        "leakage_risk": "Low", "leakage_reason": "Detected at application time from IP/browser data.",
        "notes": "fraud_mean=0.050 vs legit_mean=0.025. Fraudsters twice as likely to apply from abroad."
    },
    "source": {
        "type": "Categorical (string)", "role": "Predictor",
        "meaning": "Application channel. 2 categories: INTERNET (web browser) or TELEAPP (phone/app).",
        "leakage_risk": "Low", "leakage_reason": "Recorded at application time.",
        "notes": "TELEAPP has higher fraud rate (1.59%) vs INTERNET (1.10%). Meaningful channel-level signal."
    },
    "session_length_in_minutes": {
        "type": "Continuous numerical", "role": "Predictor",
        "meaning": "Length of the application session in minutes.",
        "leakage_risk": "Low", "leakage_reason": "Recorded at or near application submission time.",
        "notes": "fraud_mean=8.2 vs legit_mean=7.5. Minor difference. Fraudsters spend slightly longer in session."
    },
    "device_os": {
        "type": "Categorical (string)", "role": "Predictor",
        "meaning": "Operating system of the device used to submit the application. 5 categories: windows, macintosh, linux, x11, other.",
        "leakage_risk": "Low", "leakage_reason": "Detected at application time from browser/device fingerprint.",
        "notes": "Strong variation: windows=2.47% vs linux=0.52%. OS is a strong fraud signal (fraudsters may use Windows automation tools)."
    },
    "keep_alive_session": {
        "type": "Binary integer", "role": "Predictor",
        "meaning": "Whether the browser session was kept alive (persistent session). 1=yes, 0=no.",
        "leakage_risk": "Low", "leakage_reason": "Detected at application time from session data.",
        "notes": "Strong signal: fraud_mean=0.342 vs legit_mean=0.580. Fraudsters less likely to keep session alive."
    },
    "device_distinct_emails_8w": {
        "type": "Discrete integer", "role": "Predictor",
        "meaning": "Number of distinct email addresses used on the same device in the last 8 weeks. Key graph entity: links applications via shared device.",
        "leakage_risk": "Medium", "leakage_reason": "Aggregation over 8-week window — temporal ordering matters. Critical for graph ML: applications sharing a device become connected nodes.",
        "notes": "fraud_mean=1.079 vs legit_mean=1.018. Small mean difference. Contains -1 values (possibly no device ID / new device). Critical graph feature."
    },
    "device_fraud_count": {
        "type": "Discrete integer", "role": "ANOMALY",
        "meaning": "Number of prior fraud cases associated with the same device. CRITICAL LEAKAGE RISK.",
        "leakage_risk": "HIGH", "leakage_reason": "To know if a device has prior fraud, you need to already know which past applications were fraudulent. In Base.csv, this column is ALL ZEROS — consistent with either (a) the base dataset representing new devices only, or (b) this being set to 0 intentionally. Regardless, in production this feature would require post-hoc knowledge. REMOVE or quarantine for modelling.",
        "notes": "All values = 0 in Base.csv. Zero variance. Either a data artifact or deliberately zeroed. Cannot be a predictor — contributes nothing."
    },
    "month": {
        "type": "Temporal index", "role": "Temporal / Split key",
        "meaning": "Month index (0–7) representing the month the application was submitted. Used for temporal train/test splits, NOT as a model feature.",
        "leakage_risk": "HIGH if used as feature", "leakage_reason": "Month is a time index. Using it as a predictor would encode temporal information that is an artifact of dataset construction. It should be used for splitting only, not for prediction.",
        "notes": "Months 0–5 = recommended training period. Months 6–7 = recommended test period (per paper). Fraud rate rises over months 0–7."
    },
}

records = []
for col in df.columns:
    info = feature_info.get(col, {})
    nunique = df[col].nunique()
    missing = df[col].isnull().sum()
    missing_pct = round(missing / len(df) * 100, 2)
    records.append({
        "feature_name": col,
        "dtype_raw": str(df[col].dtype),
        "type": info.get("type", "Unknown"),
        "role": info.get("role", "Unknown"),
        "meaning": info.get("meaning", ""),
        "unique_count": nunique,
        "missing_count": missing,
        "missing_pct": missing_pct,
        "leakage_risk": info.get("leakage_risk", "Unknown"),
        "leakage_reason": info.get("leakage_reason", ""),
        "notes": info.get("notes", ""),
    })

feat_df = pd.DataFrame(records)
feat_df.to_csv(r"c:\fraud_detection\research\feature_dictionary.csv", index=False)
print(f"Feature dictionary saved: {len(feat_df)} features")
print(feat_df[["feature_name","type","role","unique_count","missing_pct","leakage_risk"]].to_string())

# ── Data Quality Report ───────────────────────────────────────────────────────
quality_records = []
for col in df.columns:
    s = df[col]
    is_num = pd.api.types.is_numeric_dtype(s)
    missing_c = s.isnull().sum()
    missing_p = round(missing_c / len(df) * 100, 2)
    zero_c = int((s == 0).sum()) if is_num else 0
    zero_p = round(zero_c / len(df) * 100, 2) if is_num else 0
    neg_c = int((s < 0).sum()) if is_num else 0
    nunique = s.nunique()
    
    if is_num:
        q1 = s.quantile(0.25)
        q3 = s.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outlier_c = int(((s < lower) | (s > upper)).sum())
        outlier_p = round(outlier_c / len(df) * 100, 2)
        skewness = round(float(s.skew()), 4)
        col_min = float(s.min())
        col_max = float(s.max())
        col_mean = round(float(s.mean()), 4)
        col_median = round(float(s.median()), 4)
        col_std = round(float(s.std()), 4)
    else:
        q1 = q3 = iqr = lower = upper = outlier_c = outlier_p = skewness = None
        col_min = col_max = col_mean = col_median = col_std = None

    quality_records.append({
        "feature": col,
        "dtype": str(s.dtype),
        "missing_count": missing_c,
        "missing_pct": missing_p,
        "unique_count": nunique,
        "zero_count": zero_c,
        "zero_pct": zero_p,
        "negative_count": neg_c,
        "outlier_count_iqr": outlier_c,
        "outlier_pct_iqr": outlier_p,
        "skewness": skewness,
        "min": col_min,
        "max": col_max,
        "mean": col_mean,
        "median": col_median,
        "std": col_std,
    })

quality_df = pd.DataFrame(quality_records)
quality_df.to_csv(r"c:\fraud_detection\research\data_quality_report.csv", index=False)
print(f"\nData quality report saved: {len(quality_df)} features")
print(quality_df[["feature","missing_count","unique_count","negative_count","outlier_count_iqr","skewness"]].to_string())
