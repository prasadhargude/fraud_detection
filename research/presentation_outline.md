# Final Presentation Outline

## Slide 1: Title
- **Headline:** Bank Account Fraud Detection
- **Sub-headline:** An End-to-End Applied Data Science Lifecycle
- **Visual:** Clean title slide with presenter names/date.

## Slide 2: Problem & Motivation
- **The Threat:** Bank account fraud involves malicious actors bypassing onboarding systems.
- **The Challenge:** Traditional batch models fail because adversarial behavior constantly shifts (concept drift).
- **Goal:** Build a highly discriminative classifier to intercept fraud at an operationally viable False Positive Rate (~5%), evaluating it under strict chronological conditions.

## Slide 3: Dataset & Challenges
- **Data:** 8 months of chronological applicant data, 32 diverse features.
- **The Imbalance:** Over 99% legitimate. Fraud prevalence varies significantly across temporal splits (Train: 103.6:1, Validation: 86.3:1, Test: 71.2:1).
- **The Missingness:** Sentinel value `-1` is heavily prevalent.

## Slide 4: Statistical Evidence from Phase 1-2
- **Key Finding:** `-1` isn't random missing data; it's a deliberate sentinel indicating the *absence* of information.
- **Evidence:** Statistical EDA mathematically proved that sentinels (e.g., missing previous address) heavily correlate with fraud.
- **Visual:** Figure 4 (Statistical Feature Associations / Top Features).

## Slide 5: Preprocessing & Leakage Prevention
- **Strategy:** Decouple sentinels into missingness indicators and impute numericals using train-fitted medians. Ordinal encode categoricals.
- **Leakage Prevention:** Parameters were fitted *exclusively* on the Train set (Months 0-3) to mathematically prevent look-ahead bias.

## Slide 6: Experimental Design
- **Chronological Split:** Train (M0-3) → Validate (M4-5) → Test (M6-7).
- **Metric:** AUPRC (Area Under Precision-Recall Curve) selected because Accuracy is useless at 99% imbalance, and ROC-AUC overestimates success on large negative classes.
- **Validation:** Temporal Rolling CV used for hyperparameter tuning to simulate reality.

## Slide 7: Model & Imbalance Comparison
- **Champion Selection:** LightGBM was selected over XGBoost and RF due to superior AUPRC and computational efficiency on ordinal inputs.
- **Imbalance Failure:** We proved that SMOTENC (0.100) and Class Weights (0.146) degraded precision. *No Balancing* (0.155) generated the best boundary.
- **Visual:** Figure 6 (Impact of Imbalance Strategies).

## Slide 8: Temporal Generalization
- **The Ablation:** We compared a Random 80/20 split against a Chronological split.
- **The Result:** Random 80/20 yielded an AUPRC of 0.1601 vs Temporal 0.1677.
- **Conclusion:** Random splitting produces different, misaligned estimates on temporally structured data. Chronological validation is mandatory.
- **Visual:** Figure 7 (Random vs Chronological Validation).

## Slide 9: Final Frozen Results (The Key Slide)
- **Visual Focus:** The Test Set was exclusively unlocked *once*.
- **Metrics Table:**
  | Metric | Result |
  |--------|--------|
  | **AUPRC** | 0.1805 |
  | **ROC-AUC** | 0.8905 |
  | **Recall (TPR)** | 51.15% |
  | **FPR** | 4.49% |
  | **Threshold** | 0.0348 |
- **Impact:** We catch over half the fraud while inconveniencing less than 5% of legitimate applicants.

## Slide 10: Explainability & Monitoring
- **XAI:** `shap.TreeExplainer` injected to provide instance-level transparency.
- **Monitoring:** Deployment-ready `DriftMonitor` utilizes Population Stability Index (PSI) against the M0-3 baseline to track feature decay before labels arrive.
- **Visual:** Figure 8 (SHAP Importance).

## Slide 11: FastAPI + React System Demo
- **Architecture:** Phase 4 wraps the exact Phase 3 preprocessing rules and frozen LightGBM binary into a stateless FastAPI backend.
- **Parity:** Proven 0.0000000 mathematical diff between Jupyter Notebooks and live API.
- **Demo Screenshot:** Figure 10 (React Dashboard showing the decoupling of the 0.0348 threshold and UI Risk Bands).

## Slide 12: Conclusion, Limitations & Future Work
- **Conclusion:** Rigorous chronological methodology yields robust, generalized, and deployable fraud detection.
- **Limitations:** Probabilities are uncalibrated estimates for ranking; static tabular features will eventually decay.
- **Future Work:** Continuous learning pipelines (retraining loops) and Isotonic Regression for financial calibration.
