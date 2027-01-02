/**
 * /watchlist — Multiple user-owned watchlists with search, sorting, and editable price threshold alerts.
 */
import { changeClass, escapeHtml, fmtINR, fmtPct } from "../lib/format.js";

const COMMON_SYMBOLS = [
  "RELIANCE.NS",
  "HDFCBANK.NS",
  "TCS.NS",
  "INFY.NS",
  "ICICIBANK.NS",
  "SBIN.NS",
  "TECHM.NS",
  "TATAMOTORS.NS",
  "ITC.NS",
  "KOTAKBANK.NS",
  "LT.NS",
  "AXISBANK.NS",
  "BHARTIARTL.NS",
  "SUNPHARMA.NS",
];

function validateThresholds(aboveRaw, belowRaw) {
  const hasAbove = aboveRaw !== "" && aboveRaw != null;
  const hasBelow = belowRaw !== "" && belowRaw != null;
  const above = hasAbove ? Number(aboveRaw) : null;
  const below = hasBelow ? Number(belowRaw) : null;

  if (hasAbove && (!Number.isFinite(above) || above <= 0)) {
    return { error: "Alert Above must be a positive target price in ₹ (greater than 0)." };
  }
  if (hasBelow && (!Number.isFinite(below) || below <= 0)) {
    return { error: "Alert Below must be a positive target price in ₹ (greater than 0)." };
  }
  if (above !== null && below !== null && above <= below) {
    return { error: "Alert Above must be greater than Alert Below." };
  }
  return { above, below };
}

function renderStatusBadge(it) {
  if (it.alert_status === "ABOVE_THRESHOLD") {
    return `<span class="sm-market-badge sm-market-badge-pos">Above Alert</span>`;
  }
  if (it.alert_status === "BELOW_THRESHOLD") {
    return `<span class="sm-market-badge sm-market-badge-neg">Below Alert</span>`;
  }
  if (it.alert_above != null || it.alert_below != null) {
    return `<span class="sm-market-badge" style="background:#EFF6FF;color:#2563EB;border:1px solid #BFDBFE">Within Range</span>`;
  }
  return `<span class="sm-market-small">No Alerts</span>`;
}

