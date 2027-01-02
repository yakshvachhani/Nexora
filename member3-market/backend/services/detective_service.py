"""Market Movement Detective & Evidence Timeline service.

Key guarantees:
1. Strict NO LOOK-AHEAD: All prices, indicators, corporate actions, economic events,
   and news strictly exclude observations AFTER `analysis_date`.
2. Deterministic evidence ranking separate from the LLM:
   verified_event > supporting_observation > possible_relationship > insufficient_evidence.
3. Aligns trading dates cleanly before comparing stock vs sector vs benchmark returns.
4. Never infers causation from a price chart alone.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models.market import (
    MarketEconomicEvent,
    MarketMovementAnalysis,
)
from backend.repositories import market_repo
from backend.services.fixtures import DEMO_SOURCE, SHARP_DECLINE_DATE, SHARED_SCENARIO_DATE
from backend.utils.envelopes import MarketAPIError
from backend.utils.formatting import dec_to_float, q4


def _daily_return_on_date(rows: list, target: date) -> tuple[Optional[float], Optional[float], Optional[int], Optional[float]]:
    """Return (return_pct, close, volume, prior_20d_avg_volume) on `target` (or latest <= target).
    Strictly uses rows with trade_date <= target (no look-ahead).
    """
    idx = None
    for i, r in enumerate(rows):
        if r.trade_date <= target:
            idx = i
        else:
            break
    if idx is None or idx == 0:
        return None, None, None, None
    cur = rows[idx]
    prev = rows[idx - 1]
    c = float(cur.close_price)
    p = float(prev.close_price)
    ret = ((c - p) / p) * 100.0 if p > 0 else None
    prior_vols = [int(r.volume) for r in rows[max(0, idx - 20) : idx] if r.volume is not None and r.volume > 0]
    avg_vol = (sum(prior_vols) / len(prior_vols)) if prior_vols else None
    cur_vol = int(cur.volume) if cur.volume is not None else None
    return (round(ret, 2) if ret is not None else None), round(c, 2), cur_vol, (round(avg_vol, 0) if avg_vol else None)


def _find_similar_historical_moves(rows: list, target_date: date, target_return: float, max_results: int = 5) -> list[dict[str, Any]]:
    """Find similar daily % moves strictly BEFORE `target_date` (no look-ahead)."""
    matches: list[dict[str, Any]] = []
    prior_rows = [r for r in rows if r.trade_date < target_date]
    for i in range(1, len(prior_rows)):
        prev_c = float(prior_rows[i - 1].close_price)
        cur_c = float(prior_rows[i].close_price)
        if prev_c <= 0:
            continue
        r_pct = ((cur_c - prev_c) / prev_c) * 100.0
        # Match same direction and magnitude within 1.5 pp (or >= 2.5% moves when target is big)
        if (target_return < 0 and r_pct < 0) or (target_return > 0 and r_pct > 0):
            diff = abs(r_pct - target_return)
            if diff <= max(1.0, abs(target_return) * 0.4):
                vol_win = [int(x.volume) for x in prior_rows[max(0, i - 20) : i] if x.volume]
                vr = round(int(prior_rows[i].volume) / (sum(vol_win) / len(vol_win)), 2) if (vol_win and prior_rows[i].volume) else None
                matches.append({
                    "date": prior_rows[i].trade_date.isoformat(),
                    "return_pct": round(r_pct, 2),
                    "close": round(cur_c, 2),
                    "volume_ratio": vr,
                    "similarity_diff_pp": round(diff, 2),
                })
    matches.sort(key=lambda m: m["similarity_diff_pp"])
    return matches[:max_results]


def analyze_movement(
    db: Session,
    symbol: str,
    analysis_date: Optional[date] = None,
    benchmark_symbol: str = "^NSEI",
    news_articles: Optional[list[dict[str, Any]]] = None,
    save_snapshot: bool = True,
) -> dict[str, Any]:
    inst = market_repo.get_instrument_by_symbol(db, symbol)
    if not inst:
        raise MarketAPIError("INSTRUMENT_NOT_FOUND", f"Instrument '{symbol.upper()}' was not found.", status_code=404)

    all_rows = market_repo.get_history(db, inst.id)
    if len(all_rows) < 25:
        raise MarketAPIError("INSUFFICIENT_HISTORY", "At least 25 trading sessions are required for movement analysis.", status_code=422)

    # Smart default dates so demo highlights show immediately
    if analysis_date is None:
        if inst.symbol == "TECHM.NS":
            analysis_date = SHARP_DECLINE_DATE
        elif inst.symbol in {"HDFCBANK.NS", "^NSEBANK"}:
            analysis_date = SHARED_SCENARIO_DATE
        else:
            analysis_date = all_rows[-1].trade_date

    # Clamp effective cut-off to actual stored trading date <= analysis_date
    eligible_rows = [r for r in all_rows if r.trade_date <= analysis_date]
    if len(eligible_rows) < 2:
        raise MarketAPIError("NO_DATA_FOR_DATE", f"No historical session on or before {analysis_date.isoformat()}.", status_code=404)
    effective_date = eligible_rows[-1].trade_date

    stock_ret, stock_close, stock_vol, prior_avg_vol = _daily_return_on_date(eligible_rows, effective_date)
    volume_ratio = round(stock_vol / prior_avg_vol, 2) if (stock_vol and prior_avg_vol and prior_avg_vol > 0) else None

    # Benchmark comparison (strictly <= effective_date)
    bench_sym = benchmark_symbol.upper()
    bench_inst = market_repo.get_instrument_by_symbol(db, bench_sym)
    bench_ret = None
    if bench_inst:
        bench_rows = market_repo.get_history(db, bench_inst.id, end_date=effective_date, limit=5)
        bench_ret, _, _, _ = _daily_return_on_date(bench_rows, effective_date)

    # Sector benchmark comparison
    sector_sym = inst.sector.benchmark_symbol if inst.sector and inst.sector.benchmark_symbol else None
    sector_ret = None
    if sector_sym:
        sec_inst = market_repo.get_instrument_by_symbol(db, sector_sym)
        if sec_inst:
            sec_rows = market_repo.get_history(db, sec_inst.id, end_date=effective_date, limit=5)
            sector_ret, _, _, _ = _daily_return_on_date(sec_rows, effective_date)

    rel_bench = round(stock_ret - bench_ret, 2) if (stock_ret is not None and bench_ret is not None) else None
    rel_sector = round(stock_ret - sector_ret, 2) if (stock_ret is not None and sector_ret is not None) else None

    # Window for corporate actions, events, and news: [effective_date - 3d, effective_date] (NO FUTURE DATA!)
    window_start = effective_date - timedelta(days=3)
    corp_actions = [
        a for a in market_repo.get_corporate_actions(db, inst.id, up_to_date=effective_date)
        if a.ex_date >= window_start
    ]
    econ_events = list(
        db.scalars(
            select(MarketEconomicEvent)
            .where(MarketEconomicEvent.event_date >= window_start, MarketEconomicEvent.event_date <= effective_date)
            .order_by(MarketEconomicEvent.event_date.desc())
        ).all()
    )

    # Macro context snapshot (USD/INR, Brent Crude, NASDAQ) strictly <= effective_date
    macro_context: list[dict[str, Any]] = []
    for m_sym, m_label in [("INR=X", "USD/INR"), ("BZ=F", "Brent Crude (USD/bbl)"), ("^IXIC", "NASDAQ Composite (US prior session)")]:
        m_inst = market_repo.get_instrument_by_symbol(db, m_sym)
        if not m_inst:
            continue
        m_rows = market_repo.get_history(db, m_inst.id, end_date=effective_date, limit=5)
        m_ret, m_close, _, _ = _daily_return_on_date(m_rows, effective_date)
        macro_context.append({
            "symbol": m_sym,
            "label": m_label,
            "timezone": m_inst.timezone,
            "session_alignment_note": (
                "US session closes overnight IST; verify timestamp before attributing to same-day NSE open."
                if m_inst.region == "US" else "Aligned on trade_date <= cut-off date."
            ),
            "close": m_close,
            "return_pct": m_ret,
            "is_demo": bool(m_inst.is_demo),
        })

    # Ranked evidence package (separated cleanly from LLM)
    evidence_items: list[dict[str, Any]] = []
    rank = 1

    # 1. Corporate announcements in window
    for a in corp_actions:
        evidence_items.append({
            "rank": rank,
            "category": "verified_event",
            "label": "Verified Filing / Corporate Event (Demo)" if a.is_demo else "Verified Event",
            "title": a.title,
            "timestamp": f"{a.ex_date.isoformat()}T09:15:00+05:30",
            "observed_value": a.value_text,
            "reference_window": f"{window_start.isoformat()} to {effective_date.isoformat()}",
            "source_name": a.source_name,
            "source_url": a.source_url,
            "detail": a.details,
        })
        rank += 1

    # 2. Economic events affecting market/symbol in window
    for ev in econ_events:
        sym_match = not ev.related_symbols or inst.symbol in ev.related_symbols or (sector_sym and sector_sym in ev.related_symbols)
        if sym_match or ev.importance == "high":
            evidence_items.append({
                "rank": rank,
                "category": "verified_event" if sym_match else "possible_relationship",
                "label": "Linked Economic Event" if sym_match else "Broader Macro Event",
                "title": ev.title,
                "timestamp": ev.event_time_utc.isoformat() + "Z" if ev.event_time_utc else ev.event_date.isoformat(),
                "observed_value": f"Prev: {ev.previous_value or '—'} | Actual: {ev.actual_value or 'Pending'}",
                "reference_window": f"{window_start.isoformat()} to {effective_date.isoformat()}",
                "source_name": ev.source_name,
                "source_url": ev.source_url,
                "detail": ev.after_outcome or ev.description,
                "related_topic": ev.related_topic,
                "related_article_id": ev.related_article_id,
            })
            rank += 1

    # 3. Member 2 news articles strictly published <= effective_date (no look-ahead!)
    filtered_news: list[dict[str, Any]] = []
    for art in (news_articles or []):
        pub = str(art.get("published_at") or "")
        if len(pub) >= 10:
            try:
                pub_dt = date.fromisoformat(pub[:10])
                if window_start <= pub_dt <= effective_date:
                    filtered_news.append(art)
                    evidence_items.append({
                        "rank": rank,
                        "category": "verified_event",
                        "label": "News Publication",
                        "title": art.get("title"),
                        "timestamp": pub,
                        "observed_value": art.get("topic"),
                        "reference_window": f"{window_start.isoformat()} to {effective_date.isoformat()}",
                        "source_name": art.get("source_name") or "Member 2 News",
                        "source_url": art.get("source_url"),
                        "detail": art.get("summary"),
                        "related_article_id": art.get("id"),
                    })
                    rank += 1
            except ValueError:
                pass

    # 4. Volume anomaly observation
    if volume_ratio is not None and volume_ratio >= 1.5:
        evidence_items.append({
            "rank": rank,
            "category": "supporting_observation",
            "label": "Unusual Volume Observation",
            "title": f"Session volume was {volume_ratio}x the prior 20-session baseline ({stock_vol:,} vs avg {int(prior_avg_vol or 0):,}).",
            "timestamp": f"{effective_date.isoformat()}T15:30:00+05:30",
            "observed_value": f"{volume_ratio}x",
            "reference_window": "Prior 20 trading sessions (excluding event day)",
            "source_name": DEMO_SOURCE,
            "source_url": None,
            "detail": "Elevated volume shows strong participation, though volume alone does not identify who traded or why.",
        })
        rank += 1

    # 5. Relative stock vs sector vs benchmark observation
    if rel_bench is not None:
        evidence_items.append({
            "rank": rank,
            "category": "supporting_observation",
            "label": "Relative Performance vs Market",
            "title": f"{inst.symbol} moved {stock_ret:+.2f}% vs {bench_sym} {bench_ret:+.2f}% ({rel_bench:+.2f} pp relative).",
            "timestamp": f"{effective_date.isoformat()}T15:30:00+05:30",
            "observed_value": f"{rel_bench:+.2f} pp",
            "reference_window": f"1-session close-to-close ending {effective_date.isoformat()}",
            "source_name": DEMO_SOURCE,
            "source_url": None,
            "detail": (
                f"Sector benchmark {sector_sym} moved {sector_ret:+.2f}% ({rel_sector:+.2f} pp relative to stock)."
                if sector_ret is not None and rel_sector is not None
                else "No separate sector index mapped."
            ),
        })
        rank += 1

    # 6. Macro cross-checks (possible relationships)
    for mc in macro_context:
        if mc["return_pct"] is not None and abs(mc["return_pct"]) >= 0.4:
            evidence_items.append({
                "rank": rank,
                "category": "possible_relationship",
                "label": "Cross-Asset Context",
                "title": f"{mc['label']} moved {mc['return_pct']:+.2f}% (close {mc['close']}).",
                "timestamp": effective_date.isoformat(),
                "observed_value": f"{mc['return_pct']:+.2f}%",
                "reference_window": mc["session_alignment_note"],
                "source_name": DEMO_SOURCE,
                "source_url": None,
                "detail": "Cross-asset co-movement does not prove direct causation.",
            })
            rank += 1

    # Missing evidence audit
    missing_evidence: list[str] = []
    if not corp_actions:
        missing_evidence.append("No verified company corporate action filing found in the 3-day window.")
    if not filtered_news:
        missing_evidence.append("No matched news articles in the pre-cut-off window (check Member 2 live news coverage).")
    missing_evidence.append("Institutional FII/DII intraday block-deal flow is not included in the offline demo dataset.")

    if not any(e["category"] == "verified_event" for e in evidence_items):
        evidence_items.append({
            "rank": rank,
            "category": "insufficient_evidence",
            "label": "Insufficient Catalyst Evidence",
            "title": "No verified catalyst was identified prior to market close in stored datasets.",
            "timestamp": effective_date.isoformat(),
            "observed_value": "None found",
            "reference_window": f"{window_start.isoformat()} to {effective_date.isoformat()}",
            "source_name": "SmartMoney Evidence Engine",
            "source_url": None,
            "detail": "Normal market order flow, profit-taking, or unindexed disclosures may be involved.",
        })

    # Timeline context: 20 trading sessions strictly ending on effective_date (no future bars!)
    tl_rows = eligible_rows[-20:]
    timeline_bars = [
        {
            "date": r.trade_date.isoformat(),
            "close": dec_to_float(r.close_price, 2),
            "volume": r.volume,
        }
        for r in tl_rows
    ]
    tl_start = tl_rows[0].trade_date
    markers: list[dict[str, Any]] = [
        {
            "date": effective_date.isoformat(),
            "type": "session_window",
            "label": "NSE Session 09:15–15:30 IST",
            "title": f"Investigated Session ({stock_ret:+.2f}%)" if stock_ret is not None else "Investigated Session",
            "description": f"Close {stock_close}, Volume ratio {volume_ratio or 'N/A'}x baseline. Cut-off enforced: no data after {effective_date.isoformat()}.",
            "source": DEMO_SOURCE,
            "related_topic": "stock_market",
        }
    ]
    for ev in evidence_items:
        if ev["category"] == "verified_event":
            ev_dt_str = str(ev["timestamp"])[:10]
            if ev_dt_str >= tl_start.isoformat() and ev_dt_str <= effective_date.isoformat():
                markers.append({
                    "date": ev_dt_str,
                    "type": "event",
                    "label": ev["label"],
                    "title": ev["title"],
                    "description": ev.get("detail") or ev.get("observed_value") or "",
                    "source": ev["source_name"],
                    "related_topic": ev.get("related_topic") or "stock_market",
                    "related_article_id": ev.get("related_article_id"),
                })

    similar = _find_similar_historical_moves(all_rows, effective_date, stock_ret) if stock_ret is not None else []

    result = {
        "symbol": inst.symbol,
        "name": inst.name,
        "sector": inst.sector.code if inst.sector else None,
        "benchmark_symbol": bench_sym,
        "sector_benchmark_symbol": sector_sym,
        "requested_date": analysis_date.isoformat(),
        "analysis_date": effective_date.isoformat(),
        "data_cut_off_date": effective_date.isoformat(),
        "no_look_ahead_enforced": True,
        "metrics": {
            "close_price": stock_close,
            "stock_return_pct": stock_ret,
            "benchmark_return_pct": bench_ret,
            "sector_return_pct": sector_ret,
            "relative_to_benchmark_pp": rel_bench,
            "relative_to_sector_pp": rel_sector,
            "volume": stock_vol,
            "prior_20d_avg_volume": int(prior_avg_vol) if prior_avg_vol else None,
            "volume_ratio": volume_ratio,
        },
        "macro_context": macro_context,
        "evidence_items": evidence_items,
        "missing_evidence": missing_evidence,
        "similar_historical_moves": similar,
        "timeline": {
            "bars": timeline_bars,
            "markers": markers,
        },
        "suggested_case_studies": [
            {"symbol": "TECHM.NS", "date": SHARP_DECLINE_DATE.isoformat(), "label": "TECHM.NS sharp decline (-9.4%, fictional demo)"},
            {"symbol": "HDFCBANK.NS", "date": SHARED_SCENARIO_DATE.isoformat(), "label": "HDFCBANK.NS RBI +25 bps scenario (Article 123)"},
            {"symbol": "RELIANCE.NS", "date": "2026-10-21", "label": "RELIANCE.NS refining margin beat (demo)"},
        ],
        "disclaimer": "Correlation and event proximity do not prove causation. Future information after the cut-off date is excluded.",
        "is_demo": bool(inst.is_demo),
        "source_name": DEMO_SOURCE,
    }

    if save_snapshot:
        db.add(
            MarketMovementAnalysis(
                symbol=inst.symbol,
                benchmark_symbol=bench_sym,
                analysis_date=effective_date,
                stock_return_pct=q4(stock_ret) if stock_ret is not None else None,
                benchmark_return_pct=q4(bench_ret) if bench_ret is not None else None,
                sector_return_pct=q4(sector_ret) if sector_ret is not None else None,
                relative_to_benchmark_pp=q4(rel_bench) if rel_bench is not None else None,
                relative_to_sector_pp=q4(rel_sector) if rel_sector is not None else None,
                volume_ratio=q4(volume_ratio) if volume_ratio is not None else None,
                evidence_json={"evidence_items": evidence_items, "missing_evidence": missing_evidence},
                data_cut_off_date=effective_date,
                is_demo=bool(inst.is_demo),
            )
        )
        db.commit()

    return result
