"""Supabase JWKS auth, middleware, PostgreSQL pooling, and migration tests for Member 2."""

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

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DEMO_MODE", "true")
os.environ.setdefault("ALLOW_DEMO_AUTH", "false")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{(ROOT / 'tests' / '_test_supabase_m2.sqlite3').as_posix()}")

from backend.config import get_settings, normalize_database_url  # noqa: E402
from backend.database import Base, SessionLocal, _postgres_connect_args, build_engine, engine, init_db  # noqa: E402
from backend.main import app  # noqa: E402
from backend.services.supabase_auth import clear_jwks_cache, supabase_sub_to_int  # noqa: E402
from backend.utils.seed_runner import seed_demo_data  # noqa: E402


def _make_ec_key_and_jwk(kid: str = "test-kid-1"):
    priv = ec.generate_private_key(ec.SECP256R1())
    jwk_dict = jwt.algorithms.ECAlgorithm.to_jwk(priv.public_key(), as_dict=True)
    jwk_dict["kid"] = kid
    jwk_dict["use"] = "sig"
    jwk_dict["alg"] = "ES256"
    return priv, jwk_dict


def _sign_token(priv, *, sub: str, exp_offset: int = 300, aud: str = "authenticated", iss: str = "https://example.supabase.co/auth/v1", kid: str = "test-kid-1", extra: dict | None = None) -> str:
    now = int(time.time())
    payload = {
        "sub": sub,
        "aud": aud,
        "iss": iss,
        "iat": now,
        "exp": now + exp_offset,
        "role": "authenticated",
        "email": "user@example.com",
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, priv, algorithm="ES256", headers={"kid": kid})


@pytest.fixture()
def supabase_client(monkeypatch):
    db_file = ROOT / "tests" / "_test_supabase_m2.sqlite3"
    if db_file.exists():
        engine.dispose()
        db_file.unlink()
    init_db()
    with SessionLocal() as db:
        seed_demo_data(db)

    priv, jwk_dict = _make_ec_key_and_jwk()
    clear_jwks_cache()

    monkeypatch.setenv("ALLOW_DEMO_AUTH", "false")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_JWKS_URL", "https://example.supabase.co/auth/v1/.well-known/jwks.json")
    monkeypatch.setenv("SUPABASE_JWT_AUDIENCE", "authenticated")
    get_settings.cache_clear()

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", lambda self: {"keys": [jwk_dict]})

    with TestClient(app) as c:
        yield c, priv

    clear_jwks_cache()
    get_settings.cache_clear()
    engine.dispose()
    if db_file.exists():
        try:
            db_file.unlink()
        except PermissionError:
            pass


