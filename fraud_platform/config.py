"""
Fraud Platform Configuration
Defines file paths, threshold parameters, model selections, and logging configs.
"""
from pathlib import Path
from pydantic import BaseModel, Field
from typing import Dict, Any
import os
import json

# Project roots
BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_FRAUD_DIR = BASE_DIR / "models_fraud"

class PlatformSettings(BaseModel):
    # App info
    app_name: str = "Fraud Intelligence & Live Transaction Analytics Platform"
    app_version: str = "1.0.0"
    api_prefix: str = ""
    environment: str = os.getenv("FRAUD_ENV", "development")

    # Security & Operational Safety (Phase 6H) - environment-driven, no hardcoded secrets
    auth_required: bool = os.getenv("FRAUD_AUTH_REQUIRED", "false").lower() in ("1", "true", "yes")
    jwt_secret: str = os.getenv("FRAUD_JWT_SECRET", "")
    api_keys_raw: str = os.getenv("FRAUD_API_KEYS", "")
    cors_origins_raw: str = os.getenv(
        "FRAUD_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    )
    rate_limit_enabled: bool = os.getenv("FRAUD_RATE_LIMIT_ENABLED", "true").lower() in ("1", "true", "yes")
    rate_limit_default_rpm: int = int(os.getenv("FRAUD_RATE_LIMIT_RPM", "600"))
    rate_limit_heavy_rpm: int = int(os.getenv("FRAUD_RATE_LIMIT_HEAVY_RPM", "60"))

    def get_cors_origins(self) -> list:
        raw = os.getenv("FRAUD_CORS_ORIGINS", self.cors_origins_raw)
        origins = [o.strip() for o in raw.split(",") if o.strip() and o.strip() != "*"]
        return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]

    def get_api_keys(self) -> Dict[str, str]:
        """Parses FRAUD_API_KEYS env var formatted as 'key1:role1,key2:role2'."""
        raw = os.getenv("FRAUD_API_KEYS", self.api_keys_raw)
        mapping: Dict[str, str] = {}
        for entry in raw.split(","):
            entry = entry.strip()
            if not entry:
                continue
            if ":" in entry:
                key, role = entry.split(":", 1)
                mapping[key.strip()] = role.strip().lower()
            else:
                mapping[entry] = "analyst"
        return mapping
    
    # Artifact paths
    models_dir: Path = MODELS_FRAUD_DIR
    feature_columns_path: Path = MODELS_FRAUD_DIR / "feature_columns.json"
    model_config_path: Path = MODELS_FRAUD_DIR / "model_config.json"
    calibrated_model_path: Path = MODELS_FRAUD_DIR / "calibrated_model.pkl"
    xgboost_main_path: Path = MODELS_FRAUD_DIR / "xgboost_model.json"
    xgboost_base_path: Path = MODELS_FRAUD_DIR / "xgboost_base_model.json"
    category_encoder_path: Path = MODELS_FRAUD_DIR / "category_encoder.pkl"
    country_encoder_path: Path = MODELS_FRAUD_DIR / "country_encoder.pkl"
    test_dataset_path: Path = MODELS_FRAUD_DIR / "test_synthetic_transactions (1).csv"
    
    # Default active model identifier
    default_model_name: str = os.getenv("FRAUD_MODEL_NAME", "calibrated_model")
    
    # Fallback thresholds if model_config.json cannot be read
    fraud_threshold: float = 0.6
    real_threshold: float = 0.4
    uncertainty_threshold: float = 0.5
    alpha: float = 0.6
    # Database persistence (SQLite with migration path to PostgreSQL)
    database_url: str = os.getenv("FRAUD_DATABASE_URL", f"sqlite:///{BASE_DIR / 'fraud_platform.db'}")
    
    # Streaming & Replay defaults
    default_replay_rate: float = float(os.getenv("FRAUD_REPLAY_RATE", "10.0"))  # transactions per second
    max_replay_rate: float = 100.0
    ws_queue_size: int = int(os.getenv("FRAUD_WS_QUEUE_SIZE", "100"))
    metrics_window_size: int = 1000  # rolling window size for percentiles

    # Phase 3 Analytics & Batch settings
    data_dir: Path = Path(os.getenv("FRAUD_DATA_DIR", str(BASE_DIR / "data")))
    uploads_dir: Path = Path(os.getenv("FRAUD_DATA_DIR", str(BASE_DIR / "data"))) / "uploads"
    exports_dir: Path = Path(os.getenv("FRAUD_DATA_DIR", str(BASE_DIR / "data"))) / "exports"
    reports_dir: Path = Path(os.getenv("FRAUD_DATA_DIR", str(BASE_DIR / "data"))) / "reports"
    max_upload_size_bytes: int = 50 * 1024 * 1024  # 50 MB
    max_upload_rows: int = 250_000
    batch_scoring_chunk_size: int = 1000

    model_config = {"arbitrary_types_allowed": True}

    def load_model_config(self) -> Dict[str, Any]:
        """Loads and syncs threshold values from model_config.json if present."""
        if self.model_config_path.exists():
            with open(self.model_config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                self.fraud_threshold = float(cfg.get("fraud_threshold", self.fraud_threshold))
                self.real_threshold = float(cfg.get("real_threshold", self.real_threshold))
                self.uncertainty_threshold = float(cfg.get("uncertainty_threshold", self.uncertainty_threshold))
                self.alpha = float(cfg.get("alpha", self.alpha))
                return cfg
        return {
            "fraud_threshold": self.fraud_threshold,
            "real_threshold": self.real_threshold,
            "uncertainty_threshold": self.uncertainty_threshold,
            "alpha": self.alpha
        }

settings = PlatformSettings()
# Sync model config upon module load
settings.load_model_config()
