/* Dashboard sidebar and floating AI Assistant button for the unified shell. */

const svg = (paths) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${paths}</svg>`;

const ICONS = {
  dashboard: '<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
  markets: '<path d="M3 3v18h18"/><path d="m7 15 4-5 3 3 5-7"/>',
  detective: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/><path d="M8 11h6M11 8v6"/>',
  news: '<path d="M4 4h13v16H5a2 2 0 0 1-2-2V5a1 1 0 0 1 1-1Z"/><path d="M17 8h4v10a2 2 0 0 1-4 0"/><path d="M7 8h6M7 12h6M7 16h4"/>',
  calendar: '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  portfolio: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 13h18"/>',
  watchlist: '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2-5.6-2.9-5.6 2.9 1.1-6.2L3 9.6l6.2-.9Z"/>',
  bot: '<path d="M12 8V4H8"/><rect x="4" y="8" width="16" height="12" rx="2"/><path d="M2 14h2M20 14h2M15 13v2M9 13v2"/>',
  impact: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/>',
  book: '<path d="M2 4h6a4 4 0 0 1 4 4v13a3 3 0 0 0-3-3H2Z"/><path d="M22 4h-6a4 4 0 0 0-4 4v13a3 3 0 0 1 3-3h7Z"/>',
  quiz: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 0 1 5 .3c0 1.7-2.5 2.2-2.5 3.7M12 17h.01"/>',
  score: '<circle cx="12" cy="8" r="6"/><path d="M8.5 13 7 22l5-3 5 3-1.5-9"/>',
  calculator: '<rect x="4" y="2" width="16" height="20" rx="2"/><path d="M8 6h8M8 11h.01M12 11h.01M16 11h.01M8 15h.01M12 15h.01M16 15v3M8 18h.01M12 18h.01"/>',
  sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M2 14h4M10 8h4M18 16h4"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  panel: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M9 3v18"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  close: '<path d="M18 6 6 18M6 6l12 12"/>',
};

// Only pages that exist in the shell. A null path marks the Logout action.
const GROUPS = [
  { id: "main", title: "Main", items: [["/dashboard", "Dashboard", "dashboard"]] },
  { id: "market", title: "Market Intelligence", items: [
    ["/markets", "Market Overview", "markets"],
    ["/market-detective", "Market Detective", "detective"],
    ["/news", "Market News", "news"],
    ["/calendar", "Economic Calendar", "calendar"],
  ] },
  { id: "portfolio", title: "Portfolio", items: [
    ["/portfolio", "My Portfolio", "portfolio"],
    ["/watchlist", "Watchlist", "watchlist"],
  ] },
  { id: "ai", title: "AI Intelligence", items: [
    ["/chat", "AI Assistant", "bot"],
    ["/impact", "My Financial Impact", "impact"],
    ["/scam-detector", "Scam Detector", "shield"],
  ] },
  { id: "learning", title: "Learning", items: [
    ["/learn", "Learning Hub", "book"],
    ["/quiz", "Quizzes & News Quiz", "quiz"],
    ["/knowledge-score", "Knowledge Score", "score"],
    ["/calculators", "Calculators", "calculator"],
    ["/simulator", "What-If & Stress Test", "sliders"],
  ] },
  { id: "account", title: "Account", items: [
    ["/profile", "My Profile", "user"],
    ["/legal", "Legal Policy", "shield"],
    [null, "Logout", "logout"],
  ] },
];

// Routes that belong to a page listed under another path.
const ALIASES = { "/": "/dashboard", "/stocks": "/markets", "/settings": "/profile" };

const CLOSED_KEY = "sm_nav_closed_groups";
const RAIL_KEYS = { desktop: "sm_nav_collapsed_desktop", tablet: "sm_nav_collapsed_tablet" };

const read = (key) => { try { return localStorage.getItem(key); } catch { return null; } };
const write = (key, value) => { try { localStorage.setItem(key, value); } catch {} };

function readClosed() {
  try {
    const list = JSON.parse(read(CLOSED_KEY) || "[]");
    return new Set(Array.isArray(list) ? list : []);
  } catch {
    return new Set();
  }
}

let controller = null;
let depthReady = false;

// The modules draw charts in dark-on-white colours. These are the same hues, readable on dark glass.
const CHART_COLOURS = {
  "103,61,54": "94,220,245", "16,61,54": "94,220,245", "19,118,94": "52,211,153", "21,128,61": "74,222,128", "0,168,120": "74,222,128",
  "220,38,38": "248,113,113", "37,99,235": "125,180,255", "217,119,6": "251,191,36", "124,58,237": "183,165,255",
  "82,103,98": "169,184,208", "21,47,45": "232,238,248", "223,232,226": "148,190,255", "238,243,239": "148,190,255", "241,245,242": "148,190,255",
  "100,116,139": "169,184,208", "228,242,234": "94,220,245", "191,245,128": "140,233,190",
};
const GRID = new Set(["223,232,226", "238,243,239", "241,245,242"]);

function recolour(value) {
  if (typeof value !== "string") return value;
  const hex = value.match(/^#([0-9a-f]{6})$/i);
  const rgba = value.match(/^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+))?\)$/i);
  if (!hex && !rgba) return value;
  const key = hex ? [0, 2, 4].map((i) => parseInt(hex[1].slice(i, i + 2), 16)).join(",") : rgba.slice(1, 4).join(",");
  const next = CHART_COLOURS[key];
  if (!next) return value;
  const alpha = rgba?.[4] ?? (GRID.has(key) ? "0.16" : "1");
  return `rgba(${next},${alpha})`;
}

/* Walks plain option and dataset objects, changing colour strings only: never numbers, labels or data. */
function recolourTree(node, depth = 0) {
  if (!node || typeof node !== "object" || depth > 6) return;
  for (const key of Object.keys(node)) {
    if (key === "data" || (key === "labels" && Array.isArray(node[key]))) continue;
    const value = node[key];
    if (typeof value === "string") {
      if (/color$/i.test(key) || key === "color") node[key] = recolour(value);
    } else if (Array.isArray(value)) {
      if (/color$/i.test(key)) node[key] = value.map(recolour);
      else value.forEach((item) => recolourTree(item, depth + 1));
    } else if (value && [Object.prototype, null].includes(Object.getPrototypeOf(value))) {
      recolourTree(value, depth + 1);
    }
  }
}

const chartTheme = {
  id: "smGlassChartTheme",
  // Before init: the legend resolves its colours ahead of this plugin's first update.
  beforeInit(chart) {
    recolourTree(chart.config._config?.options);
  },
  beforeUpdate(chart) {
    chart.config.data.datasets.forEach((dataset) => recolourTree(dataset));
    recolourTree(chart.config._config?.options);
  },
};

/* Pointer depth and chart tooltip styling. Set up once; does nothing on touch or low-powered devices. */
function initDepth() {
  if (depthReady) return;
  depthReady = true;

  if (window.Chart) {
    window.Chart.register(chartTheme);
    window.Chart.defaults.color = "#A9B8D0";
    window.Chart.defaults.borderColor = "rgba(148, 190, 255, 0.16)";
    // Appearance only: data, scales and tooltip text stay as each chart defines them.
    Object.assign(window.Chart.defaults.plugins.tooltip, {
      backgroundColor: "rgba(16, 28, 44, 0.96)", titleColor: "#FFFFFF", bodyColor: "#E8EEF5", footerColor: "#E8EEF5",
      borderColor: "rgba(140, 233, 190, 0.4)", borderWidth: 1, padding: 12, cornerRadius: 10, boxPadding: 4,
    });
  }

  const weak = (navigator.hardwareConcurrency || 8) <= 4 || (navigator.deviceMemory || 8) <= 4;
  document.documentElement.classList.toggle("sm-lowfx", weak);
  const fine = window.matchMedia("(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)");
  const SURFACES = ".sm-hero, .sm-index-card, .sm-stock-card, .sm-tool-tile, .sm-market-tile, .sm-learn-catalog-card";
  let last = null;
  const reset = (el) => { el?.style.removeProperty("--px"); el?.style.removeProperty("--py"); };
  document.addEventListener("pointermove", (event) => {
    if (weak || !fine.matches) return;
    const el = event.target.closest?.(SURFACES) || null;
    if (el !== last) { reset(last); last = el; }
    if (!el) return;
    const box = el.getBoundingClientRect();
    // -0.5 to 0.5 from the centre of the surface.
    el.style.setProperty("--px", ((event.clientX - box.left) / box.width - 0.5).toFixed(3));
    el.style.setProperty("--py", ((event.clientY - box.top) / box.height - 0.5).toFixed(3));
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => reset(last));
}

export const menuButtonHtml =
  `<button type="button" id="sm-nav-open" class="sm-nav-open" aria-label="Open navigation" aria-controls="sm-nav" aria-expanded="false">${svg(ICONS.menu)}</button>`;

/**
 * Builds the sidebar inside `layout`. The menu button (menuButtonHtml) must already be in the layout.
 * Buttons carry data-nav; the shell binds their navigation.
 */
export function mountSidebar(layout, { onBrand, onLogout }) {
  initDepth();
  controller?.abort();
  controller = new AbortController();
  const { signal } = controller;

  const closed = readClosed();
  const aside = document.createElement("aside");
  aside.id = "sm-nav";
  aside.className = "sm-nav";
  aside.setAttribute("aria-label", "SmartMoney Navigation");

  const item = ([path, label, icon]) =>
    `<button type="button" class="sm-nav-item" ${path ? `data-nav="${path}"` : 'data-nav-logout=""'} data-tip="${label.replace(/&/g, "&amp;")}" aria-label="${label.replace(/&/g, "&amp;")}">${svg(ICONS[icon])}<span class="sm-nav-label">${label.replace(/&/g, "&amp;")}</span></button>`;

  aside.innerHTML = `
    <div class="sm-nav-head">
      <button type="button" class="sm-nav-brand" id="sm-brand-home" aria-label="SmartMoney home">
        <span class="sm-core-brand-mark">S</span>
        <span class="sm-nav-brand-text"><strong>SmartMoney</strong><small>Stocks · News · Learn</small></span>
      </button>
      <button type="button" class="sm-nav-toggle" aria-controls="sm-nav">${svg(ICONS.panel)}</button>
      <button type="button" class="sm-nav-close" aria-label="Close navigation">${svg(ICONS.close)}</button>
    </div>
    <nav class="sm-nav-scroll">
      ${GROUPS.map((group) => `
        <div class="sm-nav-group${closed.has(group.id) ? " is-closed" : ""}" data-group="${group.id}">
          <button type="button" class="sm-nav-group-btn" aria-expanded="${!closed.has(group.id)}" aria-controls="sm-nav-group-${group.id}">
            <span>${group.title}</span>${svg(ICONS.chevron)}
          </button>
          <div class="sm-nav-group-body" id="sm-nav-group-${group.id}"><div>${group.items.map(item).join("")}</div></div>
        </div>`).join("")}
    </nav>`;

  const backdrop = document.createElement("div");
  backdrop.className = "sm-nav-backdrop";
  const tip = document.createElement("div");
  tip.className = "sm-nav-tip";
  tip.setAttribute("aria-hidden", "true");
  tip.hidden = true;
  layout.prepend(aside, backdrop);
  layout.append(tip);

  const openButton = layout.querySelector("#sm-nav-open");
  const toggle = aside.querySelector(".sm-nav-toggle");
  const wrap = layout.querySelector(".sm-core-main-wrap");
  const mobile = window.matchMedia("(max-width: 640px)");
  const desktop = window.matchMedia("(min-width: 1200px)");
  const tier = () => (desktop.matches ? "desktop" : "tablet");
  const isRail = () => layout.classList.contains("is-rail");

  const applyRail = () => {
    const saved = read(RAIL_KEYS[tier()]);
    const rail = !mobile.matches && (saved === null ? tier() === "tablet" : saved === "1");
    layout.classList.toggle("is-rail", rail);
    toggle.setAttribute("aria-expanded", String(!rail));
    toggle.setAttribute("aria-label", rail ? "Expand sidebar" : "Collapse sidebar");
    toggle.dataset.tip = rail ? "Expand sidebar" : "";
    tip.hidden = true;
  };

  const setDrawer = (open, restoreFocus = true) => {
    const wasOpen = layout.classList.contains("is-drawer-open");
    layout.classList.toggle("is-drawer-open", open);
    openButton.setAttribute("aria-expanded", String(open));
    if (wrap) wrap.inert = open;
    if (open) { aside.setAttribute("role", "dialog"); aside.setAttribute("aria-modal", "true"); }
    else { aside.removeAttribute("role"); aside.removeAttribute("aria-modal"); }
    if (open) aside.querySelector(".sm-nav-close").focus();
    else if (wasOpen && restoreFocus) openButton.focus();
  };

  const showTip = (target) => {
    if (!isRail() || !target?.dataset.tip) { tip.hidden = true; return; }
    const box = target.getBoundingClientRect();
    tip.textContent = target.dataset.tip;
    tip.style.top = `${box.top + box.height / 2}px`;
    tip.style.left = `${aside.getBoundingClientRect().right + 8}px`;
    tip.hidden = false;
  };

  aside.addEventListener("pointerover", (e) => showTip(e.target.closest("[data-tip]")), { signal });
  aside.addEventListener("focusin", (e) => showTip(e.target.closest("[data-tip]")), { signal });
  aside.addEventListener("pointerleave", () => { tip.hidden = true; }, { signal });
  aside.addEventListener("focusout", () => { tip.hidden = true; }, { signal });
  aside.querySelector(".sm-nav-scroll").addEventListener("scroll", () => { tip.hidden = true; }, { signal });

  aside.querySelectorAll(".sm-nav-group-btn").forEach((button) => {
    button.addEventListener("click", () => {
      const group = button.parentElement;
      const isClosed = group.classList.toggle("is-closed");
      button.setAttribute("aria-expanded", String(!isClosed));
      if (isClosed) closed.add(group.dataset.group);
      else closed.delete(group.dataset.group);
      write(CLOSED_KEY, JSON.stringify([...closed]));
    }, { signal });
  });

  toggle.addEventListener("click", () => {
    write(RAIL_KEYS[tier()], isRail() ? "0" : "1");
    applyRail();
  }, { signal });

  aside.querySelector("#sm-brand-home").addEventListener("click", onBrand, { signal });
  aside.querySelector("[data-nav-logout]").addEventListener("click", onLogout, { signal });
  openButton.addEventListener("click", () => setDrawer(true), { signal });
  aside.querySelector(".sm-nav-close").addEventListener("click", () => setDrawer(false), { signal });
  backdrop.addEventListener("click", () => setDrawer(false), { signal });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && layout.classList.contains("is-drawer-open")) {
      e.stopImmediatePropagation();
      setDrawer(false);
    }
  }, { signal, capture: true });

  const onViewport = () => { setDrawer(false, false); applyRail(); };
  mobile.addEventListener("change", onViewport, { signal });
  desktop.addEventListener("change", onViewport, { signal });
  applyRail();

  return {
    setActive(pathname) {
      const section = `/${pathname.split("/")[1] || ""}`;
      const current = ALIASES[section] || section;
      aside.querySelectorAll("[data-nav]").forEach((button) => {
        const active = button.dataset.nav === current;
        button.classList.toggle("is-active", active);
        if (active) button.setAttribute("aria-current", "page");
        else button.removeAttribute("aria-current");
      });
      aside.querySelectorAll(".sm-nav-group").forEach((group) => {
        group.classList.toggle("has-active", !!group.querySelector(".is-active"));
      });
      tip.hidden = true;
      setDrawer(false, false);
    },
  };
}

/** Floating button that toggles the shell's existing AI chat drawer. */
export function mountAssistantButton(layout, drawer, { open, close }) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "sm-ai-fab";
  button.setAttribute("aria-label", "AI Assistant");
  button.setAttribute("aria-haspopup", "dialog");
  button.setAttribute("aria-controls", drawer.id);
  button.innerHTML = `<span class="sm-ai-fab-icon">${svg(ICONS.bot)}</span><span class="sm-ai-fab-text">AI Assistant</span>`;
  layout.append(button);

  drawer.setAttribute("role", "dialog");
  drawer.setAttribute("aria-label", "AI Assistant");

  const isOpen = () => drawer.style.display === "block";
  let wasOpen = isOpen();
  const sync = () => {
    const now = isOpen();
    button.setAttribute("aria-expanded", String(now));
    // Closing from inside the chat would otherwise leave keyboard focus nowhere.
    if (wasOpen && !now && (document.activeElement === document.body || drawer.contains(document.activeElement))) {
      button.focus({ preventScroll: true });
    }
    wasOpen = now;
  };
  const observer = new MutationObserver(() => {
    if (!button.isConnected) { observer.disconnect(); return; }
    sync();
  });
  observer.observe(drawer, { attributes: true, attributeFilter: ["style"] });
  sync();

  button.addEventListener("click", async () => {
    if (isOpen()) { close(); return; }
    // Article pages are the only page context the chat backend understands.
    const article = window.location.pathname.match(/^\/(?:news|impact)\/(\d+)$/);
    await open(article
      ? { type: "article", id: article[1], route: window.location.pathname }
      : { type: "general", route: window.location.pathname });
    // The chat builds itself after loading its translations.
    for (let i = 0; i < 40 && isOpen(); i++) {
      const input = drawer.querySelector(".sm-ai-input");
      if (input) { input.focus({ preventScroll: true }); break; }
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
  });
}
