"""
Database Connection and Session Management
Configured for SQLite local development with full migration compatibility to PostgreSQL.
"""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from typing import Generator
from ..config import settings
from ..audit.logger import audit_logger

# SQLite requires check_same_thread=False when accessed across async thread pools
connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False
    connect_args["timeout"] = 30

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    pool_pre_ping=True
)

if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def init_db(target_engine=None):
    """Initializes tables in database and applies idempotent Phase 6 migrations."""
    eng = target_engine or engine
    from . import models  # Ensure all model declarations are registered
    from .migrations import run_migrations
    run_migrations(eng)
    audit_logger.info("Database tables and migrations initialized successfully.")

def get_db() -> Generator[Session, None, None]:
    """Dependency that provides a clean SQLAlchemy session per request/task."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
