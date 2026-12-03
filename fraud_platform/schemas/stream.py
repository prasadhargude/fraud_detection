"""
Pydantic Request and Response Schemas for Phase 2 Streaming and Monitoring
"""
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

class StartReplayRequest(BaseModel):
    """Payload to configure and initiate a replay session."""
    rate: Optional[float] = Field(default=10.0, ge=0.1, le=100.0, description="Replay rate in transactions per second.")
    max_events: Optional[int] = Field(default=None, ge=1, description="Optional cap on the number of transactions to stream.")
    model_name: Optional[str] = Field(default=None, description="Optional model identifier override.")
    continuous: bool = Field(default=False, description="Whether to loop continuously through dataset.")
    dataset_path: Optional[str] = Field(default=None, description="Optional alternative CSV dataset path.")

class SpeedUpdateRequest(BaseModel):
    """Payload to dynamically adjust the streaming rate."""
    rate: float = Field(..., ge=0.1, le=100.0, description="New replay rate in transactions per second.")

class LimitUpdateRequest(BaseModel):
    """Payload to dynamically adjust or remove the event limit."""
    limit: Optional[int] = Field(default=None, ge=1, description="New maximum event count, or None for unlimited.")

class ReplayStatusResponse(BaseModel):
    """Current lifecycle and progress status of the transaction simulator."""
    status: str
    session_id: Optional[str]
    dataset: Optional[str]
    rate_events_per_sec: float
    processed_count: int
    total_rows: int
    model_id: str
    continuous: bool
    connected_ws_clients: int

class ReviewTransitionRequest(BaseModel):
    """Payload to transition an alert/case status in the investigation state machine."""
    status: str = Field(..., description="Target status: 'PENDING_REVIEW', 'INVESTIGATING', 'CONFIRMED_FRAUD', 'CLEARED'")
    actor: str = Field(default="investigator", description="Username or system actor executing the review.")
    notes: Optional[str] = Field(default=None, description="Investigator notes explaining decision.")

class TransactionEventItem(BaseModel):
    event_id: str
    session_id: str
    sequence: int
    source_txn_id: str
    account_id: Optional[str]
    merchant_id: Optional[str]
    amount: float
    hour: int
    country: str
    category: str
    decision: str
    risk_tier: str
    score: float
    latency_ms: float
    simulation_timestamp: str
    ingestion_timestamp: str

class PaginatedEventsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    events: List[Dict[str, Any]]

class PaginatedAlertsResponse(BaseModel):
    total: int
    limit: int
    offset: int
    alerts: List[Dict[str, Any]]
