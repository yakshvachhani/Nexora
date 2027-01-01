"""Database initialization, sequence sync, and idempotent seeding CLI for Member 2."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import get_settings
from backend.database import SessionLocal, init_db, sync_postgres_sequences
from backend.utils.seed_runner import seed_demo_data


def run_migration_and_seed() -> dict:
    """Create all ai_* tables if missing and run idempotent demo seeding."""
    settings = get_settings()
    init_db()
    summary: dict = {"seeded": False}
    if settings.demo_mode:
        with SessionLocal() as db:
            summary = {"seeded": True, **seed_demo_data(db)}
    sync_postgres_sequences()
    return summary


if __name__ == "__main__":
    result = run_migration_and_seed()
    print("Migration and seeding complete:", result)