def test_supabase_jwks_auth_valid_expired_invalid_and_roles(supabase_client):
    client, priv = supabase_client
    other_priv, _ = _make_ec_key_and_jwk("other-kid")

    # Missing token -> 401
    r_missing = client.get("/api/v1/ai/bookmarks")
    assert r_missing.status_code == 401
    assert r_missing.json()["error"]["code"] == "UNAUTHORIZED"

    # Expired token -> 401 TOKEN_EXPIRED
    expired_tok = _sign_token(priv, sub="11111111-1111-1111-1111-111111111111", exp_offset=-60)
    r_exp = client.get("/api/v1/ai/bookmarks", headers={"Authorization": f"Bearer {expired_tok}"})
    assert r_exp.status_code == 401
    assert r_exp.json()["error"]["code"] == "TOKEN_EXPIRED"

    # Invalid signature -> 401 INVALID_TOKEN
    bad_sig_tok = _sign_token(other_priv, sub="11111111-1111-1111-1111-111111111111")
    r_bad = client.get("/api/v1/ai/bookmarks", headers={"Authorization": f"Bearer {bad_sig_tok}"})
    assert r_bad.status_code == 401
    assert r_bad.json()["error"]["code"] == "INVALID_TOKEN"

    # Malformed token -> 401 INVALID_TOKEN
    r_mal = client.get("/api/v1/ai/bookmarks", headers={"Authorization": "Bearer not.a.jwt"})
    assert r_mal.status_code == 401
    assert r_mal.json()["error"]["code"] == "INVALID_TOKEN"

    # Wrong issuer -> 401 INVALID_TOKEN
    wrong_iss_tok = _sign_token(priv, sub="11111111-1111-1111-1111-111111111111", iss="https://evil.example/auth/v1")
    r_iss = client.get("/api/v1/ai/bookmarks", headers={"Authorization": f"Bearer {wrong_iss_tok}"})
    assert r_iss.status_code == 401
    assert r_iss.json()["error"]["code"] == "INVALID_TOKEN"

    # Valid user token (spoofed user_metadata.roles must NOT grant admin!)
    uid1 = "11111111-1111-1111-1111-111111111111"
    uid2 = "22222222-2222-2222-2222-222222222222"
    u1_tok = _sign_token(priv, sub=uid1, extra={"user_metadata": {"roles": ["admin"], "full_name": "Aarav"}})
    u2_tok = _sign_token(priv, sub=uid2)

    bm = client.post(
        "/api/v1/ai/bookmarks",
        json={"article_id": 123, "note": "Supabase bookmark"},
        headers={"Authorization": f"Bearer {u1_tok}"},
    )
    assert bm.status_code == 201
    bm_id = bm.json()["data"]["id"]

    # User 2 is isolated from User 1
    assert client.delete(f"/api/v1/ai/bookmarks/{bm_id}", headers={"Authorization": f"Bearer {u2_tok}"}).status_code == 404

    # Spoofed user_metadata admin cannot access /admin/* -> 403
    assert client.get("/api/v1/ai/admin/usage", headers={"Authorization": f"Bearer {u1_tok}"}).status_code == 403

    # app_metadata admin role succeeds -> 200
    admin_tok = _sign_token(priv, sub=uid1, extra={"app_metadata": {"roles": ["admin"]}})
    assert client.get("/api/v1/ai/admin/usage", headers={"Authorization": f"Bearer {admin_tok}"}).status_code == 200

    # Deterministic 31-bit SQL INT mapping
    mapped = supabase_sub_to_int(uid1)
    assert 1 <= mapped <= 2_147_483_647
    assert mapped == supabase_sub_to_int(uid1)
    assert mapped != supabase_sub_to_int(uid2)


def test_postgres_url_pooling_and_migration_ddl(monkeypatch):
    assert normalize_database_url("postgres://u:p@db.host:6543/postgres") == "postgresql+psycopg://u:p@db.host:6543/postgres"
    assert normalize_database_url("postgresql://u:p@db.host:5432/postgres") == "postgresql+psycopg://u:p@db.host:5432/postgres"

    pg_url = "postgresql+psycopg://postgres.proj:secret@aws-0-ap-south-1.pooler.supabase.com:6543/postgres"
    cargs = _postgres_connect_args(pg_url)
    assert cargs["sslmode"] == "require"
    assert cargs["prepare_threshold"] is None

    pg_engine = build_engine(pg_url)
    try:
        assert pg_engine.dialect.name == "postgresql"
        assert pg_engine.pool.size() == 5
        assert pg_engine.pool._max_overflow == 10
    finally:
        pg_engine.dispose()

    # Verify PostgreSQL migration file and DDL compilation for all 17 ai_* tables
    mig = ROOT / "database" / "migrations" / "002_postgresql_schema.sql"
    assert mig.exists()
    sql_text = mig.read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS ai_articles" in sql_text

    dialect = postgresql.dialect()
    assert len(Base.metadata.sorted_tables) == 17
    for table in Base.metadata.sorted_tables:
        compiled = str(CreateTable(table, if_not_exists=True).compile(dialect=dialect))
        assert "CREATE TABLE IF NOT EXISTS" in compiled
