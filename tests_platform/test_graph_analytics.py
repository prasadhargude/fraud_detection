"""
Unit and Integration Tests for Graph Analytics (Phase 3)
Tests:
  - Bipartite Account-Merchant graph construction with NetworkX
  - Structural summary metrics (density, components, degree distributions)
  - Ego-network neighborhood extraction
  - Suspicious cluster / fraud ring candidate detection
  - Temporal boundary & non-criminality caveats
"""
import pytest
import pandas as pd
from fraud_platform.analytics.graph_analytics import GraphAnalyticsEngine

@pytest.fixture
def graph_engine():
    return GraphAnalyticsEngine()

@pytest.fixture
def sample_dataframe():
    data = [
        {"account_id": "A1", "merchant_id": "M1", "amount": 100.0, "score": 0.85, "is_fraud": 1, "txn_id": "T1"},
        {"account_id": "A1", "merchant_id": "M2", "amount": 150.0, "score": 0.75, "is_fraud": 1, "txn_id": "T2"},
        {"account_id": "A2", "merchant_id": "M1", "amount": 80.0, "score": 0.90, "is_fraud": 1, "txn_id": "T3"},
        {"account_id": "A3", "merchant_id": "M3", "amount": 25.0, "score": 0.05, "is_fraud": 0, "txn_id": "T4"},
        {"account_id": "A4", "merchant_id": "M3", "amount": 35.0, "score": 0.08, "is_fraud": 0, "txn_id": "T5"}
    ]
    return pd.DataFrame(data)

def test_build_graph_and_summary(graph_engine, sample_dataframe):
    G = graph_engine.build_graph_from_dataframe(sample_dataframe)

    # 4 accounts (A1, A2, A3, A4) + 3 merchants (M1, M2, M3) = 7 nodes
    assert G.number_of_nodes() == 7
    assert G.number_of_edges() == 5

    summary = graph_engine.get_summary()
    assert summary["total_nodes"] == 7
    assert summary["account_nodes"] == 4
    assert summary["merchant_nodes"] == 3
    assert summary["total_edges"] == 5
    assert summary["connected_components"] == 2  # (A1, A2, M1, M2) and (A3, A4, M3)
    assert summary["density"] > 0
    assert "temporal_boundary_note" in summary

def test_ego_network_neighborhood(graph_engine, sample_dataframe):
    graph_engine.build_graph_from_dataframe(sample_dataframe)

    # Ego network around Account A1
    res = graph_engine.get_node_neighborhood("A1", hop_depth=1)
    assert res["root_node_id"] == "acc:A1"
    assert res["root_node_type"] == "account"
    # A1 connected to M1 and M2
    assert len(res["links"]) == 2
    # Nodes in subgraph: A1, M1, M2
    node_ids = {n["id"] for n in res["nodes"]}
    assert "acc:A1" in node_ids
    assert "mer:M1" in node_ids
    assert "mer:M2" in node_ids

def test_find_suspicious_clusters(graph_engine, sample_dataframe):
    graph_engine.build_graph_from_dataframe(sample_dataframe)

    clusters_res = graph_engine.find_suspicious_clusters(min_cluster_size=3, min_fraud_ratio=0.5)
    assert clusters_res["total_clusters_detected"] >= 1
    top_cluster = clusters_res["clusters"][0]
    assert top_cluster["high_risk_txn_count"] >= 2
    assert top_cluster["fraud_ratio"] >= 0.5
    assert "disclaimer" in clusters_res
