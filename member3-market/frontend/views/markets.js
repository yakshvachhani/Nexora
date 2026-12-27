/**
 * /markets — Market Overview, Indices, Global, Commodities, FX, Breadth,
 * Sentiment, Sector Heatmap, Gainers/Losers/Active/Volume, 52W High/Low,
 * Stock Explorer & Screener (autocomplete, filters, sort, pagination,
 * saved screeners, compare up to 4 stocks).
 */
import { renderPriceChart, renderVolumeChart } from "../lib/charts.js";
import {
  changeClass,
  csvCell,
  downloadTextFile,
  escapeHtml,
  fmtCompactVolume,
  fmtINR,
  fmtMetricOrNA,
  fmtMoneyByCurrency,
  fmtNum,
  fmtPct,
} from "../lib/format.js";

export async function renderMarketsView(root, env) {
  const { api, charts, t, navigate, notify, addListener } = env;

  const state = {
    selectedSymbol: "^NSEI",
    selectedRange: "6M",
    chartType: "area",
    overview: null,
    screener: { items: [], pagination: { page: 1, page_size: 12, total_items: 0, total_pages: 1 } },
    filters: {
      q: "", sector: "", cap_bracket: "", exchange: "",
      pe_max: "", roe_min: "", de_max: "", div_yield_min: "",
      rev_growth_min: "", profit_growth_min: "", price_min: "", price_max: "",
      sort_by: "market_cap_cr", sort_dir: "desc", page: 1, page_size: 12,
    },
    compareSet: new Set(),
    savedScreeners: [],
    moversTab: "gainers",
  };

  root.innerHTML = `<div class="sm-market-stack"><div class="sm-market-skeleton"></div><div class="sm-market-skeleton"></div></div>`;

  let overviewRes;
  try {
    overviewRes = await api.request("/overview");
  } catch (err) {
    if (err.name === "AbortError") return;
    root.innerHTML = `<div class="sm-market-error"><strong>${escapeHtml(t("error_generic"))}</strong><p>${escapeHtml(err.message)}</p><button class="sm-market-btn sm-market-btn-sm" data-retry>${escapeHtml(t("retry"))}</button></div>`;
    const rb = root.querySelector("[data-retry]");
    if (rb) addListener(rb, "click", () => renderMarketsView(root, env));
    return;
  }

  state.overview = overviewRes.data;

  async function loadSavedScreeners() {
    try {
      const r = await api.request("/screeners");
      state.savedScreeners = r.data || [];
    } catch (_e) {
      state.savedScreeners = [];
    }
  }

  async function loadScreener() {
    const qs = new URLSearchParams();
    Object.entries(state.filters).forEach(([k, v]) => {
      if (v !== "" && v !== null && v !== undefined) qs.set(k, String(v));
    });
    const res = await api.request(`/stocks?${qs.toString()}`);
    state.screener = res.data;
    paintScreenerTable();
  }

  async function loadIndexChart() {
    const canvas = root.querySelector("#sm-market-idx-chart");
    const volCanvas = root.querySelector("#sm-market-idx-vol");
    if (!canvas) return;
    try {
      const hist = await api.request(`/stocks/${encodeURIComponent(state.selectedSymbol)}/history?range=${state.selectedRange}`);
      const d = hist.data;
      renderPriceChart(charts, "idx-main", canvas, {
        bars: d.bars || [],
        chartType: state.chartType,
      }, { symbol: state.selectedSymbol });
      if (volCanvas) renderVolumeChart(charts, "idx-vol", volCanvas, d.bars || []);
      const metaEl = root.querySelector("#sm-market-idx-meta");
      if (metaEl) {
        metaEl.textContent = `${d.symbol} • ${d.bars?.length || 0} sessions • ${d.adjustment_basis || ""} • ${d.is_demo ? "Demo Fixture" : d.source_name}`;
      }
      const warnEl = root.querySelector("#sm-market-idx-warn");
      if (warnEl) {
        warnEl.textContent = d.warning || "";
        warnEl.style.display = d.warning ? "block" : "none";
      }
    } catch (err) {
      if (err.name !== "AbortError") notify(err.message, "error");
    }
  }

  function heatBg(pct) {
    if (pct === null || pct === undefined) return "background:#E5ECE8;color:#33413C;";
    if (pct >= 2) return "background:#14532D;color:#FFFFFF;";
    if (pct >= 0.75) return "background:#15803D;color:#FFFFFF;";
    if (pct > 0) return "background:#DCFCE7;color:#14532D;";
    if (pct <= -2) return "background:#991B1B;color:#FFFFFF;";
    if (pct <= -0.75) return "background:#DC2626;color:#FFFFFF;";
    if (pct < 0) return "background:#FEE2E2;color:#991B1B;";
    return "background:#F1F5F3;color:#33413C;";
  }

  function paintMovers() {
    const ov = state.overview;
    const container = root.querySelector("#sm-market-movers-body");
    if (!container) return;
    const listMap = {
      gainers: ov.gainers || [],
      losers: ov.losers || [],
      active: ov.most_active || [],
      volume: ov.volume_leaders || [],
      highs: ov.near_52w_highs || [],
      lows: ov.near_52w_lows || [],
    };
    const rows = listMap[state.moversTab] || [];
    if (!rows.length) {
      container.innerHTML = `<div class="sm-market-empty">${escapeHtml(t("empty_state"))}</div>`;
      return;
    }
    container.innerHTML = `<div class="sm-market-list">${rows.map((s) => `
      <div class="sm-market-list-row" data-open-stock="${escapeHtml(s.symbol)}" role="button" tabindex="0">
        <div class="sm-market-row">
          <span class="sm-market-logo-chip">${escapeHtml(s.logo_label || s.symbol.slice(0, 3))}</span>
          <div>
            <div style="font-weight:700;font-size:13px">${escapeHtml(s.short_name)}</div>
            <div class="sm-market-small">${escapeHtml(s.symbol)} • Vol ${fmtCompactVolume(s.volume)}</div>
          </div>
        </div>
        <div class="sm-market-right sm-market-num">
          <div style="font-weight:700;font-size:13px">${fmtINR(s.last_price)}</div>
          <div class="${changeClass(s.percent_change)}" style="font-size:12px">${fmtPct(s.percent_change)}</div>
        </div>
      </div>`).join("")}</div>`;
    container.querySelectorAll("[data-open-stock]").forEach((el) => {
      addListener(el, "click", () => navigate(`/stocks/${encodeURIComponent(el.dataset.openStock)}`));
    });
  }

  function paintScreenerTable() {
    const body = root.querySelector("#sm-market-screener-body");
    const info = root.querySelector("#sm-market-screener-info");
    const cmpBtn = root.querySelector("#sm-market-compare-btn");
    if (!body) return;

    const { items = [], pagination = {}, excluded_by_filters = 0, universe_count = 0 } = state.screener;
    if (info) {
      info.textContent = `Showing ${items.length} of ${pagination.total_items || 0} matches (Universe: ${universe_count} NSE demo equities, excluded: ${excluded_by_filters}). Unavailable metrics display as N/A.`;
    }
    if (cmpBtn) {
      cmpBtn.disabled = state.compareSet.size < 2;
      cmpBtn.textContent = `${t("compare_btn")} (${state.compareSet.size}/4)`;
    }

    if (!items.length) {
      body.innerHTML = `<tr><td colspan="12"><div class="sm-market-empty">${escapeHtml(t("empty_state"))}</div></td></tr>`;
    } else {
      body.innerHTML = items.map((s) => `
        <tr>
          <td><input type="checkbox" data-cmp="${escapeHtml(s.symbol)}" ${state.compareSet.has(s.symbol) ? "checked" : ""} aria-label="Compare ${escapeHtml(s.symbol)}"></td>
          <td>
            <button class="sm-market-stock-link" data-open-stock="${escapeHtml(s.symbol)}">
              <span class="sm-market-logo-chip">${escapeHtml(s.logo_label || s.symbol.slice(0, 3))}</span>
              <span>
                <span class="sm-market-stock-name">${escapeHtml(s.short_name)}</span><br>
                <span class="sm-market-small">${escapeHtml(s.symbol)} • ${escapeHtml(s.exchange_alt_symbol || "NSE")}</span>
              </span>
            </button>
          </td>
          <td><span class="sm-market-badge sm-market-badge-soft">${escapeHtml(s.sector || "—")}</span></td>
          <td class="sm-market-right sm-market-num">${fmtINR(s.last_price)}</td>
          <td class="sm-market-right sm-market-num ${changeClass(s.percent_change)}">${fmtPct(s.percent_change)}</td>
          <td class="sm-market-right sm-market-num">${fmtMetricOrNA(s.market_cap_cr, "", 0)}</td>
          <td class="sm-market-right sm-market-num">${fmtMetricOrNA(s.pe_ratio, "x")}</td>
          <td class="sm-market-right sm-market-num">${fmtMetricOrNA(s.roe_pct, "%")}</td>
          <td class="sm-market-right sm-market-num">${fmtMetricOrNA(s.debt_to_equity, "")}</td>
          <td class="sm-market-right sm-market-num">${fmtMetricOrNA(s.revenue_growth_pct, "%")}</td>
          <td class="sm-market-right sm-market-num">${fmtMetricOrNA(s.dividend_yield_pct, "%")}</td>
          <td>
            <div class="sm-market-row" style="gap:4px">
              <button class="sm-market-btn sm-market-btn-sm" data-open-stock="${escapeHtml(s.symbol)}" title="Research">${escapeHtml(t("view_research"))}</button>
              <button class="sm-market-btn sm-market-btn-sm" data-detective="${escapeHtml(s.symbol)}" title="Detective">?</button>
              <button class="sm-market-btn sm-market-btn-sm" data-quick-wl="${escapeHtml(s.symbol)}" title="Add to default watchlist">+</button>
            </div>
          </td>
        </tr>`).join("");
    }

    const pg = root.querySelector("#sm-market-pagination");
    if (pg) {
      const p = pagination.page || 1;
      const tp = pagination.total_pages || 1;
      pg.innerHTML = `
        <button class="sm-market-btn sm-market-btn-sm" data-pg="${p - 1}" ${p <= 1 ? "disabled" : ""}>← Prev</button>
        <span class="sm-market-small">Page ${p} / ${tp}</span>
        <button class="sm-market-btn sm-market-btn-sm" data-pg="${p + 1}" ${p >= tp ? "disabled" : ""}>Next →</button>`;
      pg.querySelectorAll("[data-pg]").forEach((btn) => {
        addListener(btn, "click", () => {
          state.filters.page = Number(btn.dataset.pg);
          loadScreener();
        });
      });
    }

    body.querySelectorAll("[data-open-stock]").forEach((el) => {
      addListener(el, "click", () => navigate(`/stocks/${encodeURIComponent(el.dataset.openStock)}`));
    });
    body.querySelectorAll("[data-detective]").forEach((el) => {
      addListener(el, "click", () => navigate(`/market-detective?symbol=${encodeURIComponent(el.dataset.detective)}`));
    });
    body.querySelectorAll("[data-quick-wl]").forEach((el) => {
      addListener(el, "click", async () => {
        try {
          const wls = await api.request("/watchlist");
          const first = (wls.data || [])[0];
          if (!first) return notify("Create a watchlist first.", "warning");
          await api.request(`/watchlist/${first.id}/items`, {
            method: "POST",
            body: JSON.stringify({ symbol: el.dataset.quickWl }),
          });
          notify(`Added ${el.dataset.quickWl} to ${first.name}`, "success");
        } catch (err) {
          notify(err.message, "error");
        }
      });
    });
    body.querySelectorAll("[data-cmp]").forEach((chk) => {
      addListener(chk, "change", () => {
        const sym = chk.dataset.cmp;
        if (chk.checked) {
          if (state.compareSet.size >= 4) {
            chk.checked = false;
            notify("Compare supports up to 4 companies at once.", "warning");
            return;
          }
          state.compareSet.add(sym);
        } else {
          state.compareSet.delete(sym);
        }
        if (cmpBtn) {
          cmpBtn.disabled = state.compareSet.size < 2;
          cmpBtn.textContent = `${t("compare_btn")} (${state.compareSet.size}/4)`;
        }
      });
    });
  }

  async function openCompareModal() {
    const syms = Array.from(state.compareSet);
    if (syms.length < 2) return;
    try {
      const res = await api.request(`/stocks?symbols=${encodeURIComponent(syms.join(","))}`);
      const items = res.data?.items || [];
      const backdrop = document.createElement("div");
      backdrop.className = "sm-market-modal-backdrop";
      const metrics = [
        ["Price (INR)", (x) => fmtINR(x.last_price)],
        ["Daily Change", (x) => fmtPct(x.percent_change)],
        ["Market Cap (₹ Cr)", (x) => fmtMetricOrNA(x.market_cap_cr, "", 0)],
        ["P/E Ratio", (x) => fmtMetricOrNA(x.pe_ratio, "x")],
        ["P/B Ratio", (x) => fmtMetricOrNA(x.pb_ratio, "x")],
        ["ROE (%)", (x) => fmtMetricOrNA(x.roe_pct, "%")],
        ["ROCE (%)", (x) => fmtMetricOrNA(x.roce_pct, "%")],
        ["Debt / Equity", (x) => fmtMetricOrNA(x.debt_to_equity)],
        ["Operating Margin", (x) => fmtMetricOrNA(x.operating_margin_pct, "%")],
        ["Net Margin", (x) => fmtMetricOrNA(x.net_margin_pct, "%")],
        ["Revenue Growth", (x) => fmtMetricOrNA(x.revenue_growth_pct, "%")],
        ["Profit Growth", (x) => fmtMetricOrNA(x.profit_growth_pct, "%")],
        ["Dividend Yield", (x) => fmtMetricOrNA(x.dividend_yield_pct, "%")],
      ];
      backdrop.innerHTML = `
        <div class="sm-market-modal" style="max-width:780px">
          <div class="sm-market-between" style="margin-bottom:12px">
            <h3>Company Comparison (${items.length})</h3>
            <button class="sm-market-btn sm-market-btn-sm" data-close>Close</button>
          </div>
          <div class="sm-market-table-wrap">
            <table class="sm-market-table">
              <thead><tr><th>Metric</th>${items.map((x) => `<th class="sm-market-right">${escapeHtml(x.short_name)}<br><span class="sm-market-small">${escapeHtml(x.symbol)}</span></th>`).join("")}</tr></thead>
              <tbody>${metrics.map(([label, fn]) => `<tr><td><strong>${label}</strong></td>${items.map((x) => `<td class="sm-market-right sm-market-num">${fn(x)}</td>`).join("")}</tr>`).join("")}</tbody>
            </table>
          </div>
          <p class="sm-market-small" style="margin-top:10px">Demo fixture figures — unavailable ratios show as N/A (distinct from zero).</p>
        </div>`;
      root.appendChild(backdrop);
      const close = () => backdrop.remove();
      addListener(backdrop.querySelector("[data-close]"), "click", close);
      addListener(backdrop, "click", (e) => { if (e.target === backdrop) close(); });
    } catch (err) {
      notify(err.message, "error");
    }
  }

  function paintSavedScreeners() {
    const el = root.querySelector("#sm-market-saved-screeners");
    if (!el) return;
    if (!state.savedScreeners.length) {
      el.innerHTML = `<span class="sm-market-small">No saved screeners yet.</span>`;
      return;
    }
    el.innerHTML = state.savedScreeners.map((sc) => `
      <span class="sm-market-badge sm-market-badge-soft" style="gap:6px;padding:4px 10px">
        <button type="button" data-apply-scr="${sc.id}" style="background:none;border:none;cursor:pointer;color:inherit;font-weight:700;padding:0">${escapeHtml(sc.name)}</button>
        <button type="button" data-del-scr="${sc.id}" style="background:none;border:none;cursor:pointer;color:#DC2626;font-weight:700;padding:0" aria-label="Delete ${escapeHtml(sc.name)}">×</button>
      </span>`).join("");
    el.querySelectorAll("[data-apply-scr]").forEach((btn) => {
      addListener(btn, "click", () => {
        const sc = state.savedScreeners.find((x) => String(x.id) === btn.dataset.applyScr);
        if (!sc) return;
        state.filters = { ...state.filters, ...(sc.filters || {}), sort_by: sc.sort_by || "market_cap_cr", sort_dir: sc.sort_dir || "desc", page: 1 };
        loadScreener();
        notify(`Applied screener "${sc.name}"`, "info");
      });
    });
    el.querySelectorAll("[data-del-scr]").forEach((btn) => {
      addListener(btn, "click", async () => {
        try {
          await api.request(`/screeners/${btn.dataset.delScr}`, { method: "DELETE" });
          await loadSavedScreeners();
          paintSavedScreeners();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    });
  }

  const ov = state.overview;
  const b = ov.breadth;
  const sent = ov.sentiment;
  const advPct = b.included_count ? (b.advances / b.included_count) * 100 : 50;
  const decPct = b.included_count ? (b.declines / b.included_count) * 100 : 50;
  const uncPct = Math.max(0, 100 - advPct - decPct);

  root.innerHTML = `
    <div class="sm-market-stack">
      <div class="sm-market-page-head">
        <div>
          <h1>${escapeHtml(t("module_title"))}</h1>
          <p class="sm-market-page-sub">${escapeHtml(ov.meta_info?.universe_label || "")} • ${escapeHtml(ov.meta_info?.source_name || "")}</p>
        </div>
        <div class="sm-market-search-wrap">
          <input id="sm-market-global-search" class="sm-market-input" type="search" placeholder="${escapeHtml(t("search_placeholder"))}" autocomplete="off" />
          <div id="sm-market-autocomplete" class="sm-market-dropdown" style="display:none"></div>
        </div>
      </div>

      <!-- Indian Benchmarks & Sector Indices -->
      <section>
        <div class="sm-market-between" style="margin-bottom:10px">
          <h3>${escapeHtml(t("indian_indices"))}</h3>
          <span class="sm-market-badge sm-market-badge-demo">DEMO FIXTURE</span>
        </div>
        <div class="sm-market-grid-4">
          ${(ov.indian_indices || []).map((idx) => `
            <button type="button" class="sm-market-tile ${idx.symbol === state.selectedSymbol ? "sm-market-selected" : ""}" data-idx-tile="${escapeHtml(idx.symbol)}">
              <div class="sm-market-tile-top">
                <span>${escapeHtml(idx.short_name)}</span>
                <span class="sm-market-badge ${idx.market_status === "OPEN" ? "sm-market-badge-pos" : "sm-market-badge-soft"}">${escapeHtml(idx.market_status)}</span>
              </div>
              <div class="sm-market-tile-price">${fmtNum(idx.last_price, 2)}</div>
              <div class="sm-market-tile-sub ${changeClass(idx.percent_change)}">${idx.price_change >= 0 ? "+" : ""}${fmtNum(idx.price_change, 2)} (${fmtPct(idx.percent_change)})</div>
            </button>`).join("")}
        </div>
      </section>

      <!-- Main Index Chart + Market Breadth & Sentiment -->
      <section class="sm-market-grid-main">
        <div class="sm-market-card" id="sm-market-idx-card">
          <div class="sm-market-card-head">
            <div>
              <h2 id="sm-market-idx-title">NIFTY 50 (^NSEI)</h2>
              <div class="sm-market-small" id="sm-market-idx-meta">Loading chart...</div>
            </div>
            <div class="sm-market-row">
              <div class="sm-market-pills" id="sm-market-range-pills">
                ${["1D", "5D", "1M", "3M", "6M", "1Y", "MAX"].map((r) => `<button type="button" class="sm-market-pill ${r === state.selectedRange ? "sm-market-active" : ""}" data-range="${r}">${r}</button>`).join("")}
              </div>
              <select id="sm-market-chart-type" class="sm-market-select" style="width:auto" aria-label="Chart Type">
                <option value="area">Area</option>
                <option value="line">Line</option>
                <option value="candle">OHLC Candle</option>
              </select>
              <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-market-idx-full">⛶</button>
            </div>
          </div>
          <div id="sm-market-idx-warn" class="sm-market-banner sm-market-banner-warn" style="display:none;margin-bottom:8px"></div>
          <div class="sm-market-chart-box"><canvas id="sm-market-idx-chart"></canvas></div>
          <div class="sm-market-chart-sm" style="margin-top:8px"><canvas id="sm-market-idx-vol"></canvas></div>
        </div>

        <div class="sm-market-card sm-market-stack" style="gap:12px">
          <div class="sm-market-card-head" style="margin-bottom:0">
            <h3>${escapeHtml(t("market_breadth"))}</h3>
            <span class="sm-market-badge sm-market-badge-dark">${escapeHtml(sent.label)}</span>
          </div>
          <div class="sm-market-between">
            <div>
              <div class="sm-market-sentiment-score">${sent.score}</div>
              <div class="sm-market-small">Out of 100</div>
            </div>
            <div class="sm-market-right">
              <div style="font-weight:700;font-size:14px"><span class="sm-market-pos">${b.advances} Adv</span> / <span class="sm-market-neg">${b.declines} Dec</span></div>
              <div class="sm-market-small">A/D Ratio: ${b.advance_decline_ratio ?? "N/A"} • Unch: ${b.unchanged}</div>
            </div>
          </div>
          <div class="sm-market-breadth-bar" role="img" aria-label="Advance decline bar">
            <div class="sm-market-breadth-adv" style="width:${advPct.toFixed(1)}%"></div>
            <div class="sm-market-breadth-unc" style="width:${uncPct.toFixed(1)}%"></div>
            <div class="sm-market-breadth-dec" style="width:${decPct.toFixed(1)}%"></div>
          </div>
          <div class="sm-market-grid-2" style="gap:8px">
            <div style="background:#F6F9F7;padding:8px 10px;border-radius:10px">
              <div class="sm-market-small">Near 52W High</div>
              <div style="font-weight:800;font-size:16px" class="sm-market-pos">${b.near_52w_high_count}</div>
            </div>
            <div style="background:#F6F9F7;padding:8px 10px;border-radius:10px">
              <div class="sm-market-small">Near 52W Low</div>
              <div style="font-weight:800;font-size:16px" class="sm-market-neg">${b.near_52w_low_count}</div>
            </div>
          </div>
          <div style="background:#F6F9F7;padding:10px;border-radius:10px;font-size:11.5px;color:var(--smm-muted)">
            <strong>Sentiment Formula:</strong> ${escapeHtml(sent.formula)}<br>
            <span>Universe: ${b.included_count}/${b.universe_count} included (excluded: ${b.excluded_count}). ${escapeHtml(sent.disclaimer)}</span>
          </div>
        </div>
      </section>

      <!-- Movers + Sector Heatmap -->
      <section class="sm-market-grid-2">
        <div class="sm-market-card">
          <div class="sm-market-card-head">
            <h3>Market Movers</h3>
            <div class="sm-market-pills" id="sm-market-movers-tabs">
              <button type="button" class="sm-market-pill sm-market-active" data-mtab="gainers">Gainers</button>
              <button type="button" class="sm-market-pill" data-mtab="losers">Losers</button>
              <button type="button" class="sm-market-pill" data-mtab="active">Active</button>
              <button type="button" class="sm-market-pill" data-mtab="volume">Volume</button>
              <button type="button" class="sm-market-pill" data-mtab="highs">52W H</button>
              <button type="button" class="sm-market-pill" data-mtab="lows">52W L</button>
            </div>
          </div>
          <div id="sm-market-movers-body"></div>
        </div>

        <div class="sm-market-card">
          <div class="sm-market-card-head">
            <h3>${escapeHtml(t("sector_heatmap"))}</h3>
            <span class="sm-market-small">Click tile for research</span>
          </div>
          <div class="sm-market-heatmap">
            ${(ov.heatmap || []).map((cell) => `
              <button type="button" class="sm-market-heat-cell" style="${heatBg(cell.percent_change)}" data-open-stock="${escapeHtml(cell.symbol)}">
                <div class="sm-market-heat-sym">${escapeHtml(cell.symbol.replace(".NS", ""))}</div>
                <div class="sm-market-heat-pct">${fmtPct(cell.percent_change)}</div>
                <div class="sm-market-heat-sec">${escapeHtml(cell.sector || "")}</div>
              </button>`).join("")}
          </div>
        </div>
      </section>

      <!-- Global Indices, Commodities & Currencies -->
      <section class="sm-market-grid-3">
        <div class="sm-market-card">
          <div class="sm-market-card-head"><h3>${escapeHtml(t("global_indices"))}</h3></div>
          <div class="sm-market-list">
            ${(ov.global_indices || []).map((g) => `
              <div class="sm-market-list-row">
                <div><strong>${escapeHtml(g.short_name)}</strong><div class="sm-market-small">${escapeHtml(g.timezone)} • ${escapeHtml(g.market_status)}</div></div>
                <div class="sm-market-right sm-market-num"><strong>${fmtMoneyByCurrency(g.last_price, g.currency)}</strong><div class="${changeClass(g.percent_change)} sm-market-small">${fmtPct(g.percent_change)}</div></div>
              </div>`).join("")}
          </div>
        </div>

        <div class="sm-market-card">
          <div class="sm-market-card-head"><h3>${escapeHtml(t("commodities"))}</h3></div>
          <div class="sm-market-banner sm-market-banner-warn" style="padding:7px 10px;font-size:11px;margin-bottom:8px">${escapeHtml(t("commodity_disclaimer"))}</div>
          <div class="sm-market-list">
            ${(ov.commodities || []).map((c) => `
              <div class="sm-market-list-row">
                <div><strong>${escapeHtml(c.short_name)}</strong><div class="sm-market-small">${escapeHtml(c.unit)}</div></div>
                <div class="sm-market-right sm-market-num"><strong>${fmtMoneyByCurrency(c.last_price, c.currency)}</strong><div class="${changeClass(c.percent_change)} sm-market-small">${fmtPct(c.percent_change)}</div></div>
              </div>`).join("")}
          </div>
        </div>

        <div class="sm-market-card">
          <div class="sm-market-card-head"><h3>${escapeHtml(t("currencies"))}</h3></div>
          <div class="sm-market-list">
            ${(ov.currencies || []).map((fx) => `
              <div class="sm-market-list-row">
                <div><strong>${escapeHtml(fx.short_name)}</strong><div class="sm-market-small">${escapeHtml(fx.unit)}</div></div>
                <div class="sm-market-right sm-market-num"><strong>₹${fmtNum(fx.last_price, 4)}</strong><div class="${changeClass(fx.percent_change)} sm-market-small">${fmtPct(fx.percent_change)}</div></div>
              </div>`).join("")}
          </div>
        </div>
      </section>

      <!-- Stock Explorer & Screener -->
      <section class="sm-market-card">
        <div class="sm-market-card-head">
          <div>
            <h2>${escapeHtml(t("stock_screener"))}</h2>
            <div class="sm-market-small" id="sm-market-screener-info"></div>
          </div>
          <div class="sm-market-row">
            <button type="button" class="sm-market-btn sm-market-btn-accent sm-market-btn-sm" id="sm-market-compare-btn" disabled>${escapeHtml(t("compare_btn"))} (0/4)</button>
            <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-market-save-scr-btn">${escapeHtml(t("save_screener"))}</button>
            <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-market-export-csv">CSV</button>
            <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-market-reset-flt">${escapeHtml(t("clear_filters"))}</button>
          </div>
        </div>

        <div class="sm-market-filters-grid">
          <div><label class="sm-market-label">Sector</label><select class="sm-market-select" data-flt="sector"><option value="">All Sectors</option>${(ov.sectors || []).map((s) => `<option value="${escapeHtml(s.code)}">${escapeHtml(s.name)}</option>`).join("")}</select></div>
          <div><label class="sm-market-label">Market Cap</label><select class="sm-market-select" data-flt="cap_bracket"><option value="">All Caps</option><option value="large">Large Cap</option><option value="mid">Mid Cap</option><option value="small">Small Cap</option></select></div>
          <div><label class="sm-market-label">Exchange / Code</label><select class="sm-market-select" data-flt="exchange"><option value="">NSE & BSE</option><option value="NSE">NSE</option><option value="BSE">BSE mapped</option></select></div>
          <div><label class="sm-market-label">Max P/E (x)</label><input class="sm-market-input" type="number" step="1" data-flt="pe_max" placeholder="e.g. 30" /></div>
          <div><label class="sm-market-label">Min ROE (%)</label><input class="sm-market-input" type="number" step="1" data-flt="roe_min" placeholder="e.g. 15" /></div>
          <div><label class="sm-market-label">Max Debt/Equity</label><input class="sm-market-input" type="number" step="0.1" data-flt="de_max" placeholder="e.g. 0.5" /></div>
          <div><label class="sm-market-label">Min Rev Growth (%)</label><input class="sm-market-input" type="number" step="1" data-flt="rev_growth_min" placeholder="e.g. 8" /></div>
          <div><label class="sm-market-label">Min Div Yield (%)</label><input class="sm-market-input" type="number" step="0.2" data-flt="div_yield_min" placeholder="e.g. 1" /></div>
        </div>

        <div class="sm-market-row" style="margin-bottom:12px">
          <span class="sm-market-small"><strong>${escapeHtml(t("saved_screeners"))}:</strong></span>
          <div id="sm-market-saved-screeners" class="sm-market-row"></div>
        </div>

        <div class="sm-market-table-wrap">
          <table class="sm-market-table">
            <thead>
              <tr>
                <th>Cmp</th>
                <th class="sm-market-sortable" data-sort="name">Company</th>
                <th>Sector</th>
                <th class="sm-market-right sm-market-sortable" data-sort="last_price">Price</th>
                <th class="sm-market-right sm-market-sortable" data-sort="percent_change">1D %</th>
                <th class="sm-market-right sm-market-sortable" data-sort="market_cap_cr">MCap (Cr)</th>
                <th class="sm-market-right sm-market-sortable" data-sort="pe_ratio">P/E</th>
                <th class="sm-market-right sm-market-sortable" data-sort="roe_pct">ROE %</th>
                <th class="sm-market-right sm-market-sortable" data-sort="debt_to_equity">D/E</th>
                <th class="sm-market-right sm-market-sortable" data-sort="revenue_growth_pct">Rev G%</th>
                <th class="sm-market-right sm-market-sortable" data-sort="dividend_yield_pct">Div %</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody id="sm-market-screener-body"></tbody>
          </table>
        </div>
        <div class="sm-market-between" style="margin-top:12px">
          <span class="sm-market-small">Tip: Click any column header to sort. Missing ratios are shown as N/A, never zero.</span>
          <div id="sm-market-pagination" class="sm-market-row"></div>
        </div>
      </section>
    </div>
  `;

  // Wire Index tiles
  root.querySelectorAll("[data-idx-tile]").forEach((tile) => {
    addListener(tile, "click", () => {
      state.selectedSymbol = tile.dataset.idxTile;
      root.querySelectorAll("[data-idx-tile]").forEach((x) => x.classList.toggle("sm-market-selected", x === tile));
      const idxObj = (ov.indian_indices || []).find((i) => i.symbol === state.selectedSymbol);
      const tEl = root.querySelector("#sm-market-idx-title");
      if (tEl && idxObj) tEl.textContent = `${idxObj.short_name} (${idxObj.symbol})`;
      loadIndexChart();
    });
  });

  // Range pills & chart controls
  root.querySelectorAll("[data-range]").forEach((btn) => {
    addListener(btn, "click", () => {
      state.selectedRange = btn.dataset.range;
      root.querySelectorAll("[data-range]").forEach((x) => x.classList.toggle("sm-market-active", x === btn));
      loadIndexChart();
    });
  });
  addListener(root.querySelector("#sm-market-chart-type"), "change", (e) => {
    state.chartType = e.target.value;
    loadIndexChart();
  });
  addListener(root.querySelector("#sm-market-idx-full"), "click", () => {
    root.querySelector("#sm-market-idx-card")?.classList.toggle("sm-market-fullscreen");
  });

  // Movers tabs & Heatmap clicks
  root.querySelectorAll("[data-mtab]").forEach((btn) => {
    addListener(btn, "click", () => {
      state.moversTab = btn.dataset.mtab;
      root.querySelectorAll("[data-mtab]").forEach((x) => x.classList.toggle("sm-market-active", x === btn));
      paintMovers();
    });
  });
  root.querySelectorAll(".sm-market-heat-cell").forEach((cell) => {
    addListener(cell, "click", () => navigate(`/stocks/${encodeURIComponent(cell.dataset.openStock)}`));
  });

  // Autocomplete search
  const searchInput = root.querySelector("#sm-market-global-search");
  const dd = root.querySelector("#sm-market-autocomplete");
  let debounceTimer = null;
  addListener(searchInput, "input", () => {
    clearTimeout(debounceTimer);
    const val = searchInput.value.trim();
    state.filters.q = val;
    state.filters.page = 1;
    debounceTimer = setTimeout(async () => {
      loadScreener();
      if (!val) { dd.style.display = "none"; return; }
      try {
        const res = await api.request(`/stocks?q=${encodeURIComponent(val)}&page_size=7`);
        const matches = res.data?.items || [];
        if (!matches.length) {
          dd.innerHTML = `<div class="sm-market-small" style="padding:10px">No matches for "${escapeHtml(val)}"</div>`;
        } else {
          dd.innerHTML = matches.map((m) => `
            <button type="button" class="sm-market-dropdown-item" data-dd-sym="${escapeHtml(m.symbol)}">
              <span><strong>${escapeHtml(m.short_name)}</strong> <span class="sm-market-small">${escapeHtml(m.symbol)}</span></span>
              <span class="sm-market-num ${changeClass(m.percent_change)}">${fmtINR(m.last_price)} (${fmtPct(m.percent_change)})</span>
            </button>`).join("");
          dd.querySelectorAll("[data-dd-sym]").forEach((b) => {
            addListener(b, "click", () => {
              dd.style.display = "none";
              navigate(`/stocks/${encodeURIComponent(b.dataset.ddSym)}`);
            });
          });
        }
        dd.style.display = "block";
      } catch (_e) {
        dd.style.display = "none";
      }
    }, 200);
  });
  addListener(document, "click", (e) => {
    if (!e.target.closest(".sm-market-search-wrap")) dd.style.display = "none";
  });

  // Filter controls
  root.querySelectorAll("[data-flt]").forEach((el) => {
    addListener(el, "change", () => {
      state.filters[el.dataset.flt] = el.value;
      state.filters.page = 1;
      loadScreener();
    });
  });

  // Sorting
  root.querySelectorAll("[data-sort]").forEach((th) => {
    addListener(th, "click", () => {
      const col = th.dataset.sort;
      if (state.filters.sort_by === col) {
        state.filters.sort_dir = state.filters.sort_dir === "desc" ? "asc" : "desc";
      } else {
        state.filters.sort_by = col;
        state.filters.sort_dir = "desc";
      }
      loadScreener();
    });
  });

  // Screener buttons
  addListener(root.querySelector("#sm-market-compare-btn"), "click", openCompareModal);
  addListener(root.querySelector("#sm-market-reset-flt"), "click", () => {
    state.filters = {
      q: "", sector: "", cap_bracket: "", exchange: "",
      pe_max: "", roe_min: "", de_max: "", div_yield_min: "",
      rev_growth_min: "", profit_growth_min: "", price_min: "", price_max: "",
      sort_by: "market_cap_cr", sort_dir: "desc", page: 1, page_size: 12,
    };
    searchInput.value = "";
    root.querySelectorAll("[data-flt]").forEach((el) => { el.value = ""; });
    loadScreener();
  });
  addListener(root.querySelector("#sm-market-export-csv"), "click", () => {
    const items = state.screener.items || [];
    const header = "Symbol,Name,Sector,Price,Change%,MarketCapCr,PE,ROE%,DE,RevGrowth%,DivYield%\n";
    const body = items.map((s) =>
      [s.symbol, s.name, s.sector, s.last_price, s.percent_change, s.market_cap_cr, s.pe_ratio, s.roe_pct, s.debt_to_equity, s.revenue_growth_pct, s.dividend_yield_pct].map(csvCell).join(",")
    ).join("\n");
    downloadTextFile("smartmoney_screener_demo.csv", header + body);
    notify("Exported screener CSV", "success");
  });
  addListener(root.querySelector("#sm-market-save-scr-btn"), "click", async () => {
    const name = window.prompt("Name for this saved screener:");
    if (!name || !name.trim()) return;
    try {
      const filtersToSave = {};
      ["sector", "cap_bracket", "exchange", "pe_max", "roe_min", "de_max", "rev_growth_min", "div_yield_min", "q"].forEach((k) => {
        if (state.filters[k]) filtersToSave[k] = state.filters[k];
      });
      await api.request("/screeners", {
        method: "POST",
        body: JSON.stringify({ name: name.trim(), filters: filtersToSave, sort_by: state.filters.sort_by, sort_dir: state.filters.sort_dir }),
      });
      notify("Screener saved", "success");
      await loadSavedScreeners();
      paintSavedScreeners();
    } catch (err) {
      notify(err.message, "error");
    }
  });

  paintMovers();
  await Promise.all([loadIndexChart(), loadScreener(), loadSavedScreeners()]);
  paintSavedScreeners();
}
