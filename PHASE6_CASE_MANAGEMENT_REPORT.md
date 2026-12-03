# PHASE 6C — Relational Case Management & Investigation Workflow Report

**Project:** Fraud Intelligence Platform Enterprise v1.0  
**Modules:** `fraud_platform/db/models.py`, `fraud_platform/db/migrations.py`, `fraud_platform/analytics/case_manager.py`, `fraud_platform/stream/alert_manager.py`, `fraud_platform/analytics/investigation.py`, `fraud_platform/analytics/reporter.py`, `frontend/src/pages/AlertsCasesPage.tsx`, `frontend/src/components/investigation/TransactionDrawer.tsx`

---

## 1. Relational Schema & Non-Destructive SQLite Migration

All new investigation tables and columns were added cleanly to SQLite via idempotent `run_migrations(engine)` (`fraud_platform/db/migrations.py`), preserving 100% of existing historical records and adding SQLite WAL mode + `busy_timeout=30000`.

### Core Tables & Association Tables
1. **`review_cases` (`ReviewCase`)**: Extended cleanly while keeping backwards compatibility for `alert_id` (now nullable to support multi-alert, transaction, cluster, and manual cases) and `event_id`:
   - Added `case_reference` (`CASE-XXXXXXXX`), `title`, `summary`, `priority` (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), `origin_type` (`ALERT`, `MULTI_ALERT`, `TRANSACTION`, `GRAPH_CLUSTER`, `MANUAL`), `origin_ref`, `disposition`, `closed_at`.
2. **`case_alerts` (`CaseAlertLink`)**: Unique `(case_id, alert_id)` linking one or multiple alerts to an investigation case.
3. **`case_transactions` (`CaseTransactionLink`)**: Unique `(case_id, transaction_id)` linking batch or stream transactions cleanly.
4. **`case_entities` (`CaseEntityLink`)**: Unique `(case_id, entity_type, entity_id)` linking accounts, merchants, and graph clusters.
5. **`case_evidence` (`CaseEvidence`)**: Structured evidence attachments (`ALERT`, `TRANSACTION`, `ACCOUNT`, `MERCHANT`, `GRAPH_CLUSTER`) with JSON metadata and `added_by` attribution.
6. **`case_notes` (`CaseNote`)**: Immutable timestamped investigator notes.
7. **`review_history` (`ReviewHistory`)**: Extended with `event_type` (`CASE_CREATED`, `STATUS_TRANSITION`, `METADATA_UPDATED`, `NOTE_ADDED`, `EVIDENCE_LINKED`, `EVIDENCE_UNLINKED`) and `metadata_json`.
8. **`generated_reports` (`GeneratedReport`)**: Extended with `case_id` and `report_type` (`dataset` or `case`) for case investigation HTML dossiers.

### Verified Operational Database Migration Integrity (`fraud_platform.db`)
- `PRAGMA integrity_check`: `ok`
- Preserved rows & backfilled links: `review_cases=4,875`, `fraud_alerts=4,875`, `case_alerts=4,875`, `case_transactions=4,875`, `transaction_events=15,153`, `batch_scoring_results=16,500`, `review_history=4,900`.

---

## 2. Validated Case State Machine & Lifecycle

Implemented consistently across `CaseManager` (`fraud_platform/analytics/case_manager.py`) and `AlertManager` (`fraud_platform/stream/alert_manager.py`):

- **Supported Statuses (9):** `NEW`, `OPEN`, `PENDING_REVIEW`, `INVESTIGATING`, `UNDER_INVESTIGATION`, `ESCALATED`, `CONFIRMED_FRAUD`, `CLEARED`, `CLOSED`
- **Key Guardrails:**
  - Single-alert `ALERT` creation checks `CaseAlertLink` for an existing case on that alert and returns the existing case idempotently rather than creating duplicates.
  - Creating a case from `alert_ids` or `transaction_ids` automatically resolves linked `transaction_events` / `batch_scoring_results` and links discovered `account` and `merchant` entities into `case_entities`.
  - No automatic blind merging of unrelated cases purely because two transactions happen to share an account or merchant; analysts explicitly group alerts (`MULTI_ALERT`) or attach evidence (`POST /investigation/cases/{case_id}/evidence`).
  - Terminal dispositions (`CONFIRMED_FRAUD`, `CLEARED`, `CLOSED`) reject invalid regressions (e.g. `CONFIRMED_FRAUD -> PENDING_REVIEW` returns HTTP 400).
  - Transitioning case status synchronizes all linked `FraudAlert.status` rows (e.g., to `CONFIRMED_FRAUD` or `CLEARED`) and sets `closed_at` when entering `CLOSED`.
  - Validated Dispositions: `CONFIRMED_FRAUD`, `CLEARED_LEGITIMATE`, `FALSE_POSITIVE`, `INSUFFICIENT_EVIDENCE`, `REFERRED_TO_COMPLIANCE`, `CLOSED`.

---

## 3. Cross-Workstation Investigation Integration

- **Alerts & Cases (`AlertsCasesPage.tsx`)**:
  - Multi-select alerts in the Alerts Queue to open a grouped `MULTI_ALERT` case.
  - Linked case chips jump straight into the Case Investigation Workspace.
  - Full Case Investigation Workspace displays linked Alerts, Transactions (opening `TransactionDrawer`), Accounts & Merchants (linking into `GraphExplorerPage` and `TransactionsPage`), Evidence Items (with Add & Audited Unlink), Investigator Notes, Validated Transition buttons, Priority/Assignee/Disposition controls, Audit History timeline, and **Export Case Report** (`POST /investigation/cases/{case_id}/report` -> downloadable HTML dossier).
- **Transactions & Investigation Drawer (`investigation.py`, `TransactionDrawer.tsx`)**:
  - Reconstructs full 22 clean input features from source CSV at `row_index` for batch transactions and `full_features_json` for stream events while excluding ground-truth labels and historical predictions.
  - Surfacing `linked_cases` and `related_transactions` sharing the same account or merchant, plus direct deep-links to Graph Explorer (`?node_id=acc:<id>` / `?node_id=mer:<id>`), Alerts & Cases (`?case_id=<id>`), Explainability (`?txn_id=<id>`), and **Open Case from Transaction**.

