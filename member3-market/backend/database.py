"""SQLAlchemy 2.0 database engine, session management, and declarative Base."""
from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from urllib.parse import urlparse

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_settings, normalize_database_url


class Base(DeclarativeBase):
    pass


def _postgres_connect_args(url: str) -> dict:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    args: dict = {}
    if host not in {"localhost", "127.0.0.1", "::1", ""} and "sslmode=" not in url.lower():
        args["sslmode"] = "require"
    if url.startswith("postgresql+psycopg://"):
        # Required for Supabase Supavisor transaction pooling (port 6543)
        args["prepare_threshold"] = None
        args["connect_timeout"] = 10
        args["keepalives"] = 1
        args["keepalives_idle"] = 30
        args["keepalives_interval"] = 10
        args["keepalives_count"] = 3
    return args


def _build_engine(url: str) -> Engine:
    settings = get_settings()
    norm_url = normalize_database_url(url)
    kwargs: dict = {"future": True, "pool_pre_ping": True}
    if norm_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
    else:
        kwargs["pool_recycle"] = settings.db_pool_recycle
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
        if norm_url.startswith("postgresql"):
            pg_args = _postgres_connect_args(norm_url)
            if pg_args:
                kwargs["connect_args"] = pg_args
    eng = create_engine(norm_url, **kwargs)
    if norm_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_conn, _connection_record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA busy_timeout=15000")
            cur.close()
    return eng


_settings = get_settings()
engine: Engine = _build_engine(_settings.effective_database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def configure_database(url: str) -> Engine:
    """Reconfigure engine and SessionLocal (used primarily by tests)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _build_engine(url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return engine


def sync_postgres_sequences(db_engine: Engine | None = None) -> None:
    """Sync PostgreSQL SERIAL/IDENTITY sequences to MAX(id) after explicit-ID seeding."""
    target_engine = db_engine or engine
    if target_engine.dialect.name != "postgresql":
        return
    with target_engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            pk_cols = list(table.primary_key.columns)
            if len(pk_cols) == 1 and pk_cols[0].autoincrement:
                col_name = pk_cols[0].name
                seq_name = conn.execute(
                    text("SELECT pg_get_serial_sequence(:tbl, :col)"),
                    {"tbl": table.name, "col": col_name},
                ).scalar()
                if seq_name:
                    conn.execute(
                        text(
                            f'SELECT setval(:seq, COALESCE((SELECT MAX("{col_name}") FROM "{table.name}"), 1), '
                            f'EXISTS (SELECT 1 FROM "{table.name}"))'
                        ),
                        {"seq": seq_name},
                    )


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
