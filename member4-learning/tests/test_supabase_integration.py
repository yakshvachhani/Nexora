"""Supabase JWKS auth, middleware, PostgreSQL pooling, and migration tests for Member 4."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import sessionmaker
from sqlalchemy.schema import CreateTable

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import get_settings, normalize_database_url  # noqa: E402
from backend.database import Base, _build_engine, _postgres_connect_args, get_db  # noqa: E402
from backend.main import app  # noqa: E402
from backend.services.supabase_auth import clear_jwks_cache, supabase_sub_to_int  # noqa: E402


def _make_ec_key_and_jwk(kid: str = "test-m4-kid"):
    priv = ec.generate_private_key(ec.SECP256R1())
    jwk_dict = jwt.algorithms.ECAlgorithm.to_jwk(priv.public_key(), as_dict=True)
    jwk_dict["kid"] = kid
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "ES256"
    return priv, jwk_dict


def _sign_token(priv, *, sub: str, exp_offset: int = 300, aud: str = "authenticated", iss: str = "https://example.supabase.co/auth/v1", kid: str = "test-m4-kid", extra: dict | None = None) -> str:
    now = int(time.time())
    payload = {
        "sub": sub,
        "aud": aud,
        "iss": iss,
        "iat": now,
        "exp": now + exp_offset,
        "role": "authenticated",
        "email": "learner@example.com",
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, priv, algorithm="ES256", headers={"kid": kid})


def test_supabase_jwks_auth_and_role_isolation(test_engine, monkeypatch):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    priv, jwk_dict = _make_ec_key_and_jwk()
    other_priv, _ = _make_ec_key_and_jwk("other-kid")
    clear_jwks_cache()

    monkeypatch.setenv("DEMO_AUTH_MODE", "false")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWKS_URL", "https://example.supabase.co/auth/v1/.well-known/jwks.json")
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")
    get_settings.cache_clear()
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda self: {"keys": [jwk_dict]})
    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            # Missing token -> 401
            r_missing = client.get("/api/v1/learning/score")
            assert r_missing.status_code == 401
            assert r_missing.json()["error"]["code"] == "UNAUTHORIZED"

            # Expired token -> 401 TOKEN_EXPIRED
            exp_tok = _sign_token(priv, sub="cccccccc-cccc-cccc-cccc-cccccccccccc", exp_offset=-45)
            r_exp = client.get("/api/v1/learning/score", headers={"Authorization": f"Bearer {exp_tok}"})
            assert r_exp.status_code == 401
            assert r_exp.json()["error"]["code"] == "TOKEN_EXPIRED"

            # Invalid signature -> 401 INVALID_TOKEN
            bad_tok = _sign_token(other_priv, sub="cccccccc-cccc-cccc-cccc-cccccccccccc")
            r_bad = client.get("/api/v1/learning/score", headers={"Authorization": f"Bearer {bad_tok}"})
            assert r_bad.status_code == 401
            assert r_bad.json()["error"]["code"] == "INVALID_TOKEN"

            # Malformed token -> 401 INVALID_TOKEN
            r_mal = client.get("/api/v1/learning/score", headers={"Authorization": "Bearer abc.def"})
            assert r_mal.status_code == 401
            assert r_mal.json()["error"]["code"] == "INVALID_TOKEN"

            # Valid learner token
            uid = "cccccccc-cccc-cccc-cccc-cccccccccccc"
            learner_tok = _sign_token(priv, sub=uid, extra={"user_metadata": {"roles": ["admin"], "full_name": "Priya"}})
            r_score = client.get("/api/v1/learning/score", headers={"Authorization": f"Bearer {learner_tok}"})
            assert r_score.status_code == 200
            assert supabase_sub_to_int(uid) > 0

            # Spoofed user_metadata admin cannot access /admin/analytics -> 403
            r_forbid = client.get("/api/v1/learning/admin/analytics", headers={"Authorization": f"Bearer {learner_tok}"})
            assert r_forbid.status_code == 403

            # app_metadata staff role can access /admin/analytics -> 200
            staff_tok = _sign_token(priv, sub=uid, extra={"app_metadata": {"roles": ["staff"]}})
            r_staff = client.get("/api/v1/learning/admin/analytics", headers={"Authorization": f"Bearer {staff_tok}"})
            assert r_staff.status_code == 200
    finally:
        app.dependency_overrides.clear()
        clear_jwks_cache()
        monkeypatch.setenv("SUPABASE_URL", "")
        monkeypatch.setenv("SUPABASE_JWKS_URL", "")
        get_settings.cache_clear()


def test_postgres_url_pooling_and_migration_ddl():
    assert normalize_database_url("postgres://u:p@db.host:6543/postgres") == "postgresql+psycopg://u:p@db.host:6543/postgres"
    pg_url = "postgresql+psycopg://postgres.proj:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
    cargs = _postgres_connect_args(pg_url)
    assert cargs["sslmode"] == "require"
    assert cargs["prepare_threshold"] is None

    pg_engine = _build_engine(pg_url)
    try:
        assert pg_engine.dialect.name == "postgresql"
        assert pg_engine.pool.size() == 5
        assert pg_engine.pool._max_overflow == 10
    finally:
        pg_engine.dispose()

    mig = ROOT_DIR / "database" / "migrations" / "002_postgresql_schema.sql"
    assert mig.exists()
    assert "CREATE TABLE IF NOT EXISTS learn_courses" in mig.read_text(encoding="utf-8")

    dialect = postgresql.dialect()
    assert len(Base.metadata.sorted_tables) == 23
    for table in Base.metadata.sorted_tables:
        compiled = str(CreateTable(table, if_not_exists=True).compile(dialect=dialect))
        assert "CREATE TABLE IF NOT EXISTS" in compiled
