"""
Graph Analytics & Suspicious Network Intelligence Engine (Phase 6B)
Bipartite Account-Merchant graph modeling using NetworkX.

Design guarantees:
- Recomputes topology strictly from actual transaction account_id and merchant_id identifiers
  (never treats precomputed CSV graph columns as authoritative topology).
- Supports explicit isolated scopes: dataset, batch job, stream session, and investigation case.
- Computes degree centrality, betweenness centrality, connected components, greedy-modularity
  communities, shared-neighbor overlap, transaction concentration, and shortest paths.
- Preserves full edge-to-transaction lineage, stable node/edge IDs, timestamps, and risk provenance.
- Persists GraphBuild metadata in SQLite for reproducibility and startup restoration.
"""
import io
import csv
import json
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Tuple, Set
import networkx as nx
import pandas as pd
from sqlalchemy.orm import Session

from ..config import settings
from ..db.models import (
    BatchScoringResult,
    BatchScoringJob,
    TransactionEvent,
    DatasetRecord,
    GraphBuild,
    FraudAlert,
    ReviewCase,
    CaseTransactionLink,
    CaseEntityLink,
    CaseAlertLink,
)
from ..audit.logger import audit_logger


def _sanitize_csv_cell(value: Any) -> Any:
    if isinstance(value, str) and len(value) > 0 and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


def _normalize_id(val: Any) -> Optional[str]:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "null"):
        return None
    return s


def _score_to_tier(score: float) -> str:
    if score <= 0.20:
        return "very_low"
    if score <= 0.40:
        return "low"
    if score <= 0.60:
        return "medium"
    if score <= 0.80:
        return "high"
    return "very_high"


def _score_to_decision(score: float) -> str:
    if score >= settings.fraud_threshold:
        return "FRAUD"
    if score <= settings.real_threshold:
        return "REAL"
    return "UNCERTAIN"


