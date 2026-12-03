"""
Transaction & Case Investigation Service (Phase 6D)
Paginated multi-parameter querying across batch and stream records, full 22-feature
retrieval for TreeSHAP explainability, historical vs model output separation,
related transaction discovery, and linked alert/case associations.
"""
import os
import json
from typing import Dict, Any, List, Optional
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import desc, asc, or_

from ..db.models import (
    BatchScoringResult,
    BatchScoringJob,
    TransactionEvent,
    FraudAlert,
    ReviewCase,
    DatasetRecord,
    CaseTransactionLink,
)
from ..schemas.analytics import TransactionFilterParams
from ..preprocessing.schema import FEATURE_COLUMNS, EVALUATION_COLUMNS
from ..audit.logger import audit_logger


class InvestigationService:
    """Provides investigative querying, filtering, and deep forensic drilldown."""

    def query_transactions(
        self,
        params: TransactionFilterParams,
        db: Session,
    ) -> Dict[str, Any]:
        """
        Queries and filters transactions across batch scoring results and/or streaming events.
        Supports transaction_id search, review_status filtering, and unified batch+stream blending.
        """
        source = (params.source or "all").lower()
        include_batch = source in ("batch", "all") and not params.session_id
        include_stream = source in ("stream", "all") and not params.dataset_id and not params.job_id

        combined_items: List[Dict[str, Any]] = []
        total_batch = 0
        total_stream = 0
        offset = (params.page - 1) * params.page_size

        # Fetch enough records from each source to support unified pagination & sorting when source == "all"
        fetch_cap = params.page * params.page_size if (include_batch and include_stream) else params.page_size
        batch_offset = 0 if (include_batch and include_stream) else offset
        stream_offset = 0 if (include_batch and include_stream) else offset

        if include_batch:
            q_batch = db.query(BatchScoringResult)
            if params.transaction_id:
                term = f"%{params.transaction_id.strip()}%"
                q_batch = q_batch.filter(
                    or_(
                        BatchScoringResult.result_id.ilike(term),
                        BatchScoringResult.source_txn_id.ilike(term),
                    )
                )
            if params.dataset_id:
                q_batch = q_batch.filter(BatchScoringResult.dataset_id == params.dataset_id)
            if params.job_id:
                q_batch = q_batch.filter(BatchScoringResult.job_id == params.job_id)
            if params.decision:
                q_batch = q_batch.filter(BatchScoringResult.decision == params.decision.upper())
            if params.risk_tier:
                q_batch = q_batch.filter(BatchScoringResult.risk_tier == params.risk_tier.lower())
            if params.min_score is not None:
                q_batch = q_batch.filter(BatchScoringResult.score >= params.min_score)
            if params.max_score is not None:
                q_batch = q_batch.filter(BatchScoringResult.score <= params.max_score)
            if params.min_amount is not None:
                q_batch = q_batch.filter(BatchScoringResult.amount >= params.min_amount)
            if params.max_amount is not None:
                q_batch = q_batch.filter(BatchScoringResult.amount <= params.max_amount)
            if params.country:
                q_batch = q_batch.filter(BatchScoringResult.country == params.country)
            if params.category:
                q_batch = q_batch.filter(BatchScoringResult.category == params.category)
            if params.account_id:
                clean_acc = params.account_id.replace("acc:", "").strip()
                q_batch = q_batch.filter(BatchScoringResult.account_id == clean_acc)
            if params.merchant_id:
                clean_mer = params.merchant_id.replace("mer:", "").strip()
                q_batch = q_batch.filter(BatchScoringResult.merchant_id == clean_mer)
            if params.review_status:
                linked_txn_ids = (
                    db.query(CaseTransactionLink.transaction_id)
                    .join(ReviewCase, ReviewCase.case_id == CaseTransactionLink.case_id)
                    .filter(ReviewCase.status == params.review_status.upper())
                )
                q_batch = q_batch.filter(BatchScoringResult.result_id.in_(linked_txn_ids))

            total_batch = q_batch.count()
            sort_col = getattr(BatchScoringResult, params.sort_by or "score", BatchScoringResult.score)
            order_clause = desc(sort_col) if (params.sort_order or "desc").lower() == "desc" else asc(sort_col)
            batch_results = q_batch.order_by(order_clause).offset(batch_offset).limit(fetch_cap).all()

            batch_ids = [b.result_id for b in batch_results]
            case_status_map: Dict[str, Dict[str, str]] = {}
            if batch_ids:
                links = (
                    db.query(CaseTransactionLink, ReviewCase)
                    .join(ReviewCase, ReviewCase.case_id == CaseTransactionLink.case_id)
                    .filter(CaseTransactionLink.transaction_id.in_(batch_ids))
                    .all()
                )
                for tl, rc in links:
                    case_status_map[tl.transaction_id] = {
                        "case_id": rc.case_id,
                        "case_reference": rc.case_reference or rc.case_id,
                        "status": rc.status,
                    }

            for b in batch_results:
                d = b.to_dict()
                d["source_type"] = "batch"
                d["transaction_id"] = b.result_id
                d["fraud_score"] = b.score
                d["timestamp"] = d.get("created_at")
                c_info = case_status_map.get(b.result_id)
                d["linked_case_id"] = c_info["case_id"] if c_info else None
                d["linked_case_reference"] = c_info["case_reference"] if c_info else None
                d["review_status"] = c_info["status"] if c_info else "UNREVIEWED"
                combined_items.append(d)

        if include_stream:
            q_stream = db.query(TransactionEvent)
            if params.transaction_id:
                term = f"%{params.transaction_id.strip()}%"
                q_stream = q_stream.filter(
                    or_(
                        TransactionEvent.event_id.ilike(term),
                        TransactionEvent.source_txn_id.ilike(term),
                    )
                )
            if params.session_id:
                q_stream = q_stream.filter(TransactionEvent.session_id == params.session_id)
            if params.decision:
                q_stream = q_stream.filter(TransactionEvent.decision == params.decision.upper())
            if params.risk_tier:
                q_stream = q_stream.filter(TransactionEvent.risk_tier == params.risk_tier.lower())
            if params.min_score is not None:
                q_stream = q_stream.filter(TransactionEvent.score >= params.min_score)
            if params.max_score is not None:
                q_stream = q_stream.filter(TransactionEvent.score <= params.max_score)
            if params.min_amount is not None:
                q_stream = q_stream.filter(TransactionEvent.amount >= params.min_amount)
            if params.max_amount is not None:
                q_stream = q_stream.filter(TransactionEvent.amount <= params.max_amount)
            if params.country:
                q_stream = q_stream.filter(TransactionEvent.country == params.country)
            if params.category:
                q_stream = q_stream.filter(TransactionEvent.category == params.category)
            if params.account_id:
                clean_acc = params.account_id.replace("acc:", "").strip()
                q_stream = q_stream.filter(TransactionEvent.account_id == clean_acc)
            if params.merchant_id:
                clean_mer = params.merchant_id.replace("mer:", "").strip()
                q_stream = q_stream.filter(TransactionEvent.merchant_id == clean_mer)
            if params.review_status:
                q_stream = q_stream.join(FraudAlert, FraudAlert.event_id == TransactionEvent.event_id).filter(
                    FraudAlert.status == params.review_status.upper()
                )

            total_stream = q_stream.count()
            sort_col_name = params.sort_by or "score"
            if sort_col_name == "created_at":
                sort_col = TransactionEvent.ingestion_timestamp
            else:
                sort_col = getattr(TransactionEvent, sort_col_name, TransactionEvent.score)
            order_clause = desc(sort_col) if (params.sort_order or "desc").lower() == "desc" else asc(sort_col)
            stream_results = q_stream.order_by(order_clause).offset(stream_offset).limit(fetch_cap).all()

            for s in stream_results:
                d = s.to_dict()
                d["source_type"] = "stream"
                d["transaction_id"] = s.event_id
                d["fraud_score"] = s.score
                d["timestamp"] = d.get("ingestion_timestamp") or d.get("simulation_timestamp")
                al = s.alert
                cs = al.case if al else None
                d["linked_alert_id"] = al.alert_id if al else None
                d["linked_case_id"] = cs.case_id if cs else None
                d["linked_case_reference"] = (cs.case_reference or cs.case_id) if cs else None
                d["review_status"] = al.status if al else "UNREVIEWED"
                combined_items.append(d)

        total = total_batch + total_stream

        if include_batch and include_stream:
            sort_key = params.sort_by or "score"
            reverse_sort = (params.sort_order or "desc").lower() == "desc"
            combined_items.sort(key=lambda x: x.get(sort_key) or 0, reverse=reverse_sort)
            items = combined_items[offset: offset + params.page_size]
        else:
            items = combined_items

        total_pages = max(1, (total + params.page_size - 1) // params.page_size)

        return {
            "total": total,
            "page": params.page,
            "page_size": params.page_size,
            "total_pages": total_pages,
            "items": items,
        }

    def get_transaction_detail(self, txn_id: str, db: Session) -> Optional[Dict[str, Any]]:
        """
        Deep forensic retrieval for a single transaction.
        Checks BatchScoringResult first, then TransactionEvent.
        """
        batch_res = db.query(BatchScoringResult).filter(
            or_(BatchScoringResult.result_id == txn_id, BatchScoringResult.source_txn_id == txn_id)
        ).first()
        if batch_res:
            return self._build_batch_detail(batch_res, db)

        stream_res = db.query(TransactionEvent).filter(
            or_(TransactionEvent.event_id == txn_id, TransactionEvent.source_txn_id == txn_id)
        ).first()
        if stream_res:
            return self._build_stream_detail(stream_res, db)

        return None

    def _extract_batch_row_features(self, res: BatchScoringResult, db: Session) -> Dict[str, Any]:
        """Reads the source CSV row for complete 22-feature reconstruction (excluding labels/historical outputs)."""
        fallback = {
            "amount": res.amount,
            "country": res.country,
            "category": res.category,
            "account_id": res.account_id,
            "merchant_id": res.merchant_id,
        }
        ds = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == res.dataset_id).first()
        if not ds or not ds.file_path or not os.path.exists(ds.file_path):
            return fallback

        try:
            # Read only the target row via skiprows for bounded latency/memory
            skip_n = res.row_index
            row_df = pd.read_csv(
                ds.file_path,
                skiprows=range(1, skip_n + 1) if skip_n > 0 else None,
                nrows=1,
                low_memory=False,
            )
            if row_df.empty:
                return fallback
            raw_dict = row_df.iloc[0].to_dict()
            clean: Dict[str, Any] = {}
            excluded = EVALUATION_COLUMNS | {"is_fraud", "fraud_label", "ground_truth", "decision"}
            for k, v in raw_dict.items():
                if k in excluded:
                    continue
                if pd.notna(v):
                    clean[k] = v.item() if hasattr(v, "item") else v
            return clean or fallback
        except Exception as exc:
            audit_logger.warning(f"Failed CSV feature lookup for {res.result_id}: {exc}")
            return fallback

    def _get_linked_cases_for_txn(self, txn_ids: List[str], db: Session) -> List[Dict[str, Any]]:
        if not txn_ids:
            return []
        links = db.query(CaseTransactionLink).filter(CaseTransactionLink.transaction_id.in_(txn_ids)).all()
        seen: Dict[str, Dict[str, Any]] = {}
        for l in links:
            if l.case and l.case.case_id not in seen:
                seen[l.case.case_id] = l.case.to_dict()
        return list(seen.values())

    def _get_related_transactions(
        self,
        account_id: Optional[str],
        merchant_id: Optional[str],
        exclude_id: str,
        db: Session,
        limit: int = 12,
    ) -> List[Dict[str, Any]]:
        if not account_id and not merchant_id:
            return []
        related: List[Dict[str, Any]] = []
        filters_b = []
        filters_s = []
        if account_id:
            filters_b.append(BatchScoringResult.account_id == account_id)
            filters_s.append(TransactionEvent.account_id == account_id)
        if merchant_id:
            filters_b.append(BatchScoringResult.merchant_id == merchant_id)
            filters_s.append(TransactionEvent.merchant_id == merchant_id)

        for b in (
            db.query(BatchScoringResult)
            .filter(or_(*filters_b), BatchScoringResult.result_id != exclude_id)
            .order_by(BatchScoringResult.score.desc())
            .limit(limit // 2)
            .all()
        ):
            related.append({
                "transaction_id": b.result_id,
                "source_txn_id": b.source_txn_id,
                "source_type": "batch",
                "account_id": b.account_id,
                "merchant_id": b.merchant_id,
                "amount": b.amount,
                "score": b.score,
                "decision": b.decision,
                "risk_tier": b.risk_tier,
                "relation": "SHARED_ACCOUNT" if b.account_id == account_id else "SHARED_MERCHANT",
            })

        for s in (
            db.query(TransactionEvent)
            .filter(or_(*filters_s), TransactionEvent.event_id != exclude_id)
            .order_by(TransactionEvent.score.desc())
            .limit(limit // 2)
            .all()
        ):
            related.append({
                "transaction_id": s.event_id,
                "source_txn_id": s.source_txn_id,
                "source_type": "stream",
                "account_id": s.account_id,
                "merchant_id": s.merchant_id,
                "amount": s.amount,
                "score": s.score,
                "decision": s.decision,
                "risk_tier": s.risk_tier,
                "relation": "SHARED_ACCOUNT" if s.account_id == account_id else "SHARED_MERCHANT",
            })

        related.sort(key=lambda r: r["score"], reverse=True)
        return related[:limit]

    def _build_batch_detail(self, res: BatchScoringResult, db: Session) -> Dict[str, Any]:
        """Constructs detailed forensic payload for a batch scoring record."""
        raw_features = self._extract_batch_row_features(res, db)
        job = db.query(BatchScoringJob).filter(BatchScoringJob.job_id == res.job_id).first()
        model_id = job.model_id if job else "calibrated_model"

        graph_context = self._get_node_degree_context(res.account_id, res.merchant_id, db)
        linked_cases = self._get_linked_cases_for_txn([res.result_id, res.source_txn_id], db)
        related_txns = self._get_related_transactions(res.account_id, res.merchant_id, res.result_id, db)

        historical_output = None
        if res.historical_score is not None or res.historical_decision is not None:
            historical_output = {
                "historical_fraud_score": res.historical_score,
                "historical_decision": res.historical_decision,
                "provenance_note": "Supplied in source CSV upload. Strictly excluded from model inference.",
            }

        return {
            "transaction_id": res.result_id,
            "source_type": "batch",
            "dataset_or_session_id": res.dataset_id,
            "job_id": res.job_id,
            "row_index_or_seq": res.row_index,
            "source_txn_id": res.source_txn_id,
            "account_id": res.account_id,
            "merchant_id": res.merchant_id,
            "amount": res.amount,
            "hour": raw_features.get("hour"),
            "country": res.country,
            "category": res.category,
            "prediction_timestamp": res.created_at.isoformat() if res.created_at else None,
            "raw_features": raw_features,
            "model_id": model_id,
            "score": res.score,
            "score_semantics": res.score_semantics,
            "decision": res.decision,
            "risk_tier": res.risk_tier,
            "latency_ms": res.latency_ms,
            "is_calibrated": model_id == "calibrated_model",
            "prediction_vs_confirmed_note": "Model score and decision are automated statistical estimates, NOT investigator-confirmed fraud.",
            "historical_output": historical_output,
            "ground_truth_label": res.ground_truth_label,
            "ground_truth_disclosure": "Strictly evaluation-only. Isolated from inference features.",
            "linked_alert": None,
            "linked_case": linked_cases[0] if linked_cases else None,
            "linked_cases": linked_cases,
            "related_transactions": related_txns,
            "graph_context": graph_context,
        }

    def _build_stream_detail(self, ev: TransactionEvent, db: Session) -> Dict[str, Any]:
        """Constructs detailed forensic payload for a streamed transaction event."""
        if ev.full_features_json:
            meta = json.loads(ev.full_features_json)
        elif ev.raw_metadata:
            meta = json.loads(ev.raw_metadata)
        else:
            meta = {}

        alert_dict = ev.alert.to_dict() if ev.alert else None
        case_dict = ev.alert.case.to_dict() if ev.alert and ev.alert.case else None
        linked_cases = self._get_linked_cases_for_txn([ev.event_id, ev.source_txn_id], db)
        if case_dict and all(c["case_id"] != case_dict["case_id"] for c in linked_cases):
            linked_cases.insert(0, case_dict)

        graph_context = self._get_node_degree_context(ev.account_id, ev.merchant_id, db)
        related_txns = self._get_related_transactions(ev.account_id, ev.merchant_id, ev.event_id, db)

        return {
            "transaction_id": ev.event_id,
            "source_type": "stream",
            "dataset_or_session_id": ev.session_id,
            "row_index_or_seq": ev.sequence,
            "source_txn_id": ev.source_txn_id,
            "account_id": ev.account_id,
            "merchant_id": ev.merchant_id,
            "amount": ev.amount,
            "hour": ev.hour,
            "country": ev.country,
            "category": ev.category,
            "prediction_timestamp": ev.prediction_timestamp.isoformat() if ev.prediction_timestamp else None,
            "raw_features": meta,
            "model_id": ev.model_id,
            "score": ev.score,
            "score_semantics": ev.score_semantics,
            "decision": ev.decision,
            "risk_tier": ev.risk_tier,
            "latency_ms": ev.latency_ms,
            "is_calibrated": ev.is_calibrated,
            "prediction_vs_confirmed_note": "Model score and decision are automated statistical estimates, NOT investigator-confirmed fraud.",
            "historical_output": None,
            "ground_truth_label": ev.ground_truth_label,
            "ground_truth_disclosure": "Strictly evaluation-only. Isolated from inference features.",
            "linked_alert": alert_dict,
            "linked_case": case_dict or (linked_cases[0] if linked_cases else None),
            "linked_cases": linked_cases,
            "related_transactions": related_txns,
            "graph_context": graph_context,
        }

    def _get_node_degree_context(
        self,
        account_id: Optional[str],
        merchant_id: Optional[str],
        db: Session,
    ) -> Dict[str, Any]:
        """Calculates contextual relationship counts for account and merchant."""
        context = {
            "account_id": account_id,
            "merchant_id": merchant_id,
            "account_txn_count": 0,
            "merchant_txn_count": 0,
        }
        if account_id:
            acc_count_batch = db.query(BatchScoringResult).filter(BatchScoringResult.account_id == account_id).count()
            acc_count_stream = db.query(TransactionEvent).filter(TransactionEvent.account_id == account_id).count()
            context["account_txn_count"] = acc_count_batch + acc_count_stream

        if merchant_id:
            mer_count_batch = db.query(BatchScoringResult).filter(BatchScoringResult.merchant_id == merchant_id).count()
            mer_count_stream = db.query(TransactionEvent).filter(TransactionEvent.merchant_id == merchant_id).count()
            context["merchant_txn_count"] = mer_count_batch + mer_count_stream

        return context
