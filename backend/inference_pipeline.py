import joblib
import pandas as pd
from pathlib import Path
from backend.preprocessing import FraudPreprocessor, METADATA_PATH

class FraudPredictor:
    def __init__(self):
        # 1. Load Preprocessor
        self.preprocessor = FraudPreprocessor()
        
        # 2. Load Frozen Phase 3 Model
        project_root = Path(__file__).resolve().parent.parent
        model_path = project_root / 'PHASE3_FINAL' / 'final_model.joblib'
        if not model_path.exists():
            model_path = Path('PHASE3_FINAL/final_model.joblib')
        if not model_path.exists():
            raise FileNotFoundError(f"Frozen model not found at {model_path}. Ensure Phase 4.0 freeze completed.")
            
        self.model = joblib.load(model_path)
        self.threshold = self.preprocessor.metadata['threshold']
        
    def predict(self, raw_data: dict) -> dict:
        """
        Executes the exact end-to-end frozen Phase 3 pipeline.
        Returns a dictionary containing the probability and the exact features used.
        """
        # Preprocess
        X_df = self.preprocessor.preprocess(raw_data)
        
        # Predict Probability
        prob = float(self.model.predict_proba(X_df)[0, 1])
        
        return {
            "fraud_probability": prob,
            "threshold": self.threshold,
            "features_used": X_df.iloc[0].to_dict()
        }

    def predict_batch(self, raw_df: pd.DataFrame) -> pd.DataFrame:
        """
        Vectorized batch inference pipeline.
        Returns a DataFrame containing probabilities.
        """
        X_df = self.preprocessor.preprocess(raw_df)
        probs = self.model.predict_proba(X_df)[:, 1]
        
        result_df = pd.DataFrame({
            "fraud_probability": probs,
            "threshold": self.threshold
        })
        
        return result_df, X_df
