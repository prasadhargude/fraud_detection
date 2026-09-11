# Bank Account Fraud Detection

## What is this?
An end-to-end applied data science project for Bank Account Fraud Detection using chronological supervised Machine Learning. This repository spans the entire lifecycle: dataset investigation, statistical EDA, robust model development, chronological generalization evaluation, and an operational FastAPI/React deployment.

## What is the final model?
**LightGBM** (trained on Months 0-3, validated on Months 4-5).

## What is the final threshold?
**`0.0348`** (Selected on the validation set to target ~5% False Positive Rate).

## What are the locked results?
Evaluated strictly out-of-time on the fully frozen Test Set (Months 6-7):
- **AUPRC**: `0.1805`
- **ROC-AUC**: `0.8905`
- **TPR (Recall)**: `51.15%`
- **FPR**: `4.49%`

---

## Overview
This repository demonstrates how to tackle severe class imbalance and temporal distribution drift in adversarial fraud environments without contaminating generalization metrics via data leakage.

## Research Questions
1. How does fraud prevalence evolve chronologically over the dataset?
2. How should missing data (sentinel values) be treated without destroying adversarial signal?
3. Which evaluation strategy accurately predicts out-of-time performance?
4. Do synthetic balancing techniques (e.g., SMOTENC) improve precision-recall optimization?

## Dataset
Spanning 8 months, the dataset exhibits fluctuating fraud prevalence and massive class imbalance.
- **Train (0-3)**: 103.6:1 (Legitimate:Fraud)
- **Validation (4-5)**: 86.3:1
- **Test (6-7)**: 71.2:1

## Methodology
- **Exploratory Data Analysis**: Missing values (`-1`) were identified as non-random adversarial sentinels.
- **Preprocessing**: Sentinel values were explicitly decoupled into missingness indicators and train-fitted imputation. Categoricals were robustly ordinal encoded.
- **Experimental Integrity**: All modeling (LightGBM vs XGBoost vs RF), imbalance tuning (No balancing vs SMOTENC), and threshold selections were strictly locked in Phase 3. The Phase 4 deployment does NOT modify or retrain this baseline.

## Experimental Design
We employed **Temporal Rolling Cross-Validation** to tune hyperparameters and prevented optimistic look-ahead bias. Random 80/20 CV was empirically proven to generate divergent estimates, emphasizing the need for chronological testing.

## Results
The selected LightGBM pipeline, unencumbered by artificial class balancing, intercepted **51.15%** of all fraudulent attempts while triggering false alarms on only **4.49%** of legitimate applications.

## Architecture
```text
React (Frontend)
       ↓
FastAPI (Backend)
       ↓
FraudPredictor (Inference Pipeline)
       ↓
Phase 2 Preprocessing
       ↓
Frozen LightGBM
       ↓
Risk Scorer + shap.TreeExplainer
       ↓
DriftMonitor (PSI)
```

## Installation
```bash
# Backend Dependencies
pip install -r requirements.txt
pip install fastapi uvicorn pydantic shap pandas scikit-learn lightgbm

# Frontend Dependencies
cd frontend
npm install
```

## Running Backend
```bash
cd backend
python app.py
# Server runs on http://localhost:8000
```

## Running Frontend
```bash
cd frontend
npm run dev
# Dashboard available on local port
```

## API
- `POST /predict`: Submit application JSON, receive Probability, Risk Band, and XAI Explanations.
- `POST /monitoring/drift`: Calculate PSI on new batches against the M0-3 baseline.
- `GET /health`: System ping.

## Monitoring
Data drift is tracked via Population Stability Index (PSI) against the original Months 0-3 training feature distributions.

## Project Structure
- `data/`: Raw and processed tabular arrays
- `notebooks/`: Phase 1-3 exploratory and modeling experiments
- `research/`: Final academic paper (`final_paper.md`), figures, and EDA reports
- `PHASE3_FINAL/`: Frozen, immutable ML artifacts (LightGBM joblib, thresholds, schemas)
- `backend/`: Inference, XAI, and monitoring Python layer
- `frontend/`: React + Vite application
- `tests/`: Mathematical parity verification scripts

## Limitations
- **Calibration**: Probabilities operate in log-odds space and function strictly as model estimates for threshold decisioning.
- **Feature Decay**: Temporal drift will inherently degrade static tabular features over time.

## Future Work
Implement Platt Scaling/Isotonic Regression for financial probability calibration and develop a continuous-learning pipeline utilizing delayed labels.
