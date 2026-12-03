"""
XGBoost Booster Wrapper
Loads and executes inference directly using xgboost.Booster JSON artifacts.
"""
import warnings
from pathlib import Path
from typing import Dict, Any, List
import pandas as pd
import numpy as np
import xgboost as xgb

from .base import BaseInferenceModel
from ..audit.logger import audit_logger

class XGBoostBoosterWrapper(BaseInferenceModel):
    """Encapsulates standalone XGBoost Booster JSON exports."""
    def __init__(self, model_id: str, artifact_path: Path, intended_role: str):
        super().__init__(
            model_id=model_id,
            is_calibrated=False,
            score_semantics="raw_logistic_probability"
        )
        self.artifact_path = artifact_path
        self.intended_role = intended_role
        self.compatibility_warnings: List[str] = []
        self.booster = self._load_artifact()

    def _load_artifact(self) -> xgb.Booster:
        if not self.artifact_path.exists():
            raise FileNotFoundError(f"XGBoost artifact not found at {self.artifact_path}")
        
        booster = xgb.Booster()
        with warnings.catch_warnings(record=True) as captured_warnings:
            warnings.simplefilter("always")
            booster.load_model(str(self.artifact_path))
            
            for w in captured_warnings:
                msg = f"{w.category.__name__}: {w.message}"
                self.compatibility_warnings.append(msg)
                audit_logger.warning(f"[XGBoost Compatibility] {msg}")

        audit_logger.info(
            f"Loaded XGBoostBoosterWrapper '{self.model_id}' with {booster.num_boosted_rounds()} trees."
        )
        return booster

    def predict_scores(self, X: pd.DataFrame) -> np.ndarray:
        """Executes raw logistic inference via xgb.DMatrix."""
        dmat = xgb.DMatrix(X, feature_names=list(X.columns))
        preds = self.booster.predict(dmat)
        return self.validate_scores(preds)

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "model_id": self.model_id,
            "model_class": "xgboost.Booster",
            "is_calibrated": self.is_calibrated,
            "score_semantics": self.score_semantics,
            "num_boosted_rounds": self.booster.num_boosted_rounds(),
            "feature_names": self.booster.feature_names,
            "compatibility_warnings": self.compatibility_warnings,
            "intended_role": self.intended_role
        }
