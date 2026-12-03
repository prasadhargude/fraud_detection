"""
Tests for Model Registry and Base Models
"""
import pytest
from pathlib import Path
from fraud_platform.models.registry import ModelRegistry
from fraud_platform.models.base import BaseInferenceModel
import pandas as pd
import numpy as np

@pytest.fixture
def registry():
    return ModelRegistry()

def test_registry_initialization(registry):
    assert "calibrated_model" in registry.models
    assert "xgboost_main" in registry.models
    assert "xgboost_base" in registry.models
    assert registry.default_model_name == "calibrated_model"

def test_model_metadata(registry):
    models_meta = registry.list_models()
    assert len(models_meta) == 3
    cal_meta = [m for m in models_meta if m["model_id"] == "calibrated_model"][0]
    assert cal_meta["is_calibrated"] is True
    assert cal_meta["score_semantics"] == "calibrated_probability"
    
    xgb_meta = [m for m in models_meta if m["model_id"] == "xgboost_main"][0]
    assert xgb_meta["is_calibrated"] is False
    assert xgb_meta["score_semantics"] == "raw_logistic_probability"

def test_get_model_override(registry):
    model = registry.get_model("xgboost_main")
    assert model.model_id == "xgboost_main"
    
    default_model = registry.get_model()
    assert default_model.model_id == "calibrated_model"

def test_get_nonexistent_model(registry):
    with pytest.raises(KeyError) as exc:
        registry.get_model("nonexistent_random_model")
    assert "nonexistent_random_model" in str(exc.value)

def test_scores_bounded_in_unit_interval(registry):
    model = registry.get_model("calibrated_model")
    # Test validator
    valid = np.array([0.0, 0.5, 1.0])
    assert np.all(model.validate_scores(valid) == valid)
    
    # Test non-finite rejection
    with pytest.raises(ValueError):
        model.validate_scores(np.array([0.5, np.nan]))
    with pytest.raises(ValueError):
        model.validate_scores(np.array([0.5, np.inf]))