export async function renderWatchlistView(root, env) {
  const { api, t, navigate, notify, addListener } = env;

  const state = {
    watchlists: [],
    activeId: null,
    sortBy: "added_at",
    sortDir: "desc",
    search: "",
    editingSymbol: null,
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

  function getActiveWatchlist() {
    return state.watchlists.find((w) => w.id === state.activeId) || state.watchlists[0] || null;
  }

  function getFilteredItems(active) {
    return (active?.items || []).filter((i) => {
      if (!state.search) return true;
      const q = state.search.toLowerCase();
      return i.symbol.toLowerCase().includes(q) || i.name.toLowerCase().includes(q);
    });
  }

  function renderRowsHtml(items) {
    if (!items.length) {
      return `<tr><td colspan="7"><div class="sm-market-empty">${state.search ? "No stocks match your filter." : "This watchlist is empty. Add a symbol like RELIANCE.NS or HDFCBANK.NS above."}</div></td></tr>`;
    }
    return items
      .map((it) => {
        const isEditing = state.editingSymbol === it.symbol;
        const aboveCell = isEditing
          ? `<input class="sm-market-input sm-wl-edit-above" type="number" min="0.01" step="0.5" placeholder="Clear" value="${it.alert_above != null ? escapeHtml(String(it.alert_above)) : ""}" style="width:104px;text-align:right;padding:4px 8px" />`
          : it.alert_above != null
            ? fmtINR(it.alert_above)
            : "—";
        const belowCell = isEditing
          ? `<input class="sm-market-input sm-wl-edit-below" type="number" min="0.01" step="0.5" placeholder="Clear" value="${it.alert_below != null ? escapeHtml(String(it.alert_below)) : ""}" style="width:104px;text-align:right;padding:4px 8px" />`
          : it.alert_below != null
            ? fmtINR(it.alert_below)
            : "—";
        const actionsCell = isEditing
          ? `<div class="sm-market-row" style="gap:4px">
               <button type="button" class="sm-market-btn sm-market-btn-primary sm-market-btn-sm" data-save="${escapeHtml(it.symbol)}">Save</button>
               <button type="button" class="sm-market-btn sm-market-btn-sm" data-cancel="${escapeHtml(it.symbol)}">Cancel</button>
             </div>`
          : `<div class="sm-market-row" style="gap:4px">
               <button type="button" class="sm-market-btn sm-market-btn-sm" data-edit="${escapeHtml(it.symbol)}">Edit Alert</button>
               <button type="button" class="sm-market-btn sm-market-btn-sm" data-trade="${escapeHtml(it.symbol)}">Trade</button>
               <button type="button" class="sm-market-btn sm-market-btn-danger sm-market-btn-sm" data-rm="${escapeHtml(it.symbol)}">Remove</button>
             </div>`;
        return `
          <tr data-sym-row="${escapeHtml(it.symbol)}">
            <td>
              <button type="button" class="sm-market-stock-link" data-open="${escapeHtml(it.symbol)}">
                <span class="sm-market-logo-chip">${escapeHtml(it.symbol.slice(0, 3))}</span>
                <span><span class="sm-market-stock-name">${escapeHtml(it.short_name)}</span><br><span class="sm-market-small">${escapeHtml(it.symbol)}</span></span>
              </button>
            </td>
            <td class="sm-market-right sm-market-num">${fmtINR(it.last_price)}</td>
            <td class="sm-market-right sm-market-num ${changeClass(it.percent_change)}">${fmtPct(it.percent_change)}</td>
            <td class="sm-market-right sm-market-num">${aboveCell}</td>
            <td class="sm-market-right sm-market-num">${belowCell}</td>
            <td>${renderStatusBadge(it)}</td>
            <td>${actionsCell}</td>
          </tr>`;
      })
      .join("");
  }

  function bindTableEvents(active) {
    const tbody = root.querySelector("#sm-wl-tbody");
    if (!tbody || !active) return;

    tbody.querySelectorAll("[data-open]").forEach((el) =>
      addListener(el, "click", () => navigate(`/stocks/${encodeURIComponent(el.dataset.open)}`)),
    );
    tbody.querySelectorAll("[data-trade]").forEach((el) =>
      addListener(el, "click", () => navigate(`/portfolio?symbol=${encodeURIComponent(el.dataset.trade)}`)),
    );
    tbody.querySelectorAll("[data-edit]").forEach((el) =>
      addListener(el, "click", () => {
        state.editingSymbol = el.dataset.edit;
        paintTable(active);
      }),
    );
    tbody.querySelectorAll("[data-cancel]").forEach((el) =>
      addListener(el, "click", () => {
        state.editingSymbol = null;
        paintTable(active);
      }),
    );
    tbody.querySelectorAll("[data-save]").forEach((el) =>
      addListener(el, "click", async () => {
        const sym = el.dataset.save;
        const row = tbody.querySelector(`[data-sym-row="${CSS.escape(sym)}"]`);
        const aboveRaw = row?.querySelector(".sm-wl-edit-above")?.value.trim() ?? "";
        const belowRaw = row?.querySelector(".sm-wl-edit-below")?.value.trim() ?? "";
        const check = validateThresholds(aboveRaw, belowRaw);
        if (check.error) {
          notify(check.error, "error");
          return;
        }
        try {
          await api.request(`/watchlist/${active.id}/items/${encodeURIComponent(sym)}`, {
            method: "PATCH",
            body: JSON.stringify({
              alert_above: check.above,
              alert_below: check.below,
            }),
          });
          state.editingSymbol = null;
          notify(`Updated alerts for ${sym}`, "success");
          await load();
        } catch (err) {
          notify(err.message, "error");
        }
      }),
    );
    tbody.querySelectorAll("[data-rm]").forEach((el) =>
      addListener(el, "click", async () => {
        try {
          await api.request(`/watchlist/${active.id}/items/${encodeURIComponent(el.dataset.rm)}`, { method: "DELETE" });
          if (state.editingSymbol === el.dataset.rm) state.editingSymbol = null;
          notify(`Removed ${el.dataset.rm}`, "info");
          await load();
        } catch (err) {
          notify(err.message, "error");
        }
      }),
    );
  }

  function paintTable(active) {
    const tbody = root.querySelector("#sm-wl-tbody");
    if (!tbody || !active) return;
    tbody.innerHTML = renderRowsHtml(getFilteredItems(active));
    bindTableEvents(active);
  }

  function paint() {
    const active = getActiveWatchlist();
    const items = getFilteredItems(active);

    root.innerHTML = `
      <div class="sm-market-stack">
        <div class="sm-market-page-head">
          <div>
            <h1>${escapeHtml(t("watchlist_title"))}</h1>
            <p class="sm-market-page-sub">Track stocks across custom lists and configure target price alerts in ₹ (demo quotes).</p>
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
            <datalist id="sm-wl-symbols-list">
              ${COMMON_SYMBOLS.map((s) => `<option value="${s}"></option>`).join("")}
            </datalist>
            <div class="sm-market-filters-grid" style="align-items:end;margin-bottom:6px">
              <div>
                <label class="sm-market-label" for="sm-wl-add-sym">Add Stock Symbol</label>
                <input id="sm-wl-add-sym" class="sm-market-input" list="sm-wl-symbols-list" placeholder="e.g. RELIANCE.NS" autocomplete="off" />
              </div>
              <div>
                <label class="sm-market-label" for="sm-wl-add-above">Alert Above (₹ target)</label>
                <input id="sm-wl-add-above" class="sm-market-input" type="number" min="0.01" step="0.5" placeholder="e.g. 1350" />
              </div>
              <div>
                <label class="sm-market-label" for="sm-wl-add-below">Alert Below (₹ target)</label>
                <input id="sm-wl-add-below" class="sm-market-input" type="number" min="0.01" step="0.5" placeholder="e.g. 1200" />
              </div>
              <div>
                <button type="button" class="sm-market-btn sm-market-btn-primary" id="sm-wl-add-btn" style="width:100%">+ Add / Update</button>
              </div>
            </div>
            <p class="sm-market-small" style="margin:0 0 14px;color:var(--smm-muted)">
              Enter absolute target prices in ₹ (positive numbers, with Alert Above &gt; Alert Below). Adding a stock already in this list updates its alerts.
            </p>

            <div class="sm-market-between" style="margin-bottom:12px">
              <input id="sm-wl-filter" class="sm-market-input" style="max-width:260px" placeholder="Filter this watchlist..." value="${escapeHtml(state.search)}" />
              <div class="sm-market-row">
                <select id="sm-wl-sort" class="sm-market-select" style="width:auto">
                  <option value="added_at">Sort: Recently Added</option>
                  <option value="symbol">Sort: Symbol (A–Z)</option>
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
                <tbody id="sm-wl-tbody">
                  ${renderRowsHtml(items)}
                </tbody>
              </table>
            </div>
          ` : `<div class="sm-market-empty">No watchlists created yet. Click "+ New Watchlist" to start.</div>`}
        </section>
      </div>
    `;

    const sortEl = root.querySelector("#sm-wl-sort");
    if (sortEl) {
      sortEl.value = state.sortBy;
      addListener(sortEl, "change", (e) => {
        state.sortBy = e.target.value;
        state.sortDir = state.sortBy === "symbol" ? "asc" : "desc";
        load();
      });
    }

    addListener(root.querySelector("#sm-wl-new"), "click", async () => {
      const name = window.prompt("New watchlist name:");
      if (!name || !name.trim()) return;
      try {
        const res = await api.request("/watchlist", { method: "POST", body: JSON.stringify({ name: name.trim() }) });
        state.activeId = res.data.id;
        state.editingSymbol = null;
        notify("Watchlist created", "success");
        await load();
      } catch (err) {
        notify(err.message, "error");
      }
    });

    root.querySelectorAll("[data-wl-tab]").forEach((btn) => {
      addListener(btn, "click", () => {
        state.activeId = Number(btn.dataset.wlTab);
        state.editingSymbol = null;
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
          await load();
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
          state.editingSymbol = null;
          await load();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    }

    const addBtn = root.querySelector("#sm-wl-add-btn");
    if (addBtn && active) {
      addListener(addBtn, "click", async () => {
        const symEl = root.querySelector("#sm-wl-add-sym");
        const aboveEl = root.querySelector("#sm-wl-add-above");
        const belowEl = root.querySelector("#sm-wl-add-below");
        const sym = symEl.value.trim().toUpperCase();
        if (!sym) return notify("Enter a valid symbol (e.g., RELIANCE.NS).", "warning");

        const check = validateThresholds(aboveEl.value.trim(), belowEl.value.trim());
        if (check.error) {
          notify(check.error, "error");
          return;
        }

        const existing = (active.items || []).find((i) => i.symbol === sym);
        try {
          if (existing) {
            await api.request(`/watchlist/${active.id}/items/${encodeURIComponent(sym)}`, {
              method: "PATCH",
              body: JSON.stringify({
                alert_above: check.above,
                alert_below: check.below,
              }),
            });
            notify(`Updated alerts for ${sym}`, "success");
          } else {
            await api.request(`/watchlist/${active.id}/items`, {
              method: "POST",
              body: JSON.stringify({
                symbol: sym,
                alert_above: check.above,
                alert_below: check.below,
              }),
            });
            notify(`Added ${sym}`, "success");
          }
          state.editingSymbol = null;
          await load();
        } catch (err) {
          notify(err.message, "error");
        }
      });
    }

    const flt = root.querySelector("#sm-wl-filter");
    if (flt && active) {
      addListener(flt, "input", (e) => {
        state.search = e.target.value;
        paintTable(active);
      });
    }

    bindTableEvents(active);
  }

  root.innerHTML = `<div class="sm-market-skeleton"></div>`;
  await load();
}
