"""
Feature Schema Definitions and Column Categorization
Source of truth: feature_columns.json
"""
import json
from pathlib import Path
from typing import List, Set
from ..config import settings

def load_feature_columns(path: Path = settings.feature_columns_path) -> List[str]:
    """Loads authoritative feature order from feature_columns.json."""
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            features = json.load(f)
            if isinstance(features, list) and len(features) > 0:
                return features
    # Fallback to locked 22 features if file unreadable
    return [
        "amount", "hour", "velocity_1h", "velocity_24h", "avg_txn_amount",
        "amount_deviation", "distinct_merchants_7d", "foreign_txn", "card_present",
        "declined_prev_3", "new_device", "ip_country_match", "time_since_last_txn_sec",
        "acc_out_degree", "mer_in_degree", "shared_neighbors", "pagerank_score",
        "community_id", "neighborhood_fraud_ratio", "flagged_in_fraud_ring",
        "country_enc", "category_enc"
    ]

# Authoritative feature list and count
FEATURE_COLUMNS: List[str] = load_feature_columns()
EXPECTED_FEATURE_COUNT: int = len(FEATURE_COLUMNS)

# Identifier and Metadata columns (strictly excluded from model features)
METADATA_COLUMNS: Set[str] = {"txn_id", "account_id", "merchant_id", "timestamp"}

# Historical / Evaluation columns (strictly excluded from inference)
EVALUATION_COLUMNS: Set[str] = {"label", "fraud_score", "risk_tier", "predicted_label"}

# Raw categorical columns that correspond to encoded features
RAW_CATEGORICAL_MAP = {
    "country": "country_enc",
    "category": "category_enc"
}

# Graph-derived features requiring provenance documentation
GRAPH_FEATURES: List[str] = [
    "acc_out_degree", "mer_in_degree", "shared_neighbors",
    "pagerank_score", "community_id", "neighborhood_fraud_ratio",
    "flagged_in_fraud_ring"
]