class GraphAnalyticsEngine:
    """Constructs, persists, and analyzes scoped bipartite transaction graphs using NetworkX."""

    def __init__(self):
        self.graph: nx.Graph = nx.Graph()
        self.last_dataset_id: Optional[str] = None
        self.active_build_id: Optional[str] = None
        self.active_scope_type: Optional[str] = None
        self.active_scope_id: Optional[str] = None
        self.active_job_id: Optional[str] = None
        self.active_case_id: Optional[str] = None
        self.active_source_type: Optional[str] = None
        self.skipped_missing_entities: int = 0
        self.duplicate_txn_ids_seen: int = 0
        self.total_transactions_ingested: int = 0
        self.data_limitations: List[str] = []
        self._node_centrality_deg: Dict[str, float] = {}
        self._node_centrality_bet: Dict[str, float] = {}
        self._node_community: Dict[str, int] = {}
        self._node_component: Dict[str, str] = {}
        self._components_list: List[List[str]] = []
        self._communities_list: List[List[str]] = []

        self.temporal_caveat = (
            "Graph topology is recomputed strictly from observed account_id and merchant_id identifiers "
            "within the selected scope. When explicit timestamps are unavailable, source sequence order "
            "serves strictly as an ordering approximation. Graph metrics and suspicious clusters represent "
            "exploratory investigative leads and do NOT constitute proof of criminal conspiracy."
        )

    def _reset_state(self):
        self.graph = nx.Graph()
        self.skipped_missing_entities = 0
        self.duplicate_txn_ids_seen = 0
        self.total_transactions_ingested = 0
        self.data_limitations = []
        self._node_centrality_deg = {}
        self._node_centrality_bet = {}
        self._node_community = {}
        self._node_component = {}
        self._components_list = []
        self._communities_list = []

    # ------------------------------------------------------------------
    # Graph Construction (Scoped & Backward-Compatible)
    # ------------------------------------------------------------------

    def build_graph(
        self,
        scope_type: str,
        scope_id: str,
        db: Session,
        job_id: Optional[str] = None,
        persist_record: bool = True,
    ) -> nx.Graph:
        """
        Builds a scoped bipartite Account-Merchant graph.
        Supported scopes:
          - 'dataset': Latest completed BatchScoringJob for dataset_id, or raw uploaded CSV if unscored.
          - 'job': Specific BatchScoringJob results.
          - 'stream': Streamed TransactionEvent rows (scope_id='all' or specific session_id).
          - 'case': Transactions & entities linked to a ReviewCase (plus 1-hop DB transactions for those entities).
        """
        scope_type = scope_type.lower().strip()
        self._reset_state()
        self.active_build_id = f"gb_{uuid.uuid4().hex[:12]}"
        self.active_scope_type = scope_type
        self.active_scope_id = scope_id
        self.last_dataset_id = scope_id if scope_type == "dataset" else None
        self.active_job_id = job_id if scope_type == "job" else None
        self.active_case_id = scope_id if scope_type == "case" else None

        records: List[Dict[str, Any]] = []

        if scope_type == "dataset":
            ds = db.query(DatasetRecord).filter(DatasetRecord.dataset_id == scope_id).first()
            if not ds:
                raise ValueError(f"Dataset '{scope_id}' not found.")

            # Prefer explicit job_id or latest completed job for this dataset to avoid double-counting
            q_job = db.query(BatchScoringJob).filter(
                BatchScoringJob.dataset_id == scope_id,
                BatchScoringJob.status.in_(["COMPLETED", "COMPLETED_WITH_ERRORS"]),
            )
            if job_id:
                q_job = q_job.filter(BatchScoringJob.job_id == job_id)
            target_job = q_job.order_by(BatchScoringJob.created_at.desc()).first()

            if target_job:
                self.active_job_id = target_job.job_id
                self.active_source_type = "batch_scored"
                rows = (
                    db.query(BatchScoringResult)
                    .filter(
                        BatchScoringResult.dataset_id == scope_id,
                        BatchScoringResult.job_id == target_job.job_id,
                    )
                    .order_by(BatchScoringResult.row_index.asc())
                    .all()
                )
                for r in rows:
                    records.append({
                        "transaction_id": r.result_id,
                        "source_txn_id": r.source_txn_id,
                        "account_id": r.account_id,
                        "merchant_id": r.merchant_id,
                        "amount": r.amount,
                        "score": r.score,
                        "decision": r.decision,
                        "risk_tier": r.risk_tier,
                        "timestamp": r.created_at.isoformat() if r.created_at else None,
                        "seq": r.row_index,
                        "country": r.country,
                        "category": r.category,
                        "risk_provenance": "model_inference",
                    })
            else:
                # Build directly from uploaded CSV without fabricating model scores
                self.active_source_type = "uploaded_csv"
                import os
                if not os.path.exists(ds.file_path):
                    raise ValueError(f"Uploaded dataset file missing at '{ds.file_path}'.")
                df = pd.read_csv(ds.file_path, low_memory=False)
                records = self._records_from_dataframe(df, default_provenance="unscored_csv")
                self.data_limitations.append(
                    "Dataset has not been batch-scored yet. Topology is constructed from raw CSV account/merchant "
                    "identifiers; risk scores default to 0.0 (unscored) rather than trusting CSV historical outputs."
                )

        elif scope_type == "job":
            job = db.query(BatchScoringJob).filter(BatchScoringJob.job_id == scope_id).first()
            if not job:
                raise ValueError(f"Batch scoring job '{scope_id}' not found.")
            self.last_dataset_id = job.dataset_id
            self.active_job_id = job.job_id
            self.active_source_type = "batch_job"
            rows = (
                db.query(BatchScoringResult)
                .filter(BatchScoringResult.job_id == scope_id)
                .order_by(BatchScoringResult.row_index.asc())
                .all()
            )
            for r in rows:
                records.append({
                    "transaction_id": r.result_id,
                    "source_txn_id": r.source_txn_id,
                    "account_id": r.account_id,
                    "merchant_id": r.merchant_id,
                    "amount": r.amount,
                    "score": r.score,
                    "decision": r.decision,
                    "risk_tier": r.risk_tier,
                    "timestamp": r.created_at.isoformat() if r.created_at else None,
                    "seq": r.row_index,
                    "country": r.country,
                    "category": r.category,
                    "risk_provenance": "model_inference",
                })

        elif scope_type == "stream":
            self.active_source_type = "stream_events"
            q = db.query(TransactionEvent)
            if scope_id and scope_id.lower() != "all":
                q = q.filter(TransactionEvent.session_id == scope_id)
            events = q.order_by(TransactionEvent.ingestion_timestamp.asc()).all()
            for ev in events:
                records.append({
                    "transaction_id": ev.event_id,
                    "source_txn_id": ev.source_txn_id,
                    "account_id": ev.account_id,
                    "merchant_id": ev.merchant_id,
                    "amount": ev.amount,
                    "score": ev.score,
                    "decision": ev.decision,
                    "risk_tier": ev.risk_tier,
                    "timestamp": ev.simulation_timestamp.isoformat() if ev.simulation_timestamp else None,
                    "seq": ev.sequence,
                    "country": ev.country,
                    "category": ev.category,
                    "risk_provenance": "stream_inference",
                })

        elif scope_type == "case":
            case = db.query(ReviewCase).filter(ReviewCase.case_id == scope_id).first()
            if not case:
                raise ValueError(f"Investigation case '{scope_id}' not found.")
            self.active_source_type = "investigation_case"
            linked_txn_ids: Set[str] = set()
            for link in case.transaction_links:
                linked_txn_ids.add(link.transaction_id)
            if case.event_id:
                linked_txn_ids.add(case.event_id)
            for al_link in case.alert_links:
                if al_link.alert and al_link.alert.event_id:
                    linked_txn_ids.add(al_link.alert.event_id)

            linked_accounts: Set[str] = set()
            linked_merchants: Set[str] = set()
            for ent in case.entity_links:
                if ent.entity_type == "account":
                    linked_accounts.add(ent.entity_id)
                elif ent.entity_type == "merchant":
                    linked_merchants.add(ent.entity_id)

            if linked_txn_ids:
                batch_rows = db.query(BatchScoringResult).filter(
                    (BatchScoringResult.result_id.in_(linked_txn_ids))
                    | (BatchScoringResult.source_txn_id.in_(linked_txn_ids))
                ).all()
                for r in batch_rows:
                    records.append({
                        "transaction_id": r.result_id,
                        "source_txn_id": r.source_txn_id,
                        "account_id": r.account_id,
                        "merchant_id": r.merchant_id,
                        "amount": r.amount,
                        "score": r.score,
                        "decision": r.decision,
                        "risk_tier": r.risk_tier,
                        "timestamp": r.created_at.isoformat() if r.created_at else None,
                        "seq": r.row_index,
                        "country": r.country,
                        "category": r.category,
                        "risk_provenance": "model_inference",
                    })

                stream_rows = db.query(TransactionEvent).filter(
                    (TransactionEvent.event_id.in_(linked_txn_ids))
                    | (TransactionEvent.source_txn_id.in_(linked_txn_ids))
                ).all()
                for ev in stream_rows:
                    records.append({
                        "transaction_id": ev.event_id,
                        "source_txn_id": ev.source_txn_id,
                        "account_id": ev.account_id,
                        "merchant_id": ev.merchant_id,
                        "amount": ev.amount,
                        "score": ev.score,
                        "decision": ev.decision,
                        "risk_tier": ev.risk_tier,
                        "timestamp": ev.simulation_timestamp.isoformat() if ev.simulation_timestamp else None,
                        "seq": ev.sequence,
                        "country": ev.country,
                        "category": ev.category,
                        "risk_provenance": "stream_inference",
                    })

            # Also pull direct entity transactions if no explicit txn links or to enrich case context
            if linked_accounts or linked_merchants:
                seen_ids = {rec["transaction_id"] for rec in records}
                if linked_accounts:
                    for ev in db.query(TransactionEvent).filter(TransactionEvent.account_id.in_(linked_accounts)).limit(300).all():
                        if ev.event_id not in seen_ids:
                            seen_ids.add(ev.event_id)
                            records.append({
                                "transaction_id": ev.event_id,
                                "source_txn_id": ev.source_txn_id,
                                "account_id": ev.account_id,
                                "merchant_id": ev.merchant_id,
                                "amount": ev.amount,
                                "score": ev.score,
                                "decision": ev.decision,
                                "risk_tier": ev.risk_tier,
                                "timestamp": ev.simulation_timestamp.isoformat() if ev.simulation_timestamp else None,
                                "seq": ev.sequence,
                                "country": ev.country,
                                "category": ev.category,
                                "risk_provenance": "stream_inference",
                            })
                    for r in db.query(BatchScoringResult).filter(BatchScoringResult.account_id.in_(linked_accounts)).limit(300).all():
                        if r.result_id not in seen_ids:
                            seen_ids.add(r.result_id)
                            records.append({
                                "transaction_id": r.result_id,
                                "source_txn_id": r.source_txn_id,
                                "account_id": r.account_id,
                                "merchant_id": r.merchant_id,
                                "amount": r.amount,
                                "score": r.score,
                                "decision": r.decision,
                                "risk_tier": r.risk_tier,
                                "timestamp": r.created_at.isoformat() if r.created_at else None,
                                "seq": r.row_index,
                                "country": r.country,
                                "category": r.category,
                                "risk_provenance": "model_inference",
                            })
        else:
            raise ValueError(f"Unsupported graph scope_type '{scope_type}'. Use 'dataset', 'job', 'stream', or 'case'.")

        G = self._construct_bipartite_graph(records)

        if persist_record:
            summary = self.get_summary()
            clusters_info = self.find_suspicious_clusters(min_cluster_size=3, min_fraud_ratio=0.15)
            build_rec = GraphBuild(
                build_id=self.active_build_id,
                scope_type=scope_type,
                scope_id=scope_id,
                dataset_id=self.last_dataset_id,
                job_id=self.active_job_id,
                case_id=self.active_case_id,
                source_type=self.active_source_type or scope_type,
                node_count=summary["total_nodes"],
                edge_count=summary["total_edges"],
                account_count=summary["account_nodes"],
                merchant_count=summary["merchant_nodes"],
                connected_components=summary["connected_components"],
                density=summary["density"],
                suspicious_cluster_count=clusters_info["total_clusters_detected"],
                filters_json=json.dumps({}),
                summary_json=json.dumps(summary),
            )
            db.add(build_rec)
            db.commit()

        return G

    def build_graph_from_results(self, dataset_id: str, db: Session) -> nx.Graph:
        """Backward-compatible wrapper: builds scoped dataset graph."""
        return self.build_graph("dataset", dataset_id, db, persist_record=True)

    def _records_from_dataframe(self, df: pd.DataFrame, default_provenance: str = "dataframe") -> List[Dict[str, Any]]:
        records: List[Dict[str, Any]] = []
        for idx, row in df.iterrows():
            acc_id = _normalize_id(row.get("account_id"))
            mer_id = _normalize_id(row.get("merchant_id"))

            raw_score = row.get("score")
            if raw_score is None or pd.isna(raw_score):
                # Only treat explicit model score column in dataframe tests, or 0.0 for unscored CSV
                if default_provenance == "dataframe" and pd.notna(row.get("fraud_score")):
                    raw_score = row.get("fraud_score")
                else:
                    raw_score = 0.0
            score_val = float(raw_score) if pd.notna(raw_score) else 0.0

            if default_provenance == "unscored_csv":
                decision = "UNSCORED"
                risk_tier = "unscored"
            else:
                # Support existing dataframe unit tests that supply is_fraud / score
                is_fraud_flag = row.get("is_fraud")
                if pd.notna(is_fraud_flag):
                    decision = "FRAUD" if int(is_fraud_flag) == 1 else "REAL"
                else:
                    decision = _score_to_decision(score_val)
                risk_tier = _score_to_tier(score_val)

            ts_val = row.get("timestamp")
            ts_str = str(ts_val) if pd.notna(ts_val) else None
            amt_val = float(row.get("amount", 0.0)) if pd.notna(row.get("amount")) else 0.0
            txn_id = _normalize_id(row.get("txn_id")) or f"txn_{idx}"

            records.append({
                "transaction_id": txn_id,
                "source_txn_id": txn_id,
                "account_id": acc_id,
                "merchant_id": mer_id,
                "amount": amt_val,
                "score": score_val,
                "decision": decision,
                "risk_tier": risk_tier,
                "timestamp": ts_str,
                "seq": int(idx) if isinstance(idx, (int, float)) else len(records),
                "country": str(row.get("country", "UNKNOWN")) if pd.notna(row.get("country")) else "UNKNOWN",
                "category": str(row.get("category", "UNKNOWN")) if pd.notna(row.get("category")) else "UNKNOWN",
                "risk_provenance": default_provenance,
            })
        return records

    def build_graph_from_dataframe(self, df: pd.DataFrame) -> nx.Graph:
        """Constructs graph from a pandas DataFrame directly (preserves existing API & tests)."""
        self._reset_state()
        self.active_build_id = f"gb_df_{uuid.uuid4().hex[:8]}"
        self.active_scope_type = "dataframe"
        self.active_scope_id = "in_memory"
        self.active_source_type = "dataframe"
        records = self._records_from_dataframe(df, default_provenance="dataframe")
        return self._construct_bipartite_graph(records)

    def _construct_bipartite_graph(self, records: List[Dict[str, Any]]) -> nx.Graph:
        """Core bipartite graph builder with duplicate handling, analytics & centrality."""
        G = nx.Graph()
        seen_txn_keys: Set[Tuple[str, Optional[str], Optional[str]]] = set()

        for rec in records:
            acc_id = _normalize_id(rec.get("account_id"))
            mer_id = _normalize_id(rec.get("merchant_id"))
            txn_id = str(rec.get("transaction_id") or rec.get("source_txn_id") or "unknown")
            source_txn_id = str(rec.get("source_txn_id") or txn_id)

            if not acc_id and not mer_id:
                self.skipped_missing_entities += 1
                continue

            # Preserve isolated account or merchant if only one side is present
            if not acc_id or not mer_id:
                self.skipped_missing_entities += 1
                if acc_id:
                    acc_node = f"acc:{acc_id}"
                    if not G.has_node(acc_node):
                        G.add_node(
                            acc_node,
                            raw_id=acc_id,
                            node_id=acc_id,
                            node_type="account",
                            label=f"Account {acc_id}",
                            fraud_incident_count=0,
                            uncertain_incident_count=0,
                            total_txns=0,
                            total_amount=0.0,
                            max_risk_score=0.0,
                            score_sum=0.0,
                            risk_provenance=rec.get("risk_provenance", "unknown"),
                        )
                if mer_id:
                    mer_node = f"mer:{mer_id}"
                    if not G.has_node(mer_node):
                        G.add_node(
                            mer_node,
                            raw_id=mer_id,
                            node_id=mer_id,
                            node_type="merchant",
                            label=f"Merchant {mer_id}",
                            fraud_incident_count=0,
                            uncertain_incident_count=0,
                            total_txns=0,
                            total_amount=0.0,
                            max_risk_score=0.0,
                            score_sum=0.0,
                            risk_provenance=rec.get("risk_provenance", "unknown"),
                        )
                continue

            # Track exact duplicate transaction records (same txn_id + acc + mer)
            dedup_key = (txn_id, acc_id, mer_id)
            if dedup_key in seen_txn_keys:
                self.duplicate_txn_ids_seen += 1
                continue
            seen_txn_keys.add(dedup_key)

            self.total_transactions_ingested += 1
            acc_node = f"acc:{acc_id}"
            mer_node = f"mer:{mer_id}"
            amt = float(rec.get("amount") or 0.0)
            score = float(rec.get("score") or 0.0)
            decision = str(rec.get("decision") or "UNKNOWN")
            risk_tier = str(rec.get("risk_tier") or "unknown")
            ts_val = rec.get("timestamp")
            seq_val = rec.get("seq", 0)
            provenance = str(rec.get("risk_provenance") or "model_inference")

            for node_key, raw_val, n_type, lbl in (
                (acc_node, acc_id, "account", f"Account {acc_id}"),
                (mer_node, mer_id, "merchant", f"Merchant {mer_id}"),
            ):
                if not G.has_node(node_key):
                    G.add_node(
                        node_key,
                        raw_id=raw_val,
                        node_id=raw_val,
                        node_type=n_type,
                        label=lbl,
                        fraud_incident_count=0,
                        uncertain_incident_count=0,
                        total_txns=0,
                        total_amount=0.0,
                        max_risk_score=0.0,
                        score_sum=0.0,
                        risk_provenance=provenance,
                    )
                nd = G.nodes[node_key]
                nd["total_txns"] += 1
                nd["total_amount"] += amt
                nd["score_sum"] += score
                nd["max_risk_score"] = max(nd["max_risk_score"], score)
                if decision == "FRAUD":
                    nd["fraud_incident_count"] += 1
                elif decision == "UNCERTAIN":
                    nd["uncertain_incident_count"] += 1

            txn_entry = {
                "transaction_id": txn_id,
                "txn_id": source_txn_id,
                "source_txn_id": source_txn_id,
                "amount": round(amt, 2),
                "score": round(score, 4),
                "decision": decision,
                "risk_tier": risk_tier,
                "timestamp": ts_val,
                "seq": seq_val,
                "country": rec.get("country", "UNKNOWN"),
                "category": rec.get("category", "UNKNOWN"),
            }

            if G.has_edge(acc_node, mer_node):
                ed = G[acc_node][mer_node]
                ed["transaction_count"] += 1
                ed["total_amount"] += amt
                ed["score_sum"] += score
                ed["max_score"] = max(ed["max_score"], score)
                if decision == "FRAUD":
                    ed["fraud_count"] += 1
                ed["transaction_ids"].append(txn_id)
                ed["transactions"].append(txn_entry)
                if ts_val:
                    if not ed["first_observed"] or ts_val < ed["first_observed"]:
                        ed["first_observed"] = ts_val
                    if not ed["last_observed"] or ts_val > ed["last_observed"]:
                        ed["last_observed"] = ts_val
            else:
                edge_id = f"edge:{acc_node}->{mer_node}"
                G.add_edge(
                    acc_node,
                    mer_node,
                    edge_id=edge_id,
                    relationship_type="TRANSACTED_WITH",
                    transaction_count=1,
                    total_amount=amt,
                    score_sum=score,
                    max_score=score,
                    fraud_count=1 if decision == "FRAUD" else 0,
                    transaction_ids=[txn_id],
                    transactions=[txn_entry],
                    first_observed=ts_val,
                    last_observed=ts_val,
                    risk_provenance=provenance,
                )

        if self.skipped_missing_entities > 0:
            self.data_limitations.append(
                f"{self.skipped_missing_entities} record(s) lacked both account_id and merchant_id and could not form transaction edges."
            )
        if self.duplicate_txn_ids_seen > 0:
            self.data_limitations.append(
                f"Deduplicated {self.duplicate_txn_ids_seen} duplicate transaction record(s) with identical (txn_id, account_id, merchant_id)."
            )

        self.graph = G
        self._compute_topology_analytics()

        audit_logger.info(
            f"Constructed bipartite graph [{self.active_scope_type}:{self.active_scope_id}]: "
            f"nodes={G.number_of_nodes()} edges={G.number_of_edges()} txns={self.total_transactions_ingested}"
        )
        return G

    def _compute_topology_analytics(self):
        """Computes centrality, connected components, and community partitions."""
        G = self.graph
        n_nodes = G.number_of_nodes()
        if n_nodes == 0:
            return

        self._node_centrality_deg = nx.degree_centrality(G)
        if G.number_of_edges() > 0:
            k_sample = None if n_nodes <= 250 else 80
            self._node_centrality_bet = nx.betweenness_centrality(G, k=k_sample, seed=42)
        else:
            self._node_centrality_bet = {n: 0.0 for n in G.nodes()}

        comps = sorted(list(nx.connected_components(G)), key=len, reverse=True)
        self._components_list = [sorted(list(c)) for c in comps]
        for idx, c in enumerate(self._components_list):
            comp_id = f"comp_{idx + 1}"
            for node in c:
                self._node_component[node] = comp_id
                G.nodes[node]["component_id"] = comp_id

        if G.number_of_edges() > 0:
            try:
                comms = list(nx.community.greedy_modularity_communities(G))
                comms.sort(key=len, reverse=True)
                self._communities_list = [sorted(list(c)) for c in comms]
                for idx, c in enumerate(self._communities_list):
                    for node in c:
                        self._node_community[node] = idx + 1
                        G.nodes[node]["community_id"] = idx + 1
            except Exception:
                self._communities_list = self._components_list
                for idx, c in enumerate(self._communities_list):
                    for node in c:
                        self._node_community[node] = idx + 1
                        G.nodes[node]["community_id"] = idx + 1
        else:
            for idx, node in enumerate(G.nodes()):
                self._node_community[node] = idx + 1
                G.nodes[node]["community_id"] = idx + 1

        for n in G.nodes():
            G.nodes[n]["degree_centrality"] = round(float(self._node_centrality_deg.get(n, 0.0)), 6)
            G.nodes[n]["betweenness_centrality"] = round(float(self._node_centrality_bet.get(n, 0.0)), 6)

    # ------------------------------------------------------------------
    # Serialization Helpers
    # ------------------------------------------------------------------

    def _serialize_node(self, G: nx.Graph, n: str) -> Dict[str, Any]:
        d = G.nodes[n]
        total_txns = d.get("total_txns", 0)
        return {
            "id": n,
            "raw_id": d.get("raw_id", n.split(":", 1)[-1]),
            "label": d.get("label", n),
            "node_type": d.get("node_type", "unknown"),
            "degree": G.degree(n),
            "total_txns": total_txns,
            "total_amount": round(float(d.get("total_amount", 0.0)), 2),
            "fraud_incident_count": d.get("fraud_incident_count", 0),
            "uncertain_incident_count": d.get("uncertain_incident_count", 0),
            "max_risk_score": round(float(d.get("max_risk_score", 0.0)), 4),
            "avg_risk_score": round(float(d.get("score_sum", 0.0) / max(1, total_txns)), 4),
            "degree_centrality": round(float(self._node_centrality_deg.get(n, 0.0)), 5),
            "betweenness_centrality": round(float(self._node_centrality_bet.get(n, 0.0)), 5),
            "community_id": self._node_community.get(n),
            "component_id": self._node_component.get(n),
            "risk_provenance": d.get("risk_provenance", "unknown"),
        }

    def _serialize_edge(self, u: str, v: str, data: Dict[str, Any], include_txns: bool = True) -> Dict[str, Any]:
        txns = data.get("transactions", [])
        primary_txn = txns[0] if txns else {}
        txn_count = data.get("transaction_count", len(txns) or 1)
        total_amount = float(data.get("total_amount", 0.0))
        max_score = float(data.get("max_score", 0.0))
        fraud_count = int(data.get("fraud_count", 0))
        provenance = data.get("risk_provenance", "unknown")

        if provenance == "unscored_csv":
            decision = "UNSCORED"
            risk_tier = "unscored"
        elif fraud_count > 0 or max_score >= settings.fraud_threshold:
            decision = "FRAUD"
            risk_tier = _score_to_tier(max_score)
        else:
            decision = primary_txn.get("decision", _score_to_decision(max_score))
            risk_tier = primary_txn.get("risk_tier", _score_to_tier(max_score))

        txn_ids = data.get("transaction_ids") or [t.get("transaction_id", t.get("txn_id")) for t in txns if t]
        if not txn_ids and data.get("txn_id"):
            txn_ids = [data.get("txn_id")]

        return {
            "edge_id": data.get("edge_id", f"edge:{u}->{v}"),
            "source": u,
            "target": v,
            "relationship_type": data.get("relationship_type", "TRANSACTED_WITH"),
            "transaction_count": txn_count,
            "total_amount": round(total_amount, 2),
            "avg_amount": round(total_amount / max(1, txn_count), 2),
            "max_score": round(max_score, 4),
            "avg_score": round(float(data.get("score_sum", max_score)) / max(1, txn_count), 4),
            "fraud_count": fraud_count,
            "transaction_ids": txn_ids[:200],
            "transactions": txns[:100] if include_txns else [],
            "first_observed": data.get("first_observed"),
            "last_observed": data.get("last_observed"),
            "risk_provenance": provenance,
            # Backward-compatible fields
            "txn_id": primary_txn.get("txn_id", data.get("txn_id", "link")),
            "amount": round(total_amount, 2),
            "score": round(max_score, 4),
            "decision": decision,
            "risk_tier": risk_tier,
            "timestamp_or_seq": primary_txn.get("timestamp") or primary_txn.get("seq", 0),
        }

    # ------------------------------------------------------------------
    # Query & Analytics Methods
    # ------------------------------------------------------------------

    def get_summary(self) -> Dict[str, Any]:
        """Calculates global structural metrics and centrality rankings across the active graph."""
        G = self.graph
        if G.number_of_nodes() == 0:
            return {
                "build_id": self.active_build_id,
                "scope_type": self.active_scope_type,
                "scope_id": self.active_scope_id,
                "dataset_id": self.last_dataset_id,
                "job_id": self.active_job_id,
                "case_id": self.active_case_id,
                "source_type": self.active_source_type,
                "total_nodes": 0,
                "account_nodes": 0,
                "merchant_nodes": 0,
                "total_edges": 0,
                "total_transactions": 0,
                "isolated_nodes": 0,
                "density": 0.0,
                "connected_components": 0,
                "largest_component_size": 0,
                "community_count": 0,
                "avg_account_degree": 0.0,
                "avg_merchant_degree": 0.0,
                "max_account_degree": 0,
                "max_merchant_degree": 0,
                "top_central_accounts": [],
                "top_central_merchants": [],
                "skipped_missing_entities": self.skipped_missing_entities,
                "data_limitations": self.data_limitations,
                "temporal_boundary_note": self.temporal_caveat,
            }

        acc_nodes = [n for n, d in G.nodes(data=True) if d.get("node_type") == "account"]
        mer_nodes = [n for n, d in G.nodes(data=True) if d.get("node_type") == "merchant"]

        acc_degrees = [G.degree(n) for n in acc_nodes] if acc_nodes else [0]
        mer_degrees = [G.degree(n) for n in mer_nodes] if mer_nodes else [0]
        isolated = sum(1 for n in G.nodes() if G.degree(n) == 0)

        top_acc = sorted(
            [self._serialize_node(G, n) for n in acc_nodes],
            key=lambda x: (x["degree_centrality"], x["fraud_incident_count"]),
            reverse=True,
        )[:5]
        top_mer = sorted(
            [self._serialize_node(G, n) for n in mer_nodes],
            key=lambda x: (x["degree_centrality"], x["fraud_incident_count"]),
            reverse=True,
        )[:5]

        return {
            "build_id": self.active_build_id,
            "scope_type": self.active_scope_type,
            "scope_id": self.active_scope_id,
            "dataset_id": self.last_dataset_id,
            "job_id": self.active_job_id,
            "case_id": self.active_case_id,
            "source_type": self.active_source_type,
            "total_nodes": G.number_of_nodes(),
            "account_nodes": len(acc_nodes),
            "merchant_nodes": len(mer_nodes),
            "total_edges": G.number_of_edges(),
            "total_transactions": self.total_transactions_ingested,
            "isolated_nodes": isolated,
            "density": round(float(nx.density(G)), 6),
            "connected_components": len(self._components_list),
            "largest_component_size": len(self._components_list[0]) if self._components_list else 0,
            "community_count": len(self._communities_list),
            "avg_account_degree": round(float(sum(acc_degrees) / max(1, len(acc_nodes))), 2),
            "avg_merchant_degree": round(float(sum(mer_degrees) / max(1, len(mer_nodes))), 2),
            "max_account_degree": max(acc_degrees) if acc_degrees else 0,
            "max_merchant_degree": max(mer_degrees) if mer_degrees else 0,
            "top_central_accounts": top_acc,
            "top_central_merchants": top_mer,
            "skipped_missing_entities": self.skipped_missing_entities,
            "data_limitations": self.data_limitations,
            "temporal_boundary_note": self.temporal_caveat,
        }

    def search_nodes(
        self,
        query: str = "",
        node_type: Optional[str] = None,
        min_risk_score: Optional[float] = None,
        limit: int = 25,
    ) -> List[Dict[str, Any]]:
        """Searches account and merchant nodes by ID or label."""
        G = self.graph
        q = query.strip().lower()
        matches: List[Dict[str, Any]] = []
        for n, d in G.nodes(data=True):
            if node_type and d.get("node_type") != node_type.lower():
                continue
            if min_risk_score is not None and d.get("max_risk_score", 0.0) < min_risk_score:
                continue
            raw_id = str(d.get("raw_id", "")).lower()
            lbl = str(d.get("label", "")).lower()
            if not q or q in n.lower() or q in raw_id or q in lbl:
                matches.append(self._serialize_node(G, n))
        matches.sort(key=lambda x: (x["fraud_incident_count"], x["max_risk_score"], x["degree"]), reverse=True)
        return matches[:limit]

    def get_subgraph(
        self,
        node_type: Optional[str] = None,
        min_score: Optional[float] = None,
        min_amount: Optional[float] = None,
        decision: Optional[str] = None,
        community_id: Optional[int] = None,
        component_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        only_high_risk: bool = False,
        max_nodes: int = 200,
    ) -> Dict[str, Any]:
        """Returns a filtered, size-bounded subgraph safe for interactive Cytoscape rendering."""
        G = self.graph
        if G.number_of_nodes() == 0:
            return {
                "nodes": [],
                "links": [],
                "truncated": False,
                "total_matching_nodes": 0,
                "caveat": self.temporal_caveat,
            }

        # Filter edges first
        matching_edges = []
        for u, v, d in G.edges(data=True):
            serialized = self._serialize_edge(u, v, d, include_txns=True)
            if min_score is not None and serialized["max_score"] < min_score:
                continue
            if only_high_risk and serialized["max_score"] < settings.fraud_threshold:
                continue
            if min_amount is not None and serialized["total_amount"] < min_amount:
                continue
            if decision and serialized["decision"].upper() != decision.upper():
                continue
            if start_date and serialized["last_observed"] and serialized["last_observed"] < start_date:
                continue
            if end_date and serialized["first_observed"] and serialized["first_observed"] > end_date:
                continue
            if community_id is not None:
                if self._node_community.get(u) != community_id and self._node_community.get(v) != community_id:
                    continue
            if component_id is not None:
                if self._node_component.get(u) != component_id and self._node_component.get(v) != component_id:
                    continue
            matching_edges.append((u, v, serialized))

        # Prioritize high-risk and high-amount edges when bounding
        matching_edges.sort(key=lambda e: (e[2]["max_score"], e[2]["transaction_count"], e[2]["total_amount"]), reverse=True)

        selected_nodes: Set[str] = set()
        kept_links: List[Dict[str, Any]] = []
        for u, v, ed in matching_edges:
            if len(selected_nodes) >= max_nodes and (u not in selected_nodes or v not in selected_nodes):
                continue
            selected_nodes.add(u)
            selected_nodes.add(v)
            kept_links.append(ed)

        # Include isolated nodes if no edge filters are active and node matches
        if not (min_score or only_high_risk or min_amount or decision):
            for n, d in G.nodes(data=True):
                if len(selected_nodes) >= max_nodes:
                    break
                if community_id is not None and self._node_community.get(n) != community_id:
                    continue
                if component_id is not None and self._node_component.get(n) != component_id:
                    continue
                if G.degree(n) == 0:
                    selected_nodes.add(n)

        if node_type:
            selected_nodes = {n for n in selected_nodes if G.nodes[n].get("node_type") == node_type.lower()}
            kept_links = [l for l in kept_links if l["source"] in selected_nodes and l["target"] in selected_nodes]

        nodes_out = [self._serialize_node(G, n) for n in selected_nodes]
        nodes_out.sort(key=lambda x: (x["max_risk_score"], x["degree"]), reverse=True)

        return {
            "nodes": nodes_out,
            "links": kept_links,
            "truncated": len(matching_edges) > len(kept_links),
            "total_matching_nodes": len({u for u, _, _ in matching_edges} | {v for _, v, _ in matching_edges}),
            "caveat": self.temporal_caveat,
        }

    def _resolve_node(self, node_id: str) -> Optional[str]:
        G = self.graph
        if G.has_node(node_id):
            return node_id
        if not node_id.startswith(("acc:", "mer:")):
            for prefix in ("acc:", "mer:"):
                cand = f"{prefix}{node_id}"
                if G.has_node(cand):
                    return cand
        return None

    def get_node_neighborhood(
        self,
        node_id: str,
        hop_depth: int = 1,
        min_score: Optional[float] = None,
        decision: Optional[str] = None,
        max_nodes: int = 250,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """Extracts an ego-network subgraph with shared-neighbor analysis and case/alert links."""
        G = self.graph
        target_node = self._resolve_node(node_id)

        if not target_node:
            return {
                "root_node_id": node_id,
                "root_raw_id": node_id.split(":", 1)[-1],
                "root_node_type": "unknown",
                "hop_depth": hop_depth,
                "nodes": [],
                "links": [],
                "shared_neighbors": [],
                "transaction_concentration": None,
                "linked_alerts_count": 0,
                "linked_cases": [],
                "caveat": f"Node '{node_id}' not found in active graph.",
            }

        lengths = nx.single_source_shortest_path_length(G, target_node, cutoff=hop_depth)
        ordered_nodes = sorted(lengths.keys(), key=lambda n: (lengths[n], -G.nodes[n].get("max_risk_score", 0.0)))
        subgraph_nodes = ordered_nodes[:max_nodes]
        subgraph = G.subgraph(subgraph_nodes)

        nodes_list = [self._serialize_node(subgraph, n) for n in subgraph.nodes()]
        # Preserve global degree in node payload alongside subgraph connectivity
        for item in nodes_list:
            item["global_degree"] = G.degree(item["id"])

        links_list = []
        for u, v, data in subgraph.edges(data=True):
            edge_obj = self._serialize_edge(u, v, data, include_txns=True)
            if min_score is not None and edge_obj["max_score"] < min_score:
                continue
            if decision and edge_obj["decision"].upper() != decision.upper():
                continue
            links_list.append(edge_obj)

        # Shared-neighbor analysis (2-hop peers sharing >=1 counterparty)
        shared_neighbors = []
        direct_neighbors = set(G.neighbors(target_node))
        peer_counts: Dict[str, int] = {}
        for nbr in direct_neighbors:
            for peer in G.neighbors(nbr):
                if peer != target_node:
                    peer_counts[peer] = peer_counts.get(peer, 0) + 1
        for peer, shared_cnt in sorted(peer_counts.items(), key=lambda kv: kv[1], reverse=True)[:15]:
            pd_node = G.nodes[peer]
            shared_neighbors.append({
                "node_id": peer,
                "raw_id": pd_node.get("raw_id", peer),
                "node_type": pd_node.get("node_type", "unknown"),
                "shared_counterparty_count": shared_cnt,
                "max_risk_score": round(float(pd_node.get("max_risk_score", 0.0)), 4),
            })

        # Transaction concentration for root node
        root_edges = list(G.edges(target_node, data=True))
        total_root_amt = sum(d.get("total_amount", 0.0) for _, _, d in root_edges)
        total_root_txns = sum(d.get("transaction_count", 0) for _, _, d in root_edges)
        top_edge_amt = max((d.get("total_amount", 0.0) for _, _, d in root_edges), default=0.0)
        top_edge_txns = max((d.get("transaction_count", 0) for _, _, d in root_edges), default=0)
        concentration = {
            "counterparty_count": len(root_edges),
            "total_transactions": total_root_txns,
            "total_amount": round(float(total_root_amt), 2),
            "top_counterparty_txn_share": round(top_edge_txns / max(1, total_root_txns), 4),
            "top_counterparty_amount_share": round(top_edge_amt / max(1e-9, total_root_amt), 4) if total_root_amt > 0 else 0.0,
        }

        linked_alerts_count = 0
        linked_cases: List[Dict[str, Any]] = []
        if db is not None:
            raw_id = G.nodes[target_node].get("raw_id", "")
            n_type = G.nodes[target_node].get("node_type", "")
            linked_alerts_count, linked_cases = self._lookup_entity_alerts_and_cases(db, raw_id, n_type)

        root_type = G.nodes[target_node].get("node_type", "unknown")
        return {
            "root_node_id": target_node,
            "root_raw_id": G.nodes[target_node].get("raw_id", target_node),
            "root_node_type": root_type,
            "hop_depth": hop_depth,
            "nodes": nodes_list,
            "links": links_list,
            "shared_neighbors": shared_neighbors,
            "transaction_concentration": concentration,
            "linked_alerts_count": linked_alerts_count,
            "linked_cases": linked_cases,
            "caveat": self.temporal_caveat,
        }

    def _lookup_entity_alerts_and_cases(
        self,
        db: Session,
        raw_id: str,
        node_type: str,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        """Finds operational alerts and cases associated with an account or merchant ID."""
        if not raw_id:
            return 0, []
        if node_type == "merchant":
            ev_q = db.query(TransactionEvent.event_id).filter(TransactionEvent.merchant_id == raw_id)
        else:
            ev_q = db.query(TransactionEvent.event_id).filter(TransactionEvent.account_id == raw_id)
        ev_ids = [row[0] for row in ev_q.limit(500).all()]

        alerts_count = 0
        case_map: Dict[str, ReviewCase] = {}
        if ev_ids:
            alerts = db.query(FraudAlert).filter(FraudAlert.event_id.in_(ev_ids)).all()
            alerts_count = len(alerts)
            alert_ids = [a.alert_id for a in alerts]
            if alert_ids:
                for c in db.query(ReviewCase).filter(ReviewCase.alert_id.in_(alert_ids)).all():
                    case_map[c.case_id] = c
                for lnk in db.query(CaseAlertLink).filter(CaseAlertLink.alert_id.in_(alert_ids)).all():
                    if lnk.case:
                        case_map[lnk.case.case_id] = lnk.case

        # Also check explicit CaseEntityLink
        ent_links = (
            db.query(CaseEntityLink)
            .filter(CaseEntityLink.entity_type == node_type, CaseEntityLink.entity_id == raw_id)
            .all()
        )
        for el in ent_links:
            if el.case:
                case_map[el.case.case_id] = el.case

        return alerts_count, [c.to_dict() for c in list(case_map.values())[:20]]

    def find_shortest_path(self, source_id: str, target_id: str) -> Dict[str, Any]:
        """Finds the shortest path between two entities in the active graph."""
        G = self.graph
        src = self._resolve_node(source_id)
        tgt = self._resolve_node(target_id)
        if not src or not tgt:
            return {
                "found": False,
                "source_id": source_id,
                "target_id": target_id,
                "path_length": 0,
                "path_node_ids": [],
                "path_edge_ids": [],
                "nodes": [],
                "links": [],
                "message": "One or both entities were not found in the active graph.",
            }
        try:
            path = nx.shortest_path(G, source=src, target=tgt)
        except nx.NetworkXNoPath:
            return {
                "found": False,
                "source_id": src,
                "target_id": tgt,
                "path_length": 0,
                "path_node_ids": [],
                "path_edge_ids": [],
                "nodes": [],
                "links": [],
                "message": f"No transaction path connects '{src}' and '{tgt}'.",
            }

        nodes_out = [self._serialize_node(G, n) for n in path]
        links_out = []
        edge_ids = []
        for u, v in zip(path[:-1], path[1:]):
            ed = self._serialize_edge(u, v, G[u][v], include_txns=True)
            links_out.append(ed)
            edge_ids.append(ed["edge_id"])

        return {
            "found": True,
            "source_id": src,
            "target_id": tgt,
            "path_length": len(path) - 1,
            "path_node_ids": path,
            "path_edge_ids": edge_ids,
            "nodes": nodes_out,
            "links": links_out,
            "message": f"Connected via {len(path) - 1} hop(s).",
        }

    def get_components(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Returns connected component summaries sorted by size."""
        G = self.graph
        out = []
        for idx, comp_nodes in enumerate(self._components_list[:limit]):
            subG = G.subgraph(comp_nodes)
            accs = [n for n in comp_nodes if subG.nodes[n].get("node_type") == "account"]
            mers = [n for n in comp_nodes if subG.nodes[n].get("node_type") == "merchant"]
            total_txns = sum(d.get("transaction_count", 1) for _, _, d in subG.edges(data=True))
            total_amt = sum(d.get("total_amount", 0.0) for _, _, d in subG.edges(data=True))
            high_risk_txns = sum(
                d.get("transaction_count", 1)
                for _, _, d in subG.edges(data=True)
                if d.get("max_score", 0.0) >= settings.fraud_threshold
            )
            out.append({
                "component_id": f"comp_{idx + 1}",
                "node_count": len(comp_nodes),
                "edge_count": subG.number_of_edges(),
                "accounts_count": len(accs),
                "merchants_count": len(mers),
                "total_transactions": total_txns,
                "total_amount": round(float(total_amt), 2),
                "high_risk_txn_count": high_risk_txns,
                "fraud_ratio": round(high_risk_txns / max(1, total_txns), 4),
                "density": round(float(nx.density(subG)), 5),
                "sample_nodes": comp_nodes[:10],
            })
        return out

    def get_communities(self, limit: int = 30) -> List[Dict[str, Any]]:
        """Returns greedy-modularity community summaries."""
        G = self.graph
        out = []
        for idx, comm_nodes in enumerate(self._communities_list[:limit]):
            subG = G.subgraph(comm_nodes)
            accs = [n for n in comm_nodes if subG.nodes[n].get("node_type") == "account"]
            mers = [n for n in comm_nodes if subG.nodes[n].get("node_type") == "merchant"]
            total_txns = sum(d.get("transaction_count", 1) for _, _, d in subG.edges(data=True))
            total_amt = sum(d.get("total_amount", 0.0) for _, _, d in subG.edges(data=True))
            high_risk_txns = sum(
                d.get("transaction_count", 1)
                for _, _, d in subG.edges(data=True)
                if d.get("max_score", 0.0) >= settings.fraud_threshold
            )
            out.append({
                "community_id": idx + 1,
                "node_count": len(comm_nodes),
                "edge_count": subG.number_of_edges(),
                "accounts_count": len(accs),
                "merchants_count": len(mers),
                "total_transactions": total_txns,
                "total_amount": round(float(total_amt), 2),
                "high_risk_txn_count": high_risk_txns,
                "fraud_ratio": round(high_risk_txns / max(1, total_txns), 4),
                "density": round(float(nx.density(subG)), 5),
                "sample_nodes": comm_nodes[:10],
            })
        return out

    def find_suspicious_clusters(
        self,
        min_cluster_size: int = 3,
        min_fraud_ratio: float = 0.2,
        db: Optional[Session] = None,
    ) -> Dict[str, Any]:
        """
        Detects suspicious connected components and communities with elevated risk density.
        If the entire graph forms one giant connected component, inspects greedy-modularity
        communities inside it so dense sub-rings remain discoverable.
        """
        G = self.graph
        clusters: List[Dict[str, Any]] = []

        # Combine connected components with finer communities when a component is very large (> 35 nodes)
        candidate_groups: List[Tuple[str, List[str]]] = []
        for idx, comp_nodes in enumerate(self._components_list):
            if len(comp_nodes) < min_cluster_size:
                continue
            if len(comp_nodes) <= 35:
                candidate_groups.append((f"cluster_{idx + 1}", comp_nodes))
            else:
                sub = G.subgraph(comp_nodes)
                try:
                    sub_comms = list(nx.community.greedy_modularity_communities(sub))
                    sub_comms.sort(key=len, reverse=True)
                    for c_i, comm in enumerate(sub_comms):
                        if len(comm) >= min_cluster_size:
                            candidate_groups.append((f"cluster_{idx + 1}_c{c_i + 1}", sorted(list(comm))))
                except Exception:
                    candidate_groups.append((f"cluster_{idx + 1}", comp_nodes))

        for cluster_id, group_nodes in candidate_groups:
            subG = G.subgraph(group_nodes)
            accs = [n for n in group_nodes if subG.nodes[n].get("node_type") == "account"]
            mers = [n for n in group_nodes if subG.nodes[n].get("node_type") == "merchant"]

            total_txns = sum(d.get("transaction_count", 1) for _, _, d in subG.edges(data=True))
            total_amount = sum(d.get("total_amount", 0.0) for _, _, d in subG.edges(data=True))
            high_risk_txns = 0
            all_txn_ids: List[str] = []
            for _, _, d in subG.edges(data=True):
                if d.get("max_score", 0.0) >= settings.fraud_threshold:
                    high_risk_txns += d.get("transaction_count", 1)
                for tid in d.get("transaction_ids", []):
                    if len(all_txn_ids) < 200:
                        all_txn_ids.append(tid)

            fraud_ratio = round(float(high_risk_txns / max(1, total_txns)), 4)

            if fraud_ratio >= min_fraud_ratio or high_risk_txns >= 2:
                nodes_list = [self._serialize_node(subG, n) for n in subG.nodes()]
                links_list = [self._serialize_edge(u, v, d, include_txns=True) for u, v, d in subG.edges(data=True)]

                associated_alerts: List[Dict[str, Any]] = []
                associated_cases: List[Dict[str, Any]] = []
                if db is not None and all_txn_ids:
                    alerts_q = db.query(FraudAlert).filter(FraudAlert.event_id.in_(all_txn_ids)).limit(50).all()
                    associated_alerts = [a.to_dict() for a in alerts_q]
                    alert_ids = [a.alert_id for a in alerts_q]
                    case_map: Dict[str, ReviewCase] = {}
                    if alert_ids:
                        for c in db.query(ReviewCase).filter(ReviewCase.alert_id.in_(alert_ids)).all():
                            case_map[c.case_id] = c
                        for lnk in db.query(CaseAlertLink).filter(CaseAlertLink.alert_id.in_(alert_ids)).all():
                            if lnk.case:
                                case_map[lnk.case.case_id] = lnk.case
                    for cl in db.query(CaseEntityLink).filter(
                        CaseEntityLink.entity_type == "graph_cluster",
                        CaseEntityLink.entity_id == cluster_id,
                    ).all():
                        if cl.case:
                            case_map[cl.case.case_id] = cl.case
                    associated_cases = [c.to_dict() for c in case_map.values()]

                candidate_reason = (
                    f"Component/community exhibits elevated risk density: {fraud_ratio * 100:.1f}% of transactions "
                    f"meet or exceed fraud threshold ({high_risk_txns} high-risk transactions across {len(accs)} accounts "
                    f"and {len(mers)} merchants; density {nx.density(subG):.3f})."
                )

                clusters.append({
                    "cluster_id": cluster_id,
                    "node_count": len(group_nodes),
                    "edge_count": subG.number_of_edges(),
                    "accounts_count": len(accs),
                    "merchants_count": len(mers),
                    "total_transactions": total_txns,
                    "total_amount": round(float(total_amount), 2),
                    "density": round(float(nx.density(subG)), 5),
                    "high_risk_txn_count": high_risk_txns,
                    "fraud_ratio": fraud_ratio,
                    "flagged_ring_nodes": [n for n in group_nodes if subG.nodes[n].get("fraud_incident_count", 0) > 0],
                    "account_ids": [subG.nodes[n].get("raw_id", n) for n in accs],
                    "merchant_ids": [subG.nodes[n].get("raw_id", n) for n in mers],
                    "transaction_ids": all_txn_ids,
                    "associated_alerts": associated_alerts,
                    "associated_cases": associated_cases,
                    "nodes": nodes_list,
                    "links": links_list,
                    "candidate_reason": candidate_reason,
                })

        clusters.sort(key=lambda c: (c["fraud_ratio"], c["high_risk_txn_count"], c["node_count"]), reverse=True)

        return {
            "total_clusters_detected": len(clusters),
            "clusters": clusters[:25],
            "disclaimer": (
                "Candidate clusters represent topological density and shared high-risk model signals. "
                "They are investigative leads and do NOT constitute conclusive proof of coordinated fraud."
            ),
        }

    def export_graph(self, fmt: str = "json") -> Tuple[str, str, str]:
        """
        Exports active graph in 'json', 'csv' (formula-sanitized edge list), or 'graphml'.
        Returns: (content_str, media_type, filename)
        """
        fmt = fmt.lower().strip()
        scope_tag = f"{self.active_scope_type or 'graph'}_{self.active_scope_id or 'active'}"
        G = self.graph

        if fmt == "json":
            payload = {
                "summary": self.get_summary(),
                "nodes": [self._serialize_node(G, n) for n in G.nodes()],
                "links": [self._serialize_edge(u, v, d, include_txns=True) for u, v, d in G.edges(data=True)],
            }
            return json.dumps(payload, indent=2), "application/json", f"graph_{scope_tag}.json"

        if fmt == "csv":
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow([
                "edge_id", "source", "target", "relationship_type",
                "transaction_count", "total_amount", "max_score", "decision",
                "risk_tier", "fraud_count", "transaction_ids", "first_observed", "last_observed", "risk_provenance"
            ])
            for u, v, d in G.edges(data=True):
                ed = self._serialize_edge(u, v, d, include_txns=False)
                writer.writerow([
                    _sanitize_csv_cell(ed["edge_id"]),
                    _sanitize_csv_cell(ed["source"]),
                    _sanitize_csv_cell(ed["target"]),
                    _sanitize_csv_cell(ed["relationship_type"]),
                    ed["transaction_count"],
                    ed["total_amount"],
                    ed["max_score"],
                    _sanitize_csv_cell(ed["decision"]),
                    _sanitize_csv_cell(ed["risk_tier"]),
                    ed["fraud_count"],
                    _sanitize_csv_cell(";".join(ed["transaction_ids"])),
                    _sanitize_csv_cell(ed["first_observed"] or ""),
                    _sanitize_csv_cell(ed["last_observed"] or ""),
                    _sanitize_csv_cell(ed["risk_provenance"]),
                ])
            return buf.getvalue(), "text/csv", f"graph_edges_{scope_tag}.csv"

        if fmt == "graphml":
            # Build clean scalar-only GraphML copy (NetworkX GraphML forbids list/dict attributes)
            G_ml = nx.Graph()
            for n in G.nodes():
                sn = self._serialize_node(G, n)
                G_ml.add_node(
                    n,
                    raw_id=str(sn["raw_id"]),
                    node_type=str(sn["node_type"]),
                    label=str(sn["label"]),
                    degree=int(sn["degree"]),
                    fraud_incident_count=int(sn["fraud_incident_count"]),
                    max_risk_score=float(sn["max_risk_score"]),
                    degree_centrality=float(sn["degree_centrality"]),
                    betweenness_centrality=float(sn["betweenness_centrality"]),
                    community_id=int(sn["community_id"] or 0),
                    component_id=str(sn["component_id"] or ""),
                )
            for u, v, d in G.edges(data=True):
                ed = self._serialize_edge(u, v, d, include_txns=False)
                G_ml.add_edge(
                    u,
                    v,
                    edge_id=str(ed["edge_id"]),
                    transaction_count=int(ed["transaction_count"]),
                    total_amount=float(ed["total_amount"]),
                    max_score=float(ed["max_score"]),
                    decision=str(ed["decision"]),
                    transaction_ids=";".join(str(x) for x in ed["transaction_ids"]),
                )
            buf = io.BytesIO()
            nx.write_graphml(G_ml, buf)
            return buf.getvalue().decode("utf-8"), "application/xml", f"graph_{scope_tag}.graphml"

        raise ValueError(f"Unsupported export format '{fmt}'. Supported: json, csv, graphml.")

    def list_builds(self, db: Session, limit: int = 20) -> List[Dict[str, Any]]:
        rows = db.query(GraphBuild).order_by(GraphBuild.created_at.desc()).limit(limit).all()
        return [r.to_dict() for r in rows]

    def ensure_graph_loaded(self, db: Session) -> bool:
        """If in-memory graph is empty, restores the most recent GraphBuild from DB."""
        if self.graph.number_of_nodes() > 0:
            return True
        latest = db.query(GraphBuild).order_by(GraphBuild.created_at.desc()).first()
        if latest:
            try:
                self.build_graph(
                    latest.scope_type,
                    latest.scope_id,
                    db,
                    job_id=latest.job_id,
                    persist_record=False,
                )
                self.active_build_id = latest.build_id
                return True
            except Exception as exc:
                audit_logger.warning(f"Could not restore latest GraphBuild {latest.build_id}: {exc}")
        return False
