/**
 * /market-detective — Market Movement Detective & Evidence Timeline.
 * Strictly separates factual ranked evidence from AI narration and enforces
 * no look-ahead bias (cut-off date visibly labeled).
 */
import { renderPriceChart, renderVolumeChart } from "../lib/charts.js";
import { changeClass, escapeHtml, fmtCompactVolume, fmtINR, fmtNum, fmtPct } from "../lib/format.js";

export async function renderDetectiveView(root, env) {
  const { api, charts, t, navigate, notify, language, addListener } = env;
  const params = new URLSearchParams(window.location.search);

  const state = {
    symbol: (params.get("symbol") || "TECHM.NS").toUpperCase(),
    date: params.get("date") || "",
    benchmark: params.get("benchmark") || "^NSEI",
    analysis: null,
  };

  root.innerHTML = `
    <div class="sm-market-stack">
      <div class="sm-market-page-head">
        <div>
          <h1>${escapeHtml(t("detective_title"))}</h1>
          <p class="sm-market-page-sub">${escapeHtml(t("detective_subtitle"))}</p>
        </div>
        <span class="sm-market-badge sm-market-badge-dark">${escapeHtml(t("no_look_ahead_badge"))}</span>
      </div>

      <section class="sm-market-card">
        <div class="sm-market-filters-grid" style="align-items:end;margin-bottom:10px">
          <div>
            <label class="sm-market-label">Security / Index</label>
            <select id="sm-det-sym" class="sm-market-select">
              <option value="TECHM.NS">TECHM.NS (Sharp Decline Case)</option>
              <option value="HDFCBANK.NS">HDFCBANK.NS (Banking Case)</option>
              <option value="RELIANCE.NS">RELIANCE.NS</option>
              <option value="TCS.NS">TCS.NS</option>
              <option value="INFY.NS">INFY.NS</option>
              <option value="ICICIBANK.NS">ICICIBANK.NS</option>
              <option value="SBIN.NS">SBIN.NS</option>
              <option value="TATAMOTORS.NS">TATAMOTORS.NS</option>
              <option value="TATASTEEL.NS">TATASTEEL.NS</option>
              <option value="^NSEBANK">^NSEBANK (Bank Nifty)</option>
              <option value="^CNXIT">^CNXIT (Nifty IT)</option>
              <option value="^NSEI">^NSEI (Nifty 50)</option>
            </select>
          </div>
          <div>
            <label class="sm-market-label">Session Cut-off Date</label>
            <input id="sm-det-date" class="sm-market-input" type="date" value="${escapeHtml(state.date)}" />
          </div>
          <div>
            <label class="sm-market-label">Benchmark</label>
            <select id="sm-det-bench" class="sm-market-select">
              <option value="^NSEI">NIFTY 50 (^NSEI)</option>
              <option value="^BSESN">SENSEX (^BSESN)</option>
              <option value="^NSEBANK">BANK NIFTY (^NSEBANK)</option>
              <option value="^CNXIT">NIFTY IT (^CNXIT)</option>
            </select>
          </div>
          <div>
            <button type="button" id="sm-det-run" class="sm-market-btn sm-market-btn-primary" style="width:100%">Run Investigation</button>
          </div>
        </div>
        <div class="sm-market-row" style="font-size:12px">
          <span class="sm-market-small"><strong>Quick Case Studies:</strong></span>
          <button type="button" class="sm-market-btn sm-market-btn-sm" data-case="TECHM.NS|2026-11-12">TECHM.NS (-9.4% Demo)</button>
          <button type="button" class="sm-market-btn sm-market-btn-sm" data-case="HDFCBANK.NS|2026-12-04">HDFCBANK.NS (Rate Session)</button>
          <button type="button" class="sm-market-btn sm-market-btn-sm" data-case="RELIANCE.NS|2026-10-21">RELIANCE.NS (Volume Surge)</button>
        </div>
      </section>

      <div id="sm-det-content"><div class="sm-market-skeleton"></div></div>
    </div>
  `;

  root.querySelector("#sm-det-sym").value = state.symbol;
  root.querySelector("#sm-det-bench").value = state.benchmark;

  async function runInvestigation() {
    const box = root.querySelector("#sm-det-content");
    box.innerHTML = `<div class="sm-market-skeleton"></div>`;
    const qs = new URLSearchParams({
      benchmark: state.benchmark,
      include_ai: "true",
      language: language || "en",
    });
    if (state.date) qs.set("date", state.date);

    try {
      const res = await api.request(`/detective/${encodeURIComponent(state.symbol)}?${qs.toString()}`);
      const d = res.data;
      state.analysis = d;
      paintAnalysis(d);
    } catch (err) {
      if (err.name === "AbortError") return;
      box.innerHTML = `<div class="sm-market-error"><strong>${escapeHtml(err.message)}</strong></div>`;
    }
  }

  function showMarkerModal(m) {
    const backdrop = document.createElement("div");
    backdrop.className = "sm-market-modal-backdrop";
    backdrop.innerHTML = `
      <div class="sm-market-modal">
        <div class="sm-market-between" style="margin-bottom:8px">
          <span class="sm-market-badge sm-market-badge-warn">${escapeHtml(m.label || m.type)}</span>
          <button type="button" class="sm-market-btn sm-market-btn-sm" data-close>Close</button>
        </div>
        <h3>${escapeHtml(m.title)}</h3>
        <div class="sm-market-small" style="margin:6px 0">${escapeHtml(m.date)} • Source: ${escapeHtml(m.source || "Demo")}</div>
        <p style="font-size:13.5px">${escapeHtml(m.description || "")}</p>
        <div class="sm-market-row" style="margin-top:12px">
          <button type="button" class="sm-market-btn sm-market-btn-sm" data-lesson="${escapeHtml(m.related_topic || "stock_market")}">${escapeHtml(t("open_lesson"))}</button>
          ${m.related_article_id ? `<button type="button" class="sm-market-btn sm-market-btn-primary sm-market-btn-sm" data-quiz>News Quiz</button>` : ""}
        </div>
      </div>`;
    root.appendChild(backdrop);
    const close = () => backdrop.remove();
    addListener(backdrop.querySelector("[data-close]"), "click", close);
    addListener(backdrop, "click", (e) => { if (e.target === backdrop) close(); });
    addListener(backdrop.querySelector("[data-lesson]"), "click", (e) => { close(); navigate(`/learn/${encodeURIComponent(e.target.dataset.lesson)}`); });
    const qb = backdrop.querySelector("[data-quiz]");
    if (qb && m.related_article_id) addListener(qb, "click", () => { close(); navigate(`/quiz/${encodeURIComponent(m.related_topic || "interest_rates")}?article_id=${encodeURIComponent(m.related_article_id)}`); });
  }

  function paintAnalysis(d) {
    const m = d.metrics;
    const ai = d.ai_explanation;
    const box = root.querySelector("#sm-det-content");

    box.innerHTML = `
      <div class="sm-market-stack">
        <div class="sm-market-banner">
          <strong>Cut-off enforced:</strong> All prices, events, and comparisons strictly exclude observations after <strong>${escapeHtml(d.data_cut_off_date)}</strong>. ${escapeHtml(d.disclaimer)}
        </div>

        <!-- Metrics Strip -->
        <section class="sm-market-grid-4">
          <div class="sm-market-card" style="padding:14px">
            <div class="sm-market-small">${escapeHtml(d.symbol)} Move</div>
            <div class="sm-market-num ${changeClass(m.stock_return_pct)}" style="font-size:24px;font-weight:800">${fmtPct(m.stock_return_pct)}</div>
            <div class="sm-market-small">Close: ${fmtINR(m.close_price)}</div>
          </div>
          <div class="sm-market-card" style="padding:14px">
            <div class="sm-market-small">vs ${escapeHtml(d.benchmark_symbol)} (${fmtPct(m.benchmark_return_pct)})</div>
            <div class="sm-market-num ${changeClass(m.relative_to_benchmark_pp)}" style="font-size:24px;font-weight:800">${m.relative_to_benchmark_pp != null ? `${m.relative_to_benchmark_pp >= 0 ? "+" : ""}${fmtNum(m.relative_to_benchmark_pp)} pp` : "N/A"}</div>
            <div class="sm-market-small">Relative Performance</div>
          </div>
          <div class="sm-market-card" style="padding:14px">
            <div class="sm-market-small">vs Sector ${escapeHtml(d.sector_benchmark_symbol || "N/A")} (${fmtPct(m.sector_return_pct)})</div>
            <div class="sm-market-num ${changeClass(m.relative_to_sector_pp)}" style="font-size:24px;font-weight:800">${m.relative_to_sector_pp != null ? `${m.relative_to_sector_pp >= 0 ? "+" : ""}${fmtNum(m.relative_to_sector_pp)} pp` : "N/A"}</div>
            <div class="sm-market-small">Sector Relative</div>
          </div>
          <div class="sm-market-card" style="padding:14px">
            <div class="sm-market-small">Volume Ratio (vs 20D)</div>
            <div class="sm-market-num" style="font-size:24px;font-weight:800;color:var(--smm-dark)">${m.volume_ratio != null ? `${m.volume_ratio}x` : "N/A"}</div>
            <div class="sm-market-small">${fmtCompactVolume(m.volume)} vs ${fmtCompactVolume(m.prior_20d_avg_volume)}</div>
          </div>
        </section>

        <!-- Timeline Chart with Clickable Markers -->
        <section class="sm-market-card">
          <div class="sm-market-card-head">
            <h3>${escapeHtml(t("evidence_timeline"))} (${escapeHtml(d.symbol)})</h3>
            <span class="sm-market-small">Click highlighted event dots/buttons below for details</span>
          </div>
          <div class="sm-market-chart-box"><canvas id="sm-det-chart"></canvas></div>
          <div class="sm-market-chart-sm" style="margin-top:8px"><canvas id="sm-det-vol"></canvas></div>
          <div class="sm-market-row" style="margin-top:10px">
            ${(d.timeline?.markers || []).map((mk, idx) => `<button type="button" class="sm-market-btn sm-market-btn-sm" data-mk-idx="${idx}">• ${escapeHtml(mk.date)}: ${escapeHtml(mk.label)}</button>`).join("")}
          </div>
        </section>

        <!-- Ranked Evidence Package + AI Explanation (kept strictly separate!) -->
        <section class="sm-market-grid-main">
          <div class="sm-market-card sm-market-stack" style="gap:10px">
            <div class="sm-market-card-head" style="margin-bottom:0">
              <h3>${escapeHtml(t("ranked_evidence"))}</h3>
              <span class="sm-market-badge sm-market-badge-soft">Independent of AI</span>
            </div>
            ${(d.evidence_items || []).map((ev) => `
              <div class="sm-market-evidence-card sm-market-ev-${escapeHtml(ev.category)}">
                <div class="sm-market-between">
                  <span class="sm-market-badge ${ev.category === "verified_event" ? "sm-market-badge-pos" : ev.category === "supporting_observation" ? "sm-market-badge-info" : ev.category === "possible_relationship" ? "sm-market-badge-warn" : "sm-market-badge-soft"}">#${ev.rank} • ${escapeHtml(ev.label)}</span>
                  <span class="sm-market-small sm-market-num">${escapeHtml(ev.timestamp || "")}</span>
                </div>
                <div style="font-weight:700;margin-top:5px;font-size:13.5px">${escapeHtml(ev.title)}</div>
                <div class="sm-market-small" style="margin-top:3px">${escapeHtml(ev.detail || "")}</div>
                <div class="sm-market-small" style="margin-top:5px"><strong>Observed:</strong> ${escapeHtml(ev.observed_value || "—")} • <strong>Window:</strong> ${escapeHtml(ev.reference_window || "—")} • <strong>Source:</strong> ${escapeHtml(ev.source_name)}</div>
              </div>`).join("")}
          </div>

          <div class="sm-market-stack">
            <div class="sm-market-ai-box">
              <div class="sm-market-between" style="margin-bottom:8px">
                <h3>Narrative Summary</h3>
                <span class="sm-market-badge ${ai?.provider_status === "live_ai" ? "sm-market-badge-pos" : "sm-market-badge-warn"}">${ai?.provider_status === "live_ai" ? "Member 2 AI" : "Factual Fallback"}</span>
              </div>
              ${ai ? `
                <p style="margin:0 0 8px;font-size:13.5px">${escapeHtml(ai.summary)}</p>
                <div class="sm-market-label">Key Observations</div>
                <ul style="margin:4px 0 10px;padding-left:18px;font-size:12.5px">${(ai.observations || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
                <div class="sm-market-label">Possible Contributors (Unproven)</div>
                <ul style="margin:4px 0 10px;padding-left:18px;font-size:12.5px">${(ai.possible_factors || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
                <div class="sm-market-small"><strong>Uncertainties:</strong> ${escapeHtml((ai.uncertainties || []).join(" "))}</div>
              ` : `<div class="sm-market-small">AI summary not requested.</div>`}
            </div>

            <div class="sm-market-card">
              <h3 style="margin-bottom:8px">${escapeHtml(t("missing_evidence"))}</h3>
              <ul style="margin:0;padding-left:18px;font-size:12.5px;color:var(--smm-muted)">
                ${(d.missing_evidence || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}
              </ul>
            </div>
          </div>
        </section>

        <!-- Macro Cross-Check & Similar Prior Moves -->
        <section class="sm-market-grid-2">
          <div class="sm-market-card">
            <h3 style="margin-bottom:10px">Cross-Asset Context (Aligned ≤ Cut-off)</h3>
            <div class="sm-market-list">
              ${(d.macro_context || []).map((mc) => `
                <div class="sm-market-list-row" style="cursor:default">
                  <div><strong>${escapeHtml(mc.label)}</strong><div class="sm-market-small">${escapeHtml(mc.session_alignment_note)}</div></div>
                  <div class="sm-market-right sm-market-num"><strong>${fmtNum(mc.close)}</strong><div class="${changeClass(mc.return_pct)} sm-market-small">${fmtPct(mc.return_pct)}</div></div>
                </div>`).join("")}
            </div>
          </div>

          <div class="sm-market-card">
            <h3 style="margin-bottom:10px">${escapeHtml(t("similar_moves"))}</h3>
            ${(d.similar_historical_moves || []).length ? `
              <div class="sm-market-table-wrap">
                <table class="sm-market-table">
                  <thead><tr><th>Prior Date</th><th class="sm-market-right">Return</th><th class="sm-market-right">Vol Ratio</th><th>Action</th></tr></thead>
                  <tbody>
                    ${d.similar_historical_moves.map((sm) => `
                      <tr>
                        <td class="sm-market-num">${escapeHtml(sm.date)}</td>
                        <td class="sm-market-right sm-market-num ${changeClass(sm.return_pct)}">${fmtPct(sm.return_pct)}</td>
                        <td class="sm-market-right sm-market-num">${sm.volume_ratio != null ? `${sm.volume_ratio}x` : "N/A"}</td>
                        <td><button type="button" class="sm-market-btn sm-market-btn-sm" data-jump-date="${escapeHtml(sm.date)}">Inspect</button></td>
                      </tr>`).join("")}
                  </tbody>
                </table>
              </div>` : `<div class="sm-market-empty">No similar prior single-day move found in stored history.</div>`}
          </div>
        </section>
      </div>
    `;

    renderPriceChart(charts, "det-main", box.querySelector("#sm-det-chart"), {
      bars: d.timeline?.bars || [],
      chartType: "area",
      markers: d.timeline?.markers || [],
      onMarkerClick: showMarkerModal,
    }, { symbol: d.symbol });
    renderVolumeChart(charts, "det-vol", box.querySelector("#sm-det-vol"), d.timeline?.bars || []);

    box.querySelectorAll("[data-mk-idx]").forEach((btn) => {
      addListener(btn, "click", () => {
        const mk = (d.timeline?.markers || [])[Number(btn.dataset.mkIdx)];
        if (mk) showMarkerModal(mk);
      });
    });
    box.querySelectorAll("[data-jump-date]").forEach((btn) => {
      addListener(btn, "click", () => {
        state.date = btn.dataset.jumpDate;
        root.querySelector("#sm-det-date").value = state.date;
        runInvestigation();
      });
    });
  }

  addListener(root.querySelector("#sm-det-run"), "click", () => {
    state.symbol = root.querySelector("#sm-det-sym").value;
    state.date = root.querySelector("#sm-det-date").value;
    state.benchmark = root.querySelector("#sm-det-bench").value;
    runInvestigation();
  });

  root.querySelectorAll("[data-case]").forEach((btn) => {
    addListener(btn, "click", () => {
      const [sym, dt] = btn.dataset.case.split("|");
      state.symbol = sym;
      state.date = dt;
      root.querySelector("#sm-det-sym").value = sym;
      root.querySelector("#sm-det-date").value = dt;
      runInvestigation();
    });
  });

  await runInvestigation();
}
