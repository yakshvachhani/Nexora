"""SQLAlchemy engine and session management for Member 2 (ai_* tables only)."""

from __future__ import annotations

from typing import Generator
from urllib.parse import urlparse

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_settings, normalize_database_url


class Base(DeclarativeBase):
    """Declarative base strictly for Member 2 ai_* ORM models."""


def _postgres_connect_args(url: str) -> dict:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    args: dict = {}
    if host not in {"localhost", "127.0.0.1", "::1", ""} and "sslmode=" not in url.lower():
        args["sslmode"] = "require"
    if url.startswith("postgresql+psycopg://"):
        # Required for Supabase Supavisor transaction pooling (port 6543)
        args["prepare_threshold"] = None
    return args


def build_engine(database_url: str | None = None) -> Engine:
    settings = get_settings()
    url = normalize_database_url(database_url) if database_url else settings.effective_database_url
    kwargs: dict = {"pool_pre_ping": True, "future": True}

    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = settings.db_pool_size
        kwargs["max_overflow"] = settings.db_max_overflow
        kwargs["pool_recycle"] = settings.db_pool_recycle
        if url.startswith("postgresql"):
            pg_args = _postgres_connect_args(url)
            if pg_args:
                kwargs["connect_args"] = pg_args

    eng = create_engine(url, **kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return eng


settings = get_settings()
engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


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


def init_db() -> None:
    """Create only Member 2 ai_* tables declared under Base.metadata."""
    from backend.models import ai_models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    sync_postgres_sequences(engine)
