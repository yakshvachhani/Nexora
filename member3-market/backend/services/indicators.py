"""Deterministic technical indicators and series normalization utilities.

All calculations handle None/missing observations explicitly and document their
warm-up windows. No indicator is presented as a guaranteed trading signal.
"""
from __future__ import annotations

import math
from typing import Any, Optional


def _round_opt(val: Optional[float], places: int = 4) -> Optional[float]:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return None
    return round(val, places)


def sma(values: list[Optional[float]], period: int) -> list[Optional[float]]:
    """Simple Moving Average. Warm-up: first (period - 1) values are None.
    Any window containing a missing observation returns None (no silent imputation).
    """
    if period <= 0:
        raise ValueError("SMA period must be positive")
    out: list[Optional[float]] = [None] * len(values)
    for i in range(period - 1, len(values)):
        window = values[i - period + 1 : i + 1]
        if any(v is None for v in window):
            out[i] = None
        else:
            out[i] = _round_opt(sum(window) / period)  # type: ignore[arg-type]
    return out


def ema(values: list[Optional[float]], period: int) -> list[Optional[float]]:
    """Exponential Moving Average seeded with the first valid SMA(period).
    Multiplier k = 2 / (period + 1). Missing values reset/skip safely.
    """
    if period <= 0:
        raise ValueError("EMA period must be positive")
    out: list[Optional[float]] = [None] * len(values)
    k = 2.0 / (period + 1.0)
    prev: Optional[float] = None
    buffer: list[float] = []

    for i, v in enumerate(values):
        if v is None:
            out[i] = None
            continue
        if prev is None:
            buffer.append(float(v))
            if len(buffer) == period:
                prev = sum(buffer) / period
                out[i] = _round_opt(prev)
        else:
            prev = (float(v) - prev) * k + prev
            out[i] = _round_opt(prev)
    return out


def rsi(values: list[Optional[float]], period: int = 14) -> list[Optional[float]]:
    """Relative Strength Index using Wilder's smoothing.
    Warm-up: first `period` points are None; valid from index `period` onward.
    """
    if period <= 0:
        raise ValueError("RSI period must be positive")
    n = len(values)
    out: list[Optional[float]] = [None] * n
    if n <= period:
        return out

    gains: list[Optional[float]] = [None] * n
    losses: list[Optional[float]] = [None] * n
    for i in range(1, n):
        if values[i] is None or values[i - 1] is None:
            continue
        delta = float(values[i]) - float(values[i - 1])  # type: ignore[arg-type]
        gains[i] = max(delta, 0.0)
        losses[i] = max(-delta, 0.0)

    init_gains = gains[1 : period + 1]
    init_losses = losses[1 : period + 1]
    if any(g is None for g in init_gains) or any(l is None for l in init_losses):
        # Fallback: locate first contiguous valid window
        start_idx = None
        for i in range(1, n - period + 1):
            wg = gains[i : i + period]
            wl = losses[i : i + period]
            if all(g is not None for g in wg) and all(l is not None for l in wl):
                start_idx = i + period - 1
                avg_gain = sum(wg) / period  # type: ignore[arg-type]
                avg_loss = sum(wl) / period  # type: ignore[arg-type]
                break
        if start_idx is None:
            return out
    else:
        start_idx = period
        avg_gain = sum(init_gains) / period  # type: ignore[arg-type]
        avg_loss = sum(init_losses) / period  # type: ignore[arg-type]

    def _calc_rsi(ag: float, al: float) -> float:
        if al == 0:
            return 100.0 if ag > 0 else 50.0
        rs = ag / al
        return 100.0 - (100.0 / (1.0 + rs))

    out[start_idx] = _round_opt(_calc_rsi(avg_gain, avg_loss), 2)
    for i in range(start_idx + 1, n):
        g, l = gains[i], losses[i]
        if g is None or l is None:
            out[i] = None
            continue
        avg_gain = ((avg_gain * (period - 1)) + g) / period
        avg_loss = ((avg_loss * (period - 1)) + l) / period
        out[i] = _round_opt(_calc_rsi(avg_gain, avg_loss), 2)
    return out


