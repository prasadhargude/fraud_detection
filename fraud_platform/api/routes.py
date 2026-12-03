"""
FastAPI Routes for Phase 1 Fraud Analytics Engine
"""
from fastapi import APIRouter, HTTPException, Depends, status
from typing import Dict, Any

from ..config import settings
from .security import require_role, Principal
from ..schemas.transaction import SingleTransactionRequest, BatchTransactionRequest
from ..schemas.response import (
    HealthResponse,
    ModelInfoResponse,
    PredictionResponse,
    BatchPredictionResponse
)
from ..preprocessing.preprocessor import FeatureValidationError
from ..preprocessing.encoders import UnknownCategoryError, UnknownCountryError
from .service import InferenceService

router = APIRouter()

# Dependency provider (eagerly initialized on main thread to prevent concurrent C++ pickle races)
_inference_service = InferenceService()

def get_service() -> InferenceService:
    return _inference_service

@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check and platform status",
    status_code=status.HTTP_200_OK
)
def health(service: InferenceService = Depends(get_service)):
    """Pings system operational status and reports active model."""
    active_model = service.registry.default_model_name
    return HealthResponse(
        status="ok",
        version=settings.app_version,
        active_model=active_model,
        models_available=list(service.registry.models.keys())
    )

@router.get(
    "/model-info",
    response_model=ModelInfoResponse,
    summary="Inspect active model, feature schemas, and decision thresholds",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_role("viewer"))]
)
def model_info(service: InferenceService = Depends(get_service)):
    """Returns authoritative feature list, active model details, and threshold configurations."""
    active = service.registry.get_model()
    return ModelInfoResponse(
        active_model=active.model_id,
        is_calibrated=active.is_calibrated,
        score_semantics=active.score_semantics,
        feature_count=len(service.preprocessor.feature_columns),
        features=service.preprocessor.feature_columns,
        threshold_config=service.decision_engine.get_decision_metadata(),
        available_models=list(service.registry.models.keys()),
        models_metadata=service.registry.list_models(),
        allowed_categories=service.preprocessor.encoders.allowed_categories,
        allowed_countries=service.preprocessor.encoders.allowed_countries
    )

@router.post(
    "/predict",
    response_model=PredictionResponse,
    summary="Score a single transaction",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_role("viewer"))]
)
def predict(request: SingleTransactionRequest, service: InferenceService = Depends(get_service)):
    """
    Evaluates a single transaction against the authoritative feature schema.
    Returns fraud probability/score, risk tier, decision label, and metadata.
    """
    try:
        return service.predict_single(request.transaction, model_name=request.model_name)
    except (FeatureValidationError, UnknownCategoryError, UnknownCountryError) as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except KeyError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal error occurred during transaction inference."
        )

@router.post(
    "/predict/batch",
    response_model=BatchPredictionResponse,
    summary="Score a batch of transactions",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_role("analyst"))]
)
def predict_batch(request: BatchTransactionRequest, service: InferenceService = Depends(get_service)):
    """
    Vectorized batch inference endpoint.
    Accepts a list of transaction records and returns individual predictions with aggregate summaries.
    """
    try:
        return service.predict_batch(request.transactions, model_name=request.model_name)
    except (FeatureValidationError, UnknownCategoryError, UnknownCountryError) as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except KeyError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal error occurred during batch inference."
        )
