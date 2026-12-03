import shap
import pandas as pd
import numpy as np
import joblib
from pathlib import Path

class FraudExplainer:
    def __init__(self, model_path=None):
        if model_path is None:
            project_root = Path(__file__).resolve().parent.parent
            model_path = project_root / 'PHASE3_FINAL' / 'final_model.joblib'
            if not model_path.exists():
                model_path = Path('PHASE3_FINAL/final_model.joblib')
        self.model = joblib.load(model_path)
        # Using TreeExplainer which is exact and fast for LightGBM
        self.explainer = shap.TreeExplainer(self.model)

    def explain(self, x_proc_vector: pd.DataFrame, top_n: int = 3) -> list:
        """
        Returns a list of explanations for the top contributing features.
        x_proc_vector must be a single-row DataFrame with the exact 32 features.
        """
        # Calculate SHAP values (in log-odds space)
        shap_values = self.explainer.shap_values(x_proc_vector)
        
        # Depending on LightGBM version/objective, shap_values might be a list (for multi-class/binary)
        # or a single array. Usually for binary it's [N, num_features] for the positive class
        if isinstance(shap_values, list):
            shap_values = shap_values[1] # positive class
            
        shap_values = shap_values[0] # Single instance
        
        feature_names = x_proc_vector.columns.tolist()
        
        # Create a list of tuples (feature_name, shap_value, absolute_shap_value)
        contributions = []
        for name, val in zip(feature_names, shap_values):
            contributions.append((name, float(val), abs(val)))
            
        # Sort by absolute SHAP value (magnitude of impact)
        contributions.sort(key=lambda x: x[2], reverse=True)
        
        # Take the top N
        top_contributions = contributions[:top_n]
        
        explanations = []
        for name, val, _ in top_contributions:
            direction = "higher" if val > 0 else "lower"
            explanations.append({
                "feature": name,
                "direction": direction,
                "description": f"`{name}` contributed toward a {direction} model score."
            })
            
        return explanations

    def explain_batch(self, x_proc_vector: pd.DataFrame) -> list:
        """
        Returns the top contributing feature for each row in the batch.
        """
        shap_values = self.explainer.shap_values(x_proc_vector)
        if isinstance(shap_values, list):
            shap_values = shap_values[1]
            
        feature_names = x_proc_vector.columns.values
        
        # We find the feature with the highest positive contribution or highest absolute contribution.
        # Let's return the highest absolute contribution for each row.
        max_abs_idx = np.argmax(np.abs(shap_values), axis=1)
        
        top_factors = feature_names[max_abs_idx]
        return top_factors.tolist()
