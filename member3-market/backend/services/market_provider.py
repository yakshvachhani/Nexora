"""Market data provider interface and adapters.

Boundaries:
- OfflineFixtureProvider: Deterministic clearly-labeled demo data (default).
- YFinanceProvider: Permitted private research & development adapter (lazy import,
  never crashes if yfinance is absent or fails).
- LicensedProviderAdapter: Placeholder boundary for a commercial NSE/BSE/Exchange feed.

Live and fictional data are never silently mixed. If a live provider fails and
ALLOW_LIVE_PROVIDER_FALLBACK_TO_DEMO is false, an explicit error is raised.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
from typing import Any, Optional

from backend.config import get_settings
from backend.services.fixtures import DEMO_QUOTE_TIMESTAMP, DEMO_SOURCE
from backend.utils.envelopes import MarketAPIError


class MarketDataProvider(ABC):
    name: str
    is_demo: bool

    @abstractmethod
    def fetch_quote(self, canonical_symbol: str, provider_symbol: str) -> Optional[dict[str, Any]]:
        raise NotImplementedError

    @abstractmethod
    def fetch_history(
        self,
        canonical_symbol: str,
        provider_symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[dict[str, Any]]:
        raise NotImplementedError


class OfflineFixtureProvider(MarketDataProvider):
    name = DEMO_SOURCE
    is_demo = True

    def fetch_quote(self, canonical_symbol: str, provider_symbol: str) -> Optional[dict[str, Any]]:
        # Offline fixtures live in the DB after seeding; provider signals "use stored fixture".
        return {
            "symbol": canonical_symbol,
            "provider_symbol": provider_symbol,
            "source_name": DEMO_SOURCE,
            "timestamp": DEMO_QUOTE_TIMESTAMP,
            "is_demo": True,
        }

    def fetch_history(
        self,
        canonical_symbol: str,
        provider_symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[dict[str, Any]]:
        return []


class YFinanceProvider(MarketDataProvider):
    """Research/development yfinance adapter. Optional dependency."""

    name = "yfinance (delayed research data)"
    is_demo = False

    def _import_yf(self):
        try:
            import yfinance as yf  # type: ignore[import-not-found]
            return yf
        except ImportError as exc:
            raise MarketAPIError(
                "PROVIDER_UNAVAILABLE",
                "yfinance is not installed in this environment. Switch MARKET_DATA_PROVIDER=offline or install yfinance.",
                status_code=503,
            ) from exc

    def fetch_quote(self, canonical_symbol: str, provider_symbol: str) -> Optional[dict[str, Any]]:
        yf = self._import_yf()
        try:
            ticker = yf.Ticker(provider_symbol)
            info = ticker.fast_info
            last = getattr(info, "last_price", None)
            prev = getattr(info, "previous_close", None)
            if last is None:
                return None
            return {
                "symbol": canonical_symbol,
                "provider_symbol": provider_symbol,
                "last_price": float(last),
                "previous_close": float(prev) if prev is not None else None,
                "day_high": getattr(info, "day_high", None),
                "day_low": getattr(info, "day_low", None),
                "open_price": getattr(info, "open", None),
                "volume": getattr(info, "last_volume", None),
                "source_name": self.name,
                "timestamp": datetime.now(timezone.utc).replace(tzinfo=None),
                "is_demo": False,
            }
        except Exception as exc:
            raise MarketAPIError(
                "PROVIDER_ERROR",
                f"Failed to fetch quote from yfinance for {provider_symbol}: {exc}",
                status_code=502,
            ) from exc

    def fetch_history(
        self,
        canonical_symbol: str,
        provider_symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[dict[str, Any]]:
        yf = self._import_yf()
        try:
            df = yf.download(
                provider_symbol,
                start=start_date.isoformat(),
                end=end_date.isoformat(),
                auto_adjust=False,
                progress=False,
            )
            if df is None or df.empty:
                return []
            rows: list[dict[str, Any]] = []
            for idx, rec in df.iterrows():
                td = idx.date() if hasattr(idx, "date") else date.fromisoformat(str(idx)[:10])
                rows.append({
                    "trade_date": td,
                    "open_price": float(rec["Open"]) if rec.get("Open") is not None else None,
                    "high_price": float(rec["High"]) if rec.get("High") is not None else None,
                    "low_price": float(rec["Low"]) if rec.get("Low") is not None else None,
                    "close_price": float(rec["Close"]),
                    "adj_close_price": float(rec["Adj Close"]) if rec.get("Adj Close") is not None else float(rec["Close"]),
                    "volume": int(rec["Volume"]) if rec.get("Volume") is not None else None,
                })
            return rows
        except Exception as exc:
            raise MarketAPIError(
                "PROVIDER_ERROR",
                f"Failed to fetch history from yfinance for {provider_symbol}: {exc}",
                status_code=502,
            ) from exc


class LicensedProviderAdapter(MarketDataProvider):
    """Adapter boundary for a commercial licensed exchange data vendor (e.g., NSE Data / TrueData / Global Datafeeds)."""

    name = "Licensed Exchange Data Feed"
    is_demo = False

    def __init__(self, base_url: str, api_key: str) -> None:
        self.base_url = base_url
        self.api_key = api_key

    def _ensure_configured(self) -> None:
        if not self.base_url or not self.api_key:
            raise MarketAPIError(
                "LICENSED_PROVIDER_NOT_CONFIGURED",
                "Licensed market data credentials are not configured. Set LICENSED_PROVIDER_BASE_URL and LICENSED_PROVIDER_API_KEY.",
                status_code=503,
            )

    def fetch_quote(self, canonical_symbol: str, provider_symbol: str) -> Optional[dict[str, Any]]:
        self._ensure_configured()
        raise MarketAPIError(
            "PROVIDER_ADAPTER_STUB",
            "Licensed provider adapter requires vendor-specific mapping implementation.",
            status_code=501,
        )

    def fetch_history(
        self,
        canonical_symbol: str,
        provider_symbol: str,
        start_date: date,
        end_date: date,
    ) -> list[dict[str, Any]]:
        self._ensure_configured()
        raise MarketAPIError(
            "PROVIDER_ADAPTER_STUB",
            "Licensed provider adapter requires vendor-specific mapping implementation.",
            status_code=501,
        )


def get_provider() -> MarketDataProvider:
    settings = get_settings()
    mode = settings.market_data_provider.lower().strip()
    if mode == "yfinance":
        return YFinanceProvider()
    if mode == "licensed":
        return LicensedProviderAdapter(
            base_url=settings.licensed_provider_base_url,
            api_key=settings.licensed_provider_api_key,
        )
    return OfflineFixtureProvider()
