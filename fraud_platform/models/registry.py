"""
Model Registry
Discovers, instantiates, and manages all available model artifacts.
"""
from typing import Dict, Any, List, Optional
from pathlib import Path
import threading

from .base import BaseInferenceModel
from .calibrated import CalibratedModelWrapper
from .xgboost_booster import XGBoostBoosterWrapper
from ..config import settings
from ..audit.logger import audit_logger

_REGISTRY_LOCK = threading.RLock()
_SHARED_DEFAULT_MODELS: Optional[Dict[str, BaseInferenceModel]] = None
_SHARED_LOAD_ERRORS: Optional[Dict[str, str]] = None

class ModelRegistry:
    """Central registry for discovering, inspecting, and serving models."""
    def __init__(self, models_dir: Path = settings.models_dir):
        self.models_dir = models_dir
        self.models: Dict[str, BaseInferenceModel] = {}
        self.load_errors: Dict[str, str] = {}
        self.default_model_name: str = settings.default_model_name
        self._initialize_registry()

    def _initialize_registry(self):
        """Loads all available candidate artifacts from the workspace (thread-safe & cached)."""
        global _SHARED_DEFAULT_MODELS, _SHARED_LOAD_ERRORS
        with _REGISTRY_LOCK:
            if self.models_dir == settings.models_dir and _SHARED_DEFAULT_MODELS is not None:
                self.models = dict(_SHARED_DEFAULT_MODELS)
                self.load_errors = dict(_SHARED_LOAD_ERRORS or {})
                if self.default_model_name not in self.models and self.models:
                    self.default_model_name = list(self.models.keys())[0]
                return

            # 1. Calibrated Model
            cal_path = settings.calibrated_model_path
            if cal_path.exists():
                try:
                    self.models["calibrated_model"] = CalibratedModelWrapper(cal_path)
                except Exception as e:
                    err = f"Failed to load calibrated_model from {cal_path}: {e}"
                    self.load_errors["calibrated_model"] = err
                    audit_logger.error(err)
            else:
                self.load_errors["calibrated_model"] = f"File not found: {cal_path}"

            # 2. Main XGBoost Model JSON
            main_path = settings.xgboost_main_path
            if main_path.exists():
                try:
                    self.models["xgboost_main"] = XGBoostBoosterWrapper(
                        model_id="xgboost_main",
                        artifact_path=main_path,
                        intended_role="Fine-tuned standalone booster for low-latency raw scoring."
                    )
                except Exception as e:
                    err = f"Failed to load xgboost_main from {main_path}: {e}"
                    self.load_errors["xgboost_main"] = err
                    audit_logger.error(err)
            else:
                self.load_errors["xgboost_main"] = f"File not found: {main_path}"

            # 3. Base XGBoost Model JSON
            base_path = settings.xgboost_base_path
            if base_path.exists():
                try:
                    self.models["xgboost_base"] = XGBoostBoosterWrapper(
                        model_id="xgboost_base",
                        artifact_path=base_path,
                        intended_role="Uncalibrated baseline booster prior to tuning or isotonic regression."
                    )
                except Exception as e:
                    err = f"Failed to load xgboost_base from {base_path}: {e}"
                    self.load_errors["xgboost_base"] = err
                    audit_logger.error(err)
            else:
                self.load_errors["xgboost_base"] = f"File not found: {base_path}"

            if self.models_dir == settings.models_dir and "calibrated_model" in self.models:
                _SHARED_DEFAULT_MODELS = dict(self.models)
                _SHARED_LOAD_ERRORS = dict(self.load_errors)

        # Ensure default model is valid
        if self.default_model_name not in self.models:
            if self.models:
                fallback = list(self.models.keys())[0]
                audit_logger.warning(
                    f"Default model '{self.default_model_name}' not available. Falling back to '{fallback}'."
                )
                self.default_model_name = fallback
            else:
                audit_logger.critical("No models were successfully loaded into ModelRegistry!")

    def get_model(self, model_name: Optional[str] = None) -> BaseInferenceModel:
        """Retrieves the requested model, or the default configured model."""
        target_name = model_name or self.default_model_name
        if target_name not in self.models:
            available = list(self.models.keys())
            raise KeyError(
                f"Model '{target_name}' not available in registry. Available models: {available}. "
                f"Load errors: {self.load_errors}"
            )
        return self.models[target_name]

    def list_models(self) -> List[Dict[str, Any]]:
        """Returns structured metadata for all registered models."""
        return [model.get_metadata() for model in self.models.values()]

    def get_registry_info(self) -> Dict[str, Any]:
        """Provides full registry status and configuration."""
        return {
            "default_model": self.default_model_name,
            "available_models": list(self.models.keys()),
            "models_metadata": self.list_models(),
            "load_errors": self.load_errors
        }
