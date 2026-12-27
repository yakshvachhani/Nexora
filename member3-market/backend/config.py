"""Runtime configuration for Member 3 Market Intelligence service."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


MODULE_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(MODULE_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SmartMoney Market Intelligence"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8002
    api_prefix: str = "/api/v1/market"

    # Defaults to a local SQLite dev database only if DATABASE_URL is not provided
    # so standalone offline startup works out of the box without mutating external DBs.
    # For MySQL 8, set DATABASE_URL=mysql+pymysql://user:pass@localhost:3306/smartmoney?charset=utf8mb4
    database_url: str = Field(
        default=f"sqlite:///{(MODULE_ROOT / 'market_dev.sqlite3').as_posix()}"
    )

    core_api_base: str = "http://localhost:8000/api/v1/core"
    ai_api_base: str = "http://localhost:8001/api/v1/ai"
    learning_api_base: str = "http://localhost:8003/api/v1/learning"

    cors_origins: str = (
        "http://localhost:3000,http://localhost:8000,http://localhost:8002,"
        "http://127.0.0.1:8000,http://127.0.0.1:8002"
    )

    market_data_provider: str = "offline"  # offline | yfinance | licensed
    cache_ttl_seconds: int = 300
    refresh_interval_minutes: int = 15
    allow_live_provider_fallback_to_demo: bool = False
    licensed_provider_base_url: str = ""
    licensed_provider_api_key: str = ""

    paper_initial_cash: str = "100000.00"
    paper_brokerage_rate: str = "0.0005"  # 0.05% simulated brokerage
    paper_stt_sell_rate: str = "0.0010"   # 0.10% simulated STT on sell
    paper_max_quote_age_minutes: int = 20160
    paper_allow_demo_execution: bool = True

    demo_auth_enabled: bool = True
    strict_auth_timeout_seconds: float = 5.0
    auto_seed_on_startup: bool = True

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_mysql(self) -> bool:
        return self.database_url.startswith("mysql")

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
