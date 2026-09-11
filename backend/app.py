import os
import sys
# Make sure we can import from backend
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, List

from backend.inference_pipeline import FraudPredictor
from backend.risk_scorer import RiskScorer
from backend.explainability import FraudExplainer
from backend.monitoring.drift_monitor import DriftMonitor

app = FastAPI(title="Fraud Detection System API", version="1.0.0")

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize singletons
predictor = FraudPredictor()
scorer = RiskScorer()
explainer = FraudExplainer()
# Load drift monitor (this takes a few seconds to precompute distributions)
drift_monitor = DriftMonitor()

class ApplicantRequest(BaseModel):
    # We accept arbitrary dict since there are 32+ raw fields
    # In a real system, we would explicitly define all 32 fields in Pydantic
    payload: Dict[str, Any]

@app.get("/health")
def health_check():
    return {"status": "ok", "version": "1.0.0"}

@app.get("/model-info")
def model_info():
    return {
        "model_type": predictor.preprocessor.metadata['model_type'],
        "threshold": predictor.preprocessor.metadata['threshold'],
        "features_count": len(predictor.preprocessor.metadata['features']),
        "balancing": predictor.preprocessor.metadata['balancing']
    }

@app.post("/predict")
def predict(applicant: ApplicantRequest):
    try:
        raw_data = applicant.payload
        
        # 1. Preprocess and Predict
        pred_result = predictor.predict(raw_data)
        prob = pred_result['fraud_probability']
        
        # 2. Score Risk
        risk_result = scorer.score(prob)
        
        # 3. Explain
        # We need the preprocessed vector for SHAP
        x_proc = predictor.preprocessor.preprocess(raw_data)
        explanations = explainer.explain(x_proc)
        
        return {
            "fraud_probability": prob,
            "threshold": risk_result['threshold_used'],
            "risk_band": risk_result['risk_band'],
            "decision": risk_result['decision'],
            "explanations": explanations
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/batch-predict")
async def batch_predict(file: UploadFile = File(...)):
    import pandas as pd
    from io import BytesIO
    try:
        contents = await file.read()
        if file.filename.endswith('.csv'):
            df = pd.read_csv(BytesIO(contents))
        elif file.filename.endswith('.parquet'):
            df = pd.read_parquet(BytesIO(contents))
        else:
            raise HTTPException(status_code=400, detail="Only CSV and Parquet files are supported")
            
        # Optional: check if fraud_bool is present for evaluation mode
        has_labels = 'fraud_bool' in df.columns
        
        # 1. Batch Predict
        result_df, x_proc = predictor.predict_batch(df)
        
        # 2. Batch Score
        score_dict = scorer.score_batch(result_df["fraud_probability"])
        result_df["risk_band"] = score_dict["risk_band"]
        result_df["decision"] = score_dict["decision"]
        
        # 3. Batch Explain (Top Factor)
        top_factors = explainer.explain_batch(x_proc)
        result_df["top_factor"] = top_factors
        
        # Merge identifiers if they exist, or just return indices
        # We'll just return the results directly
        if has_labels:
            result_df["actual_fraud"] = df["fraud_bool"].values
            
        return result_df.to_dict(orient="records")
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/evaluate")
async def evaluate(file: UploadFile = File(...)):
    import pandas as pd
    from io import BytesIO
    from sklearn.metrics import precision_recall_curve, roc_curve, auc, confusion_matrix, accuracy_score, precision_score, recall_score, f1_score, matthews_corrcoef
    try:
        contents = await file.read()
        if file.filename.endswith('.csv'):
            df = pd.read_csv(BytesIO(contents))
        elif file.filename.endswith('.parquet'):
            df = pd.read_parquet(BytesIO(contents))
        else:
            raise HTTPException(status_code=400, detail="Only CSV and Parquet files are supported")
            
        if 'fraud_bool' not in df.columns:
            raise HTTPException(status_code=400, detail="Dataset must contain 'fraud_bool' column for evaluation")
            
        # 1. Batch Predict
        result_df, _ = predictor.predict_batch(df)
        
        y_true = df["fraud_bool"].values
        y_prob = result_df["fraud_probability"].values
        y_pred = (y_prob >= predictor.threshold).astype(int)
        
        # 2. Calculate Metrics
        precision_arr, recall_arr, _ = precision_recall_curve(y_true, y_prob)
        auprc = auc(recall_arr, precision_arr)
        
        fpr_arr, tpr_arr, _ = roc_curve(y_true, y_prob)
        roc_auc = auc(fpr_arr, tpr_arr)
        
        tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
        
        metrics = {
            "auprc": float(auprc),
            "roc_auc": float(roc_auc),
            "tpr": float(tp / (tp + fn)) if (tp+fn) > 0 else 0.0,
            "fpr": float(fp / (fp + tn)) if (fp+tn) > 0 else 0.0,
            "precision": float(precision_score(y_true, y_pred, zero_division=0)),
            "f1": float(f1_score(y_true, y_pred, zero_division=0)),
            "mcc": float(matthews_corrcoef(y_true, y_pred)),
            "tp": int(tp), "tn": int(tn), "fp": int(fp), "fn": int(fn)
        }
        
        # Subsample curves for UI rendering (recharts doesn't need 100k points)
        # Take 100 evenly spaced points
        def subsample_curve(x, y, num_points=100):
            if len(x) <= num_points:
                return [{"x": float(x[i]), "y": float(y[i])} for i in range(len(x))]
            indices = np.linspace(0, len(x)-1, num_points, dtype=int)
            return [{"x": float(x[i]), "y": float(y[i])} for i in indices]
            
        import numpy as np
        pr_curve = subsample_curve(recall_arr, precision_arr)
        roc_curve_pts = subsample_curve(fpr_arr, tpr_arr)
        
        return {
            "metrics": metrics,
            "pr_curve": pr_curve,
            "roc_curve": roc_curve_pts,
            "threshold": predictor.threshold
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/monitoring/drift")
def check_drift(batch: List[Dict[str, Any]]):
    """
    Accepts a batch of raw records, preprocesses them, and calculates PSI
    against the Month 0-3 training baseline.
    """
    import pandas as pd
    try:
        # Preprocess entire batch
        processed_list = [predictor.preprocessor.preprocess(row).iloc[0] for row in batch]
        new_data_df = pd.DataFrame(processed_list)
        
        report = drift_monitor.measure_drift(new_data_df)
        return {"drift_report": report}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
