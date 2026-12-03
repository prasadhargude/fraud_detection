# PHASE 6B — Graph Intelligence Engine & Graph Explorer Report

**Project:** Fraud Intelligence Platform Enterprise v1.0  
**Module:** `fraud_platform/analytics/graph_analytics.py`, `fraud_platform/api/analytics_routes.py`, `fraud_platform/schemas/analytics.py`, `frontend/src/components/graph/CytoscapeGraph.tsx`, `frontend/src/pages/GraphExplorerPage.tsx`

---

## 1. Bipartite Data Model & Provenance Guarantees

The Graph Analytics Engine models transactions strictly as an undirected bipartite graph $G = (A \cup M, E)$ with zero fabricated edges:

- **Account Nodes (`acc:<raw_account_id>`)**: `node_id`, `raw_id`, `node_type="account"`, `label="Account <id>"`, `degree`, `degree_centrality`, `betweenness_centrality`, `community_id`, `component_id`, `total_txns`, `total_amount`, `max_risk_score`, `fraud_incident_count`, `uncertain_incident_count`, `risk_provenance`.
- **Merchant Nodes (`mer:<raw_merchant_id>`)**: `node_id`, `raw_id`, `node_type="merchant"`, `label="Merchant <id>"`, `degree`, centrality/community/component/risk metadata. Distinct `acc:` / `mer:` prefixes guarantee identical string identifiers across entity classes never collide or falsely merge.
- **Transaction Edges (`edge:acc:<acc_id>->mer:<mer_id>`)**: `edge_id`, `source`, `target`, `relationship_type="TRANSACTED_WITH"`, `transaction_count`, `total_amount`, `max_score`, `avg_score`, `decision`, `risk_tier`, `fraud_count`, `transaction_ids[]`, `transactions[]`, `first_observed`, `last_observed`, `risk_provenance`.

### Authoritative Topology Guarantee
- Graph structure is recomputed exclusively from actual `account_id` and `merchant_id` identifiers in the selected scope.
- Precomputed CSV columns (`acc_out_degree`, `mer_in_degree`, `shared_neighbors`, `pagerank_score`, `community_id`, `neighbor_fraud_rate`, etc.) are **never** used to construct edges or centrality.
- Duplicate exact transaction tuples `(transaction_id, account_id, merchant_id)` are deduplicated and reported in `data_limitations`.
- Rows missing one entity preserve an isolated node (`degree=0`); rows missing both are excluded and counted in `skipped_missing_entities` and `data_limitations`.

---

## 2. Explicit Scope Isolation & Persistence (`graph_builds`)

`GraphAnalyticsEngine.build_graph(scope_type, scope_id, db, job_id=None, persist_record=True)` prevents cross-dataset and cross-run pollution:

| Scope Type | Data Source Resolution | Provenance Tag |
|---|---|---|
| `dataset` | Prefers latest `COMPLETED` `BatchScoringJob` for `dataset_id` to prevent double-counting across re-runs; falls back to uploaded CSV if unscored | `batch_scored` or `unscored_csv` |
| `job` | Exact `BatchScoringResult` rows for `job_id` | `batch_scored` |
| `stream` | `TransactionEvent` rows (specific `session_id` or `all` live stream sessions) | `stream_inference` |
| `case` | Linked transactions (`case_transactions`) and linked entities (`case_entities`) for `case_id` | `investigation_case` |

Build lineage is persisted in SQLite table `graph_builds` (`GraphBuild`) and restored automatically on startup or API read via `ensure_graph_loaded(db)`.

---

## 3. Graph Analytics & Suspicious Cluster Detection

1. **Centrality Metrics**: `nx.degree_centrality(G)` and `nx.betweenness_centrality(G)` (sampled with `k=min(200, n)` for large graphs to preserve interactive responsiveness).
2. **Connected Components**: Sorted component breakdown (`comp_1`, `comp_2`, ...) with node/edge/account/merchant counts, transaction volume, amount, density, and `fraud_ratio`.
3. **Community Detection**: `nx.community.greedy_modularity_communities` for sub-ring discovery inside single giant connected components (`community_id=1..k`).
4. **Shared-Neighbor & Concentration Analysis**: Returned per selected node via `GET /graph/nodes/{node_id}/neighborhood`, computing 2-hop counterparty overlap (`shared_counterparty_count`) and top-counterparty transaction/amount share.
5. **Shortest Path**: Unweighted shortest bipartite path (`nx.shortest_path`) exposed via `GET /graph/path`.
6. **Suspicious Cluster Scoring**: Evaluates components and greedy communities meeting `min_cluster_size` and `min_fraud_ratio`, attaches live linked alerts and existing cases from SQLite, and states explicitly in `disclaimer` that clusters are investigative leads, not proof of confirmed fraud.

---

## 4. API Endpoints & Interactive Graph Explorer UI

- **Backend Endpoints** (`fraud_platform/api/analytics_routes.py`):
  - `POST /graph/build`
  - `GET /graph/builds`
  - `GET /graph/summary`
  - `GET /graph/search`
  - `GET /graph/subgraph` (filters: `node_type`, `min_score`, `min_amount`, `decision`, `community_id`, `component_id`, `start_date`, `end_date`, `only_high_risk`, `max_nodes`)
  - `GET /graph/nodes/{node_id}/neighborhood`
  - `GET /graph/path`
  - `GET /graph/components`
  - `GET /graph/communities`
  - `GET /graph/suspicious-clusters`
  - `GET /graph/export?format=json|csv|graphml` (CSV export applies formula-injection sanitization; GraphML export strips non-scalar list attributes cleanly)
- **Frontend UI** (`CytoscapeGraph.tsx` & `GraphExplorerPage.tsx`):
  - Distinct visual encoding: Accounts (`#38bdf8` circles / diamond-badged when suspicious), Merchants (`#fbbf24` hexagons), plus non-color shape/border thickness and `[ACC]`/`[MER]`/`[!]` indicators in labels and badges for accessibility.
  - Controls: Zoom +/-, Fit to Viewport, Reset Layout (`cose` / `concentric`), Search Accounts/Merchants, Shortest Path Highlighter, Attribute/Date/Risk Filters, Components/Communities/Suspicious Clusters tabs, Expand 1-hop/2-hop Neighborhood, Export (`JSON`, `CSV`, `GraphML`), Cross-Navigation to `/transactions` and `/alerts`, and **"Initiate Case from Cluster"** modal preserving underlying account IDs, merchant IDs, transaction IDs, and cluster evidence.

---

## 5. Verification Summary

- **Synthetic 300-Transaction Slice** (`models_fraud/test_synthetic_transactions (1).csv` `.head(300)` with precomputed CSV graph columns zeroed out): `nodes=308`, `edges=298`, `connected_components=27`, `community_count=39` verified in `51.89 ms`.
- **Full 5,500-Transaction / 300-Account Synthetic Corpus**: `nodes=450` (`account_nodes=300`, `merchant_nodes=150`), `edges=5060`, `total_transactions=5500`, `connected_components=1`, `community_count=4` verified both in automated tests (`test_phase6_graph_intelligence.py`) and live server build (`gb_9ec89b3055da`).

