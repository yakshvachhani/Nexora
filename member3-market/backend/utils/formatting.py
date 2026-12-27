"""Date/time (UTC & IST), exchange session, and Decimal helpers."""
from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Optional
from zoneinfo import ZoneInfo

UTC = timezone.utc
IST = ZoneInfo("Asia/Kolkata")
EST = ZoneInfo("America/New_York")
JST = ZoneInfo("Asia/Tokyo")

TWO_DP = Decimal("0.01")
FOUR_DP = Decimal("0.0001")
SIX_DP = Decimal("0.000001")


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def iso_utc(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    else:
        dt = dt.astimezone(UTC)
    return dt.isoformat().replace("+00:00", "Z")


def to_ist_str(dt: Optional[datetime], fmt: str = "%d %b %Y, %I:%M %p IST") -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(IST).strftime(fmt)


def d(value: Any, default: Optional[Decimal] = None) -> Optional[Decimal]:
    if value is None or value == "":
        return default
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def q2(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def q4(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(FOUR_DP, rounding=ROUND_HALF_UP)


def q6(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(SIX_DP, rounding=ROUND_HALF_UP)


def dec_to_float(value: Optional[Decimal], places: int = 2) -> Optional[float]:
    if value is None:
        return None
    return float(round(value, places))


def format_inr(amount: Decimal | float | int | None) -> str:
    """Format a monetary amount using Indian numbering (₹1,00,000.00)."""
    if amount is None:
        return "—"
    val = q2(amount)
    neg = val < 0
    val = abs(val)
    int_part, dec_part = f"{val:.2f}".split(".")
    if len(int_part) > 3:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        int_formatted = ",".join(reversed(groups)) + "," + last3
    else:
        int_formatted = int_part
    sign = "-" if neg else ""
    return f"{sign}₹{int_formatted}.{dec_part}"


def get_exchange_session_info(exchange: str, now_utc: Optional[datetime] = None) -> dict[str, Any]:
    """Return timezone, session hours, and open/closed status for an exchange."""
    now = now_utc or datetime.now(UTC)
    if now.tzinfo is None:
        now = now.replace(tzinfo=UTC)

    ex = (exchange or "NSE").upper()
    if ex in {"NSE", "BSE", "NSE_IDX", "BSE_IDX"}:
        local = now.astimezone(IST)
        is_weekday = local.weekday() < 5
        open_t, close_t = time(9, 15), time(15, 30)
        is_open = is_weekday and open_t <= local.time() <= close_t
        return {
            "exchange": ex,
            "timezone": "Asia/Kolkata",
            "session_open_local": "09:15 IST",
            "session_close_local": "15:30 IST",
            "market_status": "OPEN" if is_open else "CLOSED",
            "local_time": local.strftime("%Y-%m-%d %H:%M IST"),
        }
    if ex in {"NASDAQ", "NYSE", "US_IDX"}:
        local = now.astimezone(EST)
        is_weekday = local.weekday() < 5
        is_open = is_weekday and time(9, 30) <= local.time() <= time(16, 0)
        return {
            "exchange": ex,
            "timezone": "America/New_York",
            "session_open_local": "09:30 ET",
            "session_close_local": "16:00 ET",
            "market_status": "OPEN" if is_open else "CLOSED",
            "local_time": local.strftime("%Y-%m-%d %H:%M ET"),
        }
    if ex in {"TSE", "JP_IDX"}:
        local = now.astimezone(JST)
        is_weekday = local.weekday() < 5
        is_open = is_weekday and (
            (time(9, 0) <= local.time() <= time(11, 30))
            or (time(12, 30) <= local.time() <= time(15, 0))
        )
        return {
            "exchange": ex,
            "timezone": "Asia/Tokyo",
            "session_open_local": "09:00 JST",
            "session_close_local": "15:00 JST",
            "market_status": "OPEN" if is_open else "CLOSED",
            "local_time": local.strftime("%Y-%m-%d %H:%M JST"),
        }
    if ex in {"COMMODITY", "FX"}:
        local = now.astimezone(IST)
        is_open = local.weekday() < 5
        return {
            "exchange": ex,
            "timezone": "UTC",
            "session_open_local": "24x5 indicative",
            "session_close_local": "Fri 22:00 UTC",
            "market_status": "OPEN" if is_open else "CLOSED",
            "local_time": local.strftime("%Y-%m-%d %H:%M IST"),
        }
    return {
        "exchange": ex,
        "timezone": "UTC",
        "session_open_local": "—",
        "session_close_local": "—",
        "market_status": "CLOSED",
        "local_time": now.strftime("%Y-%m-%d %H:%M UTC"),
    }


def date_from_str(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    return date.fromisoformat(val[:10])
