"""
SQLAlchemy ORM Models for Fraud Intelligence Platform (Phase 2)
Models:
  - ReplaySession
  - TransactionEvent
  - FraudAlert
  - ReviewCase
  - ReviewHistory
"""
from datetime import datetime, timezone
import json
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    Index,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from .session import Base

def utc_now():
    return datetime.now(timezone.utc)

class ReplaySession(Base):
    """Represents a simulated transaction replay execution."""
    __tablename__ = "replay_sessions"

    session_id = Column(String(64), primary_key=True, index=True)
    dataset_name = Column(String(128), nullable=False)
    model_id = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, default="INITIALIZED", index=True)
    rate = Column(Float, nullable=False, default=10.0)
    total_rows = Column(Integer, nullable=False, default=0)
    processed_count = Column(Integer, nullable=False, default=0)
    current_sequence = Column(Integer, nullable=False, default=0)
    error_count = Column(Integer, nullable=False, default=0)
    start_time = Column(DateTime(timezone=True), nullable=True)
    end_time = Column(DateTime(timezone=True), nullable=True)
    error_details = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    events = relationship("TransactionEvent", back_populates="session", cascade="all, delete-orphan")
    alerts = relationship("FraudAlert", back_populates="session", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "session_id": self.session_id,
            "dataset_name": self.dataset_name,
            "model_id": self.model_id,
            "status": self.status,
            "rate": self.rate,
            "total_rows": self.total_rows,
            "processed_count": self.processed_count,
            "current_sequence": self.current_sequence,
            "error_count": self.error_count,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "error_details": self.error_details,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

class TransactionEvent(Base):
    """Represents a persisted streamed transaction and model prediction."""
    __tablename__ = "transaction_events"

    event_id = Column(String(64), primary_key=True, index=True)
    session_id = Column(String(64), ForeignKey("replay_sessions.session_id"), nullable=False, index=True)
    sequence = Column(Integer, nullable=False, index=True)
    source_txn_id = Column(String(64), nullable=False, index=True)
    account_id = Column(String(64), nullable=True, index=True)
    merchant_id = Column(String(64), nullable=True, index=True)
    amount = Column(Float, nullable=False)
    hour = Column(Integer, nullable=False)
    country = Column(String(16), nullable=False)
    category = Column(String(64), nullable=False)
    
    simulation_timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    ingestion_timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    prediction_timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    
    model_id = Column(String(64), nullable=False)
    score = Column(Float, nullable=False)
    score_semantics = Column(String(64), nullable=False)
    is_calibrated = Column(Boolean, nullable=False, default=True)
    decision = Column(String(16), nullable=False, index=True)      # REAL, UNCERTAIN, FRAUD
    risk_tier = Column(String(16), nullable=False, index=True)     # very_low, low, medium, high, very_high
    latency_ms = Column(Float, nullable=False, default=0.0)
    
    # Ground truth label: strictly isolated for simulation/evaluation analysis
    ground_truth_label = Column(Integer, nullable=True)
    raw_metadata = Column(Text, nullable=True)
    full_features_json = Column(Text, nullable=True)

    # Relationships
    session = relationship("ReplaySession", back_populates="events")
    alert = relationship("FraudAlert", back_populates="event", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_txn_event_session_seq", "session_id", "sequence"),
        Index("ix_txn_event_decision_score", "decision", "score"),
    )

    def to_dict(self):
        meta = json.loads(self.full_features_json) if self.full_features_json else (json.loads(self.raw_metadata) if self.raw_metadata else {})
        return {
            "event_id": self.event_id,
            "session_id": self.session_id,
            "sequence": self.sequence,
            "source_txn_id": self.source_txn_id,
            "account_id": self.account_id,
            "merchant_id": self.merchant_id,
            "amount": self.amount,
            "hour": self.hour,
            "country": self.country,
            "category": self.category,
            "simulation_timestamp": self.simulation_timestamp.isoformat() if self.simulation_timestamp else None,
            "ingestion_timestamp": self.ingestion_timestamp.isoformat() if self.ingestion_timestamp else None,
            "prediction_timestamp": self.prediction_timestamp.isoformat() if self.prediction_timestamp else None,
            "model_id": self.model_id,
            "score": self.score,
            "score_semantics": self.score_semantics,
            "is_calibrated": self.is_calibrated,
            "decision": self.decision,
            "risk_tier": self.risk_tier,
            "latency_ms": self.latency_ms,
            "ground_truth_label": self.ground_truth_label,
            "metadata": meta
        }

class FraudAlert(Base):
    """Represents a triggered fraud or uncertainty alert."""
    __tablename__ = "fraud_alerts"

    alert_id = Column(String(64), primary_key=True, index=True)
    event_id = Column(String(64), ForeignKey("transaction_events.event_id"), unique=True, nullable=False, index=True)
    session_id = Column(String(64), ForeignKey("replay_sessions.session_id"), nullable=False, index=True)
    severity = Column(String(16), nullable=False)                  # MEDIUM, HIGH, CRITICAL
    decision = Column(String(16), nullable=False)                  # UNCERTAIN, FRAUD
    risk_tier = Column(String(16), nullable=False)                 # medium, high, very_high
    score = Column(Float, nullable=False)
    reason_codes = Column(Text, nullable=False)                    # JSON list of trigger reasons
    status = Column(String(32), nullable=False, default="PENDING_REVIEW", index=True) # PENDING_REVIEW, INVESTIGATING, CONFIRMED_FRAUD, CLEARED
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    event = relationship("TransactionEvent", back_populates="alert")
    session = relationship("ReplaySession", back_populates="alerts")
    case = relationship("ReviewCase", back_populates="alert", uselist=False, cascade="all, delete-orphan")
    case_links = relationship("CaseAlertLink", back_populates="alert", cascade="all, delete-orphan")

    def to_dict(self):
        from sqlalchemy import inspect as sa_inspect
        reasons = json.loads(self.reason_codes) if self.reason_codes else []
        source_txn_id = None
        account_id = None
        merchant_id = None
        amount = None
        case_id = None
        case_reference = None
        try:
            state = sa_inspect(self)
            if state.session is not None or "event" not in state.unloaded:
                ev = self.event
                if ev:
                    source_txn_id = ev.source_txn_id
                    account_id = ev.account_id
                    merchant_id = ev.merchant_id
                    amount = ev.amount
            if state.session is not None or "case" not in state.unloaded:
                c = self.case
                if c:
                    case_id = c.case_id
                    case_reference = c.case_reference
            if not case_id and (state.session is not None or "case_links" not in state.unloaded):
                links = self.case_links
                if links:
                    case_id = links[0].case_id
        except Exception:
            pass
        return {
            "alert_id": self.alert_id,
            "event_id": self.event_id,
            "transaction_id": self.event_id,
            "source_txn_id": source_txn_id,
            "account_id": account_id,
            "merchant_id": merchant_id,
            "amount": amount,
            "case_id": case_id,
            "case_reference": case_reference,
            "session_id": self.session_id,
            "severity": self.severity,
            "decision": self.decision,
            "risk_tier": self.risk_tier,
            "score": self.score,
            "reason_codes": reasons,
            "status": self.status,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

class ReviewCase(Base):
    """Investigation case tracking multi-entity fraud investigations and investigator actions."""
    __tablename__ = "review_cases"

    case_id = Column(String(64), primary_key=True, index=True)
    case_reference = Column(String(64), unique=True, nullable=True, index=True)
    alert_id = Column(String(64), ForeignKey("fraud_alerts.alert_id"), unique=True, nullable=True, index=True)
    event_id = Column(String(64), nullable=True, index=True)
    title = Column(String(256), nullable=True)
    summary = Column(Text, nullable=True)
    status = Column(String(32), nullable=False, default="PENDING_REVIEW", index=True)
    priority = Column(String(16), nullable=False, default="MEDIUM", index=True)  # LOW, MEDIUM, HIGH, CRITICAL
    origin_type = Column(String(32), nullable=False, default="ALERT")          # ALERT, MULTI_ALERT, TRANSACTION, GRAPH_CLUSTER, MANUAL
    origin_ref = Column(String(128), nullable=True)
    assignee = Column(String(64), nullable=True)
    disposition = Column(String(64), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)
    closed_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    alert = relationship("FraudAlert", back_populates="case")
    history = relationship("ReviewHistory", back_populates="case", cascade="all, delete-orphan", order_by="ReviewHistory.timestamp.asc()")
    alert_links = relationship("CaseAlertLink", back_populates="case", cascade="all, delete-orphan")
    transaction_links = relationship("CaseTransactionLink", back_populates="case", cascade="all, delete-orphan")
    entity_links = relationship("CaseEntityLink", back_populates="case", cascade="all, delete-orphan")
    evidence_items = relationship("CaseEvidence", back_populates="case", cascade="all, delete-orphan", order_by="CaseEvidence.created_at.desc()")
    case_notes = relationship("CaseNote", back_populates="case", cascade="all, delete-orphan", order_by="CaseNote.created_at.desc()")

    def to_dict(self):
        return {
            "case_id": self.case_id,
            "case_reference": self.case_reference or f"CASE-{self.case_id.replace('CASE_', '')[:8].upper()}",
            "alert_id": self.alert_id,
            "event_id": self.event_id,
            "title": self.title or (f"Alert Investigation: {self.alert_id}" if self.alert_id else self.case_id),
            "summary": self.summary,
            "status": self.status,
            "priority": self.priority or "MEDIUM",
            "origin_type": self.origin_type or "ALERT",
            "origin_ref": self.origin_ref,
            "assignee": self.assignee,
            "disposition": self.disposition,
            "notes": self.notes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
        }

class ReviewHistory(Base):
    """Audit log of status transitions and investigation actions on review cases."""
    __tablename__ = "review_history"

    history_id = Column(Integer, primary_key=True, autoincrement=True)
    case_id = Column(String(64), ForeignKey("review_cases.case_id"), nullable=False, index=True)
    event_type = Column(String(32), nullable=False, default="STATUS_CHANGE")
    old_status = Column(String(32), nullable=False)
    new_status = Column(String(32), nullable=False)
    actor = Column(String(64), nullable=False, default="system")
    notes = Column(Text, nullable=True)
    metadata_json = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    case = relationship("ReviewCase", back_populates="history")

    def to_dict(self):
        return {
            "history_id": self.history_id,
            "case_id": self.case_id,
            "event_type": self.event_type or "STATUS_CHANGE",
            "old_status": self.old_status,
            "new_status": self.new_status,
            "actor": self.actor,
            "notes": self.notes,
            "metadata": json.loads(self.metadata_json) if self.metadata_json else None,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }

class CaseAlertLink(Base):
    """Many-to-many relational association between ReviewCase and FraudAlert."""
    __tablename__ = "case_alerts"

    case_id = Column(String(64), ForeignKey("review_cases.case_id"), primary_key=True)
    alert_id = Column(String(64), ForeignKey("fraud_alerts.alert_id"), primary_key=True, index=True)
    added_by = Column(String(64), nullable=False, default="system")
    added_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case = relationship("ReviewCase", back_populates="alert_links")
    alert = relationship("FraudAlert", back_populates="case_links")

class CaseTransactionLink(Base):
    """Relational association between ReviewCase and transaction records (stream/batch/csv)."""
    __tablename__ = "case_transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_id = Column(String(64), ForeignKey("review_cases.case_id"), nullable=False, index=True)
    transaction_id = Column(String(64), nullable=False, index=True)
    source_type = Column(String(32), nullable=False, default="stream")
    source_txn_id = Column(String(64), nullable=True, index=True)
    dataset_id = Column(String(64), nullable=True, index=True)
    added_by = Column(String(64), nullable=False, default="system")
    added_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case = relationship("ReviewCase", back_populates="transaction_links")

    __table_args__ = (
        UniqueConstraint("case_id", "transaction_id", name="uq_case_transaction"),
    )

    def to_dict(self):
        return {
            "case_id": self.case_id,
            "transaction_id": self.transaction_id,
            "source_type": self.source_type,
            "source_txn_id": self.source_txn_id,
            "dataset_id": self.dataset_id,
            "added_by": self.added_by,
            "added_at": self.added_at.isoformat() if self.added_at else None,
        }

class CaseEntityLink(Base):
    """Relational association between ReviewCase and accounts, merchants, or graph clusters."""
    __tablename__ = "case_entities"

    id = Column(Integer, primary_key=True, autoincrement=True)
    case_id = Column(String(64), ForeignKey("review_cases.case_id"), nullable=False, index=True)
    entity_type = Column(String(32), nullable=False, index=True)   # account, merchant, graph_cluster
    entity_id = Column(String(128), nullable=False, index=True)
    label = Column(String(256), nullable=True)
    metadata_json = Column(Text, nullable=True)
    added_by = Column(String(64), nullable=False, default="system")
    added_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case = relationship("ReviewCase", back_populates="entity_links")

    __table_args__ = (
        UniqueConstraint("case_id", "entity_type", "entity_id", name="uq_case_entity"),
    )

    def to_dict(self):
        return {
            "case_id": self.case_id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "label": self.label or self.entity_id,
            "metadata": json.loads(self.metadata_json) if self.metadata_json else {},
            "added_by": self.added_by,
            "added_at": self.added_at.isoformat() if self.added_at else None,
        }

class CaseEvidence(Base):
    """Explicit evidence attachment records for investigation cases."""
    __tablename__ = "case_evidence"

    evidence_id = Column(String(64), primary_key=True, index=True)
    case_id = Column(String(64), ForeignKey("review_cases.case_id"), nullable=False, index=True)
    evidence_type = Column(String(32), nullable=False)  # ALERT, TRANSACTION, ACCOUNT, MERCHANT, GRAPH_CLUSTER, REPORT
    reference_id = Column(String(128), nullable=False)
    title = Column(String(256), nullable=False)
    details_json = Column(Text, nullable=True)
    added_by = Column(String(64), nullable=False, default="analyst")
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case = relationship("ReviewCase", back_populates="evidence_items")

    def to_dict(self):
        return {
            "evidence_id": self.evidence_id,
            "case_id": self.case_id,
            "evidence_type": self.evidence_type,
            "reference_id": self.reference_id,
            "title": self.title,
            "details": json.loads(self.details_json) if self.details_json else {},
            "added_by": self.added_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

class CaseNote(Base):
    """Structured investigator notes persisted per case."""
    __tablename__ = "case_notes"

    note_id = Column(String(64), primary_key=True, index=True)
    case_id = Column(String(64), ForeignKey("review_cases.case_id"), nullable=False, index=True)
    author = Column(String(64), nullable=False, default="analyst")
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    case = relationship("ReviewCase", back_populates="case_notes")

    def to_dict(self):
        return {
            "note_id": self.note_id,
            "case_id": self.case_id,
            "author": self.author,
            "content": self.content,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

class GraphBuild(Base):
    """Persists graph construction lineage, scope, and structural metrics."""
    __tablename__ = "graph_builds"

    build_id = Column(String(64), primary_key=True, index=True)
    scope_type = Column(String(32), nullable=False, index=True)  # dataset, job, stream, case
    scope_id = Column(String(128), nullable=False, index=True)
    dataset_id = Column(String(64), nullable=True, index=True)
    job_id = Column(String(64), nullable=True, index=True)
    case_id = Column(String(64), nullable=True, index=True)
    source_type = Column(String(32), nullable=False)
    node_count = Column(Integer, nullable=False, default=0)
    edge_count = Column(Integer, nullable=False, default=0)
    account_count = Column(Integer, nullable=False, default=0)
    merchant_count = Column(Integer, nullable=False, default=0)
    connected_components = Column(Integer, nullable=False, default=0)
    density = Column(Float, nullable=False, default=0.0)
    suspicious_cluster_count = Column(Integer, nullable=False, default=0)
    filters_json = Column(Text, nullable=True)
    summary_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    def to_dict(self):
        return {
            "build_id": self.build_id,
            "scope_type": self.scope_type,
            "scope_id": self.scope_id,
            "dataset_id": self.dataset_id,
            "job_id": self.job_id,
            "case_id": self.case_id,
            "source_type": self.source_type,
            "node_count": self.node_count,
            "edge_count": self.edge_count,
            "account_count": self.account_count,
            "merchant_count": self.merchant_count,
            "connected_components": self.connected_components,
            "density": self.density,
            "suspicious_cluster_count": self.suspicious_cluster_count,
            "filters": json.loads(self.filters_json) if self.filters_json else {},
            "summary": json.loads(self.summary_json) if self.summary_json else {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

# ============================================================================
# Phase 3 Models: Dataset Management, Batch Scoring, Evaluation, Reports
# ============================================================================

class DatasetRecord(Base):
    """Tracks uploaded CSV datasets and their preflight validation reports."""
    __tablename__ = "dataset_records"

    dataset_id = Column(String(64), primary_key=True, index=True)
    filename = Column(String(256), nullable=False)
    file_path = Column(String(512), nullable=False)
    sha256_checksum = Column(String(64), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    row_count = Column(Integer, nullable=False, default=0)
    column_count = Column(Integer, nullable=False, default=0)
    columns = Column(Text, nullable=False)                         # JSON list of columns
    has_labels = Column(Boolean, nullable=False, default=False)
    has_historical_predictions = Column(Boolean, nullable=False, default=False)
    preflight_summary = Column(Text, nullable=True)                # JSON preflight report
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    scoring_jobs = relationship("BatchScoringJob", back_populates="dataset", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "dataset_id": self.dataset_id,
            "filename": self.filename,
            "sha256_checksum": self.sha256_checksum,
            "file_size_bytes": self.file_size_bytes,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "columns": json.loads(self.columns) if self.columns else [],
            "has_labels": self.has_labels,
            "has_historical_predictions": self.has_historical_predictions,
            "preflight_summary": json.loads(self.preflight_summary) if self.preflight_summary else {},
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

class BatchScoringJob(Base):
    """Tracks asynchronous background batch scoring jobs."""
    __tablename__ = "batch_scoring_jobs"

    job_id = Column(String(64), primary_key=True, index=True)
    dataset_id = Column(String(64), ForeignKey("dataset_records.dataset_id"), nullable=False, index=True)
    model_id = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, default="QUEUED", index=True)
    total_rows = Column(Integer, nullable=False, default=0)
    processed_rows = Column(Integer, nullable=False, default=0)
    failed_rows = Column(Integer, nullable=False, default=0)
    progress_pct = Column(Float, nullable=False, default=0.0)
    throughput_ops_sec = Column(Float, nullable=False, default=0.0)
    start_time = Column(DateTime(timezone=True), nullable=True)
    end_time = Column(DateTime(timezone=True), nullable=True)
    scored_file_path = Column(String(512), nullable=True)
    error_details = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    # Relationships
    dataset = relationship("DatasetRecord", back_populates="scoring_jobs")
    results = relationship("BatchScoringResult", back_populates="job", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "job_id": self.job_id,
            "dataset_id": self.dataset_id,
            "model_id": self.model_id,
            "status": self.status,
            "total_rows": self.total_rows,
            "processed_rows": self.processed_rows,
            "failed_rows": self.failed_rows,
            "progress_pct": round(self.progress_pct, 2),
            "throughput_ops_sec": round(self.throughput_ops_sec, 2),
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "scored_file_path": self.scored_file_path,
            "error_details": self.error_details,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }

class BatchScoringResult(Base):
    """Stores individual scored predictions from batch scoring jobs."""
    __tablename__ = "batch_scoring_results"

    result_id = Column(String(64), primary_key=True, index=True)
    job_id = Column(String(64), ForeignKey("batch_scoring_jobs.job_id"), nullable=False, index=True)
    dataset_id = Column(String(64), nullable=False, index=True)
    row_index = Column(Integer, nullable=False, index=True)
    source_txn_id = Column(String(64), nullable=False, index=True)
    account_id = Column(String(64), nullable=True, index=True)
    merchant_id = Column(String(64), nullable=True, index=True)
    amount = Column(Float, nullable=False)
    country = Column(String(16), nullable=False)
    category = Column(String(64), nullable=False)
    score = Column(Float, nullable=False)
    score_semantics = Column(String(64), nullable=False)
    decision = Column(String(16), nullable=False, index=True)      # REAL, UNCERTAIN, FRAUD
    risk_tier = Column(String(16), nullable=False, index=True)     # very_low, low, medium, high, very_high
    latency_ms = Column(Float, nullable=False, default=0.0)
    ground_truth_label = Column(Integer, nullable=True)            # strictly evaluation-only
    historical_score = Column(Float, nullable=True)                # from source CSV if present
    historical_decision = Column(String(16), nullable=True)        # from source CSV if present
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    # Relationships
    job = relationship("BatchScoringJob", back_populates="results")

    __table_args__ = (
        Index("ix_batch_res_job_seq", "job_id", "row_index"),
        Index("ix_batch_res_decision_score", "decision", "score"),
    )

    def to_dict(self):
        return {
            "result_id": self.result_id,
            "job_id": self.job_id,
            "dataset_id": self.dataset_id,
            "row_index": self.row_index,
            "source_txn_id": self.source_txn_id,
            "account_id": self.account_id,
            "merchant_id": self.merchant_id,
            "amount": self.amount,
            "country": self.country,
            "category": self.category,
            "score": self.score,
            "score_semantics": self.score_semantics,
            "decision": self.decision,
            "risk_tier": self.risk_tier,
            "latency_ms": self.latency_ms,
            "ground_truth_label": self.ground_truth_label,
            "historical_score": self.historical_score,
            "historical_decision": self.historical_decision,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

class EvaluationRun(Base):
    """Stores offline evaluation metrics, threshold sweeps, and calibration analytics."""
    __tablename__ = "evaluation_runs"

    eval_id = Column(String(64), primary_key=True, index=True)
    dataset_id = Column(String(64), nullable=False, index=True)
    job_id = Column(String(64), nullable=True, index=True)
    model_id = Column(String(64), nullable=False)
    threshold = Column(Float, nullable=False, default=0.6)
    dataset_provenance = Column(String(64), nullable=False, default="unverified_synthetic")
    metrics_json = Column(Text, nullable=False)                    # summary scalar metrics
    confusion_matrix_json = Column(Text, nullable=False)           # TP, FP, TN, FN
    pr_curve_json = Column(Text, nullable=True)                    # sampled points for PR curve
    roc_curve_json = Column(Text, nullable=True)                   # sampled points for ROC curve
    calibration_json = Column(Text, nullable=True)                 # reliability curve bins
    threshold_sweep_json = Column(Text, nullable=True)             # metric sweep across thresholds
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    def to_dict(self):
        cm = json.loads(self.confusion_matrix_json) if self.confusion_matrix_json else {}
        tp = int(cm.get("true_positives", 0))
        fp = int(cm.get("false_positives", 0))
        tn = int(cm.get("true_negatives", 0))
        fn = int(cm.get("false_negatives", 0))
        total_samples = tp + fp + tn + fn
        positive_samples = tp + fn
        negative_samples = tn + fp
        prevalence = round((positive_samples / max(1, total_samples)) * 100.0, 2) if total_samples > 0 else 0.0
        return {
            "eval_id": self.eval_id,
            "dataset_id": self.dataset_id,
            "job_id": self.job_id,
            "model_id": self.model_id,
            "threshold": self.threshold,
            "dataset_provenance": self.dataset_provenance,
            "total_samples": total_samples,
            "positive_samples": positive_samples,
            "negative_samples": negative_samples,
            "positive_prevalence_pct": prevalence,
            "metrics": json.loads(self.metrics_json) if self.metrics_json else {},
            "confusion_matrix": cm,
            "pr_curve": json.loads(self.pr_curve_json) if self.pr_curve_json else [],
            "roc_curve": json.loads(self.roc_curve_json) if self.roc_curve_json else [],
            "calibration": json.loads(self.calibration_json) if self.calibration_json else [],
            "threshold_sweep": json.loads(self.threshold_sweep_json) if self.threshold_sweep_json else [],
            "methodology_caveats": [
                f"Provenance: {self.dataset_provenance}",
                "Historical prediction columns from input CSV were strictly isolated from ground-truth evaluation.",
            ],
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

class GeneratedReport(Base):
    """Tracks generated compliance and investigative analytical reports."""
    __tablename__ = "generated_reports"

    report_id = Column(String(64), primary_key=True, index=True)
    dataset_id = Column(String(64), nullable=False, index=True)
    job_id = Column(String(64), nullable=True, index=True)
    eval_id = Column(String(64), nullable=True, index=True)
    case_id = Column(String(64), nullable=True, index=True)
    report_type = Column(String(32), nullable=False, default="dataset")
    report_title = Column(String(256), nullable=False)
    html_path = Column(String(512), nullable=False)
    csv_export_path = Column(String(512), nullable=True)
    summary_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    def to_dict(self):
        return {
            "report_id": self.report_id,
            "dataset_id": self.dataset_id,
            "job_id": self.job_id,
            "eval_id": self.eval_id,
            "case_id": self.case_id,
            "report_type": self.report_type or "dataset",
            "report_title": self.report_title,
            "html_path": self.html_path,
            "csv_export_path": self.csv_export_path,
            "summary": json.loads(self.summary_json) if self.summary_json else {},
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

