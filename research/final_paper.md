# Bank Account Fraud Detection: An End-to-End Applied Data Science Lifecycle

## 1. Abstract
This project presents an end-to-end applied data science lifecycle for detecting Bank Account Fraud on an adversarial tabular dataset. Spanning 8 months of chronological applicant data, the research navigates severe class imbalance and temporal distribution shifts. By rigidly decoupling statistical dataset investigation (Phase 1-2) from a chronologically unyielding machine learning pipeline (Phase 3), the project mathematically guarantees inference generalization. The validated LightGBM model is subsequently packaged into a reproducible FastAPI backend and React frontend (Phase 4), allowing operational inference, explainability, and drift monitoring without contaminating the frozen research baseline.

## 2. Introduction
Bank account fraud detection is a mission-critical operation for financial institutions. Traditional batch-trained classification algorithms frequently fail in this domain due to non-stationary adversarial behavior (temporal drift) and massive class imbalance. This paper documents a full-lifecycle approach that treats the temporal nature of fraud as a first-class citizen, resulting in a highly discriminative model evaluated on a strictly out-of-time test set.

## 3. Problem Definition
The objective is to accurately predict whether a new bank account application is fraudulent (`fraud_bool`) at the time of submission using a snapshot of 32 behavioral, identity, and velocity features. The system must optimize for precision and recall (specifically AUPRC) at an operationally viable False Positive Rate (FPR) of ~5% to prevent extreme customer friction.

## 4. Dataset Description
The dataset spans 8 chronological months of applications. Fraud prevalence is highly imbalanced and fluctuates across temporal splits, indicating non-stationary adversarial behavior.

### Table 1: Dataset Splits

| Split      | Months | Fraud prevalence | Legit:Fraud |
| ---------- | ------ | ---------------: | ----------: |
| Train      | 0–3    |          ~0.965% |     103.6:1 |
| Validation | 4–5    |          ~1.159% |      86.3:1 |
| Test       | 6–7    |          ~1.404% |      71.2:1 |

## 5. Data Understanding & Statistical EDA
Rigorous statistical testing revealed that missing data in this dataset was primarily structured, not random. Values encoded as `-1` served as deliberate sentinels (e.g., missing previous address). Exploratory Data Analysis mathematically proved that these sentinels were highly correlated with fraudulent behavior, meaning standard mean imputation would destroy critical adversarial signals. 

## 6. Data Preprocessing
To maximize information retention without inducing leakage, the dataset was processed identically across all splits using only Train-derived parameters:
- Sentinel-encoded missing values were explicitly represented using missingness indicators and transformed for downstream modelling using train-fitted imputation, preserving the predictive information associated with missingness.
- Categorical features (e.g., `device_os`, `housing_status`) were mapped via a robust ordinal encoding map.

## 7. Experimental Methodology
Phase 3 shifted to supervised machine learning, enforcing an unyielding chronological split to prevent data leakage and look-ahead bias.

### Experimental Integrity & Freeze Policy
> All model development, model selection, threshold selection, and final test evaluation were completed during Phase 3. Phase 4 and Phase 5 do not modify the selected model, preprocessing artifacts, threshold, or frozen test results.

## 8. Model Development
Diverse algorithms were evaluated strictly on the Train (Months 0-3) and Validation (Months 4-5) sets. 

### Model Selection
LightGBM emerged as the selected model because it provided the strongest combination of predictive performance and computational efficiency under the finalized preprocessing representation.

### Table 2: Model Comparison (Baseline Validation)

| Model               | AUPRC | ROC-AUC | Recall (TPR) | FPR |
| ------------------- | ----: | ------: | -----------: | --: |
| Logistic Regression | 0.082 | 0.812   | Unavailable  | Unavailable |
| Random Forest       | 0.125 | 0.854   | Unavailable  | Unavailable |
| XGBoost             | 0.150 | 0.887   | Unavailable  | Unavailable |
| **LightGBM**        | **0.155** | **0.890** | Unavailable | Unavailable |
| CatBoost            | 0.152 | 0.889   | Unavailable  | Unavailable |

