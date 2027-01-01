"""Configuration settings for the SmartMoney Member 4 Learning Service."""

from functools import lru_cache
from pathlib import Path
from typing import List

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
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    service_name: str = "member4-learning"
    service_port: int = 8003
    api_prefix: str = "/api/v1/learning"

    database_url: str = "sqlite:///./member4_learning_dev.db"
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

    core_api_base: str = "http://localhost:8000/api/v1/core"
    ai_api_base: str = "http://localhost:8001/api/v1/ai"
    market_api_base: str = "http://localhost:8002/api/v1/market"
    learning_api_base: str = "http://localhost:8003/api/v1/learning"

    allowed_origins: str = (
        "http://localhost:8000,http://127.0.0.1:8000,"
        "http://localhost:8003,http://127.0.0.1:8003,"
        "http://localhost:3000,http://localhost:5173"
    )

    demo_auth_mode: bool = False
    demo_user_id: int = 1
    demo_user_name: str = "Demo User"
    demo_user_roles: str = "learner"
    service_timeout_seconds: float = 5.0

    @property
    def cors_origins_list(self) -> List[str]:
        """Return parsed list of allowed CORS origins."""
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def effective_database_url(self) -> str:
        return normalize_database_url(self.database_url)

    @property
    def is_postgres(self) -> bool:
        return self.effective_database_url.startswith("postgresql")

    @property
    def is_sqlite(self) -> bool:
        return self.effective_database_url.startswith("sqlite")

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
    def demo_roles_list(self) -> List[str]:
        """Return parsed list of demo user roles."""
        return [r.strip() for r in self.demo_user_roles.split(",") if r.strip()]


@lru_cache()
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
