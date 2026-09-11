# Final Research Packaging: End-to-End Bank Account Fraud Detection

## 1. Project Overview
This project presents an end-to-end applied data science lifecycle for detecting Bank Account Fraud on an adversarial, highly imbalanced tabular dataset spanning 8 months of chronological applicant data, with fraud prevalence varying across the temporal splits.

The project transitions from statistical exploration (Phase 1-2) through rigorous chronological machine learning evaluation (Phase 3) into a fully functional, reproducible, and monitored software deployment (Phase 4).

## 2. Phase 1 & 2: Dataset Understanding and Statistical EDA
The foundation of the research involved analyzing the 32-feature dataset. Key findings included:
- **Severe Class Imbalance**: Fraud prevalence naturally fluctuated over the dataset. The specific evaluated splits were approximately **103.6:1 (Train)**, **86.3:1 (Validation)**, and **71.2:1 (Test)** legitimate-to-fraud.
- **Missing Data Semantics**: Values encoded as `-1` were not random errors but deliberate sentinels (e.g., missing previous address). Our EDA proved these sentinels were highly correlated with fraudulent behavior.
- **Preprocessing Strategy**: Sentinel-encoded missing values were explicitly represented using missingness indicators and transformed for downstream modelling using train-fitted imputation, preserving the predictive information associated with missingness. We also built a robust ordinal encoding map for categorical variables.

## 3. Phase 3: Predictive Modeling & Generalization Guarantee
Phase 3 shifted to supervised machine learning, enforcing an unyielding chronological split to prevent data leakage and look-ahead bias:
- **Training**: Months 0-3 
- **Validation**: Months 4-5 
- **Test**: Months 6-7 

### Key Modeling Findings:
- **Model Selection**: Tree ensembles vastly outperformed linear models. LightGBM emerged as the selected model because it provided the strongest combination of predictive performance and computational efficiency under the finalized preprocessing representation.
- **Algorithmic Balancing Failed**: We experimentally proved that synthetic balancing (`SMOTENC`, AUPRC=0.100) and class weighting (AUPRC=0.146) degraded model precision. **No Balancing** (AUPRC=0.155) natively generated the best discriminative boundaries.
- **Random vs. Temporal Evaluation**: Random 80/20 and chronological evaluation produced different performance estimates (AUPRC 0.1601 vs. 0.1677; ROC-AUC 0.8943 vs. 0.9003). This demonstrates that evaluation strategy can affect the estimated performance of a model on temporally structured data and supports the use of chronological evaluation for the final out-of-time assessment.

### Frozen Final Evaluation (Test Set):
The Test Set was exclusively unlocked at the very end of Phase 3, evaluating against the final locked threshold of `0.0348`. The locked temporal test evaluation produced an observed FPR of 4.49% at the validation-selected threshold of 0.0348.
- **AUPRC**: `0.1805`
- **ROC-AUC**: `0.8905`
- **TPR (Recall)**: `51.15%`
- **Actual FPR**: `4.49%`

## 4. Phase 4: Deployment & System Integration
Phase 4 successfully bridged the theoretical ML research into an operational software paradigm without modifying the frozen Phase 3 model or evaluation.

### System Architecture
- **Inference Pipeline Parity**: The exact Phase 2 preprocessing rules and Phase 3 LightGBM binary logic were wrapped in a stateless backend pipeline. Rigorous mathematical testing confirmed inference parity (diff = 0.0) between the live API and the Phase 3 historical baseline.
- **Explainable AI (XAI)**: `shap.TreeExplainer` was injected into the backend, allowing every JSON probability output to carry its top localized contributing features.
- **Drift Monitoring**: The deployment includes deployment-ready monitoring functionality via a `DriftMonitor` using Population Stability Index (PSI) to track distributional shifts for all 32 model features against the Months 0-3 baseline.

### Demonstrable Prototype
The backend is packaged into an asynchronous `FastAPI` application exposing `/predict`, `/monitoring/drift`, and `/health` endpoints. This backend is visually presented through a `React + Vite` dashboard, visually separating the validation-selected operating threshold (0.0348) from the UI-level Risk Bands (Low/Moderate/High).

## 5. Limitations & Future Work
While the system successfully hits its operational targets, limitations remain:
- **Feature Decay**: As adversarial tactics evolve, static tabular features inherently decay. Monitoring PSI is a stop-gap until a continuous-learning pipeline can be orchestrated.
- **Risk Score Calibration**: The predicted probabilities have not undergone an explicit calibration procedure; therefore, they should primarily be interpreted as model probability estimates for ranking and threshold-based decisioning rather than directly calibrated financial-risk probabilities.

---

### Project Status: Phase 4 Complete — Research Prototype Deployed and Packaged

The project now provides an end-to-end, reproducible fraud-detection prototype spanning dataset investigation, statistical EDA, chronological model development, frozen test evaluation, inference, explainability, risk scoring, drift monitoring, API integration, and a React-based user interface.

The Phase 3 model and evaluation remain frozen, while Phase 4 provides the software layer required to reproduce and demonstrate inference without modifying the validated research model.
