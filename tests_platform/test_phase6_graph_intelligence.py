"""
Phase 6B Graph Intelligence Correctness, Analytics, Scope Isolation & Synthetic Dataset Tests.
Uses isolated tmp_path SQLite databases and temp directories so operational data is untouched.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from fraud_platform.analytics.graph_analytics import GraphAnalyticsEngine
from fraud_platform.api.app import app
from fraud_platform.api.security import rate_limiter
from fraud_platform.config import settings
from fraud_platform.db.models import (
    Base,
    DatasetRecord,
    BatchScoringJob,
    BatchScoringResult,
    TransactionEvent,
)
from fraud_platform.db.session import get_db


SYNTHETIC_CSV_PATH = Path(__file__).resolve().parent.parent / "models_fraud" / "test_synthetic_transactions (1).csv"


def _make_dataset_record(dataset_id: str, csv_path: Path, row_count: int, col_count: int, columns: list[str]) -> DatasetRecord:
    return DatasetRecord(
        dataset_id=dataset_id,
        filename=csv_path.name,
        file_path=str(csv_path),
        sha256_checksum="test_sha256_" + dataset_id,
        file_size_bytes=csv_path.stat().st_size if csv_path.exists() else 0,
        row_count=row_count,
        column_count=col_count,
        columns=json.dumps(columns),
        has_labels=False,
        has_historical_predictions=False,
    )


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    db_file = tmp_path / "test_phase6_graph.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    uploads_dir = tmp_path / "uploads"
    exports_dir = tmp_path / "exports"
    reports_dir = tmp_path / "reports"
    uploads_dir.mkdir()
    exports_dir.mkdir()
    reports_dir.mkdir()

    monkeypatch.setattr(settings, "uploads_dir", uploads_dir)
    monkeypatch.setattr(settings, "exports_dir", exports_dir)
    monkeypatch.setattr(settings, "reports_dir", reports_dir)
    monkeypatch.setattr(settings, "auth_required", False)
    rate_limiter.reset()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    db = TestingSession()
    try:
        yield {"client": client, "db": db, "tmp_path": tmp_path, "uploads_dir": uploads_dir}
    finally:
        db.close()
        app.dependency_overrides.clear()
        engine.dispose()


def test_repeated_relationships_shared_merchant_and_path():
    engine = GraphAnalyticsEngine()
    df = pd.DataFrame([
        {"txn_id": "t1", "account_id": "A1", "merchant_id": "M1", "amount": 100.0, "score": 0.90, "decision": "FRAUD", "timestamp": "2026-01-01T10:00:00Z"},
        {"txn_id": "t2", "account_id": "A1", "merchant_id": "M1", "amount": 250.0, "score": 0.85, "decision": "FRAUD", "timestamp": "2026-01-01T11:00:00Z"},
        {"txn_id": "t3", "account_id": "A2", "merchant_id": "M1", "amount": 50.0, "score": 0.12, "decision": "REAL", "timestamp": "2026-01-01T12:00:00Z"},
    ])
    G = engine.build_graph_from_dataframe(df)
    summary = engine.get_summary()
    assert summary["total_nodes"] == 3  # acc:A1, acc:A2, mer:M1
    assert summary["total_edges"] == 2
    assert summary["total_transactions"] == 3

    edge_a1_m1 = G["acc:A1"]["mer:M1"]
    assert edge_a1_m1["edge_id"] == "edge:acc:A1->mer:M1"
    assert edge_a1_m1["transaction_count"] == 2
    assert edge_a1_m1["total_amount"] == pytest.approx(350.0)
    assert set(edge_a1_m1["transaction_ids"]) == {"t1", "t2"}
    assert edge_a1_m1["first_observed"] == "2026-01-01T10:00:00Z"
    assert edge_a1_m1["last_observed"] == "2026-01-01T11:00:00Z"

    # Shared neighbor: A1 and A2 share merchant M1
    nb = engine.get_node_neighborhood("acc:A1", hop_depth=1)
    assert any(p["node_id"] == "acc:A2" and p["shared_counterparty_count"] == 1 for p in nb["shared_neighbors"])
    assert nb["transaction_concentration"]["top_counterparty_amount_share"] == pytest.approx(1.0)

    # Shortest path A1 -> M1 -> A2
    path = engine.find_shortest_path("A1", "A2")
    assert path["found"] is True
    assert path["path_length"] == 2
    assert path["path_node_ids"] == ["acc:A1", "mer:M1", "acc:A2"]


def test_disconnected_isolated_duplicates_missing_and_empty():
    engine = GraphAnalyticsEngine()

    # Empty dataset
    engine.build_graph_from_dataframe(pd.DataFrame(columns=["txn_id", "account_id", "merchant_id", "amount"]))
    empty_sum = engine.get_summary()
    assert empty_sum["total_nodes"] == 0
    assert empty_sum["total_edges"] == 0
    assert empty_sum["connected_components"] == 0

    # Mixed edge cases:
    # - 2 disconnected components (A1-M1 and A2-M2)
    # - Duplicate (t1, A1, M1)
    # - Isolated account A_ISO (missing merchant_id) and isolated merchant M_ISO (missing account_id)
    # - Row missing both entity IDs
    df = pd.DataFrame([
        {"txn_id": "t1", "account_id": "A1", "merchant_id": "M1", "amount": 100.0, "score": 0.9, "decision": "FRAUD"},
        {"txn_id": "t1", "account_id": "A1", "merchant_id": "M1", "amount": 100.0, "score": 0.9, "decision": "FRAUD"},
        {"txn_id": "t2", "account_id": "A2", "merchant_id": "M2", "amount": 25.0, "score": 0.1, "decision": "REAL"},
        {"txn_id": "t3", "account_id": "A_ISO", "merchant_id": None, "amount": 10.0},
        {"txn_id": "t4", "account_id": "", "merchant_id": "M_ISO", "amount": 15.0},
        {"txn_id": "t5", "account_id": None, "merchant_id": None, "amount": 20.0},
    ])
    engine.build_graph_from_dataframe(df)
    summary = engine.get_summary()
    assert summary["total_transactions"] == 2  # t1 (deduped) and t2
    assert engine.duplicate_txn_ids_seen == 1
    assert engine.skipped_missing_entities == 3  # A_ISO, M_ISO, both-missing
    assert summary["isolated_nodes"] == 2  # acc:A_ISO and mer:M_ISO
    assert summary["connected_components"] == 4  # {A1,M1}, {A2,M2}, {A_ISO}, {M_ISO}
    assert any("lacked both account_id and merchant_id" in msg for msg in summary["data_limitations"])
    assert any("Deduplicated" in msg for msg in summary["data_limitations"])

    # No path across disconnected components
    no_path = engine.find_shortest_path("acc:A1", "acc:A2")
    assert no_path["found"] is False
    assert no_path["path_length"] == 0


def test_stable_node_ids_do_not_merge_entities():
    engine = GraphAnalyticsEngine()
    df = pd.DataFrame([
        {"txn_id": "t1", "account_id": "ACC_100", "merchant_id": "ACME_1", "amount": 40.0, "score": 0.8},
        {"txn_id": "t2", "account_id": "ACME_1", "merchant_id": "ACC_100", "amount": 60.0, "score": 0.2},
    ])
    engine.build_graph_from_dataframe(df)
    summary = engine.get_summary()
    # Distinct bipartite prefixes ensure an account ID never collides with a same-named merchant ID
    assert summary["account_nodes"] == 2
    assert summary["merchant_nodes"] == 2
    assert summary["total_nodes"] == 4
    assert "acc:ACC_100" in engine.graph.nodes
    assert "mer:ACC_100" in engine.graph.nodes


def test_large_graph_bounding_and_invalid_filters(isolated_env):
    client = isolated_env["client"]
    db = isolated_env["db"]

    rows = [
        {
            "txn_id": f"tx_{i}",
            "account_id": f"A_{i:03d}",
            "merchant_id": f"M_{i % 10:02d}",
            "amount": 50.0 + i,
            "country": "US",
            "category": "retail",
            "hour": 12,
        }
        for i in range(80)
    ]
    csv_path = isolated_env["uploads_dir"] / "large_test.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    ds = _make_dataset_record("ds_large_bound", csv_path, len(rows), 7, list(rows[0].keys()))
    db.add(ds)
    db.commit()

    res = client.post("/graph/build", json={"scope_type": "dataset", "scope_id": "ds_large_bound"})
    assert res.status_code == 200
    assert res.json()["total_nodes"] == 90

    # Bounding limit respected
    bounded = client.get("/graph/subgraph?max_nodes=25")
    assert bounded.status_code == 200
    assert len(bounded.json()["nodes"]) <= 25
    assert bounded.json()["truncated"] is True

    # Invalid filters return 400 / 422 cleanly
    assert client.get("/graph/subgraph?node_type=invalid_entity").status_code == 400
    assert client.get("/graph/subgraph?decision=FAKE_LABEL").status_code == 400
    assert client.get("/graph/subgraph?min_score=1.5").status_code == 422
    assert client.get("/graph/subgraph?min_amount=-5").status_code == 422
    assert client.get("/graph/subgraph?max_nodes=5000").status_code == 422
    assert client.get("/graph/export?format=xlsx").status_code == 422


def test_scope_isolation_dataset_job_stream_case(isolated_env):
    """Workflow F + strict isolation across Dataset A, Dataset B, Stream, and Case scopes."""
    client = isolated_env["client"]
    db = isolated_env["db"]

    csv_a = isolated_env["uploads_dir"] / "ds_a.csv"
    pd.DataFrame([
        {"txn_id": "txA1", "account_id": "ACC_A1", "merchant_id": "MER_A1", "amount": 500.0},
    ]).to_csv(csv_a, index=False)
    csv_b = isolated_env["uploads_dir"] / "ds_b.csv"
    pd.DataFrame([
        {"txn_id": "txB1", "account_id": "ACC_B1", "merchant_id": "MER_B1", "amount": 900.0},
    ]).to_csv(csv_b, index=False)

    db.add_all([
        _make_dataset_record("ds_a", csv_a, 1, 4, ["txn_id", "account_id", "merchant_id", "amount"]),
        _make_dataset_record("ds_b", csv_b, 1, 4, ["txn_id", "account_id", "merchant_id", "amount"]),
        BatchScoringJob(
            job_id="job_a", dataset_id="ds_a", model_id="calibrated_model", status="COMPLETED", total_rows=1, processed_rows=1
        ),
        BatchScoringResult(
            result_id="res_a1", job_id="job_a", dataset_id="ds_a", row_index=0, source_txn_id="txA1",
            account_id="ACC_A1", merchant_id="MER_A1", amount=500.0, country="US", category="tech",
            score=0.92, score_semantics="calibrated_probability", decision="FRAUD", risk_tier="very_high", latency_ms=1.2
        ),
        TransactionEvent(
            event_id="ev_stream_1", session_id="sess_1", sequence=1, source_txn_id="txS1",
            account_id="ACC_S1", merchant_id="MER_S1", amount=220.0, hour=14, country="GB", category="travel",
            model_id="calibrated_model", score=0.81, score_semantics="calibrated_probability",
            is_calibrated=True, decision="FRAUD", risk_tier="high", latency_ms=1.0,
            simulation_timestamp=datetime.now(timezone.utc),
        ),
    ])
    db.commit()

    # Build Dataset A -> only ACC_A1/MER_A1
    r1 = client.post("/graph/build", json={"scope_type": "dataset", "scope_id": "ds_a"})
    assert r1.status_code == 200
    assert r1.json()["scope_type"] == "dataset"
    assert r1.json()["scope_id"] == "ds_a"
    sub_a = client.get("/graph/subgraph").json()
    assert {n["raw_id"] for n in sub_a["nodes"]} == {"ACC_A1", "MER_A1"}

    # Build Dataset B -> ACC_A1 gone, only ACC_B1/MER_B1
    r2 = client.post("/graph/build", json={"scope_type": "dataset", "scope_id": "ds_b"})
    assert r2.status_code == 200
    sub_b = client.get("/graph/subgraph").json()
    assert {n["raw_id"] for n in sub_b["nodes"]} == {"ACC_B1", "MER_B1"}

    # Build Stream scope -> only ACC_S1/MER_S1
    r3 = client.post("/graph/build", json={"scope_type": "stream", "scope_id": "sess_1"})
    assert r3.status_code == 200
    sub_s = client.get("/graph/subgraph").json()
    assert {n["raw_id"] for n in sub_s["nodes"]} == {"ACC_S1", "MER_S1"}

    # Graph builds history recorded in DB
    builds = client.get("/graph/builds").json()
    assert len(builds) == 3

    # Build Case scope with explicit transaction
    case_res = client.post("/investigation/cases", json={
        "title": "Scoped Case Graph Check",
        "origin_type": "MANUAL",
        "transaction_ids": ["res_a1"],
        "account_ids": ["ACC_A1"],
        "merchant_ids": ["MER_A1"],
    })
    assert case_res.status_code == 201
    case_id = case_res.json()["case_id"]

    r4 = client.post("/graph/build", json={"scope_type": "case", "scope_id": case_id})
    assert r4.status_code == 200
    assert {n["raw_id"] for n in client.get("/graph/subgraph").json()["nodes"]} == {"ACC_A1", "MER_A1"}


def test_synthetic_csv_300_txn_and_full_corpus_topology_and_exports(isolated_env):
    """
    Verify both a 300-transaction slice and the full 5,500-row / 300-account synthetic dataset
    recompute real bipartite account-merchant connections (never reading CSV graph columns as topology)
    and support cluster detection, graph-to-case links, and JSON/CSV/GraphML export.
    """
    assert SYNTHETIC_CSV_PATH.exists(), f"Missing synthetic CSV at {SYNTHETIC_CSV_PATH}"
    df_full = pd.read_csv(SYNTHETIC_CSV_PATH)
    df_300 = df_full.head(300).copy()

    # Poison precomputed graph columns if present to prove topology ignores them
    for col in list(df_300.columns):
        if "graph" in col.lower() or "degree" in col.lower() or "cluster" in col.lower():
            df_300[col] = 0

    engine = GraphAnalyticsEngine()
    engine.build_graph_from_dataframe(df_300)
    sum_300 = engine.get_summary()
    expected_acc_300 = df_300["account_id"].nunique()
    expected_mer_300 = df_300["merchant_id"].nunique()
    assert sum_300["account_nodes"] == expected_acc_300
    assert sum_300["merchant_nodes"] == expected_mer_300
    assert sum_300["total_edges"] > 0
    assert sum_300["connected_components"] >= 1
    assert sum_300["community_count"] >= 1

    # Full dataset via Dataset + BatchScoringResult + API (all 5,500 rows / 300 accounts)
    db = isolated_env["db"]
    client = isolated_env["client"]
    ds = _make_dataset_record("ds_synth_full", SYNTHETIC_CSV_PATH, len(df_full), len(df_full.columns), list(df_full.columns))
    job = BatchScoringJob(
        job_id="job_synth_full",
        dataset_id="ds_synth_full",
        model_id="calibrated_model",
        status="COMPLETED",
        total_rows=len(df_full),
        processed_rows=len(df_full),
    )
    db.add(ds)
    db.add(job)
    batch_objs = [
        BatchScoringResult(
            result_id=f"sr_{i}",
            job_id="job_synth_full",
            dataset_id="ds_synth_full",
            row_index=i,
            source_txn_id=str(row["txn_id"]),
            account_id=str(row["account_id"]),
            merchant_id=str(row["merchant_id"]),
            amount=float(row["amount"]),
            country=str(row["country"]),
            category=str(row["category"]),
            score=float(row["fraud_score"]),
            score_semantics="calibrated_probability",
            decision=str(row["predicted_label"]).upper() if str(row["predicted_label"]).upper() in ("REAL", "UNCERTAIN", "FRAUD") else "UNCERTAIN",
            risk_tier=str(row["risk_tier"]),
            latency_ms=1.0,
        )
        for i, row in df_full.iterrows()
    ]
    db.bulk_save_objects(batch_objs)
    db.commit()

    build_res = client.post("/graph/build", json={"scope_type": "dataset", "scope_id": "ds_synth_full"})
    assert build_res.status_code == 200
    summary = build_res.json()
    assert summary["account_nodes"] == 300
    assert summary["merchant_nodes"] == 150
    assert summary["total_edges"] > 100
    assert summary["source_type"] == "batch_scored"

    clusters = client.get("/graph/suspicious-clusters?min_cluster_size=3&min_fraud_ratio=0.05").json()
    assert clusters["total_clusters_detected"] >= 1
    c0 = clusters["clusters"][0]
    assert len(c0["transaction_ids"]) > 0
    assert len(c0["account_ids"]) + len(c0["merchant_ids"]) > 0

    # Create case directly from cluster evidence
    case_res = client.post("/investigation/cases", json={
        "title": f"Synthetic Cluster {c0['cluster_id']}",
        "origin_type": "GRAPH_CLUSTER",
        "origin_ref": c0["cluster_id"],
        "account_ids": c0["account_ids"][:5],
        "merchant_ids": c0["merchant_ids"][:5],
        "transaction_ids": c0["transaction_ids"][:10],
        "cluster_id": c0["cluster_id"],
    })
    assert case_res.status_code == 201
    case_data = case_res.json()
    assert len(case_data["accounts"]) > 0
    assert len(case_data["transactions"]) > 0

    # Exports work cleanly
    exp_json = client.get("/graph/export?format=json")
    assert exp_json.status_code == 200
    parsed = json.loads(exp_json.text)
    assert len(parsed["nodes"]) == summary["total_nodes"]

    exp_csv = client.get("/graph/export?format=csv")
    assert exp_csv.status_code == 200
    assert "edge_id,source,target,relationship_type,transaction_count" in exp_csv.text

    exp_gml = client.get("/graph/export?format=graphml")
    assert exp_gml.status_code == 200
    assert "<graphml" in exp_gml.text
