"""
Enterprise Case Management Service (Phase 6C)
Manages relational fraud investigation cases, multi-entity evidence linking,
validated case lifecycle transitions, investigator notes, dispositions, and audit trails.
"""
import uuid
import json
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_

from ..db.models import (
    ReviewCase,
    ReviewHistory,
    FraudAlert,
    TransactionEvent,
    BatchScoringResult,
    GeneratedReport,
    CaseAlertLink,
    CaseTransactionLink,
    CaseEntityLink,
    CaseEvidence,
    CaseNote,
    utc_now,
)
from ..stream.alert_manager import VALID_STATUSES, ALLOWED_TRANSITIONS
from ..audit.logger import audit_logger

VALID_PRIORITIES = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
VALID_ORIGIN_TYPES = {"ALERT", "MULTI_ALERT", "TRANSACTION", "GRAPH_CLUSTER", "MANUAL"}
VALID_DISPOSITIONS = {
    "CONFIRMED_FRAUD",
    "CLEARED_LEGITIMATE",
    "FALSE_POSITIVE",
    "INSUFFICIENT_EVIDENCE",
    "REFERRED_TO_COMPLIANCE",
    "CLOSED",
}


class CaseManager:
    """Provides full relational investigation case management and auditability."""

    def create_case(
        self,
        db: Session,
        title: str,
        summary: Optional[str] = None,
        origin_type: str = "MANUAL",
        origin_ref: Optional[str] = None,
        priority: str = "MEDIUM",
        assignee: Optional[str] = None,
        actor: str = "analyst",
        alert_ids: Optional[List[str]] = None,
        transaction_ids: Optional[List[str]] = None,
        account_ids: Optional[List[str]] = None,
        merchant_ids: Optional[List[str]] = None,
        cluster_id: Optional[str] = None,
        cluster_metadata: Optional[Dict[str, Any]] = None,
        initial_note: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Creates a new investigation case from alerts, transactions, a graph cluster, or manual triage.
        Prevents duplicate case creation for an already-cased single alert.
        """
        origin = origin_type.strip().upper()
        if origin not in VALID_ORIGIN_TYPES:
            raise ValueError(f"Invalid origin_type '{origin}'. Allowed: {sorted(VALID_ORIGIN_TYPES)}")

        prio = priority.strip().upper()
        if prio not in VALID_PRIORITIES:
            raise ValueError(f"Invalid priority '{prio}'. Allowed: {sorted(VALID_PRIORITIES)}")

        alert_ids = list(dict.fromkeys([a.strip() for a in (alert_ids or []) if a and a.strip()]))
        transaction_ids = list(dict.fromkeys([t.strip() for t in (transaction_ids or []) if t and t.strip()]))
        account_ids = list(dict.fromkeys([a.strip() for a in (account_ids or []) if a and a.strip()]))
        merchant_ids = list(dict.fromkeys([m.strip() for m in (merchant_ids or []) if m and m.strip()]))

        # Duplicate check for single-alert creation
        if origin == "ALERT" and len(alert_ids) == 1:
            existing_link = db.query(CaseAlertLink).filter(CaseAlertLink.alert_id == alert_ids[0]).first()
            if existing_link and existing_link.case:
                return self.get_case_detail(existing_link.case.case_id, db)

        case_id = f"CASE_{uuid.uuid4().hex[:12].upper()}"
        case_ref = f"CASE-{case_id.replace('CASE_', '')[:8]}"
        primary_alert_id = alert_ids[0] if len(alert_ids) == 1 and not db.query(ReviewCase).filter(ReviewCase.alert_id == alert_ids[0]).first() else None

        initial_status = "NEW" if origin in ("MANUAL", "GRAPH_CLUSTER", "TRANSACTION") else "OPEN"
        case = ReviewCase(
            case_id=case_id,
            case_reference=case_ref,
            alert_id=primary_alert_id,
            event_id=transaction_ids[0] if transaction_ids else None,
            title=title.strip() or f"Investigation {case_ref}",
            summary=summary,
            status=initial_status,
            priority=prio,
            origin_type=origin,
            origin_ref=origin_ref or cluster_id or (alert_ids[0] if alert_ids else (transaction_ids[0] if transaction_ids else case_ref)),
            assignee=assignee,
            notes=initial_note,
        )
        db.add(case)
        db.flush()

        # Link alerts (and auto-discover their transactions, accounts, and merchants)
        for aid in alert_ids:
            acc, mer = self._link_alert_internal(db, case, aid, actor)
            if acc and acc not in account_ids:
                account_ids.append(acc)
            if mer and mer not in merchant_ids:
                merchant_ids.append(mer)

        # Link transactions (and auto-discover their accounts/merchants if not already added)
        for tid in transaction_ids:
            acc, mer = self._link_transaction_internal(db, case, tid, actor)
            if acc and acc not in account_ids:
                account_ids.append(acc)
            if mer and mer not in merchant_ids:
                merchant_ids.append(mer)

        # Link accounts & merchants
        for acc_id in account_ids:
            clean_acc = acc_id.replace("acc:", "")
            self._link_entity_internal(db, case, "account", clean_acc, f"Account {clean_acc}", None, actor)

        for mer_id in merchant_ids:
            clean_mer = mer_id.replace("mer:", "")
            self._link_entity_internal(db, case, "merchant", clean_mer, f"Merchant {clean_mer}", None, actor)

        # Link graph cluster if present
        if cluster_id:
            self._link_entity_internal(
                db,
                case,
                "graph_cluster",
                cluster_id,
                f"Graph Cluster {cluster_id}",
                cluster_metadata or {},
                actor,
            )
            db.add(CaseEvidence(
                evidence_id=f"EVD_{uuid.uuid4().hex[:10].upper()}",
                case_id=case_id,
                evidence_type="GRAPH_CLUSTER",
                reference_id=cluster_id,
                title=f"Suspicious Network Cluster: {cluster_id}",
                details_json=json.dumps(cluster_metadata or {"cluster_id": cluster_id}),
                added_by=actor,
            ))

        if initial_note and initial_note.strip():
            db.add(CaseNote(
                note_id=f"NOTE_{uuid.uuid4().hex[:10].upper()}",
                case_id=case_id,
                author=actor,
                content=initial_note.strip(),
            ))

        db.add(ReviewHistory(
            case_id=case_id,
            event_type="CASE_CREATED",
            old_status="NONE",
            new_status=initial_status,
            actor=actor,
            notes=summary or f"Case created from origin {origin}",
            metadata_json=json.dumps({
                "origin_type": origin,
                "origin_ref": case.origin_ref,
                "alerts_count": len(alert_ids),
                "transactions_count": len(transaction_ids),
                "accounts_count": len(account_ids),
                "merchants_count": len(merchant_ids),
            }),
        ))
        db.commit()

        audit_logger.info(
            f"Created investigation case: case_id={case_id} ref={case_ref} origin={origin} actor={actor}"
        )
        return self.get_case_detail(case_id, db)

    def _link_alert_internal(self, db: Session, case: ReviewCase, alert_id: str, actor: str):
        alert = db.query(FraudAlert).filter(FraudAlert.alert_id == alert_id).first()
        if not alert:
            raise KeyError(f"Alert '{alert_id}' not found.")
        exists = db.query(CaseAlertLink).filter(
            CaseAlertLink.case_id == case.case_id,
            CaseAlertLink.alert_id == alert_id,
        ).first()
        acc_id, mer_id = None, None
        if alert.event_id:
            acc_id, mer_id = self._link_transaction_internal(db, case, alert.event_id, actor)
            if not case.event_id:
                case.event_id = alert.event_id
        if exists:
            return acc_id, mer_id
        db.add(CaseAlertLink(case_id=case.case_id, alert_id=alert_id, added_by=actor))
        db.add(CaseEvidence(
            evidence_id=f"EVD_{uuid.uuid4().hex[:10].upper()}",
            case_id=case.case_id,
            evidence_type="ALERT",
            reference_id=alert_id,
            title=f"{alert.severity} Alert {alert_id} (Score {alert.score:.4f})",
            details_json=json.dumps({"score": alert.score, "decision": alert.decision, "severity": alert.severity}),
            added_by=actor,
        ))
        return acc_id, mer_id

    def _link_transaction_internal(self, db: Session, case: ReviewCase, txn_id: str, actor: str):
        # Resolve in BatchScoringResult or TransactionEvent
        source_type = "unknown"
        resolved_id = txn_id
        source_txn_id = txn_id
        dataset_id = None
        acc_id = None
        mer_id = None
        score = None
        decision = None

        batch_res = db.query(BatchScoringResult).filter(
            or_(BatchScoringResult.result_id == txn_id, BatchScoringResult.source_txn_id == txn_id)
        ).first()
        if batch_res:
            source_type = "batch"
            resolved_id = batch_res.result_id
            source_txn_id = batch_res.source_txn_id
            dataset_id = batch_res.dataset_id
            acc_id = batch_res.account_id
            mer_id = batch_res.merchant_id
            score = batch_res.score
            decision = batch_res.decision
        else:
            stream_ev = db.query(TransactionEvent).filter(
                or_(TransactionEvent.event_id == txn_id, TransactionEvent.source_txn_id == txn_id)
            ).first()
            if stream_ev:
                source_type = "stream"
                resolved_id = stream_ev.event_id
                source_txn_id = stream_ev.source_txn_id
                dataset_id = stream_ev.session_id
                acc_id = stream_ev.account_id
                mer_id = stream_ev.merchant_id
                score = stream_ev.score
                decision = stream_ev.decision

        exists = db.query(CaseTransactionLink).filter(
            CaseTransactionLink.case_id == case.case_id,
            CaseTransactionLink.transaction_id == resolved_id,
        ).first()
        if not exists:
            db.add(CaseTransactionLink(
                case_id=case.case_id,
                transaction_id=resolved_id,
                source_type=source_type,
                source_txn_id=source_txn_id,
                dataset_id=dataset_id,
                added_by=actor,
            ))
            db.add(CaseEvidence(
                evidence_id=f"EVD_{uuid.uuid4().hex[:10].upper()}",
                case_id=case.case_id,
                evidence_type="TRANSACTION",
                reference_id=resolved_id,
                title=f"Transaction {source_txn_id}" + (f" ({decision} {score:.4f})" if score is not None else ""),
                details_json=json.dumps({
                    "source_type": source_type,
                    "source_txn_id": source_txn_id,
                    "score": score,
                    "decision": decision,
                }),
                added_by=actor,
            ))
        return acc_id, mer_id

    def _link_entity_internal(
        self,
        db: Session,
        case: ReviewCase,
        entity_type: str,
        entity_id: str,
        label: str,
        metadata: Optional[Dict[str, Any]],
        actor: str,
    ) -> bool:
        exists = db.query(CaseEntityLink).filter(
            CaseEntityLink.case_id == case.case_id,
            CaseEntityLink.entity_type == entity_type,
            CaseEntityLink.entity_id == entity_id,
        ).first()
        if exists:
            return False
        db.add(CaseEntityLink(
            case_id=case.case_id,
            entity_type=entity_type,
            entity_id=entity_id,
            label=label,
            metadata_json=json.dumps(metadata) if metadata else None,
            added_by=actor,
        ))
        return True

    def transition_case(
        self,
        db: Session,
        case_id: str,
        new_status: str,
        actor: str = "analyst",
        notes: Optional[str] = None,
        disposition: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Validates and executes a case status transition with full audit trail."""
        case = db.query(ReviewCase).filter(ReviewCase.case_id == case_id).first()
        if not case:
            raise KeyError(f"Case '{case_id}' not found.")

        target = new_status.strip().upper()
        if target not in VALID_STATUSES:
            raise ValueError(f"Invalid case status '{target}'. Allowed: {sorted(VALID_STATUSES)}")

        current = case.status
        if current != target:
            allowed = ALLOWED_TRANSITIONS.get(current, set())
            if target not in allowed:
                raise ValueError(
                    f"Forbidden state transition: Cannot move case from '{current}' to '{target}'. "
                    f"Allowed transitions from '{current}': {sorted(list(allowed))}"
                )

        now_utc = utc_now()
        old_status = case.status
        case.status = target
        case.updated_at = now_utc

        if disposition:
            disp_norm = disposition.strip().upper()
            if disp_norm not in VALID_DISPOSITIONS:
                raise ValueError(f"Invalid disposition '{disp_norm}'. Allowed: {sorted(VALID_DISPOSITIONS)}")
            case.disposition = disp_norm

        if target in ("CONFIRMED_FRAUD", "CLEARED", "CLOSED"):
            case.closed_at = now_utc
            if not case.disposition:
                case.disposition = (
                    "CONFIRMED_FRAUD" if target == "CONFIRMED_FRAUD"
                    else ("CLEARED_LEGITIMATE" if target == "CLEARED" else "CLOSED")
                )
        elif target in ("OPEN", "INVESTIGATING", "UNDER_INVESTIGATION"):
            case.closed_at = None

        if notes:
            case.notes = f"{case.notes}\n[{target} by {actor}]: {notes}" if case.notes else notes

        # Keep linked alerts synchronized consistently
        linked_alerts: List[FraudAlert] = []
        if case.alert:
            linked_alerts.append(case.alert)
        for lnk in case.alert_links:
            if lnk.alert and lnk.alert not in linked_alerts:
                linked_alerts.append(lnk.alert)
        for al in linked_alerts:
            al.status = target
            al.updated_at = now_utc
            if notes:
                al.notes = case.notes

        db.add(ReviewHistory(
            case_id=case.case_id,
            event_type="STATUS_CHANGE",
            old_status=old_status,
            new_status=target,
            actor=actor,
            notes=notes,
            metadata_json=json.dumps({"disposition": case.disposition}) if case.disposition else None,
        ))
        db.commit()
        audit_logger.info(f"Case transitioned: case_id={case_id} {old_status} -> {target} by {actor}")
        return self.get_case_detail(case_id, db)

    def update_case_metadata(
        self,
        db: Session,
        case_id: str,
        actor: str = "analyst",
        priority: Optional[str] = None,
        assignee: Optional[str] = None,
        title: Optional[str] = None,
        summary: Optional[str] = None,
        disposition: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Updates case priority, assignee, summary, or disposition with audit trail."""
        case = db.query(ReviewCase).filter(ReviewCase.case_id == case_id).first()
        if not case:
            raise KeyError(f"Case '{case_id}' not found.")

        changes = []
        if priority is not None:
            prio = priority.strip().upper()
            if prio not in VALID_PRIORITIES:
                raise ValueError(f"Invalid priority '{prio}'. Allowed: {sorted(VALID_PRIORITIES)}")
            if prio != case.priority:
                db.add(ReviewHistory(
                    case_id=case_id,
                    event_type="PRIORITY_CHANGE",
                    old_status=case.priority or "MEDIUM",
                    new_status=prio,
                    actor=actor,
                    notes=f"Priority updated from {case.priority} to {prio}",
                ))
                case.priority = prio
                changes.append("priority")

        if assignee is not None and assignee != case.assignee:
            old_assignee = case.assignee or "Unassigned"
            case.assignee = assignee.strip() or None
            db.add(ReviewHistory(
                case_id=case_id,
                event_type="ASSIGNMENT",
                old_status=old_assignee,
                new_status=case.assignee or "Unassigned",
                actor=actor,
                notes=f"Assigned case to {case.assignee or 'Unassigned'}",
            ))
            changes.append("assignee")

        if title is not None:
            case.title = title.strip() or case.title
        if summary is not None:
            case.summary = summary
        if disposition is not None:
            disp = disposition.strip().upper()
            if disp not in VALID_DISPOSITIONS:
                raise ValueError(f"Invalid disposition '{disp}'. Allowed: {sorted(VALID_DISPOSITIONS)}")
            old_disp = case.disposition or "NONE"
            case.disposition = disp
            db.add(ReviewHistory(
                case_id=case_id,
                event_type="DISPOSITION",
                old_status=old_disp,
                new_status=disp,
                actor=actor,
                notes=f"Disposition recorded as {disp}",
            ))

        case.updated_at = utc_now()
        db.commit()
        return self.get_case_detail(case_id, db)

    def add_note(self, db: Session, case_id: str, content: str, author: str = "analyst") -> Dict[str, Any]:
        case = db.query(ReviewCase).filter(ReviewCase.case_id == case_id).first()
        if not case:
            raise KeyError(f"Case '{case_id}' not found.")
        if not content or not content.strip():
            raise ValueError("Note content cannot be empty.")

        note = CaseNote(
            note_id=f"NOTE_{uuid.uuid4().hex[:10].upper()}",
            case_id=case_id,
            author=author,
            content=content.strip(),
        )
        db.add(note)
        case.updated_at = utc_now()
        db.add(ReviewHistory(
            case_id=case_id,
            event_type="NOTE",
            old_status=case.status,
            new_status=case.status,
            actor=author,
            notes=content.strip(),
        ))
        db.commit()
        return self.get_case_detail(case_id, db)

    def link_evidence(
        self,
        db: Session,
        case_id: str,
        evidence_type: str,
        reference_id: str,
        title: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        actor: str = "analyst",
    ) -> Dict[str, Any]:
        case = db.query(ReviewCase).filter(ReviewCase.case_id == case_id).first()
        if not case:
            raise KeyError(f"Case '{case_id}' not found.")

        etype = evidence_type.strip().upper()
        ref = reference_id.strip()

        if etype == "ALERT":
            acc, mer = self._link_alert_internal(db, case, ref, actor)
            if acc:
                self._link_entity_internal(db, case, "account", acc, f"Account {acc}", None, actor)
            if mer:
                self._link_entity_internal(db, case, "merchant", mer, f"Merchant {mer}", None, actor)
        elif etype == "TRANSACTION":
            acc, mer = self._link_transaction_internal(db, case, ref, actor)
            if acc:
                self._link_entity_internal(db, case, "account", acc, f"Account {acc}", None, actor)
            if mer:
                self._link_entity_internal(db, case, "merchant", mer, f"Merchant {mer}", None, actor)
        elif etype in ("ACCOUNT", "MERCHANT", "GRAPH_CLUSTER"):
            clean_ref = ref.replace("acc:", "").replace("mer:", "") if etype in ("ACCOUNT", "MERCHANT") else ref
            self._link_entity_internal(db, case, etype.lower(), clean_ref, title or f"{etype} {clean_ref}", details, actor)
            db.add(CaseEvidence(
                evidence_id=f"EVD_{uuid.uuid4().hex[:10].upper()}",
                case_id=case_id,
                evidence_type=etype,
                reference_id=clean_ref,
                title=title or f"{etype}: {clean_ref}",
                details_json=json.dumps(details or {}),
                added_by=actor,
            ))
        else:
            db.add(CaseEvidence(
                evidence_id=f"EVD_{uuid.uuid4().hex[:10].upper()}",
                case_id=case_id,
                evidence_type=etype,
                reference_id=ref,
                title=title or f"{etype}: {ref}",
                details_json=json.dumps(details or {}),
                added_by=actor,
            ))

        case.updated_at = utc_now()
        db.add(ReviewHistory(
            case_id=case_id,
            event_type="EVIDENCE_LINKED",
            old_status=case.status,
            new_status=case.status,
            actor=actor,
            notes=f"Linked {etype} evidence '{ref}'",
            metadata_json=json.dumps({"evidence_type": etype, "reference_id": ref}),
        ))
        db.commit()
        return self.get_case_detail(case_id, db)

    def unlink_evidence(self, db: Session, case_id: str, evidence_id: str, actor: str = "analyst") -> Dict[str, Any]:
        case = db.query(ReviewCase).filter(ReviewCase.case_id == case_id).first()
        if not case:
            raise KeyError(f"Case '{case_id}' not found.")

        ev = db.query(CaseEvidence).filter(
            CaseEvidence.case_id == case_id,
            CaseEvidence.evidence_id == evidence_id,
        ).first()
        if not ev:
            raise KeyError(f"Evidence '{evidence_id}' not found on case '{case_id}'.")

        etype = ev.evidence_type
        ref = ev.reference_id

        # Remove relational link if non-primary
        if etype == "ALERT" and case.alert_id != ref:
            db.query(CaseAlertLink).filter(CaseAlertLink.case_id == case_id, CaseAlertLink.alert_id == ref).delete()
        elif etype == "TRANSACTION" and case.event_id != ref:
            db.query(CaseTransactionLink).filter(CaseTransactionLink.case_id == case_id, CaseTransactionLink.transaction_id == ref).delete()
        elif etype in ("ACCOUNT", "MERCHANT", "GRAPH_CLUSTER"):
            db.query(CaseEntityLink).filter(
                CaseEntityLink.case_id == case_id,
                CaseEntityLink.entity_type == etype.lower(),
                CaseEntityLink.entity_id == ref,
            ).delete()

        db.delete(ev)
        case.updated_at = utc_now()
        db.add(ReviewHistory(
            case_id=case_id,
            event_type="EVIDENCE_UNLINKED",
            old_status=case.status,
            new_status=case.status,
            actor=actor,
            notes=f"Unlinked {etype} evidence '{ref}'",
            metadata_json=json.dumps({"evidence_type": etype, "reference_id": ref}),
        ))
        db.commit()
        return self.get_case_detail(case_id, db)

    def list_cases(
        self,
        db: Session,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        assignee: Optional[str] = None,
        origin_type: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        q = db.query(ReviewCase)
        if status:
            q = q.filter(ReviewCase.status == status.upper())
        if priority:
            q = q.filter(ReviewCase.priority == priority.upper())
        if assignee:
            q = q.filter(ReviewCase.assignee == assignee)
        if origin_type:
            q = q.filter(ReviewCase.origin_type == origin_type.upper())
        if search:
            term = f"%{search.strip()}%"
            q = q.filter(
                or_(
                    ReviewCase.case_id.ilike(term),
                    ReviewCase.case_reference.ilike(term),
                    ReviewCase.title.ilike(term),
                    ReviewCase.alert_id.ilike(term),
                )
            )
        cases = q.order_by(ReviewCase.updated_at.desc()).offset(offset).limit(limit).all()
        out = []
        for c in cases:
            d = c.to_dict()
            d["alerts_count"] = db.query(CaseAlertLink).filter(CaseAlertLink.case_id == c.case_id).count()
            d["transactions_count"] = db.query(CaseTransactionLink).filter(CaseTransactionLink.case_id == c.case_id).count()
            d["entities_count"] = db.query(CaseEntityLink).filter(CaseEntityLink.case_id == c.case_id).count()
            out.append(d)
        return out

    def get_case_detail(self, case_id: str, db: Session) -> Dict[str, Any]:
        case = db.query(ReviewCase).filter(
            or_(ReviewCase.case_id == case_id, ReviewCase.case_reference == case_id)
        ).first()
        if not case:
            raise KeyError(f"Case '{case_id}' not found.")

        res = case.to_dict()
        res["history"] = [h.to_dict() for h in case.history]
        res["alert"] = case.alert.to_dict() if case.alert else None

        # Linked alerts
        alerts_map: Dict[str, Dict[str, Any]] = {}
        if case.alert:
            alerts_map[case.alert.alert_id] = case.alert.to_dict()
        for lnk in case.alert_links:
            if lnk.alert:
                alerts_map[lnk.alert.alert_id] = lnk.alert.to_dict()
        res["alerts"] = list(alerts_map.values())

        # Linked transactions (enriched with live score/decision)
        txns_out = []
        for tlink in case.transaction_links:
            item = tlink.to_dict()
            if tlink.source_type == "batch":
                b = db.query(BatchScoringResult).filter(BatchScoringResult.result_id == tlink.transaction_id).first()
                if b:
                    item.update({"amount": b.amount, "score": b.score, "decision": b.decision, "risk_tier": b.risk_tier, "account_id": b.account_id, "merchant_id": b.merchant_id})
            else:
                ev = db.query(TransactionEvent).filter(TransactionEvent.event_id == tlink.transaction_id).first()
                if ev:
                    item.update({"amount": ev.amount, "score": ev.score, "decision": ev.decision, "risk_tier": ev.risk_tier, "account_id": ev.account_id, "merchant_id": ev.merchant_id})
            txns_out.append(item)
        res["transactions"] = txns_out

        # Linked entities partitioned cleanly
        accounts = []
        merchants = []
        graph_clusters = []
        for el in case.entity_links:
            ed = el.to_dict()
            if el.entity_type == "account":
                accounts.append(ed)
            elif el.entity_type == "merchant":
                merchants.append(ed)
            elif el.entity_type == "graph_cluster":
                graph_clusters.append(ed)

        res["accounts"] = accounts
        res["merchants"] = merchants
        res["graph_clusters"] = graph_clusters
        res["evidence_items"] = [e.to_dict() for e in case.evidence_items]
        res["notes_list"] = [n.to_dict() for n in case.case_notes]
        res["reports"] = [
            r.to_dict()
            for r in db.query(GeneratedReport).filter(GeneratedReport.case_id == case.case_id).order_by(GeneratedReport.created_at.desc()).all()
        ]
        res["allowed_transitions"] = sorted(list(ALLOWED_TRANSITIONS.get(case.status, set())))
        return res

