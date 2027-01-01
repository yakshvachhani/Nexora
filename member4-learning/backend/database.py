"""SQLAlchemy database configuration and session management."""

from typing import Generator
from urllib.parse import urlparse

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import get_settings, normalize_database_url


class Base(DeclarativeBase):
    """Declarative base for all learn_ ORM models."""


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


def _build_engine(database_url: str) -> Engine:
    """Create SQLAlchemy engine tailored for Supabase PostgreSQL, MySQL 8, or SQLite."""
    cfg = get_settings()
    norm_url = normalize_database_url(database_url)
    connect_args: dict = {}
    engine_kwargs: dict = {"pool_pre_ping": True}

    if norm_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        engine_kwargs["pool_recycle"] = cfg.db_pool_recycle
        engine_kwargs["pool_size"] = cfg.db_pool_size
        engine_kwargs["max_overflow"] = cfg.db_max_overflow
        if norm_url.startswith("postgresql"):
            connect_args.update(_postgres_connect_args(norm_url))

    eng = create_engine(norm_url, connect_args=connect_args, **engine_kwargs)

    if norm_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return eng


settings = get_settings()
engine = _build_engine(settings.effective_database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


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
    """Yield a database session and ensure cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all learn_ tables if they do not exist."""
    import backend.models.learning  # noqa: F401

    Base.metadata.create_all(bind=engine)
    sync_postgres_sequences(engine)
