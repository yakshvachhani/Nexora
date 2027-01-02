"""Configuration settings for SmartMoney Member 2 (AI & News Intelligence)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


def normalize_database_url(url: str) -> str:
    """Normalize Postgres scheme variants to SQLAlchemy's psycopg v3 driver."""
    raw = (url or "").strip()
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw[len("postgres://"):]
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw[len("postgresql://"):]
    return raw


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    service_name: str = "smartmoney-member2-ai"
    host: str = "0.0.0.0"
    port: int = 8001
    log_level: str = "INFO"

    cors_origins: str = (
        "http://localhost:8000,http://127.0.0.1:8000,"
        "http://localhost:8001,http://127.0.0.1:8001,"
        "http://localhost:5500,http://127.0.0.1:5500"
    )

    # Database defaults (Supabase PostgreSQL via DATABASE_URL, MySQL 8, or SQLite dev fallback)
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "smartmoney_user"
    mysql_password: str = ""
    mysql_database: str = "smartmoney"
    database_url: str = ""
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_recycle: int = 300

    # Supabase Auth & Project configuration (secret key strictly backend-side)
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    supabase_secret_key: str = ""
    supabase_jwks_url: str = ""
    supabase_jwt_audience: str = "authenticated"
    supabase_jwt_issuer: str = ""
    supabase_jwks_cache_ttl_seconds: int = 3600

    # Shared inter-service bases
    core_api_base: str = "http://localhost:8000/api/v1/core"
    ai_api_base: str = "http://localhost:8001/api/v1/ai"
    market_api_base: str = "http://localhost:8002/api/v1/market"
    learning_api_base: str = "http://localhost:8003/api/v1/learning"

    # Dev & Fallback toggles
    demo_mode: bool = True
    allow_demo_auth: bool = False
    allow_cross_service_mocks: bool = True
    demo_user_id: int = 1
    demo_user_name: str = "Demo User"
    demo_user_role: str = "user"
    enable_admin_demo_role: bool = False

    # AI Provider Gateway (server-side ONLY — supports FREE developer tiers!)
    ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    openrouter_api_key: str = ""
    openrouter_model: str = "meta-llama/llama-3.3-70b-instruct:free"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 12.0
    ai_max_retries: int = 2
    ai_max_input_chars: int = 6000
    ai_rate_limit_per_minute: int = 30
    ai_cache_ttl_seconds: int = 21600

    # News Ingestion
    news_ingest_enabled: bool = False
    news_ingest_interval_minutes: int = 60
    news_http_timeout_seconds: float = 10.0
    gdelt_enabled: bool = True
    rss_enabled: bool = True

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def effective_database_url(self) -> str:
        if self.database_url.strip():
            return normalize_database_url(self.database_url)
        if self.mysql_password:
            pwd = quote_plus(self.mysql_password)
            return (
                f"mysql+pymysql://{self.mysql_user}:{pwd}"
                f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
                "?charset=utf8mb4"
            )
        # Safe local fallback for standalone dev if MySQL credentials are unset
        if self.app_env.lower() in {"development", "test"} and self.demo_mode:
            sqlite_path = BASE_DIR / "member2_local_dev.sqlite3"
            return f"sqlite:///{sqlite_path.as_posix()}"
        pwd = quote_plus(self.mysql_password)
        return (
            f"mysql+pymysql://{self.mysql_user}:{pwd}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            "?charset=utf8mb4"
        )

    @property
    def is_sqlite(self) -> bool:
        return self.effective_database_url.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return self.effective_database_url.startswith("postgresql")

    @property
    def effective_supabase_jwks_url(self) -> str:
        if self.supabase_jwks_url.strip():
            return self.supabase_jwks_url.strip()
        if self.supabase_url.strip():
            return f"{self.supabase_url.strip().rstrip('/')}/auth/v1/.well-known/jwks.json"
        return ""

    @property
    def effective_supabase_issuer(self) -> str:
        if self.supabase_jwt_issuer.strip():
            return self.supabase_jwt_issuer.strip()
        if self.supabase_url.strip():
            return f"{self.supabase_url.strip().rstrip('/')}/auth/v1"
        return ""

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key.strip())

    @property
    def has_groq_key(self) -> bool:
        return bool(self.groq_api_key.strip())

    @property
    def has_openrouter_key(self) -> bool:
        return bool(self.openrouter_api_key.strip())

    @property
    def has_openai_key(self) -> bool:
        return bool(self.openai_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
