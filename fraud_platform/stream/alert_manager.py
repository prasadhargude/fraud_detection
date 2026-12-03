"""
Fraud Alert Generator and Investigation Review State Machine
Manages alert creation, review case lifecycle, valid state transitions,
and relational linkage with cases and audit trail recording.
"""
import uuid
import json
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from ..db.models import (
    FraudAlert,
    ReviewCase,
    ReviewHistory,
    TransactionEvent,
    CaseAlertLink,
    CaseTransactionLink,
    CaseEntityLink,
    CaseEvidence,
)
from ..audit.logger import audit_logger

VALID_STATUSES = {
    "NEW",
    "OPEN",
    "PENDING_REVIEW",
    "INVESTIGATING",
    "UNDER_INVESTIGATION",
    "ESCALATED",
    "CONFIRMED_FRAUD",
    "CLEARED",
    "CLOSED",
}

ALLOWED_TRANSITIONS = {
    "NEW": {"OPEN", "PENDING_REVIEW", "INVESTIGATING", "UNDER_INVESTIGATION", "ESCALATED", "CLEARED", "CLOSED"},
    "OPEN": {"PENDING_REVIEW", "INVESTIGATING", "UNDER_INVESTIGATION", "ESCALATED", "CONFIRMED_FRAUD", "CLEARED", "CLOSED"},
    "PENDING_REVIEW": {"OPEN", "INVESTIGATING", "UNDER_INVESTIGATION", "ESCALATED", "CONFIRMED_FRAUD", "CLEARED"},
    "INVESTIGATING": {"UNDER_INVESTIGATION", "PENDING_REVIEW", "ESCALATED", "CONFIRMED_FRAUD", "CLEARED", "CLOSED"},
    "UNDER_INVESTIGATION": {"INVESTIGATING", "PENDING_REVIEW", "ESCALATED", "CONFIRMED_FRAUD", "CLEARED", "CLOSED"},
    "ESCALATED": {"UNDER_INVESTIGATION", "INVESTIGATING", "CONFIRMED_FRAUD", "CLEARED", "CLOSED"},
    "CONFIRMED_FRAUD": {"CLEARED", "ESCALATED", "CLOSED"},
    "CLEARED": {"INVESTIGATING", "UNDER_INVESTIGATION", "OPEN", "CLOSED"},
    "CLOSED": {"OPEN", "INVESTIGATING", "UNDER_INVESTIGATION"},
}


