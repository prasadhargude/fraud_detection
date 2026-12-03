"""
Calibrated Model Wrapper
Loads and serves the Isotonic Calibrated XGBoost ensemble from calibrated_model.pkl.
"""
import pickle
import warnings
from pathlib import Path
from typing import Dict, Any, List
import pandas as pd
import numpy as np
from sklearn.exceptions import InconsistentVersionWarning

from .base import BaseInferenceModel
from ..audit.logger import audit_logger

class CalibratedModelWrapper(BaseInferenceModel):
    """Encapsulates the Phase 1 CalibratedClassifierCV artifact."""
    def __init__(self, artifact_path: Path):
        super().__init__(
            model_id="calibrated_model",
            is_calibrated=True,
            score_semantics="calibrated_probability"
        )
        self.artifact_path = artifact_path
        self.compatibility_warnings: List[str] = []
        self.model = self._load_artifact()

    def _load_artifact(self):
        if not self.artifact_path.exists():
            raise FileNotFoundError(f"Calibrated model artifact not found at {self.artifact_path}")
        
        with warnings.catch_warnings(record=True) as captured_warnings:
            warnings.simplefilter("always")
            with open(self.artifact_path, "rb") as f:
                model = pickle.load(f)
            
            for w in captured_warnings:
                msg = f"{w.category.__name__}: {w.message}"
                self.compatibility_warnings.append(msg)
                audit_logger.warning(f"[Artifact Compatibility] {msg}")

        audit_logger.info(
            f"Loaded CalibratedModelWrapper ({model.__class__.__name__}) with "
            f"{len(getattr(model, 'calibrated_classifiers_', []))} folds."
        )
        return model

    def predict_scores(self, X: pd.DataFrame) -> np.ndarray:
        """Computes true posterior calibrated probabilities using predict_proba."""
        # Ensure column ordering matches expectation
        probs = self.model.predict_proba(X)[:, 1]
        return self.validate_scores(probs)

    def get_metadata(self) -> Dict[str, Any]:
        cal_clfs = getattr(self.model, "calibrated_classifiers_", [])
        calibrator_types = [type(c.calibrators[0]).__name__ for c in cal_clfs] if cal_clfs else []
        n_features = getattr(self.model, "n_features_in_", 22)
        feature_names = getattr(self.model, "feature_names_in_", None)
        
        return {
            "model_id": self.model_id,
            "model_class": self.model.__class__.__name__,
            "is_calibrated": self.is_calibrated,
            "score_semantics": self.score_semantics,
            "num_folds": len(cal_clfs),
            "calibrator_methods": calibrator_types,
            "n_features_in": n_features,
            "feature_names_in": feature_names.tolist() if feature_names is not None else [],
            "compatibility_warnings": self.compatibility_warnings,
            "intended_role": "Production inference engine providing calibrated fraud posterior probabilities."
        }
