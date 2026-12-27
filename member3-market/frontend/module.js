/**
 * SmartMoney — Member 3 Market Intelligence Feature Module.
 *
 * Integration contract:
 *   export async function mount(container, context)
 *   export function unmount()
 *
 * Reads the active path and query from window.location at mount time.
 * Disposes of charts, listeners, timers, in-flight requests, and language subscriptions on unmount.
 */
import { createApiClient } from "./lib/api.js";
import { createChartRegistry } from "./lib/charts.js";
import { escapeHtml } from "./lib/format.js";
import { createT, loadTranslations } from "./lib/i18n.js";
import { renderCalendarView } from "./views/calendar.js";
import { renderDetectiveView } from "./views/detective.js";
import { renderMarketsView } from "./views/markets.js";
import { renderPortfolioView } from "./views/portfolio.js";
import { renderStockDetailView } from "./views/stock_detail.js";
import { renderWatchlistView } from "./views/watchlist.js";

let _activeState = null;

function parseRoute(pathname) {
  const clean = (pathname || "/markets").replace(/\/+$/, "") || "/markets";
  if (clean.startsWith("/stocks/")) {
    return { view: "stock", symbol: clean.slice("/stocks/".length) };
  }
  if (clean === "/market-detective") return { view: "detective" };
  if (clean === "/watchlist") return { view: "watchlist" };
  if (clean === "/portfolio") return { view: "portfolio" };
  if (clean === "/calendar") return { view: "calendar" };
  return { view: "markets" };
}

function buildModuleShell(container, t, activeView, navigate, addListener) {
  const root = document.createElement("div");
  root.className = "sm-market-root";

  const tabs = [
    ["markets", "/markets", t("nav_markets")],
    ["detective", "/market-detective", t("nav_detective")],
    ["watchlist", "/watchlist", t("nav_watchlist")],
    ["portfolio", "/portfolio", t("nav_portfolio")],
    ["calendar", "/calendar", t("nav_calendar")],
  ];

  root.innerHTML = `
    <div class="sm-market-banner" role="status">
      <span><strong>DEMO:</strong> ${escapeHtml(t("demo_banner"))}</span>
    </div>
    <nav class="sm-market-subnav" aria-label="Market Intelligence sections">
      ${tabs.map(([key, path, label]) => `
        <button type="button" class="sm-market-subnav-btn ${activeView === key || (activeView === "stock" && key === "markets") ? "sm-market-active" : ""}" data-nav="${path}">
          ${escapeHtml(label)}
        </button>`).join("")}
    </nav>
    <div class="sm-market-view-slot"></div>
  `;

  root.querySelectorAll("[data-nav]").forEach((btn) => {
    addListener(btn, "click", () => navigate(btn.dataset.nav));
  });

  container.innerHTML = "";
  container.appendChild(root);
  return root.querySelector(".sm-market-view-slot");
}

export async function mount(container, context = {}) {
  // Always clean up any previous mount cleanly first
  unmount();

  if (!container) {
    throw new Error("Market Intelligence mount() requires a target DOM container.");
  }

  const listeners = [];
  const addListener = (target, event, handler, opts) => {
    if (!target) return;
    target.addEventListener(event, handler, opts);
    listeners.push(() => target.removeEventListener(event, handler, opts));
  };

  const api = createApiClient(context);
  const charts = createChartRegistry();
  let currentLang = context.language || "en";
  let unsubLang = null;

  const navigate = (path) => {
    if (typeof context.navigate === "function") {
      context.navigate(path);
    } else {
      window.history.pushState({}, "", path);
      mount(container, context);
    }
  };

  const notify = (message, type = "info") => {
    if (typeof context.notify === "function") {
      context.notify(message, type);
    } else {
      console.info(`[SmartMoney:${type}]`, message);
    }
  };

  const openChat = (payload) => {
    if (typeof context.openChat === "function") {
      context.openChat(payload);
    } else {
      notify("Chat panel is provided by Member 1 & Member 2 in the integrated shell.", "info");
    }
  };

  async function renderCurrent() {
    charts.destroyAll();
    const dict = await loadTranslations(currentLang);
    const t = createT(dict);
    const route = parseRoute(window.location.pathname);
    const viewSlot = buildModuleShell(container, t, route.view, navigate, addListener);
    const env = { api, charts, t, language: currentLang, navigate, notify, openChat, addListener, user: context.user || null };

    if (route.view === "stock") {
      await renderStockDetailView(viewSlot, env, route.symbol);
    } else if (route.view === "detective") {
      await renderDetectiveView(viewSlot, env);
    } else if (route.view === "watchlist") {
      await renderWatchlistView(viewSlot, env);
    } else if (route.view === "portfolio") {
      await renderPortfolioView(viewSlot, env);
    } else if (route.view === "calendar") {
      await renderCalendarView(viewSlot, env);
    } else {
      await renderMarketsView(viewSlot, env);
    }
  }

  if (typeof context.onLanguageChange === "function") {
    unsubLang = context.onLanguageChange((newLang) => {
      currentLang = newLang || "en";
      renderCurrent();
    });
  }

  _activeState = {
    container,
    api,
    charts,
    listeners,
    unsubLang,
  };

  await renderCurrent();
}

export function unmount() {
  if (!_activeState) return;
  const { container, api, charts, listeners, unsubLang } = _activeState;
  try { api.abortAll(); } catch (_e) { /* noop */ }
  try { charts.destroyAll(); } catch (_e) { /* noop */ }
  for (const off of listeners) {
    try { off(); } catch (_e) { /* noop */ }
  }
  if (typeof unsubLang === "function") {
    try { unsubLang(); } catch (_e) { /* noop */ }
  }
  if (container) container.innerHTML = "";
  _activeState = null;
}
