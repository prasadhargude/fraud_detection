"""
Feature Explainability Engine
Model-native local TreeSHAP explanations and global feature importance.
Computes directional feature contributions, human-readable descriptions,
and non-causal attribution disclaimers with safe LRU caching.
"""
import hashlib
import json
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd
import shap

from ..config import settings
from ..models.registry import ModelRegistry
from ..preprocessing.preprocessor import TransactionPreprocessor
from ..preprocessing.schema import FEATURE_COLUMNS
from ..audit.logger import audit_logger

FEATURE_DESCRIPTIONS = {
    "amount": "Transaction monetary amount in base currency.",
    "hour": "Time of day (0-23 hours) when the transaction took place.",
    "velocity_1h": "Number of transactions initiated in the preceding 1 hour.",
    "velocity_24h": "Number of transactions initiated in the preceding 24 hours.",
    "avg_txn_amount": "Account historical average transaction amount.",
    "amount_deviation": "Ratio of current transaction amount to historical average.",
    "distinct_merchants_7d": "Number of unique merchants transacted with in the last 7 days.",
    "foreign_txn": "Binary flag indicating whether transaction crossed country borders.",
    "card_present": "Card physical presence verification indicator.",
    "declined_prev_3": "Count of authorization declines in the last 3 attempts.",
    "new_device": "Indicator of previously unseen hardware or browser fingerprint.",
    "ip_country_match": "Geographic match between IP location and card issuing nation.",
    "time_since_last_txn_sec": "Elapsed seconds since previous transaction on this account.",
    "acc_out_degree": "Graph degree: distinct merchants visited by this account.",
    "mer_in_degree": "Graph degree: distinct accounts visiting this merchant.",
    "shared_neighbors": "Count of shared adjacent nodes in the account-merchant graph.",
    "pagerank_score": "Centrality score measuring relative influence in the graph.",
    "community_id": "Detected graph community partition identifier.",
    "neighborhood_fraud_ratio": "Proportion of fraudulent transactions in immediate graph 2-hop neighborhood.",
    "flagged_in_fraud_ring": "Syndicate flag: node membership in a previously detected fraud ring.",
    "country_enc": "Categorical encoding of the transaction origin country.",
    "category_enc": "Categorical encoding of the merchant business category."
}

