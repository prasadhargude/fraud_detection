"""
Decision & Risk Engine
Classifies fraud probabilities into actionable decisions and risk tiers
based on model_config.json thresholds.
"""
from typing import Dict, Any, List, Union, Tuple
import numpy as np
from ..config import settings

class DecisionEngine:
    """Evaluates fraud probabilities against configured risk thresholds."""
    def __init__(
        self,
        fraud_threshold: float = settings.fraud_threshold,
        real_threshold: float = settings.real_threshold,
        uncertainty_threshold: float = settings.uncertainty_threshold,
        alpha: float = settings.alpha
    ):
        self.fraud_threshold = fraud_threshold
        self.real_threshold = real_threshold
        self.uncertainty_threshold = uncertainty_threshold
        self.alpha = alpha

        # Validate threshold consistency
        if not (0.0 <= self.real_threshold <= self.uncertainty_threshold <= self.fraud_threshold <= 1.0):
            raise ValueError(
                f"Invalid threshold ordering: real_threshold ({self.real_threshold}) <= "
                f"uncertainty_threshold ({self.uncertainty_threshold}) <= "
                f"fraud_threshold ({self.fraud_threshold}) must hold."
            )

    def classify_score(self, score: float) -> Tuple[str, str]:
        """
        Classifies a single probability score.
        Returns:
            (decision, risk_tier)
            decision: 'REAL', 'UNCERTAIN', or 'FRAUD'
            risk_tier: 'very_low', 'low', 'medium', 'high', or 'very_high'
        """
        # 1. Decision logic strictly matching dataset convention
        if score >= self.fraud_threshold:
            decision = "FRAUD"
        elif score <= self.real_threshold:
            decision = "REAL"
        else:
            decision = "UNCERTAIN"

        # 2. Risk Tier segmentation
        if score <= 0.20:
            risk_tier = "very_low"
        elif score <= 0.40:
            risk_tier = "low"
        elif score <= 0.60:
            risk_tier = "medium"
        elif score <= 0.80:
            risk_tier = "high"
        else:
            risk_tier = "very_high"

        return decision, risk_tier

    def classify_batch(self, scores: np.ndarray) -> Tuple[List[str], List[str]]:
        """Classifies an array of scores vectorized."""
        decisions = []
        risk_tiers = []
        for s in scores:
            d, r = self.classify_score(float(s))
            decisions.append(d)
            risk_tiers.append(r)
        return decisions, risk_tiers

    def get_decision_metadata(self) -> Dict[str, Any]:
        """Returns the active decision threshold configuration."""
        return {
            "fraud_threshold": self.fraud_threshold,
            "real_threshold": self.real_threshold,
            "uncertainty_threshold": self.uncertainty_threshold,
            "alpha": self.alpha,
            "decision_bands": {
                "REAL": f"score <= {self.real_threshold}",
                "UNCERTAIN": f"{self.real_threshold} < score < {self.fraud_threshold}",
                "FRAUD": f"score >= {self.fraud_threshold}"
            },
            "risk_tier_bands": {
                "very_low": "[0.00, 0.20]",
                "low": "(0.20, 0.40]",
                "medium": "(0.40, 0.60]",
                "high": "(0.60, 0.80]",
                "very_high": "(0.80, 1.00]"
            }
        }