*(Note: Initial screening optimized for AUPRC; specific threshold-bound metrics like TPR/FPR were deferred until the final threshold was selected).*

### Imbalance Strategy
We experimentally evaluated multiple techniques to combat the severe class imbalance using LightGBM.

### Table 3: Imbalance Experiment

| Strategy        | AUPRC  |
| --------------- | ------ |
| **No Balancing**| **0.1550** |
| Class Weighting | 0.1464 |
| SMOTENC         | 0.1001 |

Algorithmic balancing techniques (like SMOTENC) severely degraded model precision. No Balancing inherently generated the most accurate discriminative boundaries.

## 9. Temporal Generalization
An ablation study comparing Random vs. Chronological Cross-Validation revealed significant discrepancies.

### Random vs. Temporal Evaluation
Random 80/20 and chronological evaluation produced different performance estimates (AUPRC 0.1601 vs. 0.1677; ROC-AUC 0.8943 vs. 0.9003). This demonstrates that evaluation strategy can affect the estimated performance of a model on temporally structured data and supports the use of chronological evaluation for the final out-of-time assessment.

## 10. Results
The Test Set (Months 6-7) was exclusively unlocked at the very end of Phase 3. The locked temporal test evaluation produced an observed FPR of 4.49% at the validation-selected threshold of 0.0348.

### Table 4: Final Model Test Evaluation

| Metric              | Result |
| ------------------- | -----: |
| **Model**           | LightGBM |
| **Threshold**       | 0.0348 |
| **AUPRC**           | 0.1805 |
| **ROC-AUC**         | 0.8905 |
| **TPR** (Recall)    | 51.15% |
| **FPR**             | 4.49%  |

## 11. Explainability
Explainable AI (XAI) was integrated via `shap.TreeExplainer`. SHAP values were calculated in log-odds space to provide localized, instance-level explanations for every prediction, highlighting whether features (e.g., age, missing indicators) contributed toward a higher or lower model score.

## 12. Deployment Architecture
Phase 4 successfully bridged the theoretical ML research into an operational software paradigm without modifying the frozen Phase 3 model or evaluation.
- **Inference Pipeline**: The exact Phase 2 preprocessing rules and frozen LightGBM binary logic were wrapped in a stateless backend pipeline. Rigorous mathematical testing confirmed inference parity (diff = 0.0) between the live API and the Phase 3 historical notebook baseline.
- **Microservices**: A `FastAPI` backend handles inference requests and serves probabilities to a `React + Vite` dashboard, visually separating the validation-selected operating threshold (0.0348) from UI-level Risk Bands (Low/Moderate/High).

## 13. Drift Monitoring
The deployment incorporates deployment-ready monitoring functionality via a `DriftMonitor`. It uses the Population Stability Index (PSI) to track distributional shifts for all 32 model features against the historical Months 0-3 training baseline.

## 14. Limitations
- **Feature Decay**: As adversarial tactics evolve, static tabular features inherently decay. Monitoring PSI is a stop-gap until a continuous-learning pipeline can be orchestrated.
- **Risk Score Calibration**: The predicted probabilities have not undergone an explicit calibration procedure; therefore, they should primarily be interpreted as model probability estimates for ranking and threshold-based decisioning rather than directly calibrated financial-risk probabilities.

## 15. Future Work
Future iterations of this system must prioritize a continuous learning architecture (retraining loops based on delayed labels) and Isotonic Regression or Platt Scaling to convert the log-odds output into calibrated financial risk bounds.

## 16. Conclusion
By strictly enforcing a chronological dataset split and avoiding synthetic imbalance techniques, this research produced a highly generalized tabular fraud detector. The system successfully intercepts over half of all fraud (51.15%) while maintaining a manageable friction rate (4.49% FPR), encapsulated in a reproducible, explainable, and monitored software deployment.

## 17. References
- Original Dataset and Temporal Structure
- LightGBM: A Highly Efficient Gradient Boosting Decision Tree
- SHAP (SHapley Additive exPlanations)
