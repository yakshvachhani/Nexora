"""Shared pytest fixtures with isolated in-memory SQLite DB and mocked Member 1 Core auth verification."""

import os
import sys
from pathlib import Path
from typing import Dict

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DEMO_AUTH_MODE"] = "false"
os.environ["SUPABASE_URL"] = ""
os.environ["SUPABASE_JWKS_URL"] = ""

from backend.config import get_settings

get_settings.cache_clear()

from backend.database import Base, get_db
from backend.main import app
from backend.services import auth_service
from database.seed_data import seed_all


@pytest.fixture(scope="session")
def test_engine():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    import backend.models.learning  # noqa: F401

    Base.metadata.create_all(bind=eng)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    with TestingSessionLocal() as db:
        seed_all(db)
    yield eng
    eng.dispose()


@pytest.fixture()
def db_session(test_engine):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(test_engine, monkeypatch):
    """TestClient verifying Bearer tokens via mocked Member 1 Core auth verification."""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    TOKEN_USERS: Dict[str, auth_service.AuthenticatedUser] = {
        "user-1-token": auth_service.AuthenticatedUser(
            id=101, name="Aarav Learner", roles=["learner"], language="en", raw_token="user-1-token"
        ),
        "user-2-token": auth_service.AuthenticatedUser(
            id=202, name="Diya Learner", roles=["learner"], language="hi", raw_token="user-2-token"
        ),
        "staff-token": auth_service.AuthenticatedUser(
            id=999, name="Staff Reviewer", roles=["staff", "admin"], language="en", raw_token="staff-token"
        ),
    }

    async def fake_verify_token(token: str, _settings):
        if token in TOKEN_USERS:
            return TOKEN_USERS[token]
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401,
            detail={"code": "UNAUTHORIZED", "message": "Invalid test token."},
        )

    monkeypatch.setattr(auth_service, "verify_token_with_core", fake_verify_token)
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()
