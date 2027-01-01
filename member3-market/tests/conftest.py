"""Shared pytest fixtures using an isolated temporary SQLite database."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

# Configure isolated test DB BEFORE importing app
_TMP_DIR = tempfile.mkdtemp(prefix="smartmoney_m3_test_")
TEST_DB_PATH = Path(_TMP_DIR) / "test_market.sqlite3"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["APP_ENV"] = "test"
os.environ["DEMO_AUTH_ENABLED"] = "true"
os.environ["MARKET_DATA_PROVIDER"] = "offline"
os.environ["AUTO_SEED_ON_STARTUP"] = "true"
os.environ["AI_API_BASE"] = "http://127.0.0.1:59999/api/v1/ai"  # Guaranteed unreachable to test fallback
os.environ["CORE_API_BASE"] = "http://127.0.0.1:59998/api/v1/core"
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_JWKS_URL"] = ""

from backend.config import get_settings

get_settings.cache_clear()

import backend.models  # noqa: F401 — ensure all 20 market_* models are registered
from backend.database import Base, SessionLocal, engine
from backend.main import create_app
from backend.utils.seed import seed_market_database


@pytest.fixture(scope="session")
def test_app():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_market_database(db)
    finally:
        db.close()
    app = create_app()
    yield app


@pytest.fixture()
def client(test_app):
    with TestClient(test_app) as c:
        yield c


@pytest.fixture()
def db_session(test_app):
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


USER1_HEADERS = {"Authorization": "Bearer demo-user-token"}
USER2_HEADERS = {"Authorization": "Bearer demo-user-2-token"}
ADMIN_HEADERS = {"Authorization": "Bearer demo-admin-token"}
