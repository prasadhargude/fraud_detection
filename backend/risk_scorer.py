class RiskScorer:
    def __init__(self, threshold: float = 0.0348):
        """
        threshold: The statistically validated operational threshold (0.0348)
        The lower bound (0.01) is a UI presentation layer construct and has no independent statistical validation.
        """
        self.threshold = threshold
        self.lower_bound = 0.01

    def score(self, probability: float) -> dict:
        """
        Maps a continuous fraud probability to discrete operational risk bands.
        """
        if probability < self.lower_bound:
            risk_band = "LOW"
            decision = "APPROVE"
        elif probability < self.threshold:
            risk_band = "MODERATE"
            decision = "REVIEW"
        else:
            risk_band = "HIGH"
            decision = "FLAG"
            
        return {
            "fraud_probability": probability,
            "threshold_used": self.threshold,
            "risk_band": risk_band,
            "decision": decision
        }

    def score_batch(self, probs_series) -> dict:
        import numpy as np
        import pandas as pd
        
        bands = np.where(probs_series < self.lower_bound, "LOW",
                np.where(probs_series < self.threshold, "MODERATE", "HIGH"))
                
        decisions = np.where(probs_series < self.lower_bound, "APPROVE",
                    np.where(probs_series < self.threshold, "REVIEW", "FLAG"))
                    
        return {
            "risk_band": pd.Series(bands, index=probs_series.index),
            "decision": pd.Series(decisions, index=probs_series.index)
        }
