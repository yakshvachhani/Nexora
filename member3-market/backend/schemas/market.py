"""Pydantic v2 request/response schemas for Member 3 Market Intelligence API."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


JournalReason = Literal[
    "fundamentals",
    "news",
    "technical_indicators",
    "long_term_learning",
    "social_media",
    "fomo",
    "personal_research",
    "other",
]

EventCategory = Literal[
    "rbi",
    "cpi_wpi",
    "gdp",
    "union_budget",
    "us_fed",
    "employment",
    "ipo",
    "results",
    "dividend",
    "split",
    "bonus",
    "holiday",
]


class JournalInput(BaseModel):
    reason_category: JournalReason
    confidence_level: Optional[int] = Field(default=3, ge=1, le=5)
    thesis_note: Optional[str] = Field(default=None, max_length=1000)


class TradeRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=40)
    quantity: Decimal = Field(..., gt=0, le=Decimal("1000000"))
    idempotency_key: Optional[str] = Field(default=None, min_length=4, max_length=100)
    as_of_date: Optional[date] = None
    note: Optional[str] = Field(default=None, max_length=240)
    journal: Optional[JournalInput] = None

    @field_validator("symbol")
    @classmethod
    def _clean_symbol(cls, v: str) -> str:
        s = v.strip().upper()
        if not s:
            raise ValueError("Symbol cannot be empty")
        return s

    @field_validator("quantity")
    @classmethod
    def _check_qty(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Quantity must be strictly positive")
        # Require whole shares for Indian equity paper trading
        if v != int(v):
            raise ValueError("Equity paper orders require whole share quantities")
        return v


class PortfolioResetRequest(BaseModel):
    confirm: bool = Field(..., description="Must be true to confirm permanent virtual portfolio reset")


class JournalCreateRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=40)
    action: Literal["BUY", "SELL", "OBSERVE"] = "OBSERVE"
    reason_category: JournalReason
    confidence_level: Optional[int] = Field(default=3, ge=1, le=5)
    thesis_note: Optional[str] = Field(default=None, max_length=1000)


class JournalFeedbackRequest(BaseModel):
    language: Literal["en", "hi", "gu"] = "en"


class WatchlistCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=240)


class WatchlistRenameRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=240)


class WatchlistItemCreateRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=40)
    alert_above: Optional[Decimal] = Field(default=None, gt=0)
    alert_below: Optional[Decimal] = Field(default=None, gt=0)
    notes: Optional[str] = Field(default=None, max_length=240)

    @field_validator("symbol")
    @classmethod
    def _clean_symbol(cls, v: str) -> str:
        s = v.strip().upper()
        if not s:
            raise ValueError("Symbol cannot be empty")
        return s

    @model_validator(mode="after")
    def _validate_threshold_order(self) -> "WatchlistItemCreateRequest":
        if self.alert_above is not None and self.alert_below is not None and self.alert_above <= self.alert_below:
            raise ValueError("alert_above must be greater than alert_below")
        return self


class WatchlistItemUpdateRequest(BaseModel):
    alert_above: Optional[Decimal] = Field(default=None, gt=0)
    alert_below: Optional[Decimal] = Field(default=None, gt=0)
    notes: Optional[str] = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def _validate_threshold_order(self) -> "WatchlistItemUpdateRequest":
        if self.alert_above is not None and self.alert_below is not None and self.alert_above <= self.alert_below:
            raise ValueError("alert_above must be greater than alert_below")
        return self


class ScreenerCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    filters: dict[str, Any] = Field(default_factory=dict)
    sort_by: Optional[str] = Field(default=None, max_length=40)
    sort_dir: Optional[Literal["asc", "desc"]] = "desc"


class ExplainRequest(BaseModel):
    language: Literal["en", "hi", "gu"] = "en"
    date: Optional[date] = None
    benchmark: str = "^NSEI"


class ReminderRequest(BaseModel):
    remind_before_minutes: int = Field(default=60, ge=5, le=10080)


class AdminEventCreateRequest(BaseModel):
    event_key: str = Field(..., min_length=3, max_length=80)
    title: str = Field(..., min_length=3, max_length=200)
    category: EventCategory
    country: Literal["IN", "US", "JP", "GLOBAL"] = "IN"
    importance: Literal["high", "medium", "low"] = "medium"
    event_date: date
    event_time_utc: Optional[str] = None
    is_date_verified: bool = False
    previous_value: Optional[str] = Field(default=None, max_length=80)
    forecast_value: Optional[str] = Field(default=None, max_length=80)
    actual_value: Optional[str] = Field(default=None, max_length=80)
    before_scenario: Optional[str] = None
    after_outcome: Optional[str] = None
    description: Optional[str] = None
    related_symbols: list[str] = Field(default_factory=list)
    related_topic: Optional[str] = Field(default=None, max_length=40)
    related_article_id: Optional[int] = None
    source_name: str = Field(default="Staff Verified Entry", max_length=120)
    source_url: Optional[str] = Field(default=None, max_length=300)
    is_demo: bool = False


class AdminEventUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    category: Optional[EventCategory] = None
    country: Optional[Literal["IN", "US", "JP", "GLOBAL"]] = None
    importance: Optional[Literal["high", "medium", "low"]] = None
    event_date: Optional[date] = None
    is_date_verified: Optional[bool] = None
    previous_value: Optional[str] = Field(default=None, max_length=80)
    forecast_value: Optional[str] = Field(default=None, max_length=80)
    actual_value: Optional[str] = Field(default=None, max_length=80)
    before_scenario: Optional[str] = None
    after_outcome: Optional[str] = None
    description: Optional[str] = None
    related_symbols: Optional[list[str]] = None
    related_topic: Optional[str] = Field(default=None, max_length=40)
    related_article_id: Optional[int] = None
    source_name: Optional[str] = Field(default=None, max_length=120)
    source_url: Optional[str] = Field(default=None, max_length=300)
    is_demo: Optional[bool] = None
