/**
 * /watchlist — Multiple user-owned watchlists with search, sorting, and price alerts.
 */
import { changeClass, escapeHtml, fmtINR, fmtPct } from "../lib/format.js";

export async function renderWatchlistView(root, env) {
  const { api, t, navigate, notify, addListener } = env;

  const state = {
    watchlists: [],
    activeId: null,
    sortBy: "added_at",
    sortDir: "desc",
    search: "",
  };

  async function load() {
    try {
      const res = await api.request(`/watchlist?sort_by=${state.sortBy}&sort_dir=${state.sortDir}`);
      state.watchlists = res.data || [];
      if (!state.activeId && state.watchlists.length) {
        state.activeId = state.watchlists[0].id;
      } else if (state.activeId && !state.watchlists.some((w) => w.id === state.activeId)) {
        state.activeId = state.watchlists[0]?.id || null;
      }
      paint();
    } catch (err) {
      if (err.name === "AbortError") return;
      root.innerHTML = `<div class="sm-market-error"><strong>${escapeHtml(err.message)}</strong><p class="sm-market-small">Watchlists require an authenticated session (or demo auth enabled in development).</p></div>`;
    }
  }

  function paint() {
    const active = state.watchlists.find((w) => w.id === state.activeId) || state.watchlists[0];
    const items = (active?.items || []).filter((i) => {
      if (!state.search) return true;
      const q = state.search.toLowerCase();
      return i.symbol.toLowerCase().includes(q) || i.name.toLowerCase().includes(q);
    });

    root.innerHTML = `
      <div class="sm-market-stack">
        <div class="sm-market-page-head">
          <div>
            <h1>${escapeHtml(t("watchlist_title"))}</h1>
            <p class="sm-market-page-sub">Track stocks across custom lists and configure price threshold alerts (demo quotes).</p>
          </div>
          <button type="button" class="sm-market-btn sm-market-btn-primary" id="sm-wl-new">+ ${escapeHtml(t("new_watchlist"))}</button>
        </div>

        <section class="sm-market-card">
          <div class="sm-market-between" style="margin-bottom:14px">
            <div class="sm-market-pills">
              ${state.watchlists.map((w) => `<button type="button" class="sm-market-pill ${w.id === active?.id ? "sm-market-active" : ""}" data-wl-tab="${w.id}">${escapeHtml(w.name)} (${w.item_count})</button>`).join("")}
            </div>
            ${active ? `
              <div class="sm-market-row">
                <button type="button" class="sm-market-btn sm-market-btn-sm" id="sm-wl-rename">Rename</button>
                <button type="button" class="sm-market-btn sm-market-btn-danger sm-market-btn-sm" id="sm-wl-delete">Delete List</button>
              </div>` : ""}
          </div>

          ${active ? `
            <div class="sm-market-filters-grid" style="align-items:end">
              <div>
                <label class="sm-market-label">Add Stock Symbol</label>
                <input id="sm-wl-add-sym" class="sm-market-input" placeholder="e.g. RELIANCE.NS" />
              </div>
              <div>
                <label class="sm-market-label">Alert Above (₹)</label>
                <input id="sm-wl-add-above" class="sm-market-input" type="number" step="0.5" placeholder="Optional" />
              </div>
              <div>
                <label class="sm-market-label">Alert Below (₹)</label>
                <input id="sm-wl-add-below" class="sm-market-input" type="number" step="0.5" placeholder="Optional" />
              </div>
              <div>
                <button type="button" class="sm-market-btn sm-market-btn-primary" id="sm-wl-add-btn" style="width:100%">+ Add to List</button>
              </div>
            </div>

            <div class="sm-market-between" style="margin-bottom:12px">
              <input id="sm-wl-filter" class="sm-market-input" style="max-width:260px" placeholder="Filter this watchlist..." value="${escapeHtml(state.search)}" />
              <div class="sm-market-row">
                <select id="sm-wl-sort" class="sm-market-select" style="width:auto">
                  <option value="added_at">Sort: Recently Added</option>
                  <option value="symbol">Sort: Symbol</option>
                  <option value="last_price">Sort: Price</option>
                  <option value="percent_change">Sort: Daily %</option>
                </select>
              </div>
            </div>

            <div class="sm-market-table-wrap">
              <table class="sm-market-table">
                <thead>
                  <tr>
                    <th>Instrument</th>
                    <th class="sm-market-right">Price</th>
                    <th class="sm-market-right">Daily %</th>
                    <th class="sm-market-right">Alert Above</th>
                    <th class="sm-market-right">Alert Below</th>
                    <th>Status</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  ${items.length ? items.map((it) => `
                    <tr>
                      <td>
                        <button type="button" class="sm-market-stock-link" data-open="${escapeHtml(it.symbol)}">
                          <span class="sm-market-logo-chip">${escapeHtml(it.symbol.slice(0, 3))}</span>
                          <span><span class="sm-market-stock-name">${escapeHtml(it.short_name)}</span><br><span class="sm-market-small">${escapeHtml(it.symbol)}</span></span>
                        </button>
                      </td>
                      <td class="sm-market-right sm-market-num">${fmtINR(it.last_price)}</td>
                      <td class="sm-market-right sm-market-num ${changeClass(it.percent_change)}">${fmtPct(it.percent_change)}</td>
                      <td class="sm-market-right sm-market-num">${it.alert_above != null ? fmtINR(it.alert_above) : "—"}</td>
                      <td class="sm-market-right sm-market-num">${it.alert_below != null ? fmtINR(it.alert_below) : "—"}</td>
                      <td>
                        ${it.alert_status === "ABOVE_THRESHOLD" ? `<span class="sm-market-badge sm-market-badge-pos">Above Alert</span>` : it.alert_status === "BELOW_THRESHOLD" ? `<span class="sm-market-badge sm-market-badge-neg">Below Alert</span>` : `<span class="sm-market-small">Monitoring</span>`}
                      </td>
                      <td>
                        <div class="sm-market-row" style="gap:4px">
                          <button type="button" class="sm-market-btn sm-market-btn-sm" data-trade="${escapeHtml(it.symbol)}">Trade</button>
                          <button type="button" class="sm-market-btn sm-market-btn-danger sm-market-btn-sm" data-rm="${escapeHtml(it.symbol)}">Remove</button>
                        </div>
                      </td>
                    </tr>`).join("") : `<tr><td colspan="7"><div class="sm-market-empty">This watchlist is empty. Add a symbol like RELIANCE.NS or HDFCBANK.NS above.</div></td></tr>`}
                </tbody>
              </table>
            </div>
          ` : `<div class="sm-market-empty">No watchlists created yet. Click "+ New Watchlist" to start.</div>`}
        </section>
      </div>
    `;

    root.querySelector("#sm-wl-sort")?.addEventListener("change", (e) => {
      state.sortBy = e.target.value;
      load();
    });
    const sortEl = root.querySelector("#sm-wl-sort");
    if (sortEl) sortEl.value = state.sortBy;

    addListener(root.querySelector("#sm-wl-new"), "click", async () => {
      const name = window.prompt("New watchlist name:");
      if (!name || !name.trim()) return;
      try {
        const res = await api.request("/watchlist", { method: "POST", body: JSON.stringify({ name: name.trim() }) });
        state.activeId = res.data.id;
        notify("Watchlist created", "success");
        load();
      } catch (err) {
        notify(err.message, "error");
      }
    });

    root.querySelectorAll("[data-wl-tab]").forEach((btn) => {
      addListener(btn, "click", () => {
        state.activeId = Number(btn.dataset.wlTab);
        paint();
      });
    });

    const renBtn = root.querySelector("#sm-wl-rename");
    if (renBtn && active) {
      addListener(renBtn, "click", async () => {
        const name = window.prompt("Rename watchlist:", active.name);
        if (!name || !name.trim()) return;
        try {
          await api.request(`/watchlist/${active.id}`, { method: "PATCH", body: JSON.stringify({ name: name.trim() }) });
          notify("Watchlist renamed", "success");
          load();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    }
    const delBtn = root.querySelector("#sm-wl-delete");
    if (delBtn && active) {
      addListener(delBtn, "click", async () => {
        if (!window.confirm(`Delete watchlist "${active.name}"?`)) return;
        try {
          await api.request(`/watchlist/${active.id}`, { method: "DELETE" });
          notify("Watchlist deleted", "success");
          state.activeId = null;
          load();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    }

    const addBtn = root.querySelector("#sm-wl-add-btn");
    if (addBtn && active) {
      addListener(addBtn, "click", async () => {
        const sym = root.querySelector("#sm-wl-add-sym").value.trim().toUpperCase();
        if (!sym) return notify("Enter a valid symbol (e.g., RELIANCE.NS).", "warning");
        const aboveRaw = root.querySelector("#sm-wl-add-above").value;
        const belowRaw = root.querySelector("#sm-wl-add-below").value;
        try {
          await api.request(`/watchlist/${active.id}/items`, {
            method: "POST",
            body: JSON.stringify({
              symbol: sym,
              alert_above: aboveRaw ? Number(aboveRaw) : null,
              alert_below: belowRaw ? Number(belowRaw) : null,
            }),
          });
          notify(`Added ${sym}`, "success");
          load();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    }

    const flt = root.querySelector("#sm-wl-filter");
    if (flt) {
      addListener(flt, "input", (e) => {
        state.search = e.target.value;
        paint();
      });
    }

    root.querySelectorAll("[data-open]").forEach((el) => addListener(el, "click", () => navigate(`/stocks/${encodeURIComponent(el.dataset.open)}`)));
    root.querySelectorAll("[data-trade]").forEach((el) => addListener(el, "click", () => navigate(`/portfolio?symbol=${encodeURIComponent(el.dataset.trade)}`)));
    root.querySelectorAll("[data-rm]").forEach((el) => {
      addListener(el, "click", async () => {
        try {
          await api.request(`/watchlist/${active.id}/items/${encodeURIComponent(el.dataset.rm)}`, { method: "DELETE" });
          notify(`Removed ${el.dataset.rm}`, "info");
          load();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    });
  }

  root.innerHTML = `<div class="sm-market-skeleton"></div>`;
  await load();
}
