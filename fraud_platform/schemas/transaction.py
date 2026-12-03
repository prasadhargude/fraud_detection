"""
Pydantic Transaction Request Schemas
Enforces structure while permitting flexible raw or encoded formats.
"""
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

class SingleTransactionRequest(BaseModel):
    """Payload for scoring a single transaction."""
    transaction: Dict[str, Any] = Field(
        ...,
        description="Dictionary of transaction features (either raw category/country or encoded, plus 20 numeric fields)."
    )
    model_name: Optional[str] = Field(
        default=None,
        description="Optional model identifier override ('calibrated_model', 'xgboost_main', 'xgboost_base')."
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "model_name": "calibrated_model",
                "transaction": {
                    "txn_id": "TXN_1001",
                    "account_id": "ACC_442",
                    "merchant_id": "MER_991",
                    "country": "US",
                    "category": "electronics",
                    "amount": 285.50,
                    "hour": 14,
                    "velocity_1h": 2.0,
                    "velocity_24h": 5.0,
                    "avg_txn_amount": 120.0,
                    "amount_deviation": 1.38,
                    "distinct_merchants_7d": 4.0,
                    "foreign_txn": 0.0,
                    "card_present": 1.0,
                    "declined_prev_3": 0.0,
                    "new_device": 0.0,
                    "ip_country_match": 1.0,
                    "time_since_last_txn_sec": 3600.0,
                    "acc_out_degree": 6.0,
                    "mer_in_degree": 22.0,
                    "shared_neighbors": 1.0,
                    "pagerank_score": 0.42,
                    "community_id": 9.0,
                    "neighborhood_fraud_ratio": 0.35,
                    "flagged_in_fraud_ring": 0.0
                }
            }
        }
    }

class BatchTransactionRequest(BaseModel):
    """Payload for scoring a batch of transactions."""
    transactions: List[Dict[str, Any]] = Field(
        ...,
        description="List of transaction dictionaries."
    )
    model_name: Optional[str] = Field(
        default=None,
        description="Optional model identifier override."
    )
