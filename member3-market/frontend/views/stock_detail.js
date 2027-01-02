/**
 * /stocks/:symbol — Comprehensive Company Research Page.
 * Price chart (Area/Line/Candle, SMA/EMA/BB/RSI/MACD, Compare, Fullscreen, Export),
 * Fundamentals (N/A distinct from 0), Quarterly & Annual Statements + Revenue/Profit Chart,
 * Ownership Donut, Business Model/Products/Customers/Competitors, Corporate Actions,
 * Company News (Member 2) & AI Beginner Explanation.
 */
import {
  renderBarFinancialsChart,
  renderDonutChart,
  renderMacdChart,
  renderPriceChart,
  renderRsiChart,
  renderVolumeChart,
} from "../lib/charts.js";
import {
  changeClass,
  csvCell,
  downloadTextFile,
  escapeHtml,
  fmtCompactVolume,
  fmtINR,
  fmtIST,
  fmtMetricOrNA,
  fmtNum,
  fmtPct,
} from "../lib/format.js";

export async function renderStockDetailView(root, env, symbol) {
  const { api, charts, t, navigate, notify, openChat, language, addListener } = env;
  const cleanSym = decodeURIComponent(symbol || "RELIANCE.NS").toUpperCase();

  const state = {
    range: "6M",
    chartType: "area",
    showSma: true,
    showEma: false,
    showBb: false,
    showRsi: false,
    showMacd: false,
    compareSym: "",
    periodType: "annual",
    stmtType: "pnl",
    lastHistory: null,
  };

  root.innerHTML = `<div class="sm-market-stack"><div class="sm-market-skeleton"></div><div class="sm-market-skeleton"></div></div>`;

  let detail, fundData;
  try {
    const [dRes, fRes] = await Promise.all([
      api.request(`/stocks/${encodeURIComponent(cleanSym)}?include_news=true`),
      api.request(`/stocks/${encodeURIComponent(cleanSym)}/fundamentals`),
    ]);
    detail = dRes.data;
    fundData = fRes.data;
  } catch (err) {
    if (err.name === "AbortError") return;
    root.innerHTML = `<div class="sm-market-error"><strong>${escapeHtml(err.message)}</strong><div style="margin-top:10px"><button class="sm-market-btn sm-market-btn-sm" id="sm-back-mkt">← Back to Markets</button></div></div>`;
    const b = root.querySelector("#sm-back-mkt");
    if (b) addListener(b, "click", () => navigate("/markets"));
    return;
  }

  const inst = detail.instrument;
  const comp = detail.company;
  const fund = detail.fundamentals;
  const news = detail.news || { articles: [], service_status: "fallback_offline" };

  async function loadChart() {
    const inds = [];
    if (state.showSma) inds.push("sma");
    if (state.showEma) inds.push("ema");
    if (state.showBb) inds.push("bb");
    if (state.showRsi) inds.push("rsi");
    if (state.showMacd) inds.push("macd");

    const qs = new URLSearchParams({ range: state.range });
    if (inds.length) qs.set("indicators", inds.join(","));
    if (state.compareSym) qs.set("compare", state.compareSym);

    try {
      const res = await api.request(`/stocks/${encodeURIComponent(inst.symbol)}/history?${qs.toString()}`);
      state.lastHistory = res.data;
      const d = res.data;

      renderPriceChart(charts, "stock-main", root.querySelector("#sm-stk-chart"), {
        bars: d.bars || [],
        indicators: d.indicators || {},
        chartType: state.chartType,
        showSma: state.showSma,
        showEma: state.showEma,
        showBb: state.showBb,
        comparison: d.comparison || null,
      }, { symbol: inst.symbol });

      renderVolumeChart(charts, "stock-vol", root.querySelector("#sm-stk-vol"), d.bars || []);

      const rsiWrap = root.querySelector("#sm-stk-rsi-wrap");
      if (rsiWrap) {
        rsiWrap.style.display = state.showRsi && !d.comparison ? "block" : "none";
        if (state.showRsi && d.indicators?.rsi_14) {
          renderRsiChart(charts, "stock-rsi", root.querySelector("#sm-stk-rsi"), (d.bars || []).map((b) => b.date), d.indicators.rsi_14);
        } else {
          charts.destroy("stock-rsi");
        }
      }

      const macdWrap = root.querySelector("#sm-stk-macd-wrap");
      if (macdWrap) {
        macdWrap.style.display = state.showMacd && !d.comparison ? "block" : "none";
        if (state.showMacd && d.indicators?.macd) {
          renderMacdChart(charts, "stock-macd", root.querySelector("#sm-stk-macd"), (d.bars || []).map((b) => b.date), d.indicators.macd);
        } else {
          charts.destroy("stock-macd");
        }
      }

      const warnEl = root.querySelector("#sm-stk-chart-warn");
      if (warnEl) {
        const msgs = [];
        if (d.warning) msgs.push(d.warning);
        if (d.comparison) msgs.push(`Series rebased to 100 on common trading sessions (${d.comparison.excluded_dates_count} non-overlapping date(s) excluded).`);
        warnEl.textContent = msgs.join(" ");
        warnEl.style.display = msgs.length ? "block" : "none";
      }
    } catch (err) {
      if (err.name !== "AbortError") notify(err.message, "error");
    }
  }

  function paintStatements() {
    const stmtBox = root.querySelector("#sm-stk-stmt-table");
    const rows = fundData.statements?.[state.periodType]?.[state.stmtType] || [];
    if (!stmtBox) return;
    if (!rows.length) {
      stmtBox.innerHTML = `<div class="sm-market-empty">No ${escapeHtml(state.periodType)} ${escapeHtml(state.stmtType)} data available for this security.</div>`;
      return;
    }
    const keys = Object.keys(rows[0].line_items || {});
    stmtBox.innerHTML = `
      <div class="sm-market-table-wrap">
        <table class="sm-market-table">
          <thead><tr><th>Line Item (INR Crore)</th>${rows.map((r) => `<th class="sm-market-right">${escapeHtml(r.period_label)}</th>`).join("")}</tr></thead>
          <tbody>
            ${keys.map((k) => `<tr><td><strong>${escapeHtml(k.replaceAll("_", " ").toUpperCase())}</strong></td>${rows.map((r) => `<td class="sm-market-right sm-market-num">${fmtMetricOrNA(r.line_items?.[k], k.includes("pct") ? "%" : "", k === "eps" ? 2 : 1)}</td>`).join("")}</tr>`).join("")}
          </tbody>
        </table>
      </div>
      <div class="sm-market-small" style="margin-top:6px">Source: ${escapeHtml(rows[0].source_name || "Demo Fixture")}</div>
    `;

    const pnlAnnual = fundData.statements?.annual?.pnl || [];
    if (pnlAnnual.length) {
      renderBarFinancialsChart(charts, "stock-fin-bar", root.querySelector("#sm-stk-fin-chart"), pnlAnnual);
    }
  }

  async function requestAiExplain() {
    const box = root.querySelector("#sm-stk-ai-result");
    if (!box) return;
    box.innerHTML = `<div class="sm-market-small">Generating beginner explanation from verified metrics...</div>`;
    try {
      const res = await api.request(`/stocks/${encodeURIComponent(inst.symbol)}/explain`, {
        method: "POST",
        body: JSON.stringify({ language: language || "en" }),
      });
      const e = res.data;
      box.innerHTML = `
        <div class="sm-market-between" style="margin-bottom:8px">
          <span class="sm-market-badge ${e.provider_status === "live_ai" ? "sm-market-badge-pos" : "sm-market-badge-warn"}">
            ${e.provider_status === "live_ai" ? "Member 2 Live AI" : "Deterministic Fallback (AI Offline)"}
          </span>
        </div>
        <p style="margin:0 0 10px;font-size:13.5px">${escapeHtml(e.summary)}</p>
        <div class="sm-market-grid-2" style="gap:10px">
          <div><div class="sm-market-label">Verified Observations</div><ul style="margin:4px 0 0;padding-left:18px;font-size:12.5px">${(e.observations || []).map((o) => `<li>${escapeHtml(o)}</li>`).join("")}</ul></div>
          <div><div class="sm-market-label">Things to Explore</div><ul style="margin:4px 0 0;padding-left:18px;font-size:12.5px">${(e.possible_factors || []).map((o) => `<li>${escapeHtml(o)}</li>`).join("")}</ul></div>
        </div>
        <div class="sm-market-small" style="margin-top:8px"><strong>Uncertainties:</strong> ${escapeHtml((e.uncertainties || []).join(" "))}</div>
      `;
    } catch (err) {
      box.innerHTML = `<div class="sm-market-error">${escapeHtml(err.message)}</div>`;
    }
  }

  const ratioCards = fund ? [
    ["P/E Ratio", fund.pe_ratio, "x"],
    ["P/B Ratio", fund.pb_ratio, "x"],
    ["EPS (TTM)", fund.eps, ""],
    ["ROE", fund.roe_pct, "%"],
    ["ROCE", fund.roce_pct, "%"],
    ["Debt / Equity", fund.debt_to_equity, ""],
    ["Div Yield", fund.dividend_yield_pct, "%"],
    ["Op Margin", fund.operating_margin_pct, "%"],
    ["Net Margin", fund.net_margin_pct, "%"],
    ["Rev Growth", fund.revenue_growth_pct, "%"],
    ["Profit Growth", fund.profit_growth_pct, "%"],
    ["Free Cash Flow (Cr)", fund.free_cash_flow_cr, ""],
  ] : [];

  root.innerHTML = `
    <div class="sm-market-stack">
      <div class="sm-market-row" style="justify-content:space-between">
        <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-stk-back">← ${escapeHtml(t("nav_markets"))}</button>
        <div class="sm-market-row">
          <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-stk-wl">+ ${escapeHtml(t("add_watchlist"))}</button>
          <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-stk-detective">${escapeHtml(t("nav_detective"))}</button>
          <button type="button" class="sm-market-btn sm-market-btn-primary sm-market-btn-sm" id="sm-stk-trade">${escapeHtml(t("trade_paper"))}</button>
          <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-stk-chat">${escapeHtml(t("ask_ai"))}</button>
        </div>
      </div>

      <!-- Company Header Card -->
      <section class="sm-market-card">
        <div class="sm-market-between">
          <div class="sm-market-row" style="gap:14px">
            <span class="sm-market-logo-chip sm-market-logo-lg">${escapeHtml(comp?.logo_label || inst.symbol.slice(0, 3))}</span>
            <div>
              <div class="sm-market-row">
                <h1 style="font-size:24px">${escapeHtml(inst.name)}</h1>
                ${inst.is_demo ? `<span class="sm-market-badge sm-market-badge-demo">DEMO FIXTURE</span>` : ""}
              </div>
              <div class="sm-market-small">
                ${escapeHtml(inst.symbol)} • ${escapeHtml(inst.exchange_alt_symbol || inst.exchange)} • ${escapeHtml(inst.sector_name || "")} • ${escapeHtml(comp?.industry || inst.instrument_type)}
              </div>
            </div>
          </div>
          <div class="sm-market-right sm-market-num">
            <div style="font-size:28px;font-weight:800">${fmtINR(inst.last_price)}</div>
            <div class="${changeClass(inst.percent_change)}" style="font-size:14px">${inst.price_change >= 0 ? "+" : ""}${fmtNum(inst.price_change)} (${fmtPct(inst.percent_change)})</div>
            <div class="sm-market-small">As of ${escapeHtml(fmtIST(inst.quote_timestamp))} • Vol ${fmtCompactVolume(inst.volume)}</div>
          </div>
        </div>
        <div class="sm-market-grid-4" style="margin-top:14px">
          <div style="background:#F6F9F7;padding:10px 12px;border-radius:10px"><div class="sm-market-small">Market Cap</div><div class="sm-market-num" style="font-weight:700">${comp?.market_cap_cr ? `₹${fmtNum(comp.market_cap_cr, 0)} Cr` : "N/A"}</div></div>
          <div style="background:#F6F9F7;padding:10px 12px;border-radius:10px"><div class="sm-market-small">Day High / Low</div><div class="sm-market-num" style="font-weight:700">${fmtINR(inst.day_high)} / ${fmtINR(inst.day_low)}</div></div>
          <div style="background:#F6F9F7;padding:10px 12px;border-radius:10px"><div class="sm-market-small">52W High / Low</div><div class="sm-market-num" style="font-weight:700">${fmtINR(inst.week_52_high)} / ${fmtINR(inst.week_52_low)}</div></div>
          <div style="background:#F6F9F7;padding:10px 12px;border-radius:10px"><div class="sm-market-small">Cap Bracket / Status</div><div style="font-weight:700;text-transform:uppercase">${escapeHtml(comp?.cap_bracket || "Index")} • ${escapeHtml(inst.market_status)}</div></div>
        </div>
      </section>

      <!-- Interactive Chart Card -->
      <section class="sm-market-card" id="sm-stk-chart-card">
        <div class="sm-market-card-head">
          <div class="sm-market-pills" id="sm-stk-ranges">
            ${["1D", "5D", "1M", "3M", "6M", "1Y", "MAX"].map((r) => `<button type="button" class="sm-market-pill ${r === state.range ? "sm-market-active" : ""}" data-range="${r}">${r}</button>`).join("")}
          </div>
          <div class="sm-market-row">
            <select id="sm-stk-ctype" class="sm-market-select" style="width:auto"><option value="area">Area</option><option value="line">Line</option><option value="candle">OHLC Candle</option></select>
            <select id="sm-stk-cmp" class="sm-market-select" style="width:auto">
              <option value="">No Benchmark Compare</option>
              <option value="^NSEI">vs NIFTY 50</option>
              <option value="^NSEBANK">vs BANK NIFTY</option>
              <option value="^CNXIT">vs NIFTY IT</option>
              <option value="RELIANCE.NS">vs RELIANCE.NS</option>
              <option value="HDFCBANK.NS">vs HDFCBANK.NS</option>
              <option value="TCS.NS">vs TCS.NS</option>
            </select>
            <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-stk-dl">CSV</button>
            <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-stk-full">⛶</button>
          </div>
        </div>
        <div class="sm-market-row" style="margin-bottom:10px;font-size:12px">
          <label><input type="checkbox" id="sm-ind-sma" checked> SMA 20/50/200</label>
          <label><input type="checkbox" id="sm-ind-ema"> EMA 20</label>
          <label><input type="checkbox" id="sm-ind-bb"> Bollinger (20,2)</label>
          <label><input type="checkbox" id="sm-ind-rsi"> RSI (14)</label>
          <label><input type="checkbox" id="sm-ind-macd"> MACD (12,26,9)</label>
          <span class="sm-market-small">Indicators are historical summaries — never guaranteed buy/sell signals.</span>
        </div>
        <div id="sm-stk-chart-warn" class="sm-market-banner sm-market-banner-warn" style="display:none;margin-bottom:8px"></div>
        <div class="sm-market-chart-box"><canvas id="sm-stk-chart"></canvas></div>
        <div class="sm-market-chart-sm" style="margin-top:8px"><canvas id="sm-stk-vol"></canvas></div>
        <div id="sm-stk-rsi-wrap" style="display:none;margin-top:10px"><div class="sm-market-label">RSI (14) — Warm-up: 15 sessions</div><div class="sm-market-chart-sm"><canvas id="sm-stk-rsi"></canvas></div></div>
        <div id="sm-stk-macd-wrap" style="display:none;margin-top:10px"><div class="sm-market-label">MACD (12, 26, 9) — Warm-up: 34 sessions</div><div class="sm-market-chart-sm"><canvas id="sm-stk-macd"></canvas></div></div>
      </section>

      <!-- Key Fundamentals -->
      ${fund ? `
      <section class="sm-market-card">
        <div class="sm-market-card-head">
          <h3>${escapeHtml(t("fundamentals_title"))}</h3>
          <span class="sm-market-small">${escapeHtml(fund.reporting_period)} • ${escapeHtml(fund.source_name)}</span>
        </div>
        <div class="sm-market-grid-4">
          ${ratioCards.map(([label, val, suf]) => `
            <div style="border:1px solid var(--smm-border);border-radius:12px;padding:12px">
              <div class="sm-market-small">${escapeHtml(label)}</div>
              <div class="sm-market-num" style="font-size:18px;font-weight:800;margin-top:3px">${fmtMetricOrNA(val, suf, label.includes("Cash") ? 0 : 2)}</div>
            </div>`).join("")}
        </div>
      </section>` : ""}

      <!-- AI Beginner Explanation -->
      <section class="sm-market-ai-box">
        <div class="sm-market-between" style="margin-bottom:10px">
          <h3>${escapeHtml(t("ai_explanation"))}</h3>
          <button type="button" class="sm-market-btn sm-market-btn-primary sm-market-btn-sm" id="sm-stk-ai-btn">Explain with AI</button>
        </div>
        <div id="sm-stk-ai-result" class="sm-market-small">Click "Explain with AI" to send verified financial metrics to Member 2's explanation endpoint (falls back deterministically if offline).</div>
      </section>

      <!-- Financials & Revenue/Profit Chart -->
      <section class="sm-market-grid-main">
        <div class="sm-market-card">
          <div class="sm-market-card-head">
            <h3>${escapeHtml(t("financials_title"))}</h3>
            <div class="sm-market-row">
              <div class="sm-market-pills" id="sm-stk-period-pills">
                <button type="button" class="sm-market-pill sm-market-active" data-pt="annual">Annual</button>
                <button type="button" class="sm-market-pill" data-pt="quarterly">Quarterly</button>
              </div>
              <select id="sm-stk-stmt-type" class="sm-market-select" style="width:auto">
                <option value="pnl">Profit & Loss</option>
                <option value="balance_sheet">Balance Sheet</option>
                <option value="cash_flow">Cash Flow</option>
              </select>
            </div>
          </div>
          <div id="sm-stk-stmt-table"></div>
        </div>
        <div class="sm-market-card">
          <div class="sm-market-card-head"><h3>Revenue & Net Profit (Annual)</h3></div>
          <div class="sm-market-chart-md"><canvas id="sm-stk-fin-chart"></canvas></div>
        </div>
      </section>

      <!-- Business Overview & Ownership -->
      ${comp ? `
      <section class="sm-market-grid-2">
        <div class="sm-market-card sm-market-stack" style="gap:10px">
          <h3>Business Model & Ecosystem</h3>
          <p style="margin:0;font-size:13.5px">${escapeHtml(comp.business_model)}</p>
          <div><div class="sm-market-label">Products / Segments</div><div class="sm-market-row">${(comp.products || []).map((p) => `<span class="sm-market-badge sm-market-badge-soft">${escapeHtml(p)}</span>`).join("")}</div></div>
          <div><div class="sm-market-label">Key Customer Groups</div><div class="sm-market-row">${(comp.customers || []).map((p) => `<span class="sm-market-badge sm-market-badge-info">${escapeHtml(p)}</span>`).join("")}</div></div>
          <div><div class="sm-market-label">Peer Competitors</div><div class="sm-market-row">${(comp.competitors || []).map((p) => `<button type="button" class="sm-market-btn sm-market-btn-sm" data-peer="${escapeHtml(p)}">${escapeHtml(p)}</button>`).join("")}</div></div>
          <div class="sm-market-small">HQ: ${escapeHtml(comp.headquarters || "N/A")} • Founded: ${comp.founded_year || "N/A"}</div>
        </div>

        <div class="sm-market-card">
          <div class="sm-market-card-head"><h3>${escapeHtml(t("ownership_title"))}</h3><span class="sm-market-small">${escapeHtml(comp.ownership?.as_of || "")}</span></div>
          <div class="sm-market-chart-md"><canvas id="sm-stk-own-chart"></canvas></div>
        </div>
      </section>` : ""}

      <!-- Corporate Actions & News -->
      <section class="sm-market-grid-2">
        <div class="sm-market-card">
          <div class="sm-market-card-head"><h3>${escapeHtml(t("corporate_actions"))}</h3></div>
          <div class="sm-market-list">
            ${(detail.corporate_actions || []).map((a) => `
              <div class="sm-market-list-row" style="cursor:default;align-items:flex-start">
                <div>
                  <div class="sm-market-row"><span class="sm-market-badge sm-market-badge-soft">${escapeHtml(a.action_type.toUpperCase())}</span><strong>${escapeHtml(a.title)}</strong></div>
                  <div class="sm-market-small" style="margin-top:3px">${escapeHtml(a.details || "")}</div>
                </div>
                <div class="sm-market-right sm-market-small sm-market-num">${escapeHtml(a.ex_date)}<br><strong>${escapeHtml(a.value_text || "")}</strong></div>
              </div>`).join("") || `<div class="sm-market-empty">No corporate actions recorded.</div>`}
          </div>
        </div>

        <div class="sm-market-card">
          <div class="sm-market-card-head">
            <h3>${escapeHtml(t("company_news"))}</h3>
            <span class="sm-market-badge ${news.service_status === "live_peer" ? "sm-market-badge-pos" : "sm-market-badge-demo"}">${news.service_status === "live_peer" ? "Member 2 Live" : "Offline Mock"}</span>
          </div>
          <div class="sm-market-list">
            ${(news.articles || []).map((art) => `
              <div class="sm-market-list-row" style="flex-direction:column;align-items:flex-start;gap:4px" data-news-id="${escapeHtml(art.id)}">
                <div class="sm-market-between" style="width:100%">
                  <span class="sm-market-badge sm-market-badge-info">${escapeHtml(art.topic || "market")}</span>
                  <span class="sm-market-small">${escapeHtml(fmtIST(art.published_at))}</span>
                </div>
                <strong style="font-size:13.5px">${escapeHtml(art.title)}</strong>
                <div class="sm-market-small">${escapeHtml(art.summary || "")}</div>
                <div class="sm-market-row" style="margin-top:4px">
                  <button type="button" class="sm-market-btn sm-market-btn-sm" data-open-topic="${escapeHtml(art.topic || "stock_market")}">${escapeHtml(t("open_lesson"))}</button>
                  <button type="button" class="sm-market-btn sm-market-btn-sm" data-open-article="${escapeHtml(art.id)}">Read &amp; Impact</button>
                  <button type="button" class="sm-market-btn sm-market-btn-sm" data-open-quiz="${escapeHtml(art.id)}" data-quiz-topic="${escapeHtml(art.topic || "stock_market")}">News Quiz</button>
                </div>
              </div>`).join("") || `<div class="sm-market-empty">No recent company-specific news found. Check Member 2 news feed.</div>`}
          </div>
        </div>
      </section>
    </div>
  `;

  // Wire buttons
  addListener(root.querySelector("#sm-stk-back"), "click", () => navigate("/markets"));
  addListener(root.querySelector("#sm-stk-detective"), "click", () => navigate(`/market-detective?symbol=${encodeURIComponent(inst.symbol)}`));
  addListener(root.querySelector("#sm-stk-trade"), "click", () => navigate(`/portfolio?symbol=${encodeURIComponent(inst.symbol)}`));
  addListener(root.querySelector("#sm-stk-chat"), "click", () => openChat({ type: "stock", symbol: inst.symbol }));
  addListener(root.querySelector("#sm-stk-ai-btn"), "click", requestAiExplain);
  addListener(root.querySelector("#sm-stk-full"), "click", () => root.querySelector("#sm-stk-chart-card")?.classList.toggle("sm-market-fullscreen"));
  addListener(root.querySelector("#sm-stk-dl"), "click", () => {
    const bars = state.lastHistory?.bars || [];
    const csv = "Date,Open,High,Low,Close,Volume\n" + bars.map((b) => [b.date, b.open, b.high, b.low, b.close, b.volume].map(csvCell).join(",")).join("\n");
    downloadTextFile(`${inst.symbol}_${state.range}.csv`, csv);
  });
  addListener(root.querySelector("#sm-stk-wl"), "click", async () => {
    try {
      const wls = await api.request("/watchlist");
      const first = (wls.data || [])[0];
      if (!first) return notify("No watchlist found.", "warning");
      await api.request(`/watchlist/${first.id}/items`, { method: "POST", body: JSON.stringify({ symbol: inst.symbol }) });
      notify(`Added ${inst.symbol} to ${first.name}`, "success");
    } catch (err) {
      notify(err.message, "error");
    }
  });

  root.querySelectorAll("[data-range]").forEach((btn) => {
    addListener(btn, "click", () => {
      state.range = btn.dataset.range;
      root.querySelectorAll("[data-range]").forEach((x) => x.classList.toggle("sm-market-active", x === btn));
      loadChart();
    });
  });
  addListener(root.querySelector("#sm-stk-ctype"), "change", (e) => { state.chartType = e.target.value; loadChart(); });
  addListener(root.querySelector("#sm-stk-cmp"), "change", (e) => { state.compareSym = e.target.value; loadChart(); });
  [["#sm-ind-sma", "showSma"], ["#sm-ind-ema", "showEma"], ["#sm-ind-bb", "showBb"], ["#sm-ind-rsi", "showRsi"], ["#sm-ind-macd", "showMacd"]].forEach(([sel, key]) => {
    addListener(root.querySelector(sel), "change", (e) => { state[key] = e.target.checked; loadChart(); });
  });

  root.querySelectorAll("[data-pt]").forEach((btn) => {
    addListener(btn, "click", () => {
      state.periodType = btn.dataset.pt;
      root.querySelectorAll("[data-pt]").forEach((x) => x.classList.toggle("sm-market-active", x === btn));
      paintStatements();
    });
  });
  const stSel = root.querySelector("#sm-stk-stmt-type");
  if (stSel) addListener(stSel, "change", (e) => { state.stmtType = e.target.value; paintStatements(); });

  root.querySelectorAll("[data-peer]").forEach((b) => addListener(b, "click", () => navigate(`/stocks/${encodeURIComponent(b.dataset.peer)}`)));
  root.querySelectorAll("[data-open-topic]").forEach((b) => addListener(b, "click", () => navigate(`/learn/${encodeURIComponent(b.dataset.openTopic)}`)));
  root.querySelectorAll("[data-open-article]").forEach((b) => addListener(b, "click", () => navigate(`/impact/${encodeURIComponent(b.dataset.openArticle)}`)));
  root.querySelectorAll("[data-open-quiz]").forEach((b) => addListener(b, "click", () => navigate(`/quiz/${encodeURIComponent(b.dataset.quizTopic || "stock_market")}?article_id=${encodeURIComponent(b.dataset.openQuiz)}`)));

  if (comp?.ownership) {
    const o = comp.ownership;
    renderDonutChart(
      charts, "stock-own", root.querySelector("#sm-stk-own-chart"),
      ["Promoter", "FII / FPI", "DII", "Public"],
      [o.promoter_pct || 0, o.fii_pct || 0, o.dii_pct || 0, o.public_pct || 0]
    );
  }

  paintStatements();
  await loadChart();
}
