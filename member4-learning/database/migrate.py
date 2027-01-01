"""Database initialization and seeding CLI for Member 4 Learning Service."""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.database import SessionLocal, init_db, sync_postgres_sequences
from database.seed_data import seed_all


def run_migration_and_seed() -> dict:
    """Create all learn_ tables and run idempotent content seeding."""
    init_db()
    with SessionLocal() as db:
        summary = seed_all(db)
    sync_postgres_sequences()
    return summary


if __name__ == "__main__":
    result = run_migration_and_seed()
    print("Migration and seeding complete:", result)
