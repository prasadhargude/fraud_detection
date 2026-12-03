"""
Database Schema Migrations (Idempotent, Non-Destructive)
Safely upgrades existing SQLite/SQL databases without losing operational records:
  - Adds missing columns to existing tables
  - Upgrades review_cases to allow nullable alert_id/event_id and enterprise fields
  - Backfills case_alerts and case_transactions from existing 1:1 review_cases
  - Creates new relational tables & indexes
"""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine
from ..audit.logger import audit_logger


def _table_exists(conn_or_engine, table_name: str) -> bool:
    inspector = inspect(conn_or_engine)
    return table_name in inspector.get_table_names()


def _get_columns(conn_or_engine, table_name: str) -> dict:
    inspector = inspect(conn_or_engine)
    if table_name not in inspector.get_table_names():
        return {}
    return {col["name"]: col for col in inspector.get_columns(table_name)}


def run_migrations(engine: Engine) -> None:
    """Executes all idempotent schema migrations and backfills."""
    from .session import Base
    from . import models  # noqa: F401 - ensure all ORM models are registered

    # 1. Create any brand-new tables first
    Base.metadata.create_all(bind=engine)

    with engine.begin() as conn:
        # 2. transaction_events: add full_features_json if missing
        te_cols = _get_columns(conn, "transaction_events")
        if te_cols and "full_features_json" not in te_cols:
            conn.execute(text("ALTER TABLE transaction_events ADD COLUMN full_features_json TEXT"))
            audit_logger.info("Migration: added transaction_events.full_features_json")

        # 3. generated_reports: add case_id and report_type if missing
        gr_cols = _get_columns(conn, "generated_reports")
        if gr_cols and "case_id" not in gr_cols:
            conn.execute(text("ALTER TABLE generated_reports ADD COLUMN case_id VARCHAR(64)"))
            audit_logger.info("Migration: added generated_reports.case_id")
        if gr_cols and "report_type" not in gr_cols:
            conn.execute(text("ALTER TABLE generated_reports ADD COLUMN report_type VARCHAR(32) DEFAULT 'dataset'"))
            audit_logger.info("Migration: added generated_reports.report_type")

        # 4. review_history: add event_type and metadata_json if missing
        rh_cols = _get_columns(conn, "review_history")
        if rh_cols and "event_type" not in rh_cols:
            conn.execute(text("ALTER TABLE review_history ADD COLUMN event_type VARCHAR(32) DEFAULT 'STATUS_CHANGE'"))
            audit_logger.info("Migration: added review_history.event_type")
        if rh_cols and "metadata_json" not in rh_cols:
            conn.execute(text("ALTER TABLE review_history ADD COLUMN metadata_json TEXT"))
            audit_logger.info("Migration: added review_history.metadata_json")

        # 5. review_cases: check if alert_id is NOT NULL or missing Phase 6 columns
        rc_cols = _get_columns(conn, "review_cases")
        if rc_cols:
            needs_rebuild = (
                rc_cols.get("alert_id", {}).get("nullable") is False
                or rc_cols.get("event_id", {}).get("nullable") is False
            )
            if needs_rebuild and engine.dialect.name == "sqlite":
                audit_logger.info("Migration: rebuilding review_cases table to support nullable alert_id/event_id and Phase 6 fields")
                conn.execute(text("PRAGMA foreign_keys=OFF"))
                conn.execute(text("""
                    CREATE TABLE review_cases_v2 (
                        case_id VARCHAR(64) NOT NULL PRIMARY KEY,
                        case_reference VARCHAR(64),
                        alert_id VARCHAR(64) UNIQUE,
                        event_id VARCHAR(64),
                        title VARCHAR(256),
                        summary TEXT,
                        status VARCHAR(32) NOT NULL DEFAULT 'PENDING_REVIEW',
                        priority VARCHAR(16) NOT NULL DEFAULT 'MEDIUM',
                        origin_type VARCHAR(32) NOT NULL DEFAULT 'ALERT',
                        origin_ref VARCHAR(128),
                        assignee VARCHAR(64),
                        disposition VARCHAR(64),
                        notes TEXT,
                        created_at DATETIME NOT NULL,
                        updated_at DATETIME NOT NULL,
                        closed_at DATETIME,
                        FOREIGN KEY(alert_id) REFERENCES fraud_alerts (alert_id)
                    )
                """))
                conn.execute(text("""
                    INSERT INTO review_cases_v2 (
                        case_id, case_reference, alert_id, event_id, title, summary,
                        status, priority, origin_type, origin_ref, assignee, disposition,
                        notes, created_at, updated_at, closed_at
                    )
                    SELECT
                        case_id,
                        'CASE-' || UPPER(SUBSTR(REPLACE(case_id, 'CASE_', ''), 1, 8)),
                        alert_id,
                        event_id,
                        'Alert Investigation: ' || COALESCE(alert_id, case_id),
                        notes,
                        status,
                        'MEDIUM',
                        'ALERT',
                        alert_id,
                        assignee,
                        CASE
                            WHEN status = 'CONFIRMED_FRAUD' THEN 'CONFIRMED_FRAUD'
                            WHEN status = 'CLEARED' THEN 'CLEARED_LEGITIMATE'
                            ELSE NULL
                        END,
                        notes,
                        created_at,
                        updated_at,
                        CASE WHEN status IN ('CONFIRMED_FRAUD', 'CLEARED', 'CLOSED') THEN updated_at ELSE NULL END
                    FROM review_cases
                """))
                conn.execute(text("DROP TABLE review_cases"))
                conn.execute(text("ALTER TABLE review_cases_v2 RENAME TO review_cases"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_review_cases_case_id ON review_cases (case_id)"))
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_review_cases_case_reference ON review_cases (case_reference)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_review_cases_alert_id ON review_cases (alert_id)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_review_cases_event_id ON review_cases (event_id)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_review_cases_status ON review_cases (status)"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_review_cases_priority ON review_cases (priority)"))
                conn.execute(text("PRAGMA foreign_keys=ON"))
            else:
                # Add any missing Phase 6 columns safely
                extra_cols = {
                    "case_reference": "VARCHAR(64)",
                    "title": "VARCHAR(256)",
                    "summary": "TEXT",
                    "priority": "VARCHAR(16) DEFAULT 'MEDIUM'",
                    "origin_type": "VARCHAR(32) DEFAULT 'ALERT'",
                    "origin_ref": "VARCHAR(128)",
                    "disposition": "VARCHAR(64)",
                    "closed_at": "DATETIME",
                }
                for col_name, col_def in extra_cols.items():
                    if col_name not in rc_cols:
                        conn.execute(text(f"ALTER TABLE review_cases ADD COLUMN {col_name} {col_def}"))
                        audit_logger.info(f"Migration: added review_cases.{col_name}")

        # 6. Backfill case_alerts and case_transactions for legacy review_cases rows
        if _table_exists(conn, "case_alerts") and _table_exists(conn, "review_cases"):
            conn.execute(text("""
                INSERT OR IGNORE INTO case_alerts (case_id, alert_id, added_by, added_at)
                SELECT case_id, alert_id, 'system_migration', created_at
                FROM review_cases
                WHERE alert_id IS NOT NULL
            """))

        if _table_exists(conn, "case_transactions") and _table_exists(conn, "review_cases"):
            conn.execute(text("""
                INSERT OR IGNORE INTO case_transactions (
                    case_id, transaction_id, source_type, source_txn_id, dataset_id, added_by, added_at
                )
                SELECT
                    rc.case_id,
                    rc.event_id,
                    'stream',
                    te.source_txn_id,
                    te.session_id,
                    'system_migration',
                    rc.created_at
                FROM review_cases rc
                LEFT JOIN transaction_events te ON te.event_id = rc.event_id
                WHERE rc.event_id IS NOT NULL
            """))

        # 7. Ensure missing case_references are populated
        if _table_exists(conn, "review_cases"):
            conn.execute(text("""
                UPDATE review_cases
                SET case_reference = 'CASE-' || UPPER(SUBSTR(REPLACE(case_id, 'CASE_', ''), 1, 8))
                WHERE case_reference IS NULL OR case_reference = ''
            """))

        # 8. Useful investigation indexes
        index_stmts = [
            "CREATE INDEX IF NOT EXISTS ix_batch_res_dataset_acc ON batch_scoring_results (dataset_id, account_id)",
            "CREATE INDEX IF NOT EXISTS ix_batch_res_dataset_mer ON batch_scoring_results (dataset_id, merchant_id)",
            "CREATE INDEX IF NOT EXISTS ix_txn_event_acc_mer ON transaction_events (account_id, merchant_id)",
            "CREATE INDEX IF NOT EXISTS ix_case_alerts_alert_id ON case_alerts (alert_id)",
            "CREATE INDEX IF NOT EXISTS ix_case_txns_txn_id ON case_transactions (transaction_id)",
            "CREATE INDEX IF NOT EXISTS ix_case_txns_source_txn_id ON case_transactions (source_txn_id)",
            "CREATE INDEX IF NOT EXISTS ix_case_entities_lookup ON case_entities (entity_type, entity_id)",
            "CREATE INDEX IF NOT EXISTS ix_graph_builds_scope ON graph_builds (scope_type, scope_id)",
        ]
        for stmt in index_stmts:
            try:
                conn.execute(text(stmt))
            except Exception as exc:
                audit_logger.warning(f"Index creation skipped ({stmt}): {exc}")
