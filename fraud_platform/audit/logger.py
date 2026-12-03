"""
Structured Logging Module for Transaction Tracing and Audit Logging.
Provides structured JSON-compatible formatting with request and transaction correlation.
"""
import logging
import json
import time
from typing import Optional, Dict, Any

class StructuredLogFormatter(logging.Formatter):
    """Formats log records as structured key-value lines for auditability."""
    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "txn_id"):
            log_obj["txn_id"] = record.txn_id
        if hasattr(record, "model_id"):
            log_obj["model_id"] = record.model_id
        if hasattr(record, "latency_ms"):
            log_obj["latency_ms"] = record.latency_ms
        if hasattr(record, "decision"):
            log_obj["decision"] = record.decision
        if hasattr(record, "risk_tier"):
            log_obj["risk_tier"] = record.risk_tier
        if hasattr(record, "score"):
            log_obj["score"] = record.score
        if hasattr(record, "extra_meta"):
            log_obj["meta"] = record.extra_meta
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_obj)

def get_logger(name: str = "fraud_platform") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredLogFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger

audit_logger = get_logger("fraud_platform.audit")
