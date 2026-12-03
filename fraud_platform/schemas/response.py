"""
Pydantic Response Schemas for Fraud Detection API
Ensures standardized responses across all endpoints without exposing local secrets or paths.
"""
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

class HealthResponse(BaseModel):
    status: str = Field(..., description="API operational status")
    version: str = Field(..., description="Platform version")
    active_model: str = Field(..., description="Currently configured default model")
    models_available: List[str] = Field(..., description="List of loaded model IDs")

class ModelInfoResponse(BaseModel):
    active_model: str
    is_calibrated: bool
    score_semantics: str
    feature_count: int
    features: List[str]
    threshold_config: Dict[str, Any]
    available_models: List[str]
    models_metadata: List[Dict[str, Any]]
    allowed_categories: List[str]
    allowed_countries: List[str]

class PredictionResponse(BaseModel):
    txn_id: Optional[str] = Field(None, description="Transaction ID if supplied in input")
    fraud_probability: float = Field(..., ge=0.0, le=1.0, description="Fraud probability or score in [0.0, 1.0]")
    score_semantics: str = Field(..., description="Semantics of score: 'calibrated_probability' or 'raw_logistic_probability'")
    is_calibrated: bool = Field(..., description="True if score is calibrated via isotonic regression")
    decision: str = Field(..., description="Decision label: 'REAL', 'UNCERTAIN', or 'FRAUD'")
    risk_tier: str = Field(..., description="Granular risk band: 'very_low', 'low', 'medium', 'high', 'very_high'")
    model_id: str = Field(..., description="ID of the model that produced the inference")
    thresholds_applied: Dict[str, Any] = Field(..., description="Threshold configuration applied to decision")
    latency_ms: float = Field(..., description="Inference pipeline latency in milliseconds")

class BatchPredictionResponse(BaseModel):
    total_processed: int
    model_id: str
    predictions: List[PredictionResponse]
    decision_summary: Dict[str, int]
    risk_tier_summary: Dict[str, int]
    total_latency_ms: float
