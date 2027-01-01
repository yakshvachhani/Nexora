"""CLI script to create market_* tables and idempotently seed demo fixtures."""
from __future__ import annotations

import sys
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

import backend.models  # noqa: F401 — ensure all 20 market_* models are registered
from backend.database import Base, SessionLocal, engine, sync_postgres_sequences
from backend.utils.seed import seed_market_database


def main() -> None:
    force = "--force" in sys.argv
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        stats = seed_market_database(db, force=force)
        sync_postgres_sequences(engine)
        print(f"Seed complete: {stats}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
