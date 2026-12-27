"""Unit tests for deterministic technical indicators and series alignment."""
from __future__ import annotations

import pytest

from backend.services.indicators import (
    align_and_normalize_series,
    bollinger_bands,
    ema,
    macd,
    normalize_to_base,
    rsi,
    sma,
)


def test_sma_basic_and_warmup():
    vals = [10.0, 20.0, 30.0, 40.0, 50.0]
    res = sma(vals, 3)
    assert res == [None, None, 20.0, 30.0, 40.0]


def test_sma_missing_value_not_imputed():
    vals = [10.0, None, 30.0, 40.0, 50.0]
    res = sma(vals, 3)
    assert res[2] is None
    assert res[3] is None
    assert res[4] == 40.0


def test_ema_seeded_by_sma():
    vals = [1.0, 2.0, 3.0, 4.0, 5.0]
    res = ema(vals, 3)
    assert res[0] is None and res[1] is None
    assert res[2] == 2.0  # SMA(1,2,3)
    assert res[3] == 3.0  # (4-2)*0.5 + 2
    assert res[4] == 4.0


def test_rsi_bounds_and_monotonic():
    rising = [float(100 + i) for i in range(30)]
    r_up = rsi(rising, 14)
    assert all(x is None for x in r_up[:14])
    assert r_up[14] == 100.0
    assert r_up[-1] == 100.0

    falling = [float(200 - i) for i in range(30)]
    r_dn = rsi(falling, 14)
    assert r_dn[14] == 0.0
    assert r_dn[-1] == 0.0


def test_macd_structure_and_warmup():
    vals = [100.0 + i * 0.5 + (i % 4) for i in range(60)]
    out = macd(vals, fast=12, slow=26, signal=9)
    assert len(out["macd"]) == 60
    assert all(v is None for v in out["macd"][:25])
    assert out["macd"][25] is not None
    assert out["signal"][33] is not None
    assert out["histogram"][-1] == pytest.approx(out["macd"][-1] - out["signal"][-1], abs=1e-3)


def test_bollinger_bands_ordering():
    vals = [100.0 + (i % 5) * 2 for i in range(30)]
    bb = bollinger_bands(vals, period=20, num_std=2.0)
    assert all(x is None for x in bb["middle"][:19])
    assert bb["upper"][-1] > bb["middle"][-1] > bb["lower"][-1]


def test_normalize_and_align_common_sessions():
    s1 = [{"date": "2026-01-01", "close": 100}, {"date": "2026-01-02", "close": 110}, {"date": "2026-01-03", "close": 120}]
    s2 = [{"date": "2026-01-01", "close": 500}, {"date": "2026-01-03", "close": 550}]
    aligned = align_and_normalize_series({"A": s1, "B": s2}, base_value=100.0)
    assert aligned["dates"] == ["2026-01-01", "2026-01-03"]
    assert aligned["excluded_dates_count"] == 1
    assert aligned["series"]["A"] == [100.0, 120.0]
    assert aligned["series"]["B"] == [100.0, 110.0]

    single = normalize_to_base(s1, base_value=100.0)
    assert single[0]["value"] == 100.0
    assert single[-1]["value"] == 120.0
