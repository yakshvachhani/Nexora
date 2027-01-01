"""Supabase JWKS auth, middleware, PostgreSQL pooling, and migration tests for Member 3."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

MODULE_ROOT = Path(__file__).resolve().parent.parent
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from backend.config import get_settings, normalize_database_url  # noqa: E402
from backend.database import Base, _build_engine, _postgres_connect_args  # noqa: E402
from backend.services.supabase_auth import clear_jwks_cache, supabase_sub_to_int  # noqa: E402


def _make_ec_key_and_jwk(kid: str = "test-m3-kid"):
    priv = ec.generate_private_key(ec.SECP256R1())
    jwk_dict = jwt.algorithms.ECAlgorithm.to_jwk(priv.public_key(), as_dict=True)
    jwk_dict["kid"] = kid
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "ES256"
    return priv, jwk_dict


def _sign_token(priv, *, sub: str, exp_offset: int = 300, aud: str = "authenticated", iss: str = "https://example.supabase.co/auth/v1", kid: str = "test-m3-kid", extra: dict | None = None) -> str:
    now = int(time.time())
    payload = {
        "sub": sub,
        "aud": aud,
        "iss": iss,
        "iat": now,
        "exp": now + exp_offset,
        "role": "authenticated",
        "email": "investor@example.com",
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, priv, algorithm="ES256", headers={"kid": kid})


def test_supabase_jwks_auth_and_role_isolation(test_app, monkeypatch):
    priv, jwk_dict = _make_ec_key_and_jwk()
    other_priv, _ = _make_ec_key_and_jwk("other-kid")
    clear_jwks_cache()

    monkeypatch.setenv("DEMO_AUTH_ENABLED", "false")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWKS_URL", "https://example.supabase.co/auth/v1/.well-known/jwks.json")
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")
    get_settings.cache_clear()
    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda self: {"keys": [jwk_dict]})

    try:
        with TestClient(test_app) as client:
            # Missing token -> 401
            r_missing = client.get("/api/v1/market/portfolio")
            assert r_missing.status_code == 401
            assert r_missing.json()["error"]["code"] == "UNAUTHORIZED"

            # Expired token -> 401 TOKEN_EXPIRED
            expired_tok = _sign_token(priv, sub="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", exp_offset=-30)
            r_exp = client.get("/api/v1/market/portfolio", headers={"Authorization": f"Bearer {expired_tok}"})
            assert r_exp.status_code == 401
            assert r_exp.json()["error"]["code"] == "TOKEN_EXPIRED"

            # Invalid signature -> 401 INVALID_TOKEN
            bad_tok = _sign_token(other_priv, sub="aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
            r_bad = client.get("/api/v1/market/portfolio", headers={"Authorization": f"Bearer {bad_tok}"})
            assert r_bad.status_code == 401
            assert r_bad.json()["error"]["code"] == "INVALID_TOKEN"

            # Valid user token creates isolated portfolio using deterministic int ID
            uid1 = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
            u1_tok = _sign_token(priv, sub=uid1, extra={"user_metadata": {"roles": ["admin"]}})
            r_ok = client.get("/api/v1/market/portfolio", headers={"Authorization": f"Bearer {u1_tok}"})
            assert r_ok.status_code == 200
            assert r_ok.json()["data"]["summary"]["cash_balance"] == 100000.0
            assert supabase_sub_to_int(uid1) > 0

            # Spoofed user_metadata admin cannot create admin events -> 403
            r_forbid = client.post(
                "/api/v1/market/admin/events",
                json={
                    "event_key": "unauth-test-ev",
                    "title": "Should Fail",
                    "category": "rbi",
                    "country": "IN",
                    "importance": "low",
                    "event_date": "2027-02-01",
                },
                headers={"Authorization": f"Bearer {u1_tok}"},
            )
            assert r_forbid.status_code == 403

            # app_metadata staff role can access /admin/analytics
            staff_tok = _sign_token(priv, sub=uid1, extra={"app_metadata": {"roles": ["staff"]}})
            r_staff = client.get("/api/v1/market/admin/analytics", headers={"Authorization": f"Bearer {staff_tok}"})
            assert r_staff.status_code == 200
    finally:
        clear_jwks_cache()
        monkeypatch.setenv("DEMO_AUTH_ENABLED", "true")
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

    mig = MODULE_ROOT / "database" / "migrations" / "003_postgresql_schema.sql"
    assert mig.exists()
    assert "CREATE TABLE IF NOT EXISTS market_portfolios" in mig.read_text(encoding="utf-8")

    dialect = postgresql.dialect()
    assert len(Base.metadata.sorted_tables) == 20
    for table in Base.metadata.sorted_tables:
        compiled = str(CreateTable(table, if_not_exists=True).compile(dialect=dialect))
        assert "CREATE TABLE IF NOT EXISTS" in compiled
