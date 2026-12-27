/**
 * /portfolio & /portfolio?tab=journal — Virtual Paper Trading & Investment Journal.
 * ₹1,00,000 starting cash granted once, DECIMAL server-side execution,
 * idempotency keys, optional historical replay, simulated fees, NIFTY benchmark,
 * ledger reconciliation, confirmed reset, and anonymized AI journal feedback.
 */
import { renderDonutChart } from "../lib/charts.js";
import { changeClass, escapeHtml, fmtINR, fmtIST, fmtNum, fmtPct } from "../lib/format.js";

const REASONS = [
  ["fundamentals", "Fundamentals"],
  ["news", "News / Event"],
  ["technical_indicators", "Technical Indicators"],
  ["long_term_learning", "Long-term Learning"],
  ["personal_research", "Personal Research"],
  ["social_media", "Social Media"],
  ["fomo", "Fear of Missing Out (FOMO)"],
  ["other", "Other"],
];

export async function renderPortfolioView(root, env) {
  const { api, charts, t, navigate, notify, language, addListener } = env;
  const params = new URLSearchParams(window.location.search);

  const state = {
    tab: params.get("tab") || "overview",
    orderSide: "BUY",
    orderSymbol: (params.get("symbol") || "RELIANCE.NS").toUpperCase(),
    asOfDate: "",
    portfolio: null,
    history: null,
    journal: null,
    feedback: null,
  };

  function newIdemKey(side, sym) {
    return `${side.toLowerCase()}-${sym}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  }

  async function loadAll() {
    const qs = state.asOfDate ? `?as_of_date=${encodeURIComponent(state.asOfDate)}` : "";
    try {
      const [pRes, hRes, jRes] = await Promise.all([
        api.request(`/portfolio${qs}`),
        api.request("/portfolio/history"),
        api.request("/portfolio/journal"),
      ]);
      state.portfolio = pRes.data;
      state.history = hRes.data;
      state.journal = jRes.data;
      paint();
    } catch (err) {
      if (err.name === "AbortError") return;
      root.innerHTML = `<div class="sm-market-error"><strong>${escapeHtml(err.message)}</strong><p class="sm-market-small">Paper portfolio requires an authenticated session (or demo auth enabled in development).</p></div>`;
    }
  }

  function paint() {
    const pf = state.portfolio;
    const sum = pf.summary;
    const rec = pf.reconciliation;
    const div = pf.diversification;
    const jData = state.journal;

    root.innerHTML = `
      <div class="sm-market-stack">
        <div class="sm-market-page-head">
          <div>
            <h1>${escapeHtml(t("portfolio_title"))}</h1>
            <p class="sm-market-page-sub">${escapeHtml(t("portfolio_subtitle"))}</p>
          </div>
          <div class="sm-market-row">
            <span class="sm-market-badge ${rec.is_reconciled ? "sm-market-badge-pos" : "sm-market-badge-neg"}">${rec.is_reconciled ? "Ledger Reconciled" : "Mismatch"}</span>
            <button type="button" class="sm-market-btn sm-market-btn-danger sm-market-btn-sm" id="sm-pf-reset">${escapeHtml(t("reset_portfolio"))}</button>
          </div>
        </div>

        <!-- Tabs -->
        <div class="sm-market-pills">
          <button type="button" class="sm-market-pill ${state.tab === "overview" ? "sm-market-active" : ""}" data-tab="overview">${escapeHtml(t("tab_overview"))}</button>
          <button type="button" class="sm-market-pill ${state.tab === "journal" ? "sm-market-active" : ""}" data-tab="journal">${escapeHtml(t("tab_journal"))} (${jData.analytics.total_entries})</button>
          <button type="button" class="sm-market-pill ${state.tab === "ledger" ? "sm-market-active" : ""}" data-tab="ledger">${escapeHtml(t("tab_ledger"))}</button>
        </div>

        <!-- KPI Strip -->
        <section class="sm-market-grid-4">
          <div class="sm-market-card" style="padding:14px">
            <div class="sm-market-small">Total Portfolio Value</div>
            <div class="sm-market-num" style="font-size:24px;font-weight:800">${fmtINR(sum.total_value)}</div>
            <div class="sm-market-num ${changeClass(sum.total_return_abs)}" style="font-size:12.5px">${sum.total_return_abs >= 0 ? "+" : ""}${fmtINR(sum.total_return_abs)} (${fmtPct(sum.total_return_pct)})</div>
          </div>
          <div class="sm-market-card" style="padding:14px">
            <div class="sm-market-small">Available Virtual Cash</div>
            <div class="sm-market-num" style="font-size:24px;font-weight:800">${fmtINR(sum.cash_balance)}</div>
            <div class="sm-market-small">Initial grant: ${fmtINR(sum.initial_cash)} (once)</div>
          </div>
          <div class="sm-market-card" style="padding:14px">
            <div class="sm-market-small">Unrealized / Realized P&L</div>
            <div class="sm-market-num ${changeClass(sum.unrealized_pnl)}" style="font-size:18px;font-weight:800">${fmtINR(sum.unrealized_pnl)} <span class="sm-market-small">unreal.</span></div>
            <div class="sm-market-num ${changeClass(sum.realized_pnl)}" style="font-size:13px">${fmtINR(sum.realized_pnl)} <span class="sm-market-small">realized</span></div>
          </div>
          <div class="sm-market-card" style="padding:14px">
            <div class="sm-market-small">Diversification / Fees</div>
            <div style="font-size:17px;font-weight:800">${escapeHtml(div.label)}</div>
            <div class="sm-market-small">Max pos: ${div.max_single_position_pct}% • Fees: ${fmtINR(sum.total_fees_paid)}</div>
          </div>
        </section>

        ${state.tab === "overview" ? renderOverviewTab(pf) : ""}
        ${state.tab === "journal" ? renderJournalTab(jData) : ""}
        ${state.tab === "ledger" ? renderLedgerTab(state.history, pf.fee_model) : ""}
      </div>
    `;

    wireEvents();
  }

  function renderOverviewTab(pf) {
    const perf = pf.performance_vs_nifty || [];
    return `
      <section class="sm-market-grid-main">
        <!-- Holdings & Performance -->
        <div class="sm-market-stack">
          <div class="sm-market-card">
            <div class="sm-market-card-head">
              <h3>Holdings (${pf.holdings.length})</h3>
              <span class="sm-market-small">Mode: <strong>${escapeHtml(pf.mode)}</strong>${pf.as_of_date ? ` (${escapeHtml(pf.as_of_date)})` : ""}</span>
            </div>
            <div class="sm-market-table-wrap">
              <table class="sm-market-table">
                <thead>
                  <tr>
                    <th>Stock</th>
                    <th class="sm-market-right">Qty</th>
                    <th class="sm-market-right">Avg Cost</th>
                    <th class="sm-market-right">LTP</th>
                    <th class="sm-market-right">Value</th>
                    <th class="sm-market-right">Unreal. P&L</th>
                    <th class="sm-market-right">Wt %</th>
                  </tr>
                </thead>
                <tbody>
                  ${pf.holdings.length ? pf.holdings.map((h) => `
                    <tr>
                      <td>
                        <button type="button" class="sm-market-stock-link" data-open="${escapeHtml(h.symbol)}">
                          <span><span class="sm-market-stock-name">${escapeHtml(h.short_name)}</span><br><span class="sm-market-small">${escapeHtml(h.sector)}</span></span>
                        </button>
                      </td>
                      <td class="sm-market-right sm-market-num">${fmtNum(h.quantity, 0)}</td>
                      <td class="sm-market-right sm-market-num">${fmtINR(h.avg_cost)}</td>
                      <td class="sm-market-right sm-market-num">${fmtINR(h.current_price)}</td>
                      <td class="sm-market-right sm-market-num">${fmtINR(h.market_value)}</td>
                      <td class="sm-market-right sm-market-num ${changeClass(h.unrealized_pnl)}">${fmtINR(h.unrealized_pnl)}<br><span style="font-size:11px">${fmtPct(h.unrealized_pnl_pct)}</span></td>
                      <td class="sm-market-right sm-market-num">${h.weight_pct.toFixed(1)}%</td>
                    </tr>`).join("") : `<tr><td colspan="7"><div class="sm-market-empty">No open holdings yet. Use the order ticket on the right to place your first virtual trade!</div></td></tr>`}
                </tbody>
              </table>
            </div>
          </div>

          <div class="sm-market-grid-2">
            <div class="sm-market-card">
              <div class="sm-market-card-head"><h3>Sector Allocation</h3><span class="sm-market-small">HHI: ${pf.diversification.herfindahl_index}</span></div>
              <div class="sm-market-chart-md"><canvas id="sm-pf-alloc-chart"></canvas></div>
            </div>
            <div class="sm-market-card">
              <div class="sm-market-card-head"><h3>Portfolio vs NIFTY 50 (Base = 100)</h3></div>
              ${perf.length ? `<div class="sm-market-chart-md"><canvas id="sm-pf-perf-chart"></canvas></div>` : `<div class="sm-market-empty" style="padding:48px 16px">Execute a trade to start recording daily equity curve snapshots vs NIFTY 50.</div>`}
            </div>
          </div>
        </div>

        <!-- Order Ticket -->
        <div class="sm-market-card sm-market-stack" style="gap:12px;align-self:start">
          <h3>${escapeHtml(t("place_order"))}</h3>
          <div class="sm-market-pills">
            <button type="button" class="sm-market-pill ${state.orderSide === "BUY" ? "sm-market-active" : ""}" data-side="BUY" style="flex:1">${escapeHtml(t("buy"))}</button>
            <button type="button" class="sm-market-pill ${state.orderSide === "SELL" ? "sm-market-active" : ""}" data-side="SELL" style="flex:1">${escapeHtml(t("sell"))}</button>
          </div>
          <div>
            <label class="sm-market-label">NSE Equity Symbol</label>
            <input id="sm-ord-sym" class="sm-market-input" value="${escapeHtml(state.orderSymbol)}" placeholder="e.g. RELIANCE.NS" />
          </div>
          <div>
            <label class="sm-market-label">Quantity (whole shares)</label>
            <input id="sm-ord-qty" class="sm-market-input" type="number" min="1" step="1" value="5" />
          </div>
          <div>
            <label class="sm-market-label">Historical Replay Date (optional, hides future)</label>
            <input id="sm-ord-asof" class="sm-market-input" type="date" value="${escapeHtml(state.asOfDate)}" max="2026-12-24" />
          </div>
          <hr class="sm-market-divider" style="margin:4px 0" />
          <div>
            <label class="sm-market-label">Pre-Trade Journal Reason</label>
            <select id="sm-ord-reason" class="sm-market-select">
              ${REASONS.map(([v, l]) => `<option value="${v}">${l}</option>`).join("")}
            </select>
          </div>
          <div>
            <label class="sm-market-label">Thesis Note (kept private — never sent to AI)</label>
            <textarea id="sm-ord-thesis" class="sm-market-textarea" placeholder="Why are you placing this virtual trade?"></textarea>
          </div>
          <div class="sm-market-small" style="background:#F6F9F7;padding:8px 10px;border-radius:10px">
            <strong>Server-priced simulation:</strong> Simulated brokerage ${pf.fee_model.brokerage_pct}% (buy/sell) + STT ${pf.fee_model.stt_sell_pct}% (sell). Cost basis: ${escapeHtml(pf.fee_model.cost_basis_method)}.
          </div>
          <button type="button" id="sm-ord-submit" class="sm-market-btn ${state.orderSide === "BUY" ? "sm-market-btn-primary" : "sm-market-btn-danger"}">
            ${state.orderSide === "BUY" ? "Execute Virtual BUY" : "Execute Virtual SELL"}
          </button>
        </div>
      </section>
    `;
  }

  function renderJournalTab(jData) {
    const a = jData.analytics;
    const entries = jData.entries || [];
    const rf = Object.entries(a.reason_frequency || {});
    return `
      <section class="sm-market-grid-main">
        <div class="sm-market-card sm-market-stack">
          <div class="sm-market-card-head" style="margin-bottom:0">
            <h3>${escapeHtml(t("journal_title"))}</h3>
            <button type="button" class="sm-market-btn sm-market-btn-sm sm-market-btn-primary" id="sm-jrn-add">+ Log Observation</button>
          </div>
          <div class="sm-market-table-wrap">
            <table class="sm-market-table">
              <thead><tr><th>Date</th><th>Symbol</th><th>Action</th><th>Reason</th><th class="sm-market-right">Outcome</th><th>Private Note</th></tr></thead>
              <tbody>
                ${entries.length ? entries.map((e) => `
                  <tr>
                    <td class="sm-market-small">${escapeHtml(fmtIST(e.created_at))}</td>
                    <td><strong>${escapeHtml(e.symbol)}</strong></td>
                    <td><span class="sm-market-badge ${e.action === "BUY" ? "sm-market-badge-pos" : e.action === "SELL" ? "sm-market-badge-neg" : "sm-market-badge-info"}">${escapeHtml(e.action)}</span></td>
                    <td>${escapeHtml(e.reason_category.replaceAll("_", " "))}</td>
                    <td class="sm-market-right sm-market-num ${changeClass(e.outcome_pnl)}">${e.outcome_pnl != null ? fmtINR(e.outcome_pnl) : "—"}</td>
                    <td class="sm-market-small">${escapeHtml(e.thesis_note || "—")}</td>
                  </tr>`).join("") : `<tr><td colspan="6"><div class="sm-market-empty">No journal entries yet. Log your reasoning when placing a virtual trade!</div></td></tr>`}
              </tbody>
            </table>
          </div>
        </div>

        <div class="sm-market-stack">
          <div class="sm-market-card sm-market-stack" style="gap:10px">
            <h3>Behavioral Analytics</h3>
            <div class="sm-market-grid-2" style="gap:8px">
              <div style="background:#F6F9F7;padding:10px;border-radius:10px"><div class="sm-market-small">Closed Win Rate</div><div style="font-size:20px;font-weight:800">${a.closed_win_rate_pct != null ? `${a.closed_win_rate_pct}%` : "N/A"}</div></div>
              <div style="background:#F6F9F7;padding:10px;border-radius:10px"><div class="sm-market-small">Avg Hold Period</div><div style="font-size:20px;font-weight:800">${a.avg_holding_days != null ? `${a.avg_holding_days}d` : "N/A"}</div></div>
            </div>
            <div>
              <div class="sm-market-label">Reason Frequency</div>
              ${rf.length ? rf.map(([k, v]) => `<div class="sm-market-between" style="font-size:12.5px;padding:3px 0"><span>${escapeHtml(k.replaceAll("_", " "))}</span><strong>${v}</strong></div>`).join("") : `<div class="sm-market-small">No tagged reasons yet.</div>`}
            </div>
            <div>
              <div class="sm-market-label">Detected Patterns</div>
              <ul style="margin:4px 0 0;padding-left:18px;font-size:12.5px">${(a.recurring_patterns || []).map((p) => `<li>${escapeHtml(p)}</li>`).join("")}</ul>
            </div>
          </div>

          <div class="sm-market-ai-box">
            <div class="sm-market-between" style="margin-bottom:8px">
              <h3>Anonymized AI Coach</h3>
              <button type="button" class="sm-market-btn sm-market-btn-primary sm-market-btn-sm" id="sm-jrn-ai-btn">${escapeHtml(t("get_ai_feedback"))}</button>
            </div>
            <div id="sm-jrn-ai-out" class="sm-market-small">
              ${state.feedback ? renderFeedbackHtml(state.feedback) : "Only aggregate anonymized statistics are sent to Member 2. Raw journal notes and identity are never shared."}
            </div>
          </div>
        </div>
      </section>
    `;
  }

  function renderFeedbackHtml(fb) {
    return `
      <span class="sm-market-badge ${fb.provider_status === "live_ai" ? "sm-market-badge-pos" : "sm-market-badge-warn"}" style="margin-bottom:6px">${fb.provider_status === "live_ai" ? "Member 2 Live AI" : "Deterministic Feedback"}</span>
      <p style="margin:6px 0;color:var(--smm-text)">${escapeHtml(fb.summary)}</p>
      <ul style="margin:4px 0;padding-left:18px">${(fb.possible_factors || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
    `;
  }

  function renderLedgerTab(hist, feeModel) {
    const rec = hist.reconciliation;
    const txs = hist.transactions || [];
    return `
      <section class="sm-market-card sm-market-stack">
        <div class="sm-market-between">
          <div>
            <h3>Immutable Transaction Ledger</h3>
            <div class="sm-market-small">Stored Cash: ${fmtINR(rec.stored_cash_balance)} • Ledger Sum: ${fmtINR(rec.ledger_sum_net_cash_delta)} • Discrepancy: ${fmtINR(rec.discrepancy)}</div>
          </div>
          <span class="sm-market-badge ${rec.is_reconciled ? "sm-market-badge-pos" : "sm-market-badge-neg"}">${rec.is_reconciled ? "EXACT MATCH" : "CHECK"}</span>
        </div>
        <div class="sm-market-table-wrap">
          <table class="sm-market-table">
            <thead><tr><th>Time (IST)</th><th>Type</th><th>Symbol</th><th class="sm-market-right">Qty</th><th class="sm-market-right">Price</th><th class="sm-market-right">Fees</th><th class="sm-market-right">Cash Delta</th><th class="sm-market-right">Realized P&L</th><th>Mode</th></tr></thead>
            <tbody>
              ${txs.map((tx) => `
                <tr>
                  <td class="sm-market-small">${escapeHtml(fmtIST(tx.executed_at))}</td>
                  <td><span class="sm-market-badge ${tx.tx_type === "BUY" ? "sm-market-badge-info" : tx.tx_type === "SELL" ? "sm-market-badge-warn" : "sm-market-badge-soft"}">${escapeHtml(tx.tx_type)}</span></td>
                  <td><strong>${escapeHtml(tx.symbol || "CASH")}</strong></td>
                  <td class="sm-market-right sm-market-num">${tx.quantity ? fmtNum(tx.quantity, 0) : "—"}</td>
                  <td class="sm-market-right sm-market-num">${tx.price ? fmtINR(tx.price) : "—"}</td>
                  <td class="sm-market-right sm-market-num">${fmtINR(tx.fees)}</td>
                  <td class="sm-market-right sm-market-num ${changeClass(tx.net_cash_delta)}">${tx.net_cash_delta >= 0 ? "+" : ""}${fmtINR(tx.net_cash_delta)}</td>
                  <td class="sm-market-right sm-market-num ${changeClass(tx.realized_pnl)}">${tx.realized_pnl ? fmtINR(tx.realized_pnl) : "—"}</td>
                  <td class="sm-market-small">${escapeHtml(tx.execution_mode)}${tx.as_of_date ? ` (${escapeHtml(tx.as_of_date)})` : ""}</td>
                </tr>`).join("")}
            </tbody>
          </table>
        </div>
        <p class="sm-market-small">${escapeHtml(feeModel.cash_flow_treatment)} ${escapeHtml(feeModel.disclaimer)}</p>
      </section>
    `;
  }

  function wireEvents() {
    root.querySelectorAll("[data-tab]").forEach((btn) => {
      addListener(btn, "click", () => {
        state.tab = btn.dataset.tab;
        paint();
      });
    });

    addListener(root.querySelector("#sm-pf-reset"), "click", async () => {
      const ok1 = window.confirm("Reset your virtual portfolio back to ₹1,00,000.00? All open holdings will be cleared (reset is recorded in the ledger).");
      if (!ok1) return;
      try {
        await api.request("/portfolio/reset", { method: "POST", body: JSON.stringify({ confirm: true }) });
        notify("Virtual portfolio reset to ₹1,00,000.00", "success");
        await loadAll();
      } catch (err) {
        notify(err.message, "error");
      }
    });

    root.querySelectorAll("[data-open]").forEach((el) => addListener(el, "click", () => navigate(`/stocks/${encodeURIComponent(el.dataset.open)}`)));

    // Overview Tab controls
    root.querySelectorAll("[data-side]").forEach((btn) => {
      addListener(btn, "click", () => {
        state.orderSide = btn.dataset.side;
        paint();
      });
    });

    const ordBtn = root.querySelector("#sm-ord-submit");
    if (ordBtn) {
      addListener(ordBtn, "click", async () => {
        const sym = root.querySelector("#sm-ord-sym").value.trim().toUpperCase();
        const qty = Number(root.querySelector("#sm-ord-qty").value);
        const asOf = root.querySelector("#sm-ord-asof").value || null;
        const reason = root.querySelector("#sm-ord-reason").value;
        const thesis = root.querySelector("#sm-ord-thesis").value.trim() || null;
        if (!sym || !Number.isInteger(qty) || qty <= 0) {
          return notify("Enter a valid symbol and positive whole share quantity.", "warning");
        }
        ordBtn.disabled = true;
        try {
          const endpoint = state.orderSide === "BUY" ? "/portfolio/buy" : "/portfolio/sell";
          const res = await api.request(endpoint, {
            method: "POST",
            body: JSON.stringify({
              symbol: sym,
              quantity: qty,
              idempotency_key: newIdemKey(state.orderSide, sym),
              as_of_date: asOf,
              journal: { reason_category: reason, confidence_level: 3, thesis_note: thesis },
            }),
          });
          notify(`${state.orderSide} ${qty} ${sym} @ ${fmtINR(res.data.price)} executed`, "success");
          state.orderSymbol = sym;
          await loadAll();
        } catch (err) {
          notify(err.message, "error");
          ordBtn.disabled = false;
        }
      });
    }

    // Charts on overview tab
    if (state.tab === "overview") {
      const allocCanvas = root.querySelector("#sm-pf-alloc-chart");
      if (allocCanvas && state.portfolio.sector_allocation.length) {
        renderDonutChart(
          charts, "pf-alloc", allocCanvas,
          state.portfolio.sector_allocation.map((a) => a.sector),
          state.portfolio.sector_allocation.map((a) => a.market_value)
        );
      }
      const perfCanvas = root.querySelector("#sm-pf-perf-chart");
      const perf = state.portfolio.performance_vs_nifty || [];
      if (perfCanvas && perf.length && typeof window.Chart !== "undefined") {
        charts.register("pf-perf", new window.Chart(perfCanvas.getContext("2d"), {
          type: "line",
          data: {
            labels: perf.map((p) => p.date),
            datasets: [
              { label: "Portfolio (Base 100)", data: perf.map((p) => p.portfolio_index), borderColor: "#13765E", borderWidth: 2, tension: 0.2 },
              { label: "NIFTY 50 (Base 100)", data: perf.map((p) => p.nifty_index), borderColor: "#2563EB", borderWidth: 2, borderDash: [4, 3], tension: 0.2 },
            ],
          },
          options: { responsive: true, maintainAspectRatio: false },
        }));
      }
    }

    // Journal controls
    const jrnAdd = root.querySelector("#sm-jrn-add");
    if (jrnAdd) {
      addListener(jrnAdd, "click", async () => {
        const sym = window.prompt("Stock symbol to log (e.g. HDFCBANK.NS):", "HDFCBANK.NS");
        if (!sym) return;
        const note = window.prompt("Short thesis / observation note:") || "";
        try {
          await api.request("/portfolio/journal", {
            method: "POST",
            body: JSON.stringify({ symbol: sym.trim().toUpperCase(), action: "OBSERVE", reason_category: "personal_research", thesis_note: note }),
          });
          notify("Observation saved to journal", "success");
          await loadAll();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    }
    const aiBtn = root.querySelector("#sm-jrn-ai-btn");
    if (aiBtn) {
      addListener(aiBtn, "click", async () => {
        const out = root.querySelector("#sm-jrn-ai-out");
        out.textContent = "Analyzing anonymized ledger statistics...";
        try {
          const res = await api.request("/portfolio/journal/feedback", {
            method: "POST",
            body: JSON.stringify({ language: language || "en" }),
          });
          state.feedback = res.data;
          out.innerHTML = renderFeedbackHtml(res.data);
        } catch (err) {
          out.innerHTML = `<span class="sm-market-neg">${escapeHtml(err.message)}</span>`;
        }
      });
    }
  }

  root.innerHTML = `<div class="sm-market-skeleton"></div>`;
  await loadAll();
}