class AlertManager:
    """Handles alert evaluation, case creation, and state machine transitions."""

    def __init__(self, alert_on_uncertain: bool = True):
        self.alert_on_uncertain = alert_on_uncertain

    def evaluate_and_create_alert(
        self,
        db: Session,
        event: TransactionEvent,
    ) -> Optional[FraudAlert]:
        """
        Evaluates a transaction event and creates a FraudAlert and linked ReviewCase if triggered.
        Guarantees idempotency (returns existing alert if already created).
        """
        existing = db.query(FraudAlert).filter(FraudAlert.event_id == event.event_id).first()
        if existing:
            return existing

        reasons = []
        if event.decision == "FRAUD":
            reasons.append("MODEL_DECISION_FRAUD")
            if event.score >= 0.80 or event.risk_tier == "very_high":
                severity = "CRITICAL"
                reasons.append("VERY_HIGH_FRAUD_SCORE")
            else:
                severity = "HIGH"
        elif event.decision == "UNCERTAIN" and self.alert_on_uncertain:
            severity = "MEDIUM"
            reasons.append("MODEL_DECISION_UNCERTAIN")
        else:
            return None

        alert_id = f"ALT_{uuid.uuid4().hex[:12].upper()}"
        case_id = f"CASE_{uuid.uuid4().hex[:12].upper()}"
        case_ref = f"CASE-{case_id.replace('CASE_', '')[:8]}"

        alert = FraudAlert(
            alert_id=alert_id,
            event_id=event.event_id,
            session_id=event.session_id,
            severity=severity,
            decision=event.decision,
            risk_tier=event.risk_tier,
            score=event.score,
            reason_codes=json.dumps(reasons),
            status="PENDING_REVIEW",
        )
        db.add(alert)

        case = ReviewCase(
            case_id=case_id,
            case_reference=case_ref,
            alert_id=alert_id,
            event_id=event.event_id,
            title=f"Alert Investigation: {event.source_txn_id}",
            summary=f"Auto-generated alert for transaction {event.source_txn_id} (Score: {event.score:.4f}, Tier: {event.risk_tier})",
            status="PENDING_REVIEW",
            priority="CRITICAL" if severity == "CRITICAL" else ("HIGH" if severity == "HIGH" else "MEDIUM"),
            origin_type="ALERT",
            origin_ref=alert_id,
            notes=f"Auto-generated alert for transaction {event.source_txn_id} (Score: {event.score:.4f})",
        )
        db.add(case)
        db.flush()

        # Relational links
        db.add(CaseAlertLink(case_id=case_id, alert_id=alert_id, added_by="system"))
        db.add(CaseTransactionLink(
            case_id=case_id,
            transaction_id=event.event_id,
            source_type="stream",
            source_txn_id=event.source_txn_id,
            dataset_id=event.session_id,
            added_by="system",
        ))
        if event.account_id:
            db.add(CaseEntityLink(
                case_id=case_id,
                entity_type="account",
                entity_id=event.account_id,
                label=f"Account {event.account_id}",
                added_by="system",
            ))
        if event.merchant_id:
            db.add(CaseEntityLink(
                case_id=case_id,
                entity_type="merchant",
                entity_id=event.merchant_id,
                label=f"Merchant {event.merchant_id}",
                added_by="system",
            ))
        db.add(CaseEvidence(
            evidence_id=f"EVD_{uuid.uuid4().hex[:10].upper()}",
            case_id=case_id,
            evidence_type="ALERT",
            reference_id=alert_id,
            title=f"{severity} Alert {alert_id} (Score {event.score:.4f})",
            details_json=json.dumps({"reasons": reasons, "score": event.score, "decision": event.decision}),
            added_by="system",
        ))

        history = ReviewHistory(
            case_id=case_id,
            event_type="CASE_CREATED",
            old_status="NONE",
            new_status="PENDING_REVIEW",
            actor="system",
            notes="Initial alert creation.",
        )
        db.add(history)
        db.flush()

        audit_logger.info(
            f"FraudAlert generated: alert_id={alert_id} severity={severity} "
            f"score={event.score:.4f} txn_id={event.source_txn_id}"
        )
        return alert

    def transition_case_status(
        self,
        db: Session,
        alert_id: str,
        new_status: str,
        actor: str = "investigator",
        notes: Optional[str] = None,
    ) -> Tuple[FraudAlert, ReviewCase]:
        """
        Validates and executes an investigation state machine transition from an alert.
        Records audit trail history.
        """
        new_status = new_status.strip().upper()
        if new_status not in VALID_STATUSES:
            raise ValueError(f"Invalid review status '{new_status}'. Allowed: {sorted(VALID_STATUSES)}")

        alert = db.query(FraudAlert).filter(FraudAlert.alert_id == alert_id).first()
        if not alert:
            raise KeyError(f"Alert with ID '{alert_id}' not found.")

        case = db.query(ReviewCase).filter(ReviewCase.alert_id == alert_id).first()
        if not case:
            link = db.query(CaseAlertLink).filter(CaseAlertLink.alert_id == alert_id).first()
            case = link.case if link else None
        if not case:
            raise KeyError(f"ReviewCase for alert '{alert_id}' not found.")

        current_status = case.status
        if current_status == new_status:
            return alert, case

        allowed_targets = ALLOWED_TRANSITIONS.get(current_status, set())
        if new_status not in allowed_targets:
            raise ValueError(
                f"Forbidden state transition: Cannot move review case from '{current_status}' to '{new_status}'. "
                f"Allowed transitions from '{current_status}': {sorted(list(allowed_targets))}"
            )

        now_utc = datetime.now(timezone.utc)
        old_status = case.status
        case.status = new_status
        alert.status = new_status
        case.updated_at = now_utc
        alert.updated_at = now_utc
        if new_status in ("CONFIRMED_FRAUD", "CLEARED", "CLOSED"):
            case.closed_at = now_utc
            if not case.disposition:
                case.disposition = (
                    "CONFIRMED_FRAUD" if new_status == "CONFIRMED_FRAUD"
                    else ("CLEARED_LEGITIMATE" if new_status == "CLEARED" else "CLOSED")
                )
        elif new_status in ("OPEN", "INVESTIGATING", "UNDER_INVESTIGATION"):
            case.closed_at = None

        if notes:
            case.notes = f"{case.notes}\n[{new_status} by {actor}]: {notes}" if case.notes else notes
            alert.notes = case.notes

        history = ReviewHistory(
            case_id=case.case_id,
            event_type="STATUS_CHANGE",
            old_status=old_status,
            new_status=new_status,
            actor=actor,
            notes=notes,
        )
        db.add(history)
        db.commit()
        db.refresh(alert)
        db.refresh(case)

        audit_logger.info(
            f"Case transition: alert_id={alert_id} {old_status} -> {new_status} by {actor}"
        )
        return alert, case