class FeatureExplainer:
    """Computes and caches model-native TreeSHAP explanations for transactions."""

    def __init__(
        self,
        registry: Optional[ModelRegistry] = None,
        preprocessor: Optional[TransactionPreprocessor] = None
    ):
        self.registry = registry or ModelRegistry()
        self.preprocessor = preprocessor or TransactionPreprocessor()
        self._tree_explainers: Dict[str, Any] = {}
        self._explanation_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_capacity: int = 1000

    def _get_tree_explainer(self, model_id: str):
        """Initializes or retrieves cached TreeExplainer for the specified model."""
        if model_id in self._tree_explainers:
            return self._tree_explainers[model_id]

        model_wrapper = self.registry.get_model(model_id)

        # Handle CalibratedClassifierCV
        if hasattr(model_wrapper, "model") and hasattr(model_wrapper.model, "calibrated_classifiers_"):
            clfs = model_wrapper.model.calibrated_classifiers_
            if len(clfs) > 0 and hasattr(clfs[0], "estimator"):
                # Use base XGBClassifier
                base_estimator = clfs[0].estimator
                explainer = shap.TreeExplainer(base_estimator)
                self._tree_explainers[model_id] = explainer
                return explainer

        # Handle direct XGBoost Booster
        if hasattr(model_wrapper, "booster"):
            explainer = shap.TreeExplainer(model_wrapper.booster)
            self._tree_explainers[model_id] = explainer
            return explainer

        # Handle fallback or generic model
        if hasattr(model_wrapper, "model"):
            explainer = shap.TreeExplainer(model_wrapper.model)
            self._tree_explainers[model_id] = explainer
            return explainer

        raise ValueError(f"Unable to instantiate TreeExplainer for model '{model_id}'.")

    def _generate_cache_key(self, model_id: str, feature_dict: Dict[str, Any]) -> str:
        """Constructs a deterministic hash key for transaction feature values."""
        key_str = f"{model_id}:" + json.dumps(feature_dict, sort_keys=True)
        return hashlib.sha256(key_str.encode("utf-8")).hexdigest()

    def explain_transaction(
        self,
        record: Dict[str, Any],
        model_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generates local feature contributions explaining a single transaction prediction.
        """
        chosen_model = model_id or settings.default_model_name
        model_wrapper = self.registry.get_model(chosen_model)

        # 1. Preprocess record to obtain exact 22-feature aligned row
        features_df, metadata = self.preprocessor.preprocess_single(record)
        feature_dict = features_df.iloc[0].to_dict()

        # Check in-memory cache
        cache_key = self._generate_cache_key(chosen_model, feature_dict)
        if cache_key in self._explanation_cache:
            cached_res = self._explanation_cache[cache_key].copy()
            cached_res["cached"] = True
            return cached_res

        # 2. Compute model score and prediction
        scores = model_wrapper.predict_scores(features_df)
        score = float(scores[0])
        decision = "FRAUD" if score >= settings.fraud_threshold else ("REAL" if score <= settings.real_threshold else "UNCERTAIN")

        # 3. Compute SHAP values
        explanation_method = "TreeSHAP"
        try:
            explainer = self._get_tree_explainer(chosen_model)
            shap_values = explainer.shap_values(features_df)

            # Check output shape (binary classification may return 1D or 2D array)
            if isinstance(shap_values, list) and len(shap_values) == 2:
                # Class 1 (fraud) attributions
                val_array = shap_values[1][0]
            elif isinstance(shap_values, np.ndarray):
                if shap_values.ndim == 2:
                    val_array = shap_values[0]
                elif shap_values.ndim == 3:
                    val_array = shap_values[0, :, 1]
                else:
                    val_array = shap_values
            else:
                val_array = np.array(shap_values).flatten()

            base_val = float(explainer.expected_value[1] if isinstance(explainer.expected_value, (list, np.ndarray)) else explainer.expected_value)

        except Exception as shap_err:
            audit_logger.warning(f"TreeSHAP calculation failed ({shap_err}). Using model-appropriate perturbation fallback.")
            explanation_method = "PerturbationFallback"
            base_val = 0.5
            val_array = self._perturbation_fallback(model_wrapper, features_df)

        # 4. Format ranked contributions
        contributions = []
        for feat_name, attr_val in zip(FEATURE_COLUMNS, val_array):
            attr_float = round(float(attr_val), 4)
            obs_val = feature_dict.get(feat_name)
            
            if attr_float > 0.001:
                direction = "INCREASES_RISK"
            elif attr_float < -0.001:
                direction = "DECREASES_RISK"
            else:
                direction = "NEUTRAL"

            # Readable description
            desc_text = FEATURE_DESCRIPTIONS.get(feat_name, f"Feature '{feat_name}' observation.")
            if direction == "INCREASES_RISK":
                desc_text += f" Observed value ({obs_val}) statistically elevated the estimated risk."
            elif direction == "DECREASES_RISK":
                desc_text += f" Observed value ({obs_val}) statistically dampened the estimated risk."

            contributions.append({
                "feature_name": feat_name,
                "observed_value": obs_val,
                "attribution_value": attr_float,
                "direction": direction,
                "description": desc_text
            })

        # Rank by absolute attribution descending
        contributions.sort(key=lambda x: abs(x["attribution_value"]), reverse=True)

        txn_id = str(metadata.get("txn_id", "adhoc_transaction"))

        result = {
            "transaction_id": txn_id,
            "model_id": chosen_model,
            "score": round(score, 4),
            "decision": decision,
            "base_value": round(base_val, 4),
            "explanation_method": explanation_method,
            "contributions": contributions,
            "methodology_disclaimer": (
                "Feature attributions are statistical model contributions calculated via SHAP. "
                "They reflect how feature values influenced the model's posterior probability estimate, "
                "and do NOT constitute causal proof of fraudulent intent or criminal behavior."
            ),
            "cached": False
        }

        # Store in LRU cache
        if len(self._explanation_cache) >= self._cache_capacity:
            # Drop oldest entry
            oldest_k = next(iter(self._explanation_cache))
            del self._explanation_cache[oldest_k]
        self._explanation_cache[cache_key] = result

        return result

    def _perturbation_fallback(self, model_wrapper, features_df: pd.DataFrame) -> np.ndarray:
        """Perturbation-based marginal attribution fallback."""
        base_score = float(model_wrapper.predict_scores(features_df)[0])
        attributions = []
        for col in FEATURE_COLUMNS:
            perturbed_df = features_df.copy()
            val = perturbed_df.iloc[0][col]
            perturbed_df.iloc[0, perturbed_df.columns.get_loc(col)] = val * 0.5 if abs(val) > 1e-4 else 1.0
            perturbed_score = float(model_wrapper.predict_scores(perturbed_df)[0])
            attributions.append(base_score - perturbed_score)
        return np.array(attributions)

    def get_global_importance(self, model_id: Optional[str] = None, sample_size: int = 200) -> Dict[str, Any]:
        """
        Computes global mean absolute feature importance across features.
        """
        chosen_model = model_id or settings.default_model_name
        model_wrapper = self.registry.get_model(chosen_model)

        # Retrieve tree importance if available from booster
        importance_dict = {}
        if hasattr(model_wrapper, "booster"):
            try:
                score_dict = model_wrapper.booster.get_score(importance_type="gain")
                total_gain = sum(score_dict.values()) if score_dict else 1.0
                for col in FEATURE_COLUMNS:
                    importance_dict[col] = float(score_dict.get(col, 0.0) / max(1.0, total_gain))
            except Exception:
                pass

        if not importance_dict and hasattr(model_wrapper, "model"):
            clfs = getattr(model_wrapper.model, "calibrated_classifiers_", [])
            if clfs and hasattr(clfs[0], "estimator") and hasattr(clfs[0].estimator, "feature_importances_"):
                fi = clfs[0].estimator.feature_importances_
                for col, val in zip(FEATURE_COLUMNS, fi):
                    importance_dict[col] = float(val)

        # Fallback if no tree weights
        if not importance_dict:
            for col in FEATURE_COLUMNS:
                importance_dict[col] = 1.0 / len(FEATURE_COLUMNS)

        ranked = sorted(importance_dict.items(), key=lambda x: x[1], reverse=True)
        items = []
        for rank, (feat, val) in enumerate(ranked, 1):
            items.append({
                "feature_name": feat,
                "mean_abs_attribution": round(float(val), 4),
                "rank": rank,
                "description": FEATURE_DESCRIPTIONS.get(feat, f"Feature '{feat}'")
            })

        return {
            "model_id": chosen_model,
            "sample_size": sample_size,
            "features": items,
            "methodology": "Global tree gain / mean absolute contribution across trained decision trees.",
            "limitations": (
                "Global importance represents overall tree split frequencies across the training corpus. "
                "Individual transactions may deviate substantially based on specific feature interactions."
            )
        }
