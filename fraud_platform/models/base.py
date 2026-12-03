"""
Abstract Base Model Interface for Fraud Inference
Ensures consistent interface, finite probability checks, and metadata reporting.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List
import pandas as pd
import numpy as np

class BaseInferenceModel(ABC):
    """Abstract base class for all fraud detection models."""
    def __init__(self, model_id: str, is_calibrated: bool, score_semantics: str):
        self.model_id = model_id
        self.is_calibrated = is_calibrated
        self.score_semantics = score_semantics

    @abstractmethod
    def predict_scores(self, X: pd.DataFrame) -> np.ndarray:
        """
        Executes inference on a validated 22-feature DataFrame.
        Returns a 1D NumPy array of finite float probabilities / scores in [0, 1].
        """
        pass

    def validate_scores(self, scores: np.ndarray) -> np.ndarray:
        """Enforces that all output scores are strictly finite and bounded within [0, 1]."""
        if not np.all(np.isfinite(scores)):
            raise ValueError(f"Model {self.model_id} generated non-finite score values!")
        # Clip slight numerical float precision drift
        clipped = np.clip(scores, 0.0, 1.0)
        return clipped.astype(float)

    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """Returns structured metadata about the model artifact and parameters."""
        pass