def macd(
    values: list[Optional[float]],
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> dict[str, list[Optional[float]]]:
    """MACD line (EMA_fast - EMA_slow), Signal line (EMA_signal of MACD), and Histogram."""
    if not (0 < fast < slow and signal > 0):
        raise ValueError("MACD requires 0 < fast < slow and signal > 0")
    ema_fast = ema(values, fast)
    ema_slow = ema(values, slow)
    macd_line: list[Optional[float]] = []
    for f_val, s_val in zip(ema_fast, ema_slow):
        if f_val is None or s_val is None:
            macd_line.append(None)
        else:
            macd_line.append(_round_opt(f_val - s_val))
    signal_line = ema(macd_line, signal)
    hist: list[Optional[float]] = []
    for m_val, sig_val in zip(macd_line, signal_line):
        if m_val is None or sig_val is None:
            hist.append(None)
        else:
            hist.append(_round_opt(m_val - sig_val))
    return {"macd": macd_line, "signal": signal_line, "histogram": hist}


def bollinger_bands(
    values: list[Optional[float]],
    period: int = 20,
    num_std: float = 2.0,
) -> dict[str, list[Optional[float]]]:
    """Bollinger Bands using population standard deviation over `period`."""
    if period <= 1 or num_std <= 0:
        raise ValueError("Bollinger requires period > 1 and num_std > 0")
    middle = sma(values, period)
    upper: list[Optional[float]] = [None] * len(values)
    lower: list[Optional[float]] = [None] * len(values)

    for i in range(period - 1, len(values)):
        mid = middle[i]
        window = values[i - period + 1 : i + 1]
        if mid is None or any(v is None for v in window):
            continue
        variance = sum((float(v) - mid) ** 2 for v in window) / period  # type: ignore[arg-type]
        sd = math.sqrt(variance)
        upper[i] = _round_opt(mid + num_std * sd)
        lower[i] = _round_opt(mid - num_std * sd)
    return {"upper": upper, "middle": middle, "lower": lower}


def normalize_to_base(series: list[dict[str, Any]], base_value: float = 100.0) -> list[dict[str, Any]]:
    """Rebase a price series [{date, close}, ...] so the first non-null close equals base_value."""
    base_price: Optional[float] = None
    for row in series:
        c = row.get("close")
        if c is not None and float(c) > 0:
            base_price = float(c)
            break
    if base_price is None:
        return [{"date": r["date"], "value": None} for r in series]
    return [
        {
            "date": r["date"],
            "value": _round_opt((float(r["close"]) / base_price) * base_value, 2)
            if r.get("close") is not None
            else None,
        }
        for r in series
    ]


def align_and_normalize_series(
    series_map: dict[str, list[dict[str, Any]]],
    base_value: float = 100.0,
) -> dict[str, Any]:
    """Align multiple series on common trading dates (inner join of dates where all symbols exist)
    and rebase each to base_value (default 100). Reports excluded observation counts.
    """
    if not series_map:
        return {"dates": [], "series": {}, "excluded_dates_count": 0, "base_value": base_value}

    date_maps: dict[str, dict[str, Optional[float]]] = {}
    all_dates: set[str] = set()
    for sym, rows in series_map.items():
        dmap = {str(r["date"]): (float(r["close"]) if r.get("close") is not None else None) for r in rows}
        date_maps[sym] = dmap
        all_dates.update(dmap.keys())

    common_dates = sorted(
        dt for dt in all_dates if all(date_maps[sym].get(dt) is not None for sym in series_map)
    )
    excluded = len(all_dates) - len(common_dates)

    normalized: dict[str, list[Optional[float]]] = {}
    for sym, dmap in date_maps.items():
        if not common_dates:
            normalized[sym] = []
            continue
        first_val = dmap[common_dates[0]]
        if not first_val or first_val <= 0:
            normalized[sym] = [None] * len(common_dates)
            continue
        normalized[sym] = [_round_opt((dmap[dt] / first_val) * base_value, 2) for dt in common_dates]  # type: ignore[operator]

    return {
        "dates": common_dates,
        "series": normalized,
        "excluded_dates_count": excluded,
        "base_value": base_value,
        "alignment_method": "inner_join_common_trading_sessions",
    }


def indicator_metadata() -> dict[str, Any]:
    return {
        "sma_20": {"label": "SMA 20", "warmup_sessions": 20, "method": "Simple arithmetic mean of last 20 closes"},
        "sma_50": {"label": "SMA 50", "warmup_sessions": 50, "method": "Simple arithmetic mean of last 50 closes"},
        "sma_200": {"label": "SMA 200", "warmup_sessions": 200, "method": "Simple arithmetic mean of last 200 closes"},
        "ema_20": {"label": "EMA 20", "warmup_sessions": 20, "method": "Exponential moving average, k=2/(20+1), SMA-seeded"},
        "rsi_14": {"label": "RSI 14", "warmup_sessions": 15, "method": "Wilder smoothed Relative Strength Index (0–100)"},
        "macd": {"label": "MACD (12,26,9)", "warmup_sessions": 34, "method": "EMA(12) - EMA(26), signal EMA(9)"},
        "bollinger_20_2": {"label": "Bollinger Bands (20,2)", "warmup_sessions": 20, "method": "SMA(20) ± 2 population standard deviations"},
        "disclaimer": "Technical indicators summarize historical prices only and are not guaranteed trading signals or buy/sell advice.",
    }
