"""
Inference Service
Coordinates feature preprocessing, model scoring, risk classification,
and structured transaction audit logging.
"""
import time
from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np

from ..preprocessing.preprocessor import TransactionPreprocessor, FeatureValidationError
from ..preprocessing.encoders import EncoderManager, UnknownCategoryError, UnknownCountryError
from ..models.registry import ModelRegistry
from ..decision.risk_engine import DecisionEngine
from ..schemas.response import PredictionResponse, BatchPredictionResponse
from ..audit.logger import audit_logger

class InferenceService:
    """High-level service powering API endpoints and offline inference."""
    def __init__(
        self,
        registry: Optional[ModelRegistry] = None,
        preprocessor: Optional[TransactionPreprocessor] = None,
        decision_engine: Optional[DecisionEngine] = None
    ):
        self.registry = registry or ModelRegistry()
        self.preprocessor = preprocessor or TransactionPreprocessor()
        self.decision_engine = decision_engine or DecisionEngine()

    def predict_single(
        self,
        record: Dict[str, Any],
        model_name: Optional[str] = None
    ) -> PredictionResponse:
        """Executes full single-transaction inference pipeline."""
        start_time = time.perf_counter()
        
        # 1. Preprocess & validate
        feature_df, metadata = self.preprocessor.preprocess_single(record)
        
        # 2. Model retrieval & inference
        model = self.registry.get_model(model_name)
        scores = model.predict_scores(feature_df)
        score = float(scores[0])
        
        # 3. Decision classification
        decision, risk_tier = self.decision_engine.classify_score(score)
        
        latency_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
        txn_id = metadata.get("txn_id")

        # 4. Structured audit logging
        extra_log = {
            "txn_id": txn_id,
            "model_id": model.model_id,
            "score": round(score, 6),
            "decision": decision,
            "risk_tier": risk_tier,
            "latency_ms": latency_ms,
            "extra_meta": {k: v for k, v in metadata.items() if k != "txn_id"}
        }
        logger_adapter = logging_adapter = audit_logger
        logger_adapter.info(
            f"Transaction scored: txn_id={txn_id} score={score:.4f} decision={decision} tier={risk_tier}",
            extra=extra_log
        )

        return PredictionResponse(
            txn_id=str(txn_id) if txn_id is not None else None,
            fraud_probability=score,
            score_semantics=model.score_semantics,
            is_calibrated=model.is_calibrated,
            decision=decision,
            risk_tier=risk_tier,
            model_id=model.model_id,
            thresholds_applied=self.decision_engine.get_decision_metadata(),
            latency_ms=latency_ms
        )

    def predict_batch(
        self,
        records: List[Dict[str, Any]],
        model_name: Optional[str] = None
    ) -> BatchPredictionResponse:
        """Executes vectorized batch inference across multiple transactions."""
        start_time = time.perf_counter()
        
        if not records:
            raise FeatureValidationError("Batch input must contain at least one record.")

        raw_df = pd.DataFrame(records)
        feature_df, metadata_df = self.preprocessor.preprocess_batch(raw_df)
        
        model = self.registry.get_model(model_name)
        scores = model.predict_scores(feature_df)
        
        decisions, risk_tiers = self.decision_engine.classify_batch(scores)
        
        total_latency_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
        per_item_latency = round(total_latency_ms / len(records), 4)
        threshold_meta = self.decision_engine.get_decision_metadata()

        predictions = []
        decision_summary = {"REAL": 0, "UNCERTAIN": 0, "FRAUD": 0}
        tier_summary = {"very_low": 0, "low": 0, "medium": 0, "high": 0, "very_high": 0}

        for idx, (score, decision, tier) in enumerate(zip(scores, decisions, risk_tiers)):
            decision_summary[decision] = decision_summary.get(decision, 0) + 1
            tier_summary[tier] = tier_summary.get(tier, 0) + 1
            
            txn_id = None
            if "txn_id" in metadata_df.columns:
                val = metadata_df.iloc[idx]["txn_id"]
                if pd.notna(val):
                    txn_id = str(val)

            predictions.append(
                PredictionResponse(
                    txn_id=txn_id,
                    fraud_probability=float(score),
                    score_semantics=model.score_semantics,
                    is_calibrated=model.is_calibrated,
                    decision=decision,
                    risk_tier=tier,
                    model_id=model.model_id,
                    thresholds_applied=threshold_meta,
                    latency_ms=per_item_latency
                )
            )

        audit_logger.info(
            f"Batch processed: count={len(records)} model={model.model_id} latency={total_latency_ms}ms "
            f"summary={decision_summary}"
        )

        return BatchPredictionResponse(
            total_processed=len(predictions),
            model_id=model.model_id,
            predictions=predictions,
            decision_summary=decision_summary,
            risk_tier_summary=tier_summary,
            total_latency_ms=total_latency_ms
        )
